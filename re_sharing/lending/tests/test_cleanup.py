"""
The removal of the old lending data from bookings, resources and providers,
run as the migrations themselves: the database is migrated back to the state
before the conversion, filled with the old models, converted as by the first
deployment and then migrated to the end.
"""

from datetime import time
from decimal import Decimal

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from re_sharing.bookings.models import Booking
from re_sharing.bookings.models import BookingMessage
from re_sharing.lending.conversion import ConversionError
from re_sharing.lending.models import Item
from re_sharing.lending.models import ItemImage
from re_sharing.lending.models import LendingClosure
from re_sharing.lending.models import LendingTimeSlot
from re_sharing.lending.models import Loan
from re_sharing.lending.models import LoanLine
from re_sharing.organizations.models import OrganizationGroup
from re_sharing.resources.models import Compensation
from re_sharing.resources.models import Resource
from re_sharing.resources.models import ResourceImage
from re_sharing.resources.models import ResourceRestriction

from .test_conversion import CANCELLED
from .test_conversion import ConversionTestCase
from .test_conversion import _aware

FIRST_DEPLOYMENT = ("lending", "0003_lendingpause")
REMAINING_CONVERTED = ("lending", "0004_convert_remaining_lending_data")
ITEM_BOOKINGS_DELETED = ("bookings", "0016_delete_item_bookings")


class CleanupTestCase(ConversionTestCase):
    """A room with a booking and, unless there is no lending data, a projector
    lent once before the first deployment."""

    with_lending_data = True

    def setUp(self):
        super().setUp()
        compensations = self._old("resources", "Compensation").objects
        self.room = self.resource("Hall", kind="room")
        self.hourly = compensations.create(name="Hourly", hourly_rate=10)
        self.hourly.resource.add(self.room)
        self.room_booking = self.booking(
            self.room, compensation=self.hourly, amount="20.00", is_item_booking=False
        )
        if not self.with_lending_data:
            return

        self.projector = self.resource("Projector", quantity_available=3)
        self._old("resources", "ResourceImage").objects.create(
            resource=self.projector, image="resource_images/front.png"
        )
        self.everyone.resource.add(self.projector)
        self.group = self.booking_group()
        self.item_booking = self.booking(
            self.projector, self.group, quantity=2, amount="30.00"
        )

    def migrate_to(self, *targets):
        # The tests run in one transaction; a table with foreign key checks
        # waiting for its end cannot be altered.
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        executor = MigrationExecutor(connection)
        executor.migrate(list(targets) or executor.loader.graph.leaf_nodes())

    def first_deployment(self):
        self.migrate_to(FIRST_DEPLOYMENT)

    def clean_up(self):
        self.migrate_to()

    def restriction(self, message, resources):
        restriction = self._old("resources", "ResourceRestriction").objects.create(
            start_time=time(8),
            end_time=time(20),
            message=message,
            days_of_week="0,1,2,3,4,5,6",
        )
        restriction.resources.add(*resources)
        return restriction


class TestCleanupConverts(CleanupTestCase):
    def test_converts_what_was_added_since_the_first_deployment(self):
        self.first_deployment()
        screen = self.resource("Screen", quantity_available=1)
        added_group = self.booking_group()
        added = self.booking(screen, added_group, amount="7.50")
        added_to_first = self.booking(
            self.projector, self.group, status=CANCELLED, amount="2.50"
        )

        self.clean_up()

        assert set(Item.objects.values_list("name", flat=True)) == {
            "Projector",
            "Screen",
        }
        assert Loan.objects.count() == 2  # noqa: PLR2004
        assert Loan.objects.get(uuid=added_group.uuid).total_amount == Decimal("7.50")
        assert LoanLine.objects.get(uuid=added.uuid).item.name == "Screen"
        first = Loan.objects.get(uuid=self.group.uuid)
        assert first.loanlines_of_loan.count() == 2  # noqa: PLR2004
        assert (
            first.loanlines_of_loan.get(uuid=added_to_first.uuid).cancelled_at
            is not None
        )
        assert first.total_amount == Decimal("30.00")

    def test_keeps_what_was_changed_in_lending(self):
        self.first_deployment()
        Item.objects.update(quantity=9)
        Loan.objects.update(status=Loan.Status.CANCELLED)
        LoanLine.objects.update(total_amount=Decimal("1.00"))

        self.clean_up()

        assert Item.objects.get().quantity == 9  # noqa: PLR2004
        assert Loan.objects.get().status == Loan.Status.CANCELLED
        assert LoanLine.objects.get().total_amount == Decimal("1.00")

    def test_does_not_convert_the_configuration_again(self):
        slots = self._old("providers", "LendingTimeSlot").objects
        slots.create(
            slot_type="pickup", weekday=0, start_time=time(10), end_time=time(12)
        )
        self.restriction("Summer break", [self.projector])
        self.organization_group("Group 1", id=1)
        self.first_deployment()
        # what was changed on purpose in lending, and what the old pages still
        # allowed to change
        LendingTimeSlot.objects.all().delete()
        LendingClosure.objects.all().delete()
        OrganizationGroup.objects.update(can_borrow_equipment=False)
        slots.create(
            slot_type="return", weekday=3, start_time=time(14), end_time=time(15)
        )
        self.restriction("Winter break", [self.projector])

        self.clean_up()

        assert not LendingTimeSlot.objects.exists()
        assert not LendingClosure.objects.exists()
        assert not OrganizationGroup.objects.filter(can_borrow_equipment=True).exists()


