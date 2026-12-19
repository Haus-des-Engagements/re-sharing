"""Reads of the lending app."""

from datetime import date
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.db.models import Q
from django.db.models import QuerySet
from django.db.models import Sum
from django.utils import timezone

from re_sharing.lending.models import Item
from re_sharing.lending.models import LendingClosure
from re_sharing.lending.models import LendingPause
from re_sharing.lending.models import LendingTimeSlot
from re_sharing.lending.models import Loan
from re_sharing.lending.models import LoanComment
from re_sharing.lending.models import LoanLine
from re_sharing.organizations.models import Organization
from re_sharing.organizations.services import (
    organizations_with_confirmed_bookingpermission,
)
from re_sharing.organizations.services import user_has_normal_bookingpermission

DASHBOARD_LOANS = 5

# ---- who may borrow ---------------------------------------------------------


def is_lending_manager(user) -> bool:
    return user.is_authenticated and user.is_manager()


def organization_can_borrow(organization: Organization) -> bool:
    """An organization may borrow if one of its groups is marked for lending."""
    return organization.organization_groups.filter(can_borrow_equipment=True).exists()


def get_organizations_to_borrow_for(user) -> QuerySet[Organization]:
    """Managers lend to every organization, users borrow for their own."""
    if not user.is_authenticated:
        return Organization.objects.none()
    if user.is_manager():
        return Organization.objects.all()
    return organizations_with_confirmed_bookingpermission(user)


def user_can_see_lending(user) -> bool:
    """Whether lending concerns the user: it is on, and the user is a manager
    or belongs to an organization that may borrow."""
    if not settings.LENDING_ENABLED or not user.is_authenticated:
        return False
    if user.is_manager():
        return True
    return (
        organizations_with_confirmed_bookingpermission(user)
        .filter(organization_groups__can_borrow_equipment=True)
        .exists()
    )


# ---- pause ------------------------------------------------------------------


def get_active_pauses() -> QuerySet[LendingPause]:
    """Lending is paused while there is at least one of them."""
    return LendingPause.objects.filter(is_active=True)


# ---- items ------------------------------------------------------------------


def get_items(user) -> QuerySet[Item]:
    items = Item.objects.prefetch_related("itemimages_of_item")
    if is_lending_manager(user):
        return items
    return items.filter(managers_only=False)


def get_items_with_availability(
    user, pickup_date: date | None = None, return_date: date | None = None
) -> list[dict]:
    """The items a user can borrow with their stock and, for a valid period,
    what is left of it."""
    period = (
        get_loan_period(pickup_date, return_date)
        if pickup_date and return_date
        else None
    )
    return [
        {
            "item": item,
            "available": (
                get_available_quantity(item, *period) if period else item.quantity
            ),
            "total": item.quantity,
            "daily_rate": item.daily_rate,
        }
        for item in get_items(user)
    ]


# ---- dates ------------------------------------------------------------------


def get_slots(slot_type: str) -> QuerySet[LendingTimeSlot]:
    return LendingTimeSlot.objects.filter(slot_type=slot_type, is_active=True)


def get_pickup_slots() -> QuerySet[LendingTimeSlot]:
    return get_slots(LendingTimeSlot.SlotType.PICKUP)


def get_return_slots() -> QuerySet[LendingTimeSlot]:
    return get_slots(LendingTimeSlot.SlotType.RETURN)


def get_slot_for_date(slot_type: str, day: date) -> LendingTimeSlot | None:
    return get_slots(slot_type).filter(weekday=day.weekday()).first()


def is_closed(day: date) -> bool:
    return any(
        closure.applies_to_date(day)
        for closure in LendingClosure.objects.filter(is_active=True)
    )


def is_valid_pickup_date(day: date) -> bool:
    slot = get_slot_for_date(LendingTimeSlot.SlotType.PICKUP, day)
    return slot is not None and not is_closed(day)


def is_valid_return_date(day: date) -> bool:
    slot = get_slot_for_date(LendingTimeSlot.SlotType.RETURN, day)
    return slot is not None and not is_closed(day)


def get_closure_ranges() -> list[dict]:
    """The active closures in the form the date picker of the borrow page reads."""
    return [
        {
            "start_date": closure.start_date.isoformat()
            if closure.start_date
            else None,
            "end_date": closure.end_date.isoformat() if closure.end_date else None,
            "days": closure.get_weekdays(),
        }
        for closure in LendingClosure.objects.filter(is_active=True)
    ]


def get_loan_period(
    pickup_date: date, return_date: date
) -> tuple[datetime, datetime] | None:
    """From the start of the pickup slot to the end of the return slot, or
    None if one of the days has no slot."""
    pickup_slot = get_slot_for_date(LendingTimeSlot.SlotType.PICKUP, pickup_date)
    return_slot = get_slot_for_date(LendingTimeSlot.SlotType.RETURN, return_date)
    if pickup_slot is None or return_slot is None:
        return None
    return (
        timezone.make_aware(datetime.combine(pickup_date, pickup_slot.start_time)),
        timezone.make_aware(datetime.combine(return_date, return_slot.end_time)),
    )


# ---- availability and price ---------------------------------------------------


def get_available_quantity(item: Item, start: datetime, end: datetime) -> int:
    """Stock minus what confirmed loans hold in an overlapping period. A period
    that ends when another one starts does not overlap it."""
    lent = (
        LoanLine.objects.filter(
            item=item,
            cancelled_at__isnull=True,
            loan__status=Loan.Status.CONFIRMED,
            loan__pickup_from__lt=end,
            loan__return_until__gt=start,
        ).aggregate(total=Sum("quantity"))["total"]
        or 0
    )
    return max(item.quantity - lent, 0)


