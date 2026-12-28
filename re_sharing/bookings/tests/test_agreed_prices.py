"""Bookings keep the hourly rate they were made at when rates change."""

import datetime
from datetime import timedelta
from decimal import Decimal
from importlib import import_module

from django.apps import apps
from django.test import TestCase
from django.utils import timezone

from re_sharing.bookings.models import Booking
from re_sharing.bookings.services import generate_booking
from re_sharing.bookings.services import get_booking_activity_stream
from re_sharing.bookings.services import manager_confirm_booking
from re_sharing.bookings.services import save_booking
from re_sharing.bookings.services_booking_series import extend_booking_series
from re_sharing.bookings.tests.factories import BookingFactory
from re_sharing.bookings.tests.test_services import FreeBookingsQuotaTestMixin
from re_sharing.bookings.tests.test_services import FreeBookingsSeriesTestMixin
from re_sharing.organizations.models import BookingPermission
from re_sharing.organizations.models import Organization
from re_sharing.organizations.tests.factories import BookingPermissionFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.resources.tests.factories import CompensationFactory
from re_sharing.resources.tests.factories import ResourceFactory
from re_sharing.utils.models import BookingStatus

DAY = datetime.date(2027, 3, 1)


class TestEditKeepsAgreedRate(FreeBookingsQuotaTestMixin, TestCase):
    """A 2 hour booking made at 15 €/h; the rate is 25 €/h now."""

    def setUp(self):
        self.set_up_quota()
        self.booking = save_booking(
            self.user, generate_booking(self.paid_data(DAY, title="Original"))
        )
        self.paid_compensation.hourly_rate = 25
        self.paid_compensation.save()

    def paid_data(self, day, **kwargs):
        kwargs.setdefault("compensation", self.paid_compensation)
        return self.booking_data(day, **kwargs)

    def edit(self, day=DAY, **kwargs):
        data = self.paid_data(day, booking_id=self.booking.id, **kwargs)
        edited = save_booking(self.user, generate_booking(data))
        edited.refresh_from_db()
        return edited

    def assert_price(self, booking, rate, total):
        assert booking.hourly_rate == Decimal(rate)
        assert booking.total_amount == Decimal(total)

    def test_raise_does_not_change_the_booking(self):
        self.booking.refresh_from_db()
        self.assert_price(self.booking, 15, 30)

    def test_new_booking_costs_the_current_rate(self):
        day = DAY + timedelta(days=1)
        booking = save_booking(self.user, generate_booking(self.paid_data(day)))
        self.assert_price(booking, 25, 50)

    def test_confirming_keeps_the_price(self):
        start = timezone.now().date() + timedelta(days=10)
        pending = BookingFactory(
            title="pending",
            start_date=start,
            compensation=self.paid_compensation,
            status=BookingStatus.PENDING,
            hourly_rate=15,
            total_amount=30,
        )

        manager_confirm_booking(self.user, pending.slug)

        pending.refresh_from_db()
        assert pending.status == BookingStatus.CONFIRMED
        self.assert_price(pending, 15, 30)

    def test_title(self):
        self.assert_price(self.edit(title="New title"), 15, 30)

    def test_longer(self):
        self.assert_price(self.edit(hours=3), 15, 45)

    def test_other_year(self):
        self.assert_price(self.edit(day=datetime.date(2028, 3, 1)), 15, 30)

    def test_other_room(self):
        other = ResourceFactory()
        self.paid_compensation.resource.add(other)
        self.assert_price(self.edit(resource=other.slug), 25, 50)

    def test_other_compensation(self):
        other = CompensationFactory(hourly_rate=40, resource=[self.resource])
        self.assert_price(self.edit(compensation=other), 40, 80)

    def test_other_organization(self):
        other = OrganizationFactory(status=Organization.Status.CONFIRMED)
        BookingPermissionFactory(
            user=self.user,
            organization=other,
            status=BookingPermission.Status.CONFIRMED,
        )
        self.assert_price(self.edit(organization=other.slug), 25, 50)

    def test_total_corrected_by_hand_is_kept_for_the_same_duration(self):
        Booking.objects.filter(pk=self.booking.pk).update(total_amount=22)

        self.assert_price(self.edit(title="New title"), 15, 22)

    def test_total_is_rounded_to_cents(self):
        Booking.objects.filter(pk=self.booking.pk).update(hourly_rate="64.2857")

        self.assert_price(self.edit(hours=7), "64.2857", 450)

    def test_paid_booking_without_agreed_rate_uses_the_current_one(self):
        Booking.objects.filter(pk=self.booking.pk).update(hourly_rate=None)

        self.assert_price(self.edit(title="New title"), 25, 50)

    def test_switch_to_free_booking_clears_the_rate(self):
        edited = self.edit(compensation=self.free_compensation)

        assert edited.uses_free_booking is True
        assert edited.hourly_rate is None
        assert edited.total_amount is None

    def test_compensation_that_became_free_follows_the_allowance_in_a_new_year(self):
        self.paid_compensation.hourly_rate = None
        self.paid_compensation.counts_against_free_bookings = True
        self.paid_compensation.save()

        edited = self.edit(day=datetime.date(2028, 3, 1))

        assert edited.uses_free_booking is True
        assert edited.total_amount is None

    def test_activity_stream_shows_the_total_but_not_the_rate(self):
        other = CompensationFactory(hourly_rate=40, resource=[self.resource])
        edited = self.edit(compensation=other)

        fields = [
            str(change["field"])
            for entry in get_booking_activity_stream(edited)
            for change in entry["changes"]
        ]
        assert "Total amount" in fields
        assert "Hourly rate" not in fields


