from datetime import datetime
from datetime import time
from datetime import timedelta
from decimal import Decimal
from http import HTTPStatus
from zoneinfo import ZoneInfo

from auditlog.context import set_actor
from dateutil import parser
from dateutil.parser import isoparse
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_list_or_404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from re_sharing.bookings.models import Booking
from re_sharing.bookings.models import BookingMessage
from re_sharing.bookings.models import BookingSeries
from re_sharing.bookings.services_booking_series import create_rrule
from re_sharing.bookings.services_pricing import FreeBookingsExhaustedError
from re_sharing.bookings.services_pricing import _as_date
from re_sharing.bookings.services_pricing import apply_agreed_price
from re_sharing.bookings.services_pricing import consumes_free_booking
from re_sharing.bookings.services_pricing import get_usable_fallback_compensation
from re_sharing.bookings.services_pricing import keeps_agreed_rate
from re_sharing.bookings.services_pricing import needs_quota_reevaluation
from re_sharing.bookings.services_pricing import price_booking
from re_sharing.bookings.services_pricing import set_current_price
from re_sharing.organizations.mails import send_booking_cancellation_email
from re_sharing.organizations.mails import send_booking_confirmation_email
from re_sharing.organizations.mails import send_booking_not_available_email
from re_sharing.organizations.mails import send_booking_series_confirmation_email
from re_sharing.organizations.mails import send_manager_new_booking_email
from re_sharing.organizations.mails import send_new_booking_message_email
from re_sharing.organizations.models import Organization
from re_sharing.organizations.selectors import get_remaining_free_bookings
from re_sharing.organizations.services import (
    organizations_with_confirmed_bookingpermission,
)
from re_sharing.organizations.services import user_has_bookingpermission
from re_sharing.resources.models import Compensation
from re_sharing.resources.models import Location
from re_sharing.resources.models import PermanentCode
from re_sharing.resources.models import Resource
from re_sharing.resources.selectors import get_paid_fallback_compensations
from re_sharing.resources.services import get_access_code
from re_sharing.users.models import User
from re_sharing.utils.models import BookingStatus
from re_sharing.utils.models import get_booking_status

# An access code search shorter than this is treated as no search at all.
MIN_ACCESS_CODE_SEARCH_LENGTH = 3

# Default date range for an access code search that was given none. Wider
# forward than backward: callers ask about a booking that is about to start
# far more often than about one that already ended.
ACCESS_CODE_WINDOW_DAYS_BEFORE = 7
ACCESS_CODE_WINDOW_DAYS_AFTER = 90


def default_access_code_window(reference=None):
    """Return the (from_date, until_date) an access code search falls back to.

    A single permanent code can be shared by thousands of bookings, so an
    unbounded code search is unusable while someone waits on the phone.
    """
    today = (reference or timezone.now()).date()
    return (
        today - timedelta(days=ACCESS_CODE_WINDOW_DAYS_BEFORE),
        today + timedelta(days=ACCESS_CODE_WINDOW_DAYS_AFTER),
    )


def _enqueue_smartlock_sync_if_today(booking) -> None:
    """Enqueue a NUKI smartlock sync for all smartlocks if the booking starts today."""
    from re_sharing.resources.services_nuki import sync_all_smartlock_codes

    if booking.timespan.lower.date() != timezone.now().date():
        return

    access = booking.resource.access
    if not access:
        return

    # Only enqueue if this access has a smartlock configured
    if access.smartlock_id or (
        access.parent_access and access.parent_access.smartlock_id
    ):
        sync_all_smartlock_codes.enqueue()


class InvalidBookingOperationError(Exception):
    def __init__(self):
        self.message = "You cannot perform this action."
        self.status_code = HTTPStatus.BAD_REQUEST


def _exceeds_free_bookings(  # noqa: PLR0913
    organization, resource, compensation, start_date, booking, *, is_series
):
    if not consumes_free_booking(compensation, resource):
        return False
    if not needs_quota_reevaluation(booking, organization, compensation, start_date):
        return False
    # Occurrences of a series beyond the allowance are charged with the fallback,
    # so a series may start in a year whose free bookings are used up.
    if is_series and get_paid_fallback_compensations(organization, resource).exists():
        return False
    remaining = get_remaining_free_bookings(
        organization, _as_date(start_date), exclude_booking=booking
    )
    return remaining is not None and remaining < 1


def is_bookable_by_organization(  # noqa: PLR0913
    user,
    organization,
    resource,
    compensation,
    start_date=None,
    booking=None,
    *,
    is_series=False,
):
    # the free bookings allowance applies to managers too, so it is checked first
    if start_date is not None and _exceeds_free_bookings(
        organization, resource, compensation, start_date, booking, is_series=is_series
    ):
        return False

    # staff users are allowed to book any combination
    if user.is_manager():
        return True

    # check if organization is confirmed
    if organization.status != Organization.Status.CONFIRMED:
        return False

    # check if user is allowed to book for that organization
    if not organization.has_confirmed_user(user):
        return False

    # check if resource and compensations are bookable
    if resource.is_bookable_by_organization(
        organization
    ) and compensation.is_bookable_by_organization(organization):
        return True

    return False