def count_days(pickup_date: date, return_date: date) -> int:
    """Calendar days of a loan; pickup and return day both count."""
    return (return_date - pickup_date).days + 1


def calculate_line_total(
    daily_rate: Decimal | None, quantity: int, days: int
) -> Decimal:
    if daily_rate is None:
        return Decimal("0.00")
    return daily_rate * quantity * days


# ---- loans ------------------------------------------------------------------


def _with_lines(loans: QuerySet[Loan]) -> QuerySet[Loan]:
    return loans.select_related("organization", "user").prefetch_related(
        "loanlines_of_loan__item"
    )


def user_can_see_loan(user, loan: Loan) -> bool:
    """The borrower, members of the loan's organization and staff."""
    return (
        loan.user_id == user.id
        or user.is_staff
        or user_has_normal_bookingpermission(user, loan.organization)
    )


def get_loans_of_user_organizations(user) -> QuerySet[Loan]:
    organizations = organizations_with_confirmed_bookingpermission(user)
    return _with_lines(Loan.objects.filter(organization__in=organizations))


def get_dashboard_loans(*, user) -> QuerySet[Loan]:
    """The newest pending and confirmed loans of the user's organizations."""
    if not settings.LENDING_ENABLED:
        return Loan.objects.none()
    return get_loans_of_user_organizations(user).filter(
        status__in=[Loan.Status.PENDING, Loan.Status.CONFIRMED]
    )[:DASHBOARD_LOANS]


def manager_filter_loans(
    *,
    status: str = str(Loan.Status.CONFIRMED.value),
    organization_search: str = "",
    period_type: str = "all",
    date_filter: date | None = None,
    show_past: bool = False,
) -> QuerySet[Loan]:
    """Loans of all organizations for the manager list. `period_type` says
    whether `date_filter` is matched against pickups, returns or both."""
    loans = _with_lines(Loan.objects.all())
    if not show_past:
        loans = loans.filter(return_until__gte=timezone.now())
    if status != "all":
        loans = loans.filter(status=int(status))
    if organization_search:
        loans = loans.filter(organization__name__icontains=organization_search)
    if date_filter:
        picked_up = _on_local_date("pickup_from", date_filter)
        returned = _on_local_date("return_until", date_filter)
        if period_type == "pickups":
            loans = loans.filter(picked_up)
        elif period_type == "returns":
            loans = loans.filter(returned)
        else:
            loans = loans.filter(picked_up | returned)
    return loans


def _on_local_date(field: str, day: date) -> Q:
    start = timezone.make_aware(datetime.combine(day, datetime.min.time()))
    end = timezone.make_aware(datetime.combine(day, datetime.max.time()))
    return Q(**{f"{field}__gte": start, f"{field}__lte": end})


def get_loan_with_lines(slug: str) -> Loan | None:
    return _with_lines(Loan.objects.filter(slug=slug)).first()


def get_loan_comments(loan: Loan) -> QuerySet[LoanComment]:
    """What managers noted on the loan, oldest first."""
    return loan.loancomments_of_loan.select_related("user").order_by("created", "id")


# ---- report -----------------------------------------------------------------


def get_report_years() -> list[int]:
    """The years in which confirmed loans were picked up, and the current one."""
    years = set(
        Loan.objects.filter(status=Loan.Status.CONFIRMED).values_list(
            "pickup_from__year", flat=True
        )
    )
    years.add(timezone.localdate().year)
    return sorted(years, reverse=True)


def _empty_cell() -> dict:
    return {
        "lines_count": 0,
        "amount": Decimal("0.00"),
        "not_invoiced_amount": Decimal("0.00"),
    }


def get_lending_report(*, year: int) -> dict:
    """
    What was lent in a year: per item and month the active lines of confirmed
    loans picked up in that month, their amount, and the amount of loans
    without an invoice number.
    """
    lines = LoanLine.objects.filter(
        cancelled_at__isnull=True,
        loan__status=Loan.Status.CONFIRMED,
        loan__pickup_from__year=year,
    ).select_related("loan")
    now = timezone.now()

    cells: dict[tuple[int, int], dict] = {}
    monthly_totals = [_empty_cell() for _month in range(12)]
    yearly_totals = _empty_cell()
    picked_up_totals = {"lines_count": 0, "amount": Decimal("0.00")}
    not_invoiced_loans = set()
    for line in lines:
        month = timezone.localtime(line.loan.pickup_from).month
        invoiced = bool(line.loan.invoice_number)
        cell = cells.setdefault((line.item_id, month), _empty_cell())
        for total in (cell, monthly_totals[month - 1], yearly_totals):
            total["lines_count"] += 1
            total["amount"] += line.total_amount
            if not invoiced:
                total["not_invoiced_amount"] += line.total_amount
        if line.loan.pickup_from < now:
            picked_up_totals["lines_count"] += 1
            picked_up_totals["amount"] += line.total_amount
        if not invoiced and line.total_amount > 0:
            not_invoiced_loans.add(line.loan_id)

    return {
        "rows": [
            {
                "item": item,
                "months": [
                    cells.get((item.pk, month), _empty_cell()) for month in range(1, 13)
                ],
            }
            for item in Item.objects.all()
        ],
        "monthly_totals": monthly_totals,
        "yearly_totals": yearly_totals,
        "picked_up_totals": picked_up_totals,
        "not_yet_invoiced": {
            "loans_count": len(not_invoiced_loans),
            "amount": yearly_totals["not_invoiced_amount"],
        },
    }
