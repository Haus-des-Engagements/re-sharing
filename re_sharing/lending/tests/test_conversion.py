"""
The conversion of the lending data kept in bookings and resources into the
lending models, run as the migration itself: the database is migrated back to
the state before it, filled with the old models and migrated forward again.
"""

from datetime import date
from datetime import datetime
from datetime import time
from decimal import Decimal
from unittest import mock

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase
from django.utils import timezone
from django.utils.text import slugify

from re_sharing.lending.conversion import ConversionError

MIGRATION = ("lending", "0002_convert_lending_data")
PENDING, CONFIRMED, CANCELLED, UNAVAILABLE = 1, 2, 3, 4


def _aware(*args):
    return timezone.make_aware(datetime(*args))  # noqa: DTZ001


class ConversionTestCase(TestCase):
    def setUp(self):
        executor = MigrationExecutor(connection)
        self.before = list(executor.loader.graph.nodes[MIGRATION].dependencies)
        executor.migrate(self.before)
        self.old = executor.loader.project_state(self.before).apps
        self.new = None

        self.user = self._old("users", "User").objects.create(
            email="borrower@example.org", first_name="Bo", last_name="Rower"
        )
        self.organization = self._old("organizations", "Organization").objects.create(
            name="Garden Club",
            slug="garden-club",
            description="",
            street_and_housenb="",
            zip_code="",
            city="",
            email="",
            phone="",
            legal_form=1,
            area_of_activity=1,
            values_approval=True,
        )
        self.everyone = self.compensation("Items", "5.00")

    # ---- the old data -----------------------------------------------------

    def _old(self, app, model):
        return self.old.get_model(app, model)

    def resource(self, name="Projector", kind="lendable_item", **fields):
        return self._old("resources", "Resource").objects.create(
            name=name, type=kind, **fields
        )

    def compensation(self, name, daily_rate, resources=(), groups=()):
        compensation = self._old("resources", "Compensation").objects.create(
            name=name, daily_rate=Decimal(daily_rate) if daily_rate else None
        )
        compensation.resource.add(*resources)
        compensation.organization_groups.add(*groups)
        return compensation

    def organization_group(self, name, **fields):
        return self._old("organizations", "OrganizationGroup").objects.create(
            name=name, slug=slugify(name), description="", **fields
        )

    def booking_group(self, status=CONFIRMED):
        return self._old("bookings", "BookingGroup").objects.create(
            organization=self.organization, user=self.user, status=status
        )

    def booking(  # noqa: PLR0913
        self,
        resource,
        group=None,
        *,
        start=None,
        end=None,
        status=CONFIRMED,
        quantity=1,
        amount="15.00",
        compensation=None,
        is_item_booking=True,
        **fields,
    ):
        start = start or _aware(2027, 3, 1, 12, 0)
        end = end or _aware(2027, 3, 3, 15, 0)
        return self._old("bookings", "Booking").objects.create(
            title=resource.name,
            organization=self.organization,
            user=self.user,
            resource=resource,
            booking_group=group,
            timespan=(start, end),
            start_date=timezone.localtime(start).date(),
            end_date=timezone.localtime(end).date(),
            start_time=timezone.localtime(start).time(),
            end_time=timezone.localtime(end).time(),
            status=status,
            quantity=quantity,
            total_amount=None if amount is None else Decimal(amount),
            compensation=compensation or self.everyone,
            activity_description="",
            is_item_booking=is_item_booking,
            **fields,
        )

    # ---- converting -------------------------------------------------------

    def convert(self):
        executor = MigrationExecutor(connection)
        executor.migrate([MIGRATION])
        self.new = executor.loader.project_state([MIGRATION]).apps

    def convert_again(self):
        MigrationExecutor(connection).migrate(self.before)
        self.convert()

    def _new(self, model):
        return self.new.get_model("lending", model)

    def counts(self):
        groups = self.new.get_model("organizations", "OrganizationGroup")
        return {
            **{
                model: self._new(model).objects.count()
                for model in (
                    "Item",
                    "ItemImage",
                    "Loan",
                    "LoanLine",
                    "LendingTimeSlot",
                    "LendingClosure",
                )
            },
            "eligible groups": groups.objects.filter(can_borrow_equipment=True).count(),
        }


