"""
One-time conversion of the lending data that was kept in bookings and
resources into the lending models (ADR 0030).

It is called from migrations with the models of the migration state (`apps`)
and therefore imports no models. It can run any number of times: everything
is matched by its uuid (or, for configuration, by its content), what exists
is left as it is, what is missing is added.

The first deployment converted everything. The cleanup converts items, loans
and lines once more, checks that nothing is left unconverted and only then
deletes the old data.
"""

from collections import defaultdict
from decimal import Decimal

from django.db.models import Q
from django.db.models import Sum

LENDABLE_ITEM = "lendable_item"
# The organization groups the code allowed to borrow until now.
ELIGIBLE_GROUP_IDS = (1, 4)
PENDING, CONFIRMED, CANCELLED, UNAVAILABLE = 1, 2, 3, 4


class ConversionError(Exception):
    """The converted data does not match the old data."""


def convert_lending_data(apps, schema_editor=None):
    convert_configuration(apps)
    convert_loans(apps)


# ---- configuration ------------------------------------------------------------


def convert_configuration(apps):
    """Time slots, closures and the groups that may borrow."""
    _convert_time_slots(apps)
    _convert_restrictions(apps)
    apps.get_model("organizations", "OrganizationGroup").objects.filter(
        pk__in=ELIGIBLE_GROUP_IDS
    ).update(can_borrow_equipment=True)


def _convert_time_slots(apps):
    old_slots = apps.get_model("providers", "LendingTimeSlot").objects.order_by("pk")
    slots = apps.get_model("lending", "LendingTimeSlot").objects
    for slot in old_slots:
        slots.get_or_create(
            slot_type=slot.slot_type,
            weekday=slot.weekday,
            defaults={
                "start_time": slot.start_time,
                "end_time": slot.end_time,
                "is_active": slot.is_active,
            },
        )


def _convert_restrictions(apps):
    """A restriction on a lendable item closes lending on its days. Its times
    and exempt groups never applied to items and are dropped."""
    restrictions = (
        apps.get_model("resources", "ResourceRestriction")
        .objects.filter(resources__type=LENDABLE_ITEM)
        .distinct()
        .order_by("pk")
    )
    closures = apps.get_model("lending", "LendingClosure").objects
    for restriction in restrictions:
        closures.get_or_create(
            start_date=restriction.start_date,
            end_date=restriction.end_date,
            days_of_week=restriction.days_of_week,
            message=restriction.message,
            defaults={"is_active": restriction.is_active},
        )


# ---- items, loans and lines ---------------------------------------------------


def convert_loans(apps):
    """Lendable resources to items, booking groups to loans, item bookings to
    lines. Raises ConversionError if a booking is left without a line or the
    amounts differ."""
    items = _convert_items(apps)
    converted = _convert_bookings(apps, items)
    _verify(apps, converted)


def _convert_items(apps) -> dict:
    """Returns the item of every lendable resource by the id of the resource."""
    resources = apps.get_model("resources", "Resource").objects.filter(
        type=LENDABLE_ITEM
    )
    images = apps.get_model("resources", "ResourceImage").objects
    items = apps.get_model("lending", "Item").objects
    item_images = apps.get_model("lending", "ItemImage").objects

    converted = {}
    for resource in resources.order_by("pk"):
        item = items.filter(uuid=resource.uuid).first()
        if item is None:
            item = items.create(
                uuid=resource.uuid,
                name=resource.name,
                description=resource.description or "",
                quantity=resource.quantity_available or 0,
                daily_rate=_daily_rate(apps, resource),
                managers_only=resource.is_private,
            )
            # saving makes a new slug from the name; keep the old one
            items.filter(pk=item.pk).update(slug=resource.slug)
            for image in images.filter(resource=resource).order_by("pk"):
                item_images.create(
                    item=item, image=image.image.name, description=image.description
                )
        converted[resource.pk] = item
    return converted


def _daily_rate(apps, resource):
    """The price for everyone; without one, the first price by name."""
    with_daily_rate = (
        apps.get_model("resources", "Compensation")
        .objects.filter(resource=resource, daily_rate__isnull=False)
        .order_by("name", "pk")
    )
    compensation = (
        with_daily_rate.filter(organization_groups__isnull=True).first()
        or with_daily_rate.first()
    )
    return compensation.daily_rate if compensation else None


def item_bookings(apps):
    """An item booking is marked as one or is on a lendable resource."""
    return apps.get_model("bookings", "Booking").objects.filter(
        Q(is_item_booking=True) | Q(resource__type=LENDABLE_ITEM)
    )


