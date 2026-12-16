"""
Bookings and resources contain no lending: a loan is no booking, an item is
no resource, and nothing that lists or counts bookings sees a loan.
"""

from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from dateutil.relativedelta import relativedelta
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from psycopg.types.range import Range

from re_sharing.bookings.models import Booking
from re_sharing.bookings.services import filter_bookings_list
from re_sharing.bookings.services import get_organizations_with_bundleable_bookings
from re_sharing.bookings.services import manager_filter_bookings_list
from re_sharing.bookings.services import manager_filter_invoice_bookings_list
from re_sharing.bookings.tests.factories import BookingFactory
from re_sharing.dashboards.services import get_users_bookings_and_permissions
from re_sharing.lending.services import create_loan
from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory
from re_sharing.lending.tests.helpers import MONDAY
from re_sharing.lending.tests.helpers import THURSDAY
from re_sharing.lending.tests.helpers import create_borrower
from re_sharing.lending.tests.helpers import create_slots
from re_sharing.lending.tests.helpers import upcoming
from re_sharing.organizations.selectors import get_custom_email_filterable_resources
from re_sharing.organizations.selectors import get_free_bookings_used
from re_sharing.organizations.selectors import get_organization_booking_stats
from re_sharing.organizations.selectors import get_remaining_free_bookings
from re_sharing.providers.tests.factories import ManagerFactory
from re_sharing.resources.models import Resource
from re_sharing.resources.tests.factories import ResourceFactory
from re_sharing.users.tests.factories import UserFactory
from re_sharing.utils.models import BookingStatus

REMINDER = (
    "re_sharing.organizations.management.commands.send_booking_reminder_emails"
    ".send_booking_reminder_email"
)
MONTHLY_OVERVIEW = (
    "re_sharing.organizations.management.commands.send_monthly_bookings_overview"
    ".send_monthly_overview_email"
)


def _loan(organization, pickup_from, *, amount="15.00", **fields):
    loan = LoanFactory(organization=organization, pickup_from=pickup_from, **fields)
    LoanLineFactory(loan=loan, total_amount=Decimal(amount))
    return loan


def _room_booking(organization, start, **fields):
    return BookingFactory(
        organization=organization,
        resource=ResourceFactory(type=Resource.ResourceTypeChoices.ROOM),
        status=BookingStatus.CONFIRMED,
        timespan=Range(start, start + timedelta(hours=2)),
        start_date=timezone.localtime(start).date(),
        **fields,
    )


class TestLoansAreNoBookings(TestCase):
    """A user's organization has an upcoming loan and an upcoming room booking."""

    def setUp(self):
        self.user, self.organization = create_borrower()
        in_a_week = timezone.now() + timedelta(days=7)
        self.loan = _loan(self.organization, in_a_week)
        self.room_booking = _room_booking(self.organization, in_a_week)

    def test_the_loan_is_no_booking(self):
        assert list(Booking.objects.all()) == [self.room_booking]

    def test_bookings_list_of_the_user(self):
        bookings, _organizations = filter_bookings_list(
            organization="all",
            show_past_bookings=True,
            status="all",
            user=self.user,
            hide_recurring_bookings=False,
            page_number=1,
        )

        assert list(bookings) == [self.room_booking]

    def test_bookings_list_of_the_manager(self):
        manager = ManagerFactory(
            resources=[self.room_booking.resource],
            organization_groups=self.organization.organization_groups.all(),
        )

        bookings, *_rest = manager_filter_bookings_list(
            organization_search=None,
            show_past_bookings=True,
            status="all",
            show_recurring_bookings=True,
            resource="all",
            location="all",
            from_date_string=None,
            until_date_string=None,
            user=manager.user,
        )

        assert [booking.pk for booking in bookings] == [self.room_booking.pk]

    def test_upcoming_bookings_of_the_dashboard(self):
        bookings, _permissions, loans = get_users_bookings_and_permissions(
            user=self.user
        )

        assert list(bookings) == [self.room_booking]
        assert list(loans) == [self.loan]

    def test_page_of_a_booking_is_not_found_under_the_slug_of_the_loan(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("bookings:show-booking", kwargs={"booking": self.loan.slug})
        )

        assert response.status_code == 404  # noqa: PLR2004