def set_initial_booking_data(**kwargs):
    endtime = kwargs.get("endtime")
    startdate = kwargs.get("startdate")
    starttime = kwargs.get("starttime")
    resource = kwargs.get("resource")
    organization = kwargs.get("organization")
    title = kwargs.get("title")
    activity_description = kwargs.get("activity_description")
    attendees = kwargs.get("attendees")
    import_id = kwargs.get("import_id")

    initial_data = {}
    if startdate:
        initial_data["startdate"] = startdate
    else:
        initial_data["startdate"] = datetime.strftime(timezone.now().date(), "%Y-%m-%d")
    if starttime:
        initial_data["starttime"] = starttime
        starttime = datetime.strptime(starttime, "%H:%M").astimezone(
            timezone.get_current_timezone()
        )
    else:
        starttime = timezone.localtime(timezone.now()) + timedelta(hours=1)
        initial_data["starttime"] = datetime.strftime(starttime, "%H:00")
    if endtime:
        initial_data["endtime"] = endtime
    else:
        endtime = starttime + timedelta(hours=1)
        initial_data["endtime"] = datetime.strftime(endtime, "%H:00")
    if resource:
        initial_data["resource"] = get_object_or_404(Resource, slug=resource)
    if organization:
        initial_data["organization"] = get_object_or_404(
            Organization, slug=organization
        )
    if title:
        initial_data["title"] = title
    if activity_description:
        initial_data["activity_description"] = activity_description
    if attendees:
        initial_data["number_of_attendees"] = attendees
    if import_id:
        initial_data["import_id"] = import_id

    return initial_data


def create_booking_data(user, form):
    if isinstance(form.cleaned_data["timespan"], tuple):
        start, end = form.cleaned_data["timespan"]
        timespan = (start.isoformat(), end.isoformat())

    booking_data = {
        "title": form.cleaned_data["title"],
        "resource": form.cleaned_data["resource"].slug,
        "timespan": timespan,
        "organization": form.cleaned_data["organization"].slug,
        "start_date": form.cleaned_data["startdate"].isoformat(),
        "end_date": form.cleaned_data["enddate"].isoformat(),
        "start_time": form.cleaned_data["starttime"].isoformat(),
        "end_time": form.cleaned_data["endtime"].isoformat(),
        "user": user.slug,
        "compensation": form.cleaned_data["compensation"].id,
        "invoice_address": form.cleaned_data["invoice_address"],
        "activity_description": form.cleaned_data["activity_description"],
        "number_of_attendees": form.cleaned_data["number_of_attendees"],
    }
    fallback = form.cleaned_data.get("fallback_compensation")
    booking_data["fallback_compensation"] = fallback.id if fallback else None
    rrule = None
    if form.cleaned_data["rrule_repetitions"] != "NO_REPETITIONS":
        rrule = create_rrule(form.cleaned_data)
        booking_data["rrule_string"] = rrule

    return booking_data, rrule


def generate_booking(booking_data):
    timespan = (
        isoparse(booking_data["timespan"][0]),
        isoparse(booking_data["timespan"][1]),
    )
    organization = get_object_or_404(Organization, slug=booking_data["organization"])
    resource = get_object_or_404(Resource, slug=booking_data["resource"])
    user = get_object_or_404(User, slug=booking_data["user"])

    compensation = get_object_or_404(Compensation, id=booking_data["compensation"])

    if booking_data.get("booking_id"):
        # Retrieve the existing booking object
        booking = get_object_or_404(Booking, id=booking_data["booking_id"])
        reevaluate_quota = needs_quota_reevaluation(
            booking, organization, compensation, booking_data["start_date"]
        )
        keep_rate = keeps_agreed_rate(booking, organization, resource, compensation)
        previous_timespan = booking.timespan

        # Update the existing object's fields
        booking.user = user
        booking.title = booking_data["title"]
        booking.number_of_attendees = booking_data["number_of_attendees"]
        booking.resource = resource
        booking.organization = organization
        booking.status = get_booking_status(user, organization, resource)
        booking.timespan = timespan
        booking.start_date = booking_data["start_date"]
        booking.end_date = booking_data["end_date"]
        booking.start_time = booking_data["start_time"]
        booking.end_time = booking_data["end_time"]
        booking.invoice_address = booking_data["invoice_address"]
        booking.activity_description = booking_data["activity_description"]

        if reevaluate_quota and (
            not keep_rate or consumes_free_booking(compensation, resource)
        ):
            price_booking(booking, compensation, exclude_booking=booking)
        elif keep_rate:
            apply_agreed_price(booking, previous_timespan)
        else:
            # Other edits keep whether the booking is free (uses_free_booking)
            set_current_price(booking, compensation)

    else:
        # Create a new booking object
        booking = Booking(
            user=user,
            title=booking_data["title"],
            number_of_attendees=booking_data.get("number_of_attendees", 5),
            resource=resource,
            organization=organization,
            status=get_booking_status(user, organization, resource),
            timespan=timespan,
            start_date=booking_data["start_date"],
            end_date=booking_data["end_date"],
            start_time=booking_data["start_time"],
            end_time=booking_data["end_time"],
            invoice_address=booking_data["invoice_address"],
            activity_description=booking_data["activity_description"],
        )
        price_booking(booking, compensation)

    return booking


