from datetime import date
from datetime import datetime
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import IntegrityError
from django.db import transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from re_sharing.lending.models import Item
from re_sharing.lending.models import LendingTimeSlot
from re_sharing.lending.models import Loan
from re_sharing.lending.models import LoanComment
from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import ItemImageFactory
from re_sharing.lending.tests.factories import LendingClosureFactory
from re_sharing.lending.tests.factories import LendingTimeSlotFactory
from re_sharing.lending.tests.factories import LoanCommentFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory


def _aware(*args):
    return timezone.make_aware(datetime(*args))  # noqa: DTZ001


class TestItem(TestCase):
    def test_slug_is_made_from_the_name(self):
        item = Item.objects.create(name="Video Projector")

        assert item.slug == "video-projector"

    def test_defaults(self):
        item = Item.objects.create(name="Screen")

        assert item.quantity == 1
        assert item.daily_rate is None
        assert item.managers_only is False

    def test_text_is_the_name(self):
        assert str(ItemFactory(name="Screen")) == "Screen"

    def test_image_text_names_the_item(self):
        image = ItemImageFactory(item=ItemFactory(name="Screen"), description="Front")

        assert str(image) == "Screen: Front"


class TestLoan(TestCase):
    def test_status_values_match_the_booking_status(self):
        assert [(status.value, status.name) for status in Loan.Status] == [
            (1, "PENDING"),
            (2, "CONFIRMED"),
            (3, "CANCELLED"),
        ]

    def test_slug_is_made_from_the_uuid(self):
        loan = LoanFactory()

        assert loan.slug == str(loan.uuid)

    def test_dates_are_the_local_dates_of_the_period(self):
        loan = LoanFactory(
            pickup_from=_aware(2027, 3, 1, 12, 0),
            return_until=_aware(2027, 3, 4, 15, 0),
        )

        assert loan.pickup_date == date(2027, 3, 1)
        assert loan.return_date == date(2027, 3, 4)

    def test_total_is_the_sum_of_the_active_lines(self):
        loan = LoanFactory()
        LoanLineFactory(loan=loan, total_amount=Decimal("30.00"))
        LoanLineFactory(
            loan=loan, total_amount=Decimal("20.00"), cancelled_at=timezone.now()
        )

        assert loan.total_amount == Decimal("30.00")

    def test_total_of_a_loan_without_lines_is_zero(self):
        assert LoanFactory().total_amount == 0

    def test_summary_lists_the_active_lines(self):
        loan = LoanFactory()
        LoanLineFactory(loan=loan, item=ItemFactory(name="Projector"), quantity=2)
        LoanLineFactory(loan=loan, item=ItemFactory(name="Screen"), quantity=1)
        LoanLineFactory(
            loan=loan, item=ItemFactory(name="Cable"), cancelled_at=timezone.now()
        )

        assert loan.get_items_summary() == "2 Projector, 1 Screen"

    def test_summary_of_a_fully_cancelled_loan_lists_all_lines(self):
        loan = LoanFactory(status=Loan.Status.CANCELLED)
        LoanLineFactory(
            loan=loan,
            item=ItemFactory(name="Projector"),
            quantity=2,
            cancelled_at=timezone.now(),
        )

        assert loan.get_items_summary() == "2 Projector"

    def test_cancelable_until_the_period_starts(self):
        upcoming = LoanFactory()
        started = LoanFactory(pickup_from=timezone.now() - timedelta(hours=1))
        cancelled = LoanFactory(status=Loan.Status.CANCELLED)

        assert upcoming.is_cancelable()
        assert not started.is_cancelable()
        assert not cancelled.is_cancelable()

    def test_cancelable_by_a_manager_unless_cancelled(self):
        started = LoanFactory(pickup_from=timezone.now() - timedelta(hours=1))
        cancelled = LoanFactory(status=Loan.Status.CANCELLED)

        assert LoanFactory().is_cancelable_by_manager()
        assert started.is_cancelable_by_manager()
        assert not cancelled.is_cancelable_by_manager()

    def test_confirmable_when_pending_and_not_started(self):
        pending = LoanFactory(status=Loan.Status.PENDING)
        confirmed = LoanFactory()
        started = LoanFactory(
            status=Loan.Status.PENDING,
            pickup_from=timezone.now() - timedelta(hours=1),
        )

        assert pending.is_confirmable()
        assert not confirmed.is_confirmable()
        assert not started.is_confirmable()

    def test_absolute_url_is_the_loan_page(self):
        loan = LoanFactory()

        assert loan.get_absolute_url() == reverse(
            "lending:show-loan", kwargs={"slug": loan.slug}
        )