class TestCleanupWithoutLendingData(CleanupTestCase):
    with_lending_data = False

    def test_rooms_and_their_bookings_stay(self):
        self.first_deployment()

        self.clean_up()

        assert not Item.objects.exists()
        assert not Loan.objects.exists()
        assert Booking.objects.get().pk == self.room_booking.pk
        assert Resource.objects.get().pk == self.room.pk
        # the price of items that no item uses
        assert list(Compensation.objects.values_list("name", flat=True)) == ["Hourly"]


class TestCleanupStops(CleanupTestCase):
    def assert_nothing_deleted(self):
        bookings = self._old("bookings", "Booking").objects
        resources = self._old("resources", "Resource").objects
        assert bookings.filter(pk=self.item_booking.pk).exists()
        assert self._old("bookings", "BookingGroup").objects.exists()
        assert resources.filter(type="lendable_item").exists()
        assert self._old("resources", "ResourceImage").objects.exists()
        compensations = self._old("resources", "Compensation").objects
        assert compensations.filter(pk=self.everyone.pk).exists()

    def test_item_booking_that_cannot_be_converted(self):
        self.first_deployment()
        self.booking(
            self.room,
            self.group,
            start=_aware(2027, 4, 1, 12, 0),
            end=_aware(2027, 4, 3, 15, 0),
        )

        with pytest.raises(ConversionError, match="not a lendable item"):
            self.clean_up()

        self.assert_nothing_deleted()

    def test_item_booking_made_after_the_last_conversion(self):
        self.first_deployment()
        self.migrate_to(REMAINING_CONVERTED)
        self.booking(self.projector, self.group, amount="5.00")

        with pytest.raises(ConversionError, match="2 item bookings, but 1 lines"):
            self.clean_up()

        self.assert_nothing_deleted()

    def test_lendable_resource_made_after_the_last_conversion(self):
        self.first_deployment()
        self.migrate_to(REMAINING_CONVERTED)
        self.resource("Screen")

        with pytest.raises(ConversionError, match="Screen"):
            self.clean_up()

        self.assert_nothing_deleted()

    def test_lendable_resource_made_after_the_item_bookings_were_deleted(self):
        self.first_deployment()
        self.migrate_to(ITEM_BOOKINGS_DELETED)
        self.resource("Screen")

        with pytest.raises(ConversionError, match="Screen"):
            self.clean_up()

        resources = self._old("resources", "Resource").objects
        assert resources.filter(type="lendable_item").count() == 2  # noqa: PLR2004
        assert self._old("resources", "ResourceImage").objects.exists()