def save_booking(user, booking):
    if not user_has_bookingpermission(user, booking):
        raise PermissionDenied

    with transaction.atomic():
        # Bookings of one organization are serialized on its row, so two
        # simultaneous requests cannot both take the last free booking.
        Organization.objects.select_for_update().get(pk=booking.organization_id)
        original = Booking.objects.get(pk=booking.pk) if booking.pk else None
        if consumes_free_booking(booking.compensation, booking.resource) and (
            needs_quota_reevaluation(
                original, booking.organization, booking.compensation, booking.start_date
            )
        ):
            price_booking(booking, booking.compensation, exclude_booking=original)
        if not is_bookable_by_organization(
            user,
            booking.organization,
            booking.resource,
            booking.compensation,
            start_date=booking.start_date,
            booking=original,
        ):
            raise PermissionDenied

        booking.save()
    # re-retrieve booking object, to be able to call timespan.lower
    booking.refresh_from_db()
    if booking.status == BookingStatus.PENDING:
        send_manager_new_booking_email.enqueue(booking.id)
    elif booking.status == BookingStatus.CONFIRMED:
        _enqueue_smartlock_sync_if_today(booking)

    return booking


def show_booking(user, booking_slug):
    booking = get_object_or_404(Booking, slug=booking_slug)

    if not user_has_bookingpermission(user, booking):
        raise PermissionDenied

    activity_stream = get_booking_activity_stream(booking)

    access_code = get_access_code(booking)

    if access_code and booking.status in [
        BookingStatus.PENDING,
        BookingStatus.CANCELLED,
    ]:
        access_code = _("only shown when confirmed")
    elif access_code and booking.status == BookingStatus.CONFIRMED:
        if booking.timespan.lower > (timezone.now() + timedelta(days=7)):
            access_code = _("only shown 7 days before booking")
    else:
        access_code = "not necessary"

    return booking, activity_stream, access_code


def save_bookingmessage(booking, message, user):
    booking_message = BookingMessage(
        booking=booking,
        text=message,
        user=user,
    )
    booking_message.save()
    send_new_booking_message_email.enqueue(booking_message.id)

    return booking_message


def create_bookingmessage(booking_slug, form, user):
    booking = get_object_or_404(Booking, slug=booking_slug)

    if not user_has_bookingpermission(user, booking):
        raise PermissionDenied

    if form.is_valid():
        message = form.cleaned_data["text"]
        return save_bookingmessage(booking, message, user)

    raise InvalidBookingOperationError


def cancel_booking(user, booking_slug):
    booking = get_object_or_404(Booking, slug=booking_slug)

    if not user_has_bookingpermission(user, booking):
        raise PermissionDenied

    if booking.is_cancelable():
        was_confirmed = booking.status == BookingStatus.CONFIRMED
        with set_actor(user):
            booking.status = BookingStatus.CANCELLED
            booking.save()

        # Notify the booking owner only when a manager cancels someone else's
        # booking. Users cancelling their own bookings receive no email.
        if (user.is_staff or user.is_manager()) and booking.user_id != user.id:
            send_booking_cancellation_email.enqueue(booking.id)

        if was_confirmed:
            _enqueue_smartlock_sync_if_today(booking)

        return booking

    raise InvalidBookingOperationError


def process_field_changes(field, values):  # noqa: C901, PLR0912, PLR0915
    """Process specific field changes and return formatted details."""
    old_value, new_value = values

    # Generic structure for change details:
    change_details = {
        "field": field,
        "old_value": old_value,
        "new_value": new_value,
    }

    # Handle field-specific cases
    if field == "user":
        try:
            old_user = User.objects.get(id=int(old_value))
            old_user_display = f"{old_user.first_name} {old_user.last_name}"
        except User.DoesNotExist:
            old_user_display = _("(deleted)")

        try:
            new_user = User.objects.get(id=int(new_value))
            new_user_display = f"{new_user.first_name} {new_user.last_name}"
        except User.DoesNotExist:
            new_user_display = _("(deleted)")

        change_details.update(
            {
                "field": _("User"),
                "old_value": old_user_display,
                "new_value": new_user_display,
            }
        )
    elif field == "start_date":
        change_details.update(
            {
                "field": _("Start Date"),
                "old_value": datetime.strptime(old_value, "%Y-%m-%d").strftime(  # noqa: DTZ007
                    "%d.%m.%Y"
                ),
                "new_value": datetime.strptime(new_value, "%Y-%m-%d").strftime(  # noqa: DTZ007
                    "%d.%m.%Y"
                ),
            }
        )
    elif field == "resource":
        try:
            old_resource = Resource.objects.get(id=int(old_value))
            old_resource_display = old_resource.name
        except Resource.DoesNotExist:
            old_resource_display = _("(deleted)")

        try:
            new_resource = Resource.objects.get(id=int(new_value))
            new_resource_display = new_resource.name
        except Resource.DoesNotExist:
            new_resource_display = _("(deleted)")

        change_details.update(
            {
                "field": _("Resource"),
                "old_value": old_resource_display,
                "new_value": new_resource_display,
            }
        )
    elif field == "compensation":
        try:
            old_compensation = Compensation.objects.get(id=int(old_value))
            old_compensation_display = old_compensation.name
        except Compensation.DoesNotExist:
            old_compensation_display = _("(deleted)")

        try:
            new_compensation = Compensation.objects.get(id=int(new_value))
            new_compensation_display = new_compensation.name
        except Compensation.DoesNotExist:
            new_compensation_display = _("(deleted)")

        change_details.update(
            {
                "field": _("Compensation"),
                "old_value": old_compensation_display,
                "new_value": new_compensation_display,
            }
        )
    elif field == "organization":
        try:
            old_organization = Organization.objects.get(id=int(old_value))
            old_organization_display = old_organization.name
        except Organization.DoesNotExist:
            old_organization_display = _("(deleted)")

        try:
            new_organization = Organization.objects.get(id=int(new_value))
            new_organization_display = new_organization.name
        except Organization.DoesNotExist:
            new_organization_display = _("(deleted)")

        change_details.update(
            {
                "field": _("Organization"),
                "old_value": old_organization_display,
                "new_value": new_organization_display,
            }
        )
    elif field == "status":
        old_value_text = dict(BookingStatus.choices).get(int(old_value))
        new_value_text = dict(BookingStatus.choices).get(int(new_value))
        change_details.update(
            {
                "field": _("Status"),
                "old_value": old_value_text,
                "new_value": new_value_text,
            }
        )
    elif field in ("start_time", "end_time"):
        change_details.update(
            {
                "field": _(field.replace("_", " ").capitalize()),
                "old_value": datetime.strptime(old_value, "%H:%M:%S").strftime("%H:%M"),  # noqa: DTZ007
                "new_value": datetime.strptime(new_value, "%H:%M:%S").strftime("%H:%M"),  # noqa: DTZ007
            }
        )
    else:
        change_details.update(
            {
                "field": _(field.replace("_", " ").capitalize()),
                "old_value": old_value,
                "new_value": new_value,
            }
        )

    return change_details