class TestItems(ConversionTestCase):
    def test_lendable_resource_becomes_an_item(self):
        resource = self.resource(
            "Video Projector", quantity_available=5, description="<p>Bright</p>"
        )
        self._old("resources", "ResourceImage").objects.create(
            resource=resource, image="resource_images/front.png", description="Front"
        )
        self.compensation("Per day", "4.00", resources=[resource])

        self.convert()

        item = self._new("Item").objects.get()
        image = self._new("ItemImage").objects.get()
        assert (item.uuid, item.name, item.slug) == (
            resource.uuid,
            "Video Projector",
            resource.slug,
        )
        assert (item.description, item.quantity, item.daily_rate) == (
            "<p>Bright</p>",
            5,
            Decimal("4.00"),
        )
        assert item.managers_only is False
        assert (image.item, image.image.name, image.description) == (
            item,
            "resource_images/front.png",
            "Front",
        )

    def test_price_for_everyone_wins_over_the_price_of_a_group(self):
        resource = self.resource()
        group = self.organization_group("Members")
        self.compensation("A for members", "3.00", [resource], groups=[group])
        self.compensation("B for everyone", "5.00", [resource])
        self.compensation("C hourly only", None, [resource])

        self.convert()

        assert self._new("Item").objects.get().daily_rate == Decimal("5.00")

    def test_first_price_by_name_when_all_belong_to_groups(self):
        resource = self.resource()
        group = self.organization_group("Members")
        self.compensation("B", "5.00", [resource], groups=[group])
        self.compensation("A", "3.00", [resource], groups=[group])

        self.convert()

        assert self._new("Item").objects.get().daily_rate == Decimal("3.00")

    def test_private_resource_without_stock_and_price(self):
        self.resource(is_private=True, quantity_available=None)

        self.convert()

        item = self._new("Item").objects.get()
        assert (item.managers_only, item.quantity, item.daily_rate) == (True, 0, None)

    def test_rooms_are_not_converted(self):
        room = self.resource("Hall", kind="room")
        self._old("resources", "ResourceImage").objects.create(
            resource=room, image="resource_images/hall.png"
        )

        self.convert()

        assert self.counts()["Item"] == 0
        assert self.counts()["ItemImage"] == 0


