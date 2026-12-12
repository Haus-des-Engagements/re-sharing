from datetime import date
from datetime import time
from datetime import timedelta

from django.utils import timezone

from re_sharing.lending.models import LendingTimeSlot
from re_sharing.lending.tests.factories import LendingTimeSlotFactory
from re_sharing.organizations.tests.factories import BookingPermissionFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.organizations.tests.factories import OrganizationGroupFactory
from re_sharing.providers.tests.factories import ManagerFactory
from re_sharing.users.tests.factories import UserFactory

MONDAY = 0
THURSDAY = 3


def create_slots():
    """Pickup and return on Mondays and Thursdays. Like in real use, the
    return slot of a day ends when its pickup slot starts."""
    pickup, giving_back = (
        LendingTimeSlot.SlotType.PICKUP,
        LendingTimeSlot.SlotType.RETURN,
    )
    LendingTimeSlotFactory(
        slot_type=giving_back,
        weekday=MONDAY,
        start_time=time(11, 30),
        end_time=time(12),
    )
    LendingTimeSlotFactory(
        slot_type=pickup, weekday=MONDAY, start_time=time(12), end_time=time(12, 30)
    )
    LendingTimeSlotFactory(
        slot_type=giving_back,
        weekday=THURSDAY,
        start_time=time(14, 30),
        end_time=time(15),
    )
    LendingTimeSlotFactory(
        slot_type=pickup, weekday=THURSDAY, start_time=time(15), end_time=time(15, 30)
    )


def upcoming(weekday: int, weeks_ahead: int = 1) -> date:
    """The given weekday in the week that starts `weeks_ahead` Mondays from now."""
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday()) + timedelta(weeks=weeks_ahead)
    return monday + timedelta(days=weekday)


def create_eligible_organization(**kwargs):
    organization = OrganizationFactory(**kwargs)
    organization.organization_groups.add(
        OrganizationGroupFactory(can_borrow_equipment=True)
    )
    return organization


def create_borrower(organization=None):
    """A user with a confirmed booking permission for an eligible organization."""
    organization = organization or create_eligible_organization()
    user = UserFactory()
    BookingPermissionFactory(user=user, organization=organization)
    return user, organization


def create_manager():
    return ManagerFactory().user