def get_booking_activity_stream(booking):
    activity_stream = []
    booking_logs = booking.history.filter(action=1)
    for log_entry in booking_logs:
        changes = log_entry.changes  # Access all changes
        change_details = []

        for field, values in changes.items():
            # a new hourly rate shows in the total amount
            if field in {"end_date", "timespan", "hourly_rate"}:
                continue
            processed_change = process_field_changes(field, values)
            change_details.append(processed_change)

        # Get actor, handling deleted users
        try:
            actor = User.objects.get(id=log_entry.actor_id)
        except User.DoesNotExist:
            actor = None

        # Append information for this log entry to the activity stream
        activity_stream.append(
            {
                "date": log_entry.timestamp,
                "type": "change",
                "user": actor,
                "changes": change_details,
            }
        )

    # Retrieve associated booking messages
    messages = BookingMessage.objects.filter(booking=booking)
    for message in messages:
        message_dict = {
            "date": message.created,
            "type": "message",
            "text": message.text,
            "user": message.user,
        }
        activity_stream.append(message_dict)
    return sorted(activity_stream, key=lambda x: x["date"], reverse=True)


def filter_bookings_list(  # noqa: PLR0913
    organization, show_past_bookings, status, user, hide_recurring_bookings, page_number
):
    organizations = organizations_with_confirmed_bookingpermission(user)
    related_fields = [
        "organization",
        "resource__compensations_of_resource",
        "user",
        "booking_series",
    ]
    bookings = Booking.objects.filter(organization__in=organizations).prefetch_related(
        *related_fields
    )
    if not show_past_bookings:
        bookings = bookings.filter(timespan__endswith__gte=timezone.now())
    if organization != "all":
        bookings = bookings.filter(organization__slug=organization)
    if status != "all":
        bookings = bookings.filter(status__in=status)
    if hide_recurring_bookings:
        bookings = bookings.filter(booking_series__isnull=True)

    paginator = Paginator(bookings, 100)
    page_objects = paginator.get_page(page_number)
    bookings = page_objects

    return bookings, organizations


def bookings_webview(location="all"):
    bookings = Booking.objects.filter(
        resource__type=Resource.ResourceTypeChoices.ROOM,
        status=BookingStatus.CONFIRMED,
        organization__show_bookings_on_info_screens=True,
    )

    # Filter by location if not "all"
    if location != "all":
        location = get_object_or_404(Location, slug=location)
        bookings = bookings.filter(resource__location=location)

    bookings = bookings.filter(
        timespan__overlap=(
            timezone.now(),
            datetime.combine(timezone.now(), time(hour=23, minute=59)),
        )
    )

    bookings = bookings.order_by("timespan")

    return bookings, location


def _bookings_matching_access_code(bookings, code):
    """Return the bookings from ``bookings`` that actually display ``code``.

    Every booking carries an ``access_code`` from a default generator, whether
    or not that code is ever shown to anyone, so a stored match proves nothing
    on its own. Candidates are prefiltered in SQL and then confirmed against
    ``get_access_code``, which is the single source of truth for the code a
    booking displays.

    Results are ordered by proximity to now: the caller on the phone is asking
    about the booking happening around now, and a permanent code can be shared
    by bookings spread over months.
    """
    accesses_with_code = PermanentCode.objects.filter(code__iexact=code).values(
        "accesses"
    )
    candidates = bookings.filter(
        Q(access_code__iexact=code) | Q(resource__access__in=accesses_with_code)
    ).select_related("resource__access__parent_access", "organization")

    wanted = code.casefold()
    matching = [
        booking
        for booking in candidates
        if (get_access_code(booking) or "").casefold() == wanted
    ]

    reference = timezone.now()

    def distance_from_now(booking):
        if not booking.timespan.lower:
            return timedelta.max
        return abs(booking.timespan.lower - reference)

    matching.sort(key=distance_from_now)
    return matching


