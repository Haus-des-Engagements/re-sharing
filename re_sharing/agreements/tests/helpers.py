from re_sharing.organizations.models import BookingPermission
from re_sharing.organizations.tests.factories import BookingPermissionFactory
from re_sharing.providers.tests.factories import ManagerFactory
from re_sharing.users.tests.factories import UserFactory
from re_sharing.utils.tests.helpers import signature_data

PLACE = "Example City"


def signing_data(name="Ada Example", place=PLACE) -> dict:
    """What a member posts to sign: the place of signing, the typed name and
    the drawn signature."""
    return {"signing_place": place, **signature_data(name)}


def make_admin(organization, **kwargs):
    user = UserFactory(**kwargs)
    BookingPermissionFactory(
        user=user,
        organization=organization,
        role=BookingPermission.Role.ADMIN,
        status=BookingPermission.Status.CONFIRMED,
    )
    return user


def make_booker(organization, status=BookingPermission.Status.CONFIRMED):
    user = UserFactory()
    BookingPermissionFactory(
        user=user,
        organization=organization,
        role=BookingPermission.Role.BOOKER,
        status=status,
    )
    return user


def make_pending_booker(organization):
    return make_booker(organization, status=BookingPermission.Status.PENDING)


def make_manager(*groups):
    user = UserFactory()
    ManagerFactory(user=user, organization_groups=list(groups))
    return user
