from datetime import time
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from factory import Faker
from factory import LazyAttribute
from factory import LazyFunction
from factory import Sequence
from factory import SubFactory
from factory.django import DjangoModelFactory
from factory.django import ImageField

from re_sharing.lending.models import Item
from re_sharing.lending.models import ItemImage
from re_sharing.lending.models import LendingClosure
from re_sharing.lending.models import LendingPause
from re_sharing.lending.models import LendingTimeSlot
from re_sharing.lending.models import Loan
from re_sharing.lending.models import LoanComment
from re_sharing.lending.models import LoanLine
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.users.tests.factories import UserFactory


class ItemFactory(DjangoModelFactory):
    name = Sequence(lambda n: f"Item {n}")
    description = Faker("text", max_nb_chars=200)
    quantity = 5
    daily_rate = Decimal("5.00")
    managers_only = False

    class Meta:
        model = Item


class ItemImageFactory(DjangoModelFactory):
    item = SubFactory(ItemFactory)
    image = ImageField(filename="item.png")
    description = "An image"

    class Meta:
        model = ItemImage


class LoanFactory(DjangoModelFactory):
    organization = SubFactory(OrganizationFactory)
    user = SubFactory(UserFactory)
    status = Loan.Status.CONFIRMED
    pickup_from = LazyFunction(lambda: timezone.now() + timedelta(days=7))
    return_until = LazyAttribute(lambda o: o.pickup_from + timedelta(days=2))

    class Meta:
        model = Loan


class LoanLineFactory(DjangoModelFactory):
    loan = SubFactory(LoanFactory)
    item = SubFactory(ItemFactory)
    quantity = 1
    daily_rate = Decimal("5.00")
    total_amount = Decimal("15.00")

    class Meta:
        model = LoanLine


class LoanCommentFactory(DjangoModelFactory):
    loan = SubFactory(LoanFactory)
    user = SubFactory(UserFactory)
    text = "Returned a day late"

    class Meta:
        model = LoanComment


class LendingTimeSlotFactory(DjangoModelFactory):
    slot_type = LendingTimeSlot.SlotType.PICKUP
    weekday = 0
    start_time = time(10, 0)
    end_time = time(12, 0)
    is_active = True

    class Meta:
        model = LendingTimeSlot
        django_get_or_create = ["slot_type", "weekday"]


class LendingClosureFactory(DjangoModelFactory):
    start_date = None
    end_date = None
    days_of_week = "0,1,2,3,4,5,6"
    message = "Closed"
    is_active = True

    class Meta:
        model = LendingClosure


class LendingPauseFactory(DjangoModelFactory):
    message = "Lending is paused"
    is_active = True

    class Meta:
        model = LendingPause