def manager_filter_bookings_list(  # noqa: PLR0913
    organization_search,
    show_past_bookings,
    status,
    show_recurring_bookings,
    resource,
    location,
    from_date_string,
    until_date_string,
    user,
    access_code_search=None,
):
    manager = user.get_manager()
    organizations = manager.get_organizations()
    resources = manager.get_resources()

    # Get distinct locations from resources the manager has access to
    locations = (
        Location.objects.filter(resource_of_location__in=resources)
        .distinct()
        .order_by("name")
    )

    related_fields = [
        "organization",
        "resource__compensations_of_resource",
        "resource__location",
        "user",
        "booking_series",
    ]
    bookings = (
        Booking.objects.filter(organization__in=organizations)
        .filter(resource__in=resources)
        .prefetch_related(*related_fields)
    )
    if not show_past_bookings:
        bookings = bookings.filter(timespan__endswith__gte=timezone.now())
    if organization_search:
        bookings = bookings.filter(organization__name__icontains=organization_search)
    if resource != "all":
        bookings = bookings.filter(resource__slug=resource)
    if location != "all":
        bookings = bookings.filter(resource__location__slug=location)
    if status != "all":
        bookings = bookings.filter(status__in=status)
    if not show_recurring_bookings:
        bookings = bookings.exclude(booking_series__isnull=False)

    # Date range filtering
    if from_date_string:
        from_date = parser.parse(from_date_string).date()
        start_of_from_date = timezone.make_aware(
            datetime.combine(from_date, time(hour=0)),
        )
        bookings = bookings.filter(timespan__endswith__gte=start_of_from_date)

    if until_date_string:
        until_date = parser.parse(until_date_string).date()
        end_of_until_date = timezone.make_aware(
            datetime.combine(until_date, time(hour=23, minute=59)),
        )
        bookings = bookings.filter(timespan__startswith__lte=end_of_until_date)

    access_code_query = (access_code_search or "").strip()
    if len(access_code_query) >= MIN_ACCESS_CODE_SEARCH_LENGTH:
        return (
            _bookings_matching_access_code(bookings, access_code_query),
            resources,
            locations,
        )

    bookings = bookings.order_by("created")

    return bookings, resources, locations


def manager_cancel_booking(user, booking_slug):
    booking = get_object_or_404(Booking, slug=booking_slug)

    if booking.is_cancelable():
        was_confirmed = booking.status == BookingStatus.CONFIRMED
        with set_actor(user):
            booking.status = BookingStatus.CANCELLED
            booking.save()
        send_booking_cancellation_email.enqueue(booking.id)
        if was_confirmed:
            _enqueue_smartlock_sync_if_today(booking)

        return booking

    raise InvalidBookingOperationError


def manager_confirm_booking(user, booking_slug):
    booking = get_object_or_404(Booking, slug=booking_slug)
    if booking.is_confirmable():
        # Check for overlaps with existing confirmed bookings
        overlapping_bookings = Booking.objects.filter(
            status=BookingStatus.CONFIRMED,
            resource=booking.resource,
            timespan__overlap=booking.timespan,
        ).exclude(id=booking.id)

        if overlapping_bookings.exists():
            # Set status to UNAVAILABLE instead of CONFIRMED
            with set_actor(user):
                booking.status = BookingStatus.UNAVAILABLE
                booking.save()
            send_booking_not_available_email.enqueue(booking.id)
        else:
            # No overlap, confirm the booking
            with set_actor(user):
                booking.status = BookingStatus.CONFIRMED
                booking.save()
            send_booking_confirmation_email.enqueue(booking.id)
            _enqueue_smartlock_sync_if_today(booking)

        return booking

    raise InvalidBookingOperationError


def _price_occurrence_on_confirmation(user, booking_series, booking):
    """
    An unavailable occurrence of a quota-priced series was never priced. When
    confirmation finds the room free, price it now; delete it if that fails.
    Returns False when the occurrence was deleted.
    """
    if (
        booking.status != BookingStatus.UNAVAILABLE
        or not booking_series.is_quota_priced
    ):
        return True
    try:
        price_booking(
            booking,
            booking_series.compensation,
            fallback_compensation=get_usable_fallback_compensation(booking_series),
        )
    except FreeBookingsExhaustedError:
        with set_actor(user):
            booking.delete()
        return False
    return True