def _convert_bookings(apps, items) -> list:
    """Returns the bookings converted in this run with their new lines."""
    groups = apps.get_model("bookings", "BookingGroup").objects.in_bulk()
    lines = apps.get_model("lending", "LoanLine").objects
    already_converted = set(lines.values_list("uuid", flat=True))

    of_group, without_group = defaultdict(list), []
    bookings = item_bookings(apps).select_related("compensation").order_by("pk")
    for booking in bookings:
        if booking.uuid in already_converted:
            continue
        if booking.booking_group_id is None:
            without_group.append(booking)
        else:
            of_group[booking.booking_group_id].append(booking)

    # a booking without group becomes a loan of its own
    loans = [
        *(
            (groups[group_id], group_bookings, True)
            for group_id, group_bookings in of_group.items()
        ),
        *((booking, [booking], False) for booking in without_group),
    ]
    converted = []
    for source, loan_bookings, is_group in loans:
        loan = _get_or_create_loan(apps, source, loan_bookings, keep_slug=is_group)
        for booking in loan_bookings:
            line = _convert_booking(apps, booking, loan, items)
            converted.append((booking, line))
    return converted


def _get_or_create_loan(apps, source, bookings, *, keep_slug):
    """The loan of a booking group, or of a booking without group."""
    loans = apps.get_model("lending", "Loan").objects
    loan = loans.filter(uuid=source.uuid).first()
    if loan is not None:
        return loan
    invoice_numbers = sorted({b.invoice_number for b in bookings if b.invoice_number})
    loan = loans.create(
        uuid=source.uuid,
        organization_id=source.organization_id,
        user_id=source.user_id,
        status=CANCELLED if source.status == UNAVAILABLE else source.status,
        pickup_from=min(booking.timespan.lower for booking in bookings),
        return_until=max(booking.timespan.upper for booking in bookings),
        invoice_number=", ".join(invoice_numbers)[:160],
    )
    kept = {"created": source.created, "updated": source.updated}
    if keep_slug:
        # links to the booking group lead to the loan
        kept["slug"] = source.slug
    loans.filter(pk=loan.pk).update(**kept)
    return loan


def _amount(booking) -> Decimal:
    return booking.total_amount or Decimal("0.00")


def _convert_booking(apps, booking, loan, items):
    item = items.get(booking.resource_id)
    if item is None:
        message = (
            f"Booking {booking.pk} is marked as item booking, "
            "but its resource is not a lendable item."
        )
        raise ConversionError(message)
    quantity = booking.quantity or 1
    amount = _amount(booking)
    days = (booking.end_date - booking.start_date).days + 1
    daily_rate = booking.compensation.daily_rate
    is_cancelled = booking.status in (CANCELLED, UNAVAILABLE)

    lines = apps.get_model("lending", "LoanLine").objects
    line = lines.create(
        uuid=booking.uuid,
        loan=loan,
        item=item,
        quantity=quantity,
        # prices changed over time; the rate is kept only if it gives the amount
        daily_rate=(
            daily_rate
            if daily_rate is not None and daily_rate * quantity * days == amount
            else None
        ),
        total_amount=amount,
        cancelled_at=booking.updated if is_cancelled else None,
    )
    lines.filter(pk=line.pk).update(created=booking.created, updated=booking.updated)
    return line


def _verify(apps, converted):
    """Every item booking has a line, and the lines made in this run amount to
    what their bookings amounted to."""
    check_item_bookings_are_converted(apps)
    lines = apps.get_model("lending", "LoanLine").objects
    booked = sum(
        (booking.total_amount or Decimal("0.00") for booking, _line in converted),
        Decimal("0.00"),
    )
    lent = lines.filter(pk__in=[line.pk for _booking, line in converted]).aggregate(
        total=Sum("total_amount")
    )["total"] or Decimal("0.00")
    if booked != lent:
        message = f"The item bookings amount to {booked}, their lines to {lent}."
        raise ConversionError(message)


# ---- before the old data is deleted -------------------------------------------


def check_item_bookings_are_converted(apps):
    bookings = item_bookings(apps)
    lines = apps.get_model("lending", "LoanLine").objects
    booking_count = bookings.count()
    line_count = lines.filter(uuid__in=bookings.values("uuid")).count()
    if booking_count != line_count:
        message = f"{booking_count} item bookings, but {line_count} lines for them."
        raise ConversionError(message)


def check_lendable_resources_are_converted(apps):
    items = apps.get_model("lending", "Item").objects
    missing = (
        apps.get_model("resources", "Resource")
        .objects.filter(type=LENDABLE_ITEM)
        .exclude(uuid__in=items.values("uuid"))
    )
    if missing.exists():
        names = ", ".join(missing.order_by("name").values_list("name", flat=True))
        message = f"Lendable resources without an item: {names}."
        raise ConversionError(message)