class TestLoans(ConversionTestCase):
    def setUp(self):
        super().setUp()
        self.projector = self.resource("Projector", quantity_available=3)
        self.screen = self.resource("Screen", quantity_available=1)

    def test_group_with_an_active_and_a_cancelled_booking(self):
        group = self.booking_group()
        active = self.booking(self.projector, group, quantity=2, amount="30.00")
        cancelled = self.booking(self.screen, group, status=CANCELLED, amount="10.00")

        self.convert()

        loan = self._new("Loan").objects.get()
        lines = {line.uuid: line for line in self._new("LoanLine").objects.all()}
        assert (loan.uuid, loan.slug, loan.status) == (
            group.uuid,
            group.slug,
            CONFIRMED,
        )
        assert (loan.organization_id, loan.user_id) == (
            self.organization.pk,
            self.user.pk,
        )
        line = lines[active.uuid]
        assert (line.loan, line.item.name, line.quantity, line.total_amount) == (
            loan,
            "Projector",
            2,
            Decimal("30.00"),
        )
        assert line.cancelled_at is None
        assert lines[cancelled.uuid].cancelled_at is not None
        assert lines[cancelled.uuid].total_amount == Decimal("10.00")

    def test_period_and_times_of_creation(self):
        group = self.booking_group()
        self.booking(
            self.projector,
            group,
            start=_aware(2027, 3, 1, 10, 0),
            end=_aware(2027, 3, 3, 16, 0),
        )
        booking = self.booking(
            self.screen,
            group,
            start=_aware(2027, 3, 1, 12, 0),
            end=_aware(2027, 3, 3, 15, 0),
        )
        created, updated = _aware(2026, 5, 1, 9, 0), _aware(2026, 5, 2, 9, 0)
        self._old("bookings", "BookingGroup").objects.update(
            created=created, updated=updated
        )
        self._old("bookings", "Booking").objects.filter(pk=booking.pk).update(
            created=created, updated=updated
        )

        self.convert()

        loan = self._new("Loan").objects.get()
        line = self._new("LoanLine").objects.get(uuid=booking.uuid)
        assert (loan.pickup_from, loan.return_until) == (
            _aware(2027, 3, 1, 10, 0),
            _aware(2027, 3, 3, 16, 0),
        )
        assert (loan.created, loan.updated) == (created, updated)
        assert (line.created, line.updated) == (created, updated)

    def test_cancelled_group(self):
        group = self.booking_group(status=CANCELLED)
        self.booking(self.projector, group, status=CANCELLED)
        self.booking(self.screen, group, status=UNAVAILABLE)

        self.convert()

        assert self._new("Loan").objects.get().status == CANCELLED
        assert not self._new("LoanLine").objects.filter(cancelled_at=None).exists()

    def test_invoice_numbers_are_kept_on_the_loan(self):
        group = self.booking_group()
        self.booking(self.projector, group, invoice_number="2027-001")
        self.booking(self.screen, group, invoice_number="2027-001")
        other = self.booking_group()
        self.booking(self.projector, other)

        self.convert()

        loans = self._new("Loan").objects
        assert loans.get(uuid=group.uuid).invoice_number == "2027-001"
        assert loans.get(uuid=other.uuid).invoice_number == ""

    def test_daily_rate_only_when_it_explains_the_amount(self):
        # five days at 0.50 for two units are 5.00
        week = {"start": _aware(2027, 3, 1, 12, 0), "end": _aware(2027, 3, 5, 15, 0)}
        half = self.compensation("Half", "0.50")
        group = self.booking_group()
        explained = self.booking(
            self.projector, group, quantity=2, amount="5.00", compensation=half, **week
        )
        earlier_price = self.booking(
            self.screen, group, quantity=2, amount="2.00", compensation=half, **week
        )
        without_amount = self.booking(
            self.projector, group, amount=None, compensation=half, **week
        )

        self.convert()

        lines = self._new("LoanLine").objects
        assert lines.get(uuid=explained.uuid).daily_rate == Decimal("0.50")
        assert lines.get(uuid=earlier_price.uuid).daily_rate is None
        assert lines.get(uuid=earlier_price.uuid).total_amount == Decimal("2.00")
        assert lines.get(uuid=without_amount.uuid).total_amount == Decimal("0.00")

    def test_booking_without_group_becomes_a_loan_of_its_own(self):
        booking = self.booking(self.projector, status=PENDING)

        self.convert()

        loan = self._new("Loan").objects.get()
        line = self._new("LoanLine").objects.get()
        assert (loan.uuid, loan.status) == (booking.uuid, PENDING)
        assert (loan.pickup_from, loan.return_until) == (
            _aware(2027, 3, 1, 12, 0),
            _aware(2027, 3, 3, 15, 0),
        )
        assert (line.loan, line.uuid) == (loan, booking.uuid)

    def test_unmarked_booking_on_a_lendable_resource_is_converted(self):
        group = self.booking_group()
        booking = self.booking(self.projector, group, is_item_booking=False)

        self.convert()

        assert self._new("LoanLine").objects.get().uuid == booking.uuid

    def test_room_bookings_and_empty_groups_are_left_alone(self):
        room = self.resource("Hall", kind="room")
        self.booking(room, is_item_booking=False)
        self.booking_group()

        self.convert()

        assert self.counts()["Loan"] == 0
        assert self.counts()["LoanLine"] == 0
        assert self._old("bookings", "Booking").objects.count() == 1
        assert self._old("bookings", "BookingGroup").objects.count() == 1

    def test_item_booking_on_a_room_stops_the_conversion(self):
        room = self.resource("Hall", kind="room")
        self.booking(room, self.booking_group(), is_item_booking=True)

        with pytest.raises(ConversionError, match="not a lendable item"):
            self.convert()