def manager_confirm_booking_series(user, booking_series_uuid):
    booking_series = get_object_or_404(BookingSeries, uuid=booking_series_uuid)
    bookings = get_list_or_404(Booking, booking_series=booking_series)
    booking_series.status = BookingStatus.CONFIRMED
    booking_series.save()
    confirmed = []
    # date order, so earlier occurrences get the free bookings
    for booking in sorted(bookings, key=lambda booking: booking.start_date):
        if booking.status != BookingStatus.CANCELLED:
            overlapping_bookings = Booking.objects.filter(
                status=BookingStatus.CONFIRMED,
                resource=booking.resource,
                timespan__overlap=booking.timespan,
            ).exclude(id=booking.id)
            if overlapping_bookings.exists():
                with set_actor(user):
                    booking.status = BookingStatus.UNAVAILABLE
                    booking.save()
                continue
            if not _price_occurrence_on_confirmation(user, booking_series, booking):
                continue
            with set_actor(user):
                booking.status = BookingStatus.CONFIRMED
                booking.save()
        confirmed.append(booking)
    bookings = confirmed

    send_booking_series_confirmation_email.enqueue(booking_series.id)

    for booking in bookings:
        if booking.status == BookingStatus.CONFIRMED:
            _enqueue_smartlock_sync_if_today(booking)

    return booking_series


def manager_filter_invoice_bookings_list(  # noqa: PLR0913
    organization_search,
    invoice_filter,
    invoice_number,
    resource,
    invoice_address_filter="all",
    timespan_filter="past",
):
    resources = Resource.objects.all()
    related_fields = [
        "organization",
        "resource__compensations_of_resource",
        "user",
        "booking_series",
    ]

    bookings = (
        Booking.objects.filter(total_amount__gt=0)
        .filter(status=BookingStatus.CONFIRMED)
        .prefetch_related(*related_fields)
    )
    if organization_search:
        bookings = bookings.filter(organization__name__icontains=organization_search)
    if invoice_number:
        bookings = bookings.filter(invoice_number__icontains=invoice_number)
    if resource != "all":
        bookings = bookings.filter(resource__slug=resource)
    if invoice_filter == "with_invoice":
        bookings = bookings.exclude(invoice_number="")
    elif invoice_filter == "without_invoice":
        bookings = bookings.filter(invoice_number="")
    if invoice_address_filter == "with_address":
        bookings = bookings.exclude(invoice_address={})
    elif invoice_address_filter == "without_address":
        bookings = bookings.filter(invoice_address={})
    if timespan_filter == "past":
        bookings = bookings.filter(timespan__endswith__lt=timezone.now())

    bookings = bookings.order_by("timespan")

    return bookings, resources


def _format_number(value) -> str:
    """Format a number as a plain string without trailing zeros ("15", "12.5")."""
    text = str(float(value))
    return text.rstrip("0").rstrip(".") if "." in text else text


def _build_invoice_line(total_amount, duration_hours: float) -> tuple[str, str, str]:
    """Return (item_amount, item_unit, item_single_price) for one invoice line.

    Prefer an "X Std. x hourly rate" breakdown. BuchhaltungsButler only accepts
    a unit price with at most two decimals, so when total_amount does not divide
    into a 2-decimal price that reconstructs the total exactly (e.g. 450 / 7 h),
    fall back to a single lump-sum line to keep the invoice total exact.
    """
    if not duration_hours or not total_amount:
        return "1", "Pauschale", "0"

    total = Decimal(str(total_amount))
    hours = Decimal(str(duration_hours))
    unit_price = (total / hours).quantize(Decimal("0.01"))

    if unit_price * hours == total:
        return _format_number(duration_hours), "Std.", _format_number(unit_price)

    return "1", "Pauschale", _format_number(total)


def build_invoice_payload(booking: "Booking") -> dict:
    """Build the JSON payload for creating a draft invoice in BuchhaltungsButler."""
    org = booking.organization
    local_tz = ZoneInfo(settings.TIME_ZONE)
    start = booking.timespan.lower.astimezone(local_tz)
    end = booking.timespan.upper.astimezone(local_tz)
    duration_hours = (end - start).total_seconds() / 3600

    item_name = (
        f"{booking.resource.name} am {start.strftime('%d.%m.%Y')}"
        f" von {start.strftime('%H:%M')}-{end.strftime('%H:%M')}"
    )

    item_amount, item_unit, single_price = _build_invoice_line(
        booking.total_amount, duration_hours
    )

    payload = {
        "type": "invoice",
        "show_prices_type": "gross",
        "company_name": org.name,
        "date": timezone.now().strftime("%Y-%m-%d"),
        "due_days": "14",
        "item_name": [item_name],
        "item_amount": [item_amount],
        "item_unit": [item_unit],
        "item_vat": ["0"],
        "item_single_price": [single_price],
        "email": org.email,
        "date_of_supply": start.strftime("%d.%m.%Y"),
        "show_bankdata": True,
        "show_contactdata": True,
        "contact_person_name": booking.user.get_full_name(),
        "correspondence": (
            "Wir stellen Ihnen hiermit die Raumnutzung im Haus des Engagements"
            " wie vereinbart in Rechnung."
        ),
        "final_provisions": (
            "Bitte überweisen Sie den Rechnungsbetrag mit Angabe der oben"
            " genannten Rechnungsnummer auf unser Konto bei der"
            " GLS Gemeinschaftsbank. \nZahlbar binnen 14 Tagen nach"
            " Rechnungsstellung.\n\nHerzlichen Dank und mit freundlichen"
            " Grüßen \ni.A. Philip Bedall"
        ),
    }

    addr = booking.invoice_address or {}
    if addr.get("company_name"):
        payload["company_name"] = addr["company_name"]
        payload["street"] = addr.get("street", "")
        payload["zip"] = addr.get("zip_code", "")
        payload["city"] = addr.get("city", "")
        if addr.get("email"):
            payload["email"] = addr["email"]
        payload["buyer_reference"] = addr.get("buyer_reference") or "0"
    else:
        payload["street"] = org.street_and_housenb
        payload["zip"] = org.zip_code
        payload["city"] = org.city
        payload["buyer_reference"] = "0"

    return payload