class TestItemsAreNoResources(TestCase):
    def test_resources_of_a_user_and_of_the_custom_email_filter(self):
        room = ResourceFactory(name="Hall", type=Resource.ResourceTypeChoices.ROOM)
        parking_lot = ResourceFactory(
            name="P1", type=Resource.ResourceTypeChoices.PARKING_LOT
        )
        ItemFactory(name="Projector")

        assert list(UserFactory().get_resources().order_by("name")) == [
            room,
            parking_lot,
        ]
        assert list(get_custom_email_filterable_resources()) == [parking_lot, room]

    def test_resource_types_are_room_and_parking_lot(self):
        types = [value for value, _label in Resource.ResourceTypeChoices.choices]

        assert types == ["room", "parking_lot"]


class TestCountsCoverBookingsOnly(TestCase):
    def setUp(self):
        self.user, self.organization = create_borrower()
        cache.clear()

    def test_home_statistics(self):
        yesterday = timezone.now() - timedelta(days=1)
        if yesterday.year != timezone.now().year:  # pragma: no cover
            self.skipTest("The statistics count this year until yesterday.")
        _room_booking(self.organization, yesterday)

        before = self.client.get(reverse("home")).context["confirmed_bookings"]
        cache.clear()
        _loan(self.organization, yesterday - timedelta(days=2))
        after = self.client.get(reverse("home")).context["confirmed_bookings"]

        assert (before, after) == (1, 1)

    def test_booking_report(self):
        _loan(self.organization, timezone.now())
        self.client.force_login(UserFactory(is_staff=True))

        response = self.client.get(reverse("dashboards:reports"))

        assert [value for value, _label in response.context["resource_types"]] == [
            "room",
            "parking_lot",
        ]
        assert response.context["yearly_totals"]["bookings_count"] == 0
        assert response.context["bookings_by_resource"] == []

    def test_custom_email_counts(self):
        today = timezone.now()
        _loan(self.organization, today)
        _room_booking(self.organization, today, total_amount=Decimal("40.00"))

        assert get_organization_booking_stats(self.organization) == {
            "booking_count": 1,
            "total_amount": Decimal("40.00"),
        }

    def test_invoice_list_and_bundles(self):
        _loan(self.organization, timezone.now() - timedelta(days=30))

        bookings, *_rest = manager_filter_invoice_bookings_list(
            organization_search=None,
            invoice_filter="all",
            invoice_number=None,
            resource="all",
        )

        assert list(bookings) == []
        assert get_organizations_with_bundleable_bookings() == []

    @patch(REMINDER)
    def test_booking_reminders(self, reminder):
        _loan(self.organization, timezone.now() + timedelta(days=5))

        call_command("send_booking_reminder_emails", stdout=StringIO())

        reminder.enqueue.assert_not_called()

    @patch(MONTHLY_OVERVIEW)
    def test_monthly_bookings_overview(self, overview):
        self.organization.monthly_bulk_access_codes = True
        self.organization.save()
        next_month = (timezone.now() + relativedelta(months=1)).replace(day=10)
        _loan(self.organization, next_month)

        call_command("send_monthly_bookings_overview", stdout=StringIO())

        overview.enqueue.assert_not_called()

    def test_free_bookings(self):
        group = self.organization.organization_groups.get()
        group.free_bookings_per_year = 3
        group.free_bookings_valid_from = timezone.localdate() - timedelta(days=365)
        group.save()
        create_slots()
        pickup = upcoming(MONDAY)
        free_item = ItemFactory(daily_rate=None)

        loan = create_loan(
            user=self.user,
            organization=self.organization,
            pickup_date=pickup,
            return_date=upcoming(THURSDAY),
            quantities={free_item.pk: 1},
        )

        assert loan.total_amount == 0
        assert get_free_bookings_used(self.organization, pickup.year) == 0
        assert get_remaining_free_bookings(self.organization, pickup) == 3  # noqa: PLR2004