class TestConfiguration(ConversionTestCase):
    def test_time_slots_are_copied(self):
        slots = self._old("providers", "LendingTimeSlot").objects
        slots.create(
            slot_type="pickup", weekday=0, start_time=time(10), end_time=time(12)
        )
        slots.create(
            slot_type="return",
            weekday=3,
            start_time=time(14),
            end_time=time(15),
            is_active=False,
        )

        self.convert()

        assert list(
            self._new("LendingTimeSlot").objects.values_list(
                "slot_type", "weekday", "start_time", "end_time", "is_active"
            )
        ) == [
            ("pickup", 0, time(10), time(12), True),
            ("return", 3, time(14), time(15), False),
        ]

    def _restriction(self, message, resources, **fields):
        restriction = self._old("resources", "ResourceRestriction").objects.create(
            start_time=time(8),
            end_time=time(20),
            message=message,
            **fields,
        )
        restriction.resources.add(*resources)
        return restriction

    def test_restriction_on_an_item_becomes_a_closure(self):
        item, room = self.resource(), self.resource("Hall", kind="room")
        restriction = self._restriction(
            "Summer break",
            [item, room],
            start_date=date(2027, 8, 1),
            end_date=date(2027, 8, 16),
            days_of_week="0,3",
        )
        restriction.exempt_organization_groups.add(self.organization_group("Exempt"))
        self._restriction("Rooms only", [room], days_of_week="0,1,2,3,4,5,6")
        self._restriction(
            "Inactive", [item], days_of_week="0,1,2,3,4,5,6", is_active=False
        )

        self.convert()

        assert list(
            self._new("LendingClosure").objects.values_list(
                "message", "start_date", "end_date", "days_of_week", "is_active"
            )
        ) == [
            ("Summer break", date(2027, 8, 1), date(2027, 8, 16), "0,3", True),
            ("Inactive", None, None, "0,1,2,3,4,5,6", False),
        ]
        assert set(restriction.resources.values_list("pk", flat=True)) == {
            item.pk,
            room.pk,
        }

    def test_groups_named_in_the_code_become_eligible(self):
        for pk in (1, 2, 4):
            self.organization_group(f"Group {pk}", id=pk)

        self.convert()

        groups = self.new.get_model("organizations", "OrganizationGroup").objects
        assert list(
            groups.filter(can_borrow_equipment=True).values_list("pk", flat=True)
        ) == [1, 4]

    def test_nothing_to_convert(self):
        self.convert()

        assert set(self.counts().values()) == {0}


class TestVerificationAndRepetition(ConversionTestCase):
    def setUp(self):
        super().setUp()
        self.projector = self.resource("Projector", quantity_available=3)
        self._old("resources", "ResourceImage").objects.create(
            resource=self.projector, image="resource_images/front.png"
        )
        self.group = self.booking_group()
        self.booking(self.projector, self.group, quantity=2, amount="30.00")
        self._old("providers", "LendingTimeSlot").objects.create(
            slot_type="pickup", weekday=0, start_time=time(10), end_time=time(12)
        )
        restriction = self._old("resources", "ResourceRestriction").objects.create(
            start_time=time(8), end_time=time(20), message="Closed", days_of_week="0"
        )
        restriction.resources.add(self.projector)
        self.organization_group("Group 1", id=1)

    def test_second_run_changes_nothing(self):
        self.convert()
        first = self.counts()

        self.convert_again()

        assert first == {
            "Item": 1,
            "ItemImage": 1,
            "Loan": 1,
            "LoanLine": 1,
            "LendingTimeSlot": 1,
            "LendingClosure": 1,
            "eligible groups": 1,
        }
        assert self.counts() == first

    def test_second_run_converts_what_was_added(self):
        self.convert()
        loan = self._new("Loan").objects.get()
        added_group = self.booking_group()
        self.booking(self.projector, added_group, amount="7.50")
        added_to_first = self.booking(self.projector, self.group, amount="2.50")

        self.convert_again()

        loans = self._new("Loan").objects
        assert loans.count() == 2  # noqa: PLR2004
        assert loans.get(uuid=added_group.uuid).pk != loan.pk
        added_line = self._new("LoanLine").objects.get(uuid=added_to_first.uuid)
        assert added_line.loan_id == loan.pk
        assert self.counts()["LoanLine"] == 3  # noqa: PLR2004

    def test_second_run_keeps_what_was_changed_in_lending(self):
        self.convert()
        self._new("Item").objects.update(quantity=9)
        self._new("ItemImage").objects.all().delete()
        self._new("Loan").objects.update(status=CANCELLED)
        self._new("LoanLine").objects.update(total_amount=Decimal("1.00"))

        self.convert_again()

        assert self._new("Item").objects.get().quantity == 9  # noqa: PLR2004
        assert self.counts()["ItemImage"] == 0
        assert self._new("Loan").objects.get().status == CANCELLED
        assert self._new("LoanLine").objects.get().total_amount == Decimal("1.00")

    def test_differing_sums_stop_the_conversion_and_nothing_is_kept(self):
        with (
            mock.patch(
                "re_sharing.lending.conversion._amount", return_value=Decimal("1.00")
            ),
            pytest.raises(ConversionError, match="amount"),
        ):
            self.convert()

        new = MigrationExecutor(connection).loader.project_state([MIGRATION]).apps
        for model in ("Item", "Loan", "LoanLine", "LendingTimeSlot", "LendingClosure"):
            assert not new.get_model("lending", model).objects.exists(), model

    def test_missing_line_stops_the_conversion(self):
        with (
            mock.patch("re_sharing.lending.conversion._convert_booking"),
            pytest.raises(ConversionError, match="1 item bookings"),
        ):
            self.convert()