def build_einvoice_payload(booking: "Booking") -> dict:
    """Build the JSON payload for creating an e-invoice in BuchhaltungsButler."""
    org = booking.organization
    local_tz = ZoneInfo(settings.TIME_ZONE)
    start = booking.timespan.lower.astimezone(local_tz)
    end = booking.timespan.upper.astimezone(local_tz)
    duration_hours = (end - start).total_seconds() / 3600

    item_name = (
        f"{booking.resource.name} am {start.strftime('%d.%m.%Y')}"
        f" von {start.strftime('%H:%M')}-{end.strftime('%H:%M')}"
    )

    item_amount, item_unit, single_price = _build_invoice_line(
        booking.total_amount, duration_hours
    )

    payload = {
        "type": "invoice",
        "show_prices_type": "gross",
        "company_name": org.name,
        "date": timezone.now().strftime("%Y-%m-%d"),
        "due_days": "14",
        "item_name": [item_name],
        "item_amount": [item_amount],
        "item_unit": [item_unit],
        "item_tax_type": ["E"],
        "item_tax_amount": ["0"],
        "item_single_price": [single_price],
        "email": org.email,
        "street": org.street_and_housenb,
        "zip": org.zip_code,
        "city": org.city,
        "country": "DE",
        "date_of_supply": start.strftime("%d.%m.%Y"),
        "show_bankdata": True,
        "show_contactdata": True,
        "contact_person_name": booking.user.get_full_name(),
        "e_invoice_id": "0",
        "correspondence": (
            "Wir stellen Ihnen hiermit die Raumnutzung im Haus des Engagements"
            " wie vereinbart in Rechnung."
        ),
        "final_provisions": (
            "Bitte überweisen Sie den Rechnungsbetrag mit Angabe der oben"
            " genannten Rechnungsnummer auf unser Konto bei der"
            " GLS Gemeinschaftsbank. \nZahlbar binnen 14 Tagen nach"
            " Rechnungsstellung.\n\nHerzlichen Dank und mit freundlichen"
            " Grüßen \ni.A. Philip Bedall"
        ),
    }

    addr = booking.invoice_address or {}
    if addr.get("company_name"):
        payload["company_name"] = addr["company_name"]
        payload["street"] = addr.get("street", "")
        payload["zip"] = addr.get("zip_code", "")
        payload["city"] = addr.get("city", "")
        if addr.get("email"):
            payload["email"] = addr["email"]
        payload["e_invoice_id"] = addr.get("buyer_reference") or "0"

    return payload


def get_organizations_with_bundleable_bookings(
    organization_search=None,
) -> list[dict]:
    """Get organizations that have past uninvoiced bookings eligible for bundling."""
    from django.db.models import Count

    bookings_qs = Booking.objects.filter(
        status=BookingStatus.CONFIRMED,
        total_amount__gt=0,
        invoice_number="",
        timespan__endswith__lt=timezone.now(),
    ).exclude(invoice_address__contains={"single_invoice": True})

    if organization_search:
        bookings_qs = bookings_qs.filter(
            organization__name__icontains=organization_search
        )

    orgs_with_counts = (
        bookings_qs.values(
            "organization__id", "organization__name", "organization__slug"
        )
        .annotate(booking_count=Count("id"))
        .order_by("organization__name")
    )

    return list(orgs_with_counts)


def build_org_invoice_payload(
    organization: "Organization", bookings: list["Booking"]
) -> dict:
    """Build a bundled draft invoice payload with one line item per booking."""
    local_tz = ZoneInfo(settings.TIME_ZONE)

    # Sort bookings by date
    sorted_bookings = sorted(bookings, key=lambda b: b.timespan.lower)

    item_names = []
    item_amounts = []
    item_units = []
    item_vats = []
    item_single_prices = []

    for booking in sorted_bookings:
        start = booking.timespan.lower.astimezone(local_tz)
        end = booking.timespan.upper.astimezone(local_tz)
        duration_hours = (end - start).total_seconds() / 3600

        item_name = (
            f"{booking.resource.name} am {start.strftime('%d.%m.%Y')}"
            f" von {start.strftime('%H:%M')}-{end.strftime('%H:%M')}"
        )
        item_amount, item_unit, single_price = _build_invoice_line(
            booking.total_amount, duration_hours
        )
        item_names.append(item_name)
        item_amounts.append(item_amount)
        item_units.append(item_unit)
        item_vats.append("0")
        item_single_prices.append(single_price)

    earliest_start = sorted_bookings[0].timespan.lower.astimezone(local_tz)

    return {
        "type": "invoice",
        "show_prices_type": "gross",
        "company_name": organization.name,
        "street": organization.street_and_housenb,
        "zip": organization.zip_code,
        "city": organization.city,
        "email": organization.email,
        "date": timezone.now().strftime("%Y-%m-%d"),
        "due_days": "14",
        "item_name": item_names,
        "item_amount": item_amounts,
        "item_unit": item_units,
        "item_vat": item_vats,
        "item_single_price": item_single_prices,
        "date_of_supply": earliest_start.strftime("%d.%m.%Y"),
        "show_bankdata": True,
        "show_contactdata": True,
        "correspondence": (
            "Wir stellen Ihnen hiermit die Raumnutzung im Haus des Engagements"
            " wie vereinbart in Rechnung."
        ),
        "final_provisions": (
            "Bitte überweisen Sie den Rechnungsbetrag mit Angabe der oben"
            " genannten Rechnungsnummer auf unser Konto bei der"
            " GLS Gemeinschaftsbank. \nZahlbar binnen 14 Tagen nach"
            " Rechnungsstellung.\n\nHerzlichen Dank und mit freundlichen"
            " Grüßen \ni.A. Philip Bedall"
        ),
    }


