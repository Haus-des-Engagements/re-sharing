"""Writes of the lending app."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from decimal import Decimal

from auditlog.context import set_actor
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from re_sharing.lending import selectors
from re_sharing.lending.models import Item
from re_sharing.lending.models import Loan
from re_sharing.lending.models import LoanComment
from re_sharing.lending.models import LoanLine
from re_sharing.organizations.models import Organization
from re_sharing.organizations.services import user_has_normal_bookingpermission


@dataclass(frozen=True)
class RequestedLine:
    item: Item
    quantity: int
    daily_rate: Decimal | None
    total_amount: Decimal


@dataclass(frozen=True)
class LoanRequest:
    """A checked and priced request to borrow. The preview shows it and
    `create_loan` stores it, so both always carry the same amounts."""

    organization: Organization
    pickup_from: datetime
    return_until: datetime
    days: int
    lines: list[RequestedLine]

    @property
    def total_amount(self) -> Decimal:
        return sum((line.total_amount for line in self.lines), Decimal("0.00"))


def build_loan_request(
    *,
    user,
    organization: Organization,
    pickup_date: date,
    return_date: date,
    quantities: dict[int, int],
) -> LoanRequest:
    """
    Check that the user may borrow the given quantities (item id -> quantity)
    for the organization on these dates, and price them.

    Raises:
        ValidationError: with a code that names the reason
        PermissionDenied: without a confirmed booking permission
    """
    _check_not_paused()
    _check_borrower(user, organization)
    period = _check_dates(pickup_date, return_date)
    days = selectors.count_days(pickup_date, return_date)

    wanted = {item_id: qty for item_id, qty in quantities.items() if qty > 0}
    lines = []
    for item in Item.objects.filter(pk__in=wanted).order_by("name", "pk"):
        quantity = wanted[item.pk]
        if item.managers_only and not selectors.is_lending_manager(user):
            raise ValidationError(
                _("%(item)s is not available for your organization")
                % {"item": item.name},
                code="item_not_available",
            )
        available = selectors.get_available_quantity(item, *period)
        if quantity > available:
            raise ValidationError(
                _("Only %(n)s available for %(item)s")
                % {"n": available, "item": item.name},
                code="not_available",
            )
        lines.append(
            RequestedLine(
                item=item,
                quantity=quantity,
                daily_rate=item.daily_rate,
                total_amount=selectors.calculate_line_total(
                    item.daily_rate, quantity, days
                ),
            )
        )
    if not lines:
        raise ValidationError(_("Please select at least one item."), code="no_items")

    return LoanRequest(
        organization=organization,
        pickup_from=period[0],
        return_until=period[1],
        days=days,
        lines=lines,
    )


def _check_not_paused() -> None:
    """A pause stops everybody, managers too, with the message it was given."""
    pause = selectors.get_active_pauses().first()
    if pause is not None:
        raise ValidationError(pause.message, code="paused")


def _check_borrower(user, organization: Organization) -> None:
    if not user.is_authenticated:
        raise ValidationError(
            _("You need to log in before you can borrow equipment."),
            code="login_required",
        )
    if selectors.is_lending_manager(user):
        return
    if not user_has_normal_bookingpermission(user, organization):
        raise PermissionDenied(
            _("You don't have permission to book for this organization")
        )
    if not selectors.organization_can_borrow(organization):
        raise ValidationError(
            _(
                "Your organisation is not eligible to borrow equipment. "
                "Please contact us if you think you should have access."
            ),
            code="not_eligible",
        )


def _check_dates(pickup_date: date, return_date: date) -> tuple[datetime, datetime]:
    if not selectors.is_valid_pickup_date(pickup_date):
        raise ValidationError(
            _("Pickup not available on this date."), code="invalid_pickup_date"
        )
    if not selectors.is_valid_return_date(return_date):
        raise ValidationError(
            _("Return not available on this date."), code="invalid_return_date"
        )
    if pickup_date >= return_date:
        raise ValidationError(
            _("Return date must be after pickup date."), code="return_before_pickup"
        )
    return selectors.get_loan_period(pickup_date, return_date)


@transaction.atomic
def create_loan(
    *,
    user,
    organization: Organization,
    pickup_date: date,
    return_date: date,
    quantities: dict[int, int],
) -> Loan:
    """Create a confirmed loan with one line per requested item."""
    # Requests for the same items wait for each other here, so two of them
    # cannot both take the last unit.
    requested_ids = [item_id for item_id, qty in quantities.items() if qty > 0]
    list(Item.objects.select_for_update().filter(pk__in=requested_ids).order_by("pk"))

    loan_request = build_loan_request(
        user=user,
        organization=organization,
        pickup_date=pickup_date,
        return_date=return_date,
        quantities=quantities,
    )
    with set_actor(user):
        loan = Loan.objects.create(
            organization=organization,
            user=user,
            status=Loan.Status.CONFIRMED,
            pickup_from=loan_request.pickup_from,
            return_until=loan_request.return_until,
        )
        for line in loan_request.lines:
            LoanLine.objects.create(
                loan=loan,
                item=line.item,
                quantity=line.quantity,
                daily_rate=line.daily_rate,
                total_amount=line.total_amount,
            )
    return loan


# ---- cancelling and confirming ------------------------------------------------


def get_loan_for_user(*, user, slug: str) -> Loan:
    loan = get_object_or_404(Loan, slug=slug)
    if not selectors.user_can_see_loan(user, loan):
        raise PermissionDenied
    return loan


def cancel_loan(*, user, slug: str) -> Loan:
    loan = get_loan_for_user(user=user, slug=slug)
    return _cancel_loan(loan, user, cancelable=Loan.is_cancelable)


def cancel_loan_line(*, user, slug: str, line_id: int) -> LoanLine:
    loan = get_loan_for_user(user=user, slug=slug)
    return _cancel_line(loan, line_id, user, cancelable=LoanLine.is_cancelable)


def manager_confirm_loan(*, user, slug: str) -> Loan:
    """Confirm a pending loan. Lines cancelled before stay cancelled."""
    loan = _get_loan_for_manager(user, slug)
    if not loan.is_confirmable():
        raise ValidationError(_("This booking cannot be confirmed"))
    with set_actor(user):
        loan.status = Loan.Status.CONFIRMED
        loan.save()
    return loan


def manager_cancel_loan(*, user, slug: str) -> Loan:
    """Cancel a loan, also after its period has started or ended."""
    loan = _get_loan_for_manager(user, slug)
    return _cancel_loan(loan, user, cancelable=Loan.is_cancelable_by_manager)


def manager_cancel_loan_line(*, user, slug: str, line_id: int) -> LoanLine:
    """Cancel a line, also after the period of its loan has started or ended."""
    loan = _get_loan_for_manager(user, slug)
    return _cancel_line(
        loan, line_id, user, cancelable=LoanLine.is_cancelable_by_manager
    )


def _get_loan_for_manager(user, slug: str) -> Loan:
    if not selectors.is_lending_manager(user):
        raise PermissionDenied
    return get_object_or_404(Loan, slug=slug)


def _cancel_loan(loan: Loan, user, *, cancelable: Callable[[Loan], bool]) -> Loan:
    """`cancelable` is the rule of who cancels: the borrower's or the manager's."""
    if not cancelable(loan):
        raise ValidationError(_("This booking cannot be cancelled"))
    with set_actor(user), transaction.atomic():
        loan.status = Loan.Status.CANCELLED
        loan.save()
        now = timezone.now()
        for line in loan.loanlines_of_loan.filter(cancelled_at__isnull=True):
            line.cancelled_at = now
            line.save()
    return loan


def _cancel_line(
    loan: Loan, line_id: int, user, *, cancelable: Callable[[LoanLine], bool]
) -> LoanLine:
    line = get_object_or_404(LoanLine, pk=line_id, loan=loan)
    if not cancelable(line):
        raise ValidationError(_("This item cannot be cancelled"))
    with set_actor(user):
        line.cancelled_at = timezone.now()
        line.save()
    return line


# ---- corrections by managers ---------------------------------------------------


def manager_add_loan_line(
    *,
    user,
    slug: str,
    item_id: int,
    quantity: int,
    total_amount: Decimal | None = None,
) -> LoanLine:
    """
    Add a line for the period of the loan. The manager records what happened:
    stock, pickup and return days, closures and a pause are not checked.
    Without an amount the line is priced like any other.
    """
    loan = _get_loan_for_manager(user, slug)
    if loan.status == Loan.Status.CANCELLED:
        raise ValidationError(_("A cancelled booking cannot be changed"))
    if quantity < 1:
        raise ValidationError(_("The quantity must be at least one"))
    item = get_object_or_404(Item, pk=item_id)
    if total_amount is None:
        total_amount = selectors.calculate_line_total(
            item.daily_rate, quantity, _count_days(loan)
        )
    _check_amount(total_amount)

    line = LoanLine(
        loan=loan,
        item=item,
        quantity=quantity,
        daily_rate=_rate_that_gives(total_amount, item.daily_rate, quantity, loan),
        total_amount=total_amount,
    )
    line.full_clean()
    with set_actor(user):
        line.save()
    return line


def manager_set_loan_line_amount(
    *, user, slug: str, line_id: int, total_amount: Decimal
) -> LoanLine:
    """Set the amount of an active line. Its daily rate is emptied unless it
    still gives the amount."""
    loan = _get_loan_for_manager(user, slug)
    line = get_object_or_404(LoanLine, pk=line_id, loan=loan)
    if line.is_cancelled:
        raise ValidationError(_("The amount of a cancelled item cannot be changed"))
    _check_amount(total_amount)

    line.total_amount = total_amount
    line.daily_rate = _rate_that_gives(
        total_amount, line.daily_rate, line.quantity, loan
    )
    line.full_clean()
    with set_actor(user):
        line.save()
    return line


def manager_add_loan_comment(*, user, slug: str, text: str) -> LoanComment:
    """Note something on a loan, also on a cancelled one. The borrower reads
    it on the page of the loan; nobody is notified."""
    loan = _get_loan_for_manager(user, slug)
    comment = LoanComment(loan=loan, user=user, text=text.strip())
    comment.full_clean()
    comment.save()
    return comment


def _count_days(loan: Loan) -> int:
    return selectors.count_days(loan.pickup_date, loan.return_date)


def _check_amount(total_amount: Decimal) -> None:
    if total_amount < 0:
        raise ValidationError(_("The amount cannot be negative"))


def _rate_that_gives(
    total_amount: Decimal, daily_rate: Decimal | None, quantity: int, loan: Loan
) -> Decimal | None:
    """A line keeps its daily rate only while the rate explains its amount."""
    priced = selectors.calculate_line_total(daily_rate, quantity, _count_days(loan))
    return daily_rate if priced == total_amount else None