class TestCleanupDeletes(CleanupTestCase):
    def test_item_bookings_with_their_messages_and_groups(self):
        messages = self._old("bookings", "BookingMessage").objects
        messages.create(booking=self.item_booking, user=self.user, text="When?")
        on_room = messages.create(
            booking=self.room_booking, user=self.user, text="Key?"
        )
        unmarked = self.booking(
            self.projector,
            start=_aware(2027, 5, 3, 12, 0),
            end=_aware(2027, 5, 6, 15, 0),
            is_item_booking=False,
        )
        self.first_deployment()

        self.clean_up()

        assert list(Booking.objects.values_list("pk", flat=True)) == [
            self.room_booking.pk
        ]
        assert list(BookingMessage.objects.values_list("pk", flat=True)) == [on_room.pk]
        assert "bookings_bookinggroup" not in connection.introspection.table_names()
        # the loans stay, also the one of the booking that was not marked
        assert set(LoanLine.objects.values_list("uuid", flat=True)) == {
            self.item_booking.uuid,
            unmarked.uuid,
        }

    def test_room_booking_is_unchanged(self):
        self.room_booking.refresh_from_db()
        self.first_deployment()

        self.clean_up()

        booking = Booking.objects.get()
        assert (booking.uuid, booking.slug, booking.title) == (
            self.room_booking.uuid,
            self.room_booking.slug,
            "Hall",
        )
        assert (booking.status, booking.total_amount, booking.timespan) == (
            self.room_booking.status,
            Decimal("20.00"),
            self.room_booking.timespan,
        )
        assert (booking.resource_id, booking.compensation_id) == (
            self.room.pk,
            self.hourly.pk,
        )
        assert (booking.created, booking.updated) == (
            self.room_booking.created,
            self.room_booking.updated,
        )

    def test_room_booking_of_a_group_is_kept(self):
        """Nothing made such a booking; if one exists it is no loan."""
        self.first_deployment()
        self._old("bookings", "Booking").objects.filter(pk=self.room_booking.pk).update(
            booking_group=self.group
        )

        self.clean_up()

        assert Booking.objects.get().pk == self.room_booking.pk

    def test_lendable_resources_with_their_images_and_old_slots(self):
        self._old("resources", "ResourceImage").objects.create(
            resource=self.room, image="resource_images/hall.png"
        )
        self._old("providers", "LendingTimeSlot").objects.create(
            slot_type="pickup", weekday=0, start_time=time(10), end_time=time(12)
        )
        manager = self._old("providers", "Manager").objects.create(user=self.user)
        manager.resources.add(self.room, self.projector)
        self.first_deployment()

        self.clean_up()

        room = Resource.objects.get()
        assert (room.pk, room.name, room.type) == (self.room.pk, "Hall", "room")
        assert list(ResourceImage.objects.values_list("image", flat=True)) == [
            "resource_images/hall.png"
        ]
        assert list(manager.resources.values_list("pk", flat=True)) == [self.room.pk]
        assert "providers_lendingtimeslot" not in connection.introspection.table_names()
        # the item keeps the file of the image
        assert ItemImage.objects.get().image.name == "resource_images/front.png"
        assert LendingTimeSlot.objects.count() == 1

    def test_restrictions_left_without_a_resource(self):
        self.restriction("Items only", [self.projector])
        both = self.restriction("Items and rooms", [self.projector, self.room])
        rooms = self.restriction("Rooms only", [self.room])
        nothing = self.restriction("No resource before", [])
        self.first_deployment()

        self.clean_up()

        assert set(ResourceRestriction.objects.values_list("pk", flat=True)) == {
            both.pk,
            rooms.pk,
            nothing.pk,
        }
        assert list(both.resources.values_list("pk", flat=True)) == [self.room.pk]
        assert set(LendingClosure.objects.values_list("message", flat=True)) == {
            "Items only",
            "Items and rooms",
        }

    def test_compensations_with_a_daily_rate_that_nothing_uses(self):
        compensations = self._old("resources", "Compensation").objects
        on_a_room = self.compensation("Daily, on a room", "4.00", [self.room])
        with_booking = self.compensation("Daily, with a room booking", "4.00")
        self.booking(
            self.room,
            compensation=with_booking,
            is_item_booking=False,
            start=_aware(2027, 6, 1, 12, 0),
            end=_aware(2027, 6, 1, 15, 0),
        )
        with_hourly_rate = compensations.create(
            name="Both rates", hourly_rate=5, daily_rate=Decimal("4.00")
        )
        free = compensations.create(name="Free")
        self.compensation("Daily, unused", "4.00")
        self.first_deployment()

        self.clean_up()

        assert set(Compensation.objects.values_list("pk", flat=True)) == {
            self.hourly.pk,
            on_a_room.pk,
            with_booking.pk,
            with_hourly_rate.pk,
            free.pk,
        }
        assert Compensation.objects.get(pk=self.hourly.pk).hourly_rate == 10  # noqa: PLR2004


class TestCleanupSchema(CleanupTestCase):
    def test_item_fields_are_gone(self):
        self.first_deployment()

        self.clean_up()

        with connection.cursor() as cursor:
            columns = {
                table: {
                    column.name
                    for column in connection.introspection.get_table_description(
                        cursor, table
                    )
                }
                for table in (
                    "bookings_booking",
                    "resources_resource",
                    "resources_compensation",
                )
            }
        assert columns["bookings_booking"].isdisjoint(
            {"booking_group_id", "quantity", "is_item_booking"}
        )
        assert "quantity_available" not in columns["resources_resource"]
        assert "daily_rate" not in columns["resources_compensation"]