def build_org_einvoice_payload(
    organization: "Organization", bookings: list["Booking"]
) -> dict:
    """Build a bundled e-invoice payload with one line item per booking."""
    local_tz = ZoneInfo(settings.TIME_ZONE)

    sorted_bookings = sorted(bookings, key=lambda b: b.timespan.lower)

    item_names = []
    item_amounts = []
    item_units = []
    item_tax_types = []
    item_tax_amounts = []
    item_single_prices = []

    for booking in sorted_bookings:
        start = booking.timespan.lower.astimezone(local_tz)
        end = booking.timespan.upper.astimezone(local_tz)
        duration_hours = (end - start).total_seconds() / 3600

        item_name = (
            f"{booking.resource.name} am {start.strftime('%d.%m.%Y')}"
            f" von {start.strftime('%H:%M')}-{end.strftime('%H:%M')}"
        )
        item_amount, item_unit, single_price = _build_invoice_line(
            booking.total_amount, duration_hours
        )
        item_names.append(item_name)
        item_amounts.append(item_amount)
        item_units.append(item_unit)
        item_tax_types.append("E")
        item_tax_amounts.append("0")
        item_single_prices.append(single_price)

    earliest_start = sorted_bookings[0].timespan.lower.astimezone(local_tz)

    return {
        "type": "invoice",
        "show_prices_type": "gross",
        "company_name": organization.name,
        "street": organization.street_and_housenb,
        "zip": organization.zip_code,
        "city": organization.city,
        "country": "DE",
        "email": organization.email,
        "date": timezone.now().strftime("%Y-%m-%d"),
        "due_days": "14",
        "item_name": item_names,
        "item_amount": item_amounts,
        "item_unit": item_units,
        "item_tax_type": item_tax_types,
        "item_tax_amount": item_tax_amounts,
        "item_single_price": item_single_prices,
        "date_of_supply": earliest_start.strftime("%d.%m.%Y"),
        "show_bankdata": True,
        "show_contactdata": True,
        "e_invoice_id": "0",
        "correspondence": (
            "Wir stellen Ihnen hiermit die Raumnutzung im Haus des Engagements"
            " wie vereinbart in Rechnung."
        ),
        "final_provisions": (
            "Bitte überweisen Sie den Rechnungsbetrag mit Angabe der oben"
            " genannten Rechnungsnummer auf unser Konto bei der"
            " GLS Gemeinschaftsbank. \nZahlbar binnen 14 Tagen nach"
            " Rechnungsstellung.\n\nHerzlichen Dank und mit freundlichen"
            " Grüßen \ni.A. Philip Bedall"
        ),
    }


def get_external_events(ics_url: str, cache_key: str = "external_events") -> list[dict]:
    """
    Fetch and parse events from an external ICS calendar feed.

    Returns a list of upcoming events sorted by start date.
    Results are cached for 24 hours.
    """
    import logging

    import requests
    from django.core.cache import cache
    from icalendar import Calendar

    logger = logging.getLogger(__name__)

    # Try cache first
    cached_events = cache.get(cache_key)
    if cached_events is not None:
        return cached_events

    events = []
    try:
        response = requests.get(ics_url, timeout=10)
        response.raise_for_status()

        cal = Calendar.from_ical(response.content)
        today = timezone.now().date()

        for component in cal.walk():
            if component.name == "VEVENT":
                dtstart = component.get("dtstart")
                if dtstart is None:
                    continue

                # Get start date (handle both date and datetime)
                start_dt = dtstart.dt
                start_date = start_dt.date() if hasattr(start_dt, "date") else start_dt

                # Skip past events
                if start_date < today:
                    continue

                # Get end date/time
                dtend = component.get("dtend")
                end_dt = dtend.dt if dtend else None

                events.append(
                    {
                        "title": str(component.get("summary", "")),
                        "start": start_dt,
                        "end": end_dt,
                        "location": str(component.get("location", "")),
                        "description": str(component.get("description", "")),
                        "url": str(component.get("url", "")),
                    }
                )

        # Sort by start date
        events.sort(key=lambda x: x["start"])

    except requests.RequestException:
        logger.exception("Failed to fetch external events from %s", ics_url)
    except Exception:
        logger.exception("Failed to parse ICS feed from %s", ics_url)

    # Cache for 24 hours
    cache.set(cache_key, events, 60 * 60 * 24)
    return events