class TestSeriesUseTheCurrentRate(FreeBookingsSeriesTestMixin, TestCase):
    def setUp(self):
        self.set_up_quota()
        self.today = timezone.now().date()
        rrule = f"DTSTART:{self.today:%Y%m%d}T100000Z\nRRULE:FREQ=DAILY"
        self.series = self.quota_series(
            rrule,
            is_quota_priced=False,
            with_fallback=False,
            compensation=self.paid_compensation,
            total_amount_per_booking=30,
        )
        self.existing = self.occurrence(
            self.series,
            self.today + timedelta(days=5),
            compensation=self.paid_compensation,
            status=BookingStatus.CONFIRMED,
            hourly_rate=15,
            total_amount=30,
        )

    def test_new_date_of_an_older_series(self):
        self.paid_compensation.hourly_rate = 25
        self.paid_compensation.save()

        (new,) = extend_booking_series()

        assert new.hourly_rate == 25  # noqa: PLR2004
        assert new.total_amount == 50  # noqa: PLR2004
        self.existing.refresh_from_db()
        assert self.existing.hourly_rate == 15  # noqa: PLR2004
        assert self.existing.total_amount == 30  # noqa: PLR2004

    def test_unavailable_date_of_a_newer_series(self):
        self.series.is_quota_priced = True
        self.series.save()
        BookingFactory(
            title="blocker",
            resource=self.resource,
            start_date=self.today + timedelta(days=731),
            start_time=datetime.time(10),
            end_time=datetime.time(12),
        )
        self.paid_compensation.hourly_rate = 25
        self.paid_compensation.save()

        (new,) = extend_booking_series()

        assert new.status == BookingStatus.UNAVAILABLE
        assert new.hourly_rate == 25  # noqa: PLR2004
        assert new.total_amount == 50  # noqa: PLR2004


class TestBackfill(TestCase):
    """The data migration that gives existing bookings an agreed rate."""

    def backfill(self, **kwargs):
        defaults = {
            "start_date": DAY,
            "start_time": datetime.time(10),
            "end_time": datetime.time(12),
            "compensation": CompensationFactory(hourly_rate=20),
        }
        booking = BookingFactory(**{**defaults, **kwargs})
        migration = import_module(
            "re_sharing.bookings.migrations.0019_fill_booking_hourly_rate"
        )
        migration.fill_hourly_rate(apps, None)
        total = booking.total_amount
        booking.refresh_from_db()
        assert booking.total_amount == total
        return booking.hourly_rate

    def test_current_rate(self):
        assert self.backfill(total_amount=40) == 20  # noqa: PLR2004

    def test_earlier_rate(self):
        assert self.backfill(total_amount=30) == 15  # noqa: PLR2004

    def test_current_rate_despite_a_rounded_total(self):
        rate = self.backfill(
            end_time=datetime.time(10, 20), total_amount=Decimal("6.67")
        )
        assert rate == 20  # noqa: PLR2004

    def test_compensation_without_a_rate(self):
        rate = self.backfill(
            total_amount=30, compensation=CompensationFactory(hourly_rate=None)
        )
        assert rate == 15  # noqa: PLR2004

    def test_booking_without_a_total(self):
        assert self.backfill(total_amount=None) is None