class TestLoanLine(TestCase):
    def test_active_line_has_the_status_of_its_loan(self):
        line = LoanLineFactory(loan=LoanFactory(status=Loan.Status.PENDING))

        assert line.status == Loan.Status.PENDING
        assert line.get_status_display() == "Pending"
        assert not line.is_cancelled

    def test_cancelled_line_is_cancelled_whatever_the_loan(self):
        line = LoanLineFactory(cancelled_at=timezone.now())

        assert line.status == Loan.Status.CANCELLED
        assert line.get_status_display() == "Cancelled"
        assert line.is_cancelled

    def test_cancelable_while_active_and_the_loan_is_cancelable(self):
        active = LoanLineFactory()
        cancelled = LoanLineFactory(cancelled_at=timezone.now())
        started = LoanLineFactory(
            loan=LoanFactory(pickup_from=timezone.now() - timedelta(hours=1))
        )

        assert active.is_cancelable()
        assert not cancelled.is_cancelable()
        assert not started.is_cancelable()

    def test_cancelable_by_a_manager_unless_cancelled(self):
        started = LoanLineFactory(
            loan=LoanFactory(pickup_from=timezone.now() - timedelta(hours=1))
        )
        cancelled = LoanLineFactory(cancelled_at=timezone.now())

        assert started.is_cancelable_by_manager()
        assert not cancelled.is_cancelable_by_manager()


class TestLoanComment(TestCase):
    def test_text_is_the_comment(self):
        assert str(LoanCommentFactory(text="Returned a day late")) == (
            "Returned a day late"
        )

    def test_comments_of_a_loan_are_ordered_oldest_first(self):
        loan = LoanFactory()
        first = LoanCommentFactory(loan=loan)
        second = LoanCommentFactory(loan=loan)
        LoanComment.objects.filter(pk=first.pk).update(
            created=timezone.now() - timedelta(days=1)
        )

        assert list(loan.loancomments_of_loan.all()) == [first, second]

    def test_comments_are_deleted_with_their_loan(self):
        comment = LoanCommentFactory()

        comment.loan.delete()

        assert not LoanComment.objects.exists()

    def test_author_cannot_be_deleted(self):
        comment = LoanCommentFactory()

        with pytest.raises(ProtectedError):
            comment.user.delete()


class TestLendingTimeSlot(TestCase):
    def test_one_slot_per_kind_and_weekday(self):
        LendingTimeSlot.objects.create(
            slot_type=LendingTimeSlot.SlotType.PICKUP,
            weekday=0,
            start_time="10:00",
            end_time="12:00",
        )

        with pytest.raises(IntegrityError), transaction.atomic():
            LendingTimeSlot.objects.create(
                slot_type=LendingTimeSlot.SlotType.PICKUP,
                weekday=0,
                start_time="14:00",
                end_time="16:00",
            )

    def test_pickup_and_return_on_the_same_weekday(self):
        LendingTimeSlotFactory(slot_type=LendingTimeSlot.SlotType.PICKUP, weekday=0)
        LendingTimeSlotFactory(slot_type=LendingTimeSlot.SlotType.RETURN, weekday=0)

        assert LendingTimeSlot.objects.count() == 2  # noqa: PLR2004

    def test_text_and_short_weekday(self):
        slot = LendingTimeSlotFactory(weekday=3)

        assert str(slot) == "Pickup - Thursday (10:00-12:00)"
        assert slot.get_weekday_short_name() == "Thu"


class TestLendingClosure(TestCase):
    def test_applies_within_the_date_range(self):
        closure = LendingClosureFactory(
            start_date=date(2027, 8, 1), end_date=date(2027, 8, 16)
        )

        assert closure.applies_to_date(date(2027, 8, 1))
        assert closure.applies_to_date(date(2027, 8, 16))
        assert not closure.applies_to_date(date(2027, 7, 31))
        assert not closure.applies_to_date(date(2027, 8, 17))

    def test_open_ends_are_unlimited(self):
        from_august = LendingClosureFactory(start_date=date(2027, 8, 1))
        until_august = LendingClosureFactory(end_date=date(2027, 8, 1))
        always = LendingClosureFactory()

        assert from_august.applies_to_date(date(2030, 1, 1))
        assert not from_august.applies_to_date(date(2027, 7, 31))
        assert until_august.applies_to_date(date(2020, 1, 1))
        assert not until_august.applies_to_date(date(2027, 8, 2))
        assert always.applies_to_date(date(2027, 8, 2))

    def test_applies_on_its_weekdays_only(self):
        mondays = LendingClosureFactory(days_of_week="0")

        assert mondays.applies_to_date(date(2027, 8, 2))  # a Monday
        assert not mondays.applies_to_date(date(2027, 8, 3))

    def test_text_is_the_message(self):
        assert str(LendingClosureFactory(message="Summer break")) == "Summer break"
