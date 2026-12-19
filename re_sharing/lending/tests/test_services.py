from datetime import datetime
from datetime import time
from datetime import timedelta
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db import connection
from django.http import Http404
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from re_sharing.lending import selectors
from re_sharing.lending import services
from re_sharing.lending.models import Loan
from re_sharing.lending.models import LoanComment
from re_sharing.lending.models import LoanLine
from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import LendingClosureFactory
from re_sharing.lending.tests.factories import LendingPauseFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory
from re_sharing.lending.tests.helpers import MONDAY
from re_sharing.lending.tests.helpers import THURSDAY
from re_sharing.lending.tests.helpers import create_borrower
from re_sharing.lending.tests.helpers import create_manager
from re_sharing.lending.tests.helpers import create_slots
from re_sharing.lending.tests.helpers import upcoming
from re_sharing.organizations.models import BookingPermission
from re_sharing.organizations.tests.factories import BookingPermissionFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.users.tests.factories import UserFactory


class LoanRequestTestCase(TestCase):
    def setUp(self):
        create_slots()
        self.user, self.organization = create_borrower()
        self.projector = ItemFactory(
            name="Projector", quantity=3, daily_rate=Decimal("5.00")
        )
        self.screen = ItemFactory(name="Screen", quantity=1, daily_rate=None)
        self.monday, self.thursday = upcoming(MONDAY), upcoming(THURSDAY)

    def _request(self, **overrides):
        arguments = {
            "user": self.user,
            "organization": self.organization,
            "pickup_date": self.monday,
            "return_date": self.thursday,
            "quantities": {self.projector.pk: 2},
        }
        arguments.update(overrides)
        return arguments


class TestBuildLoanRequest(LoanRequestTestCase):
    def _code(self, **overrides):
        with pytest.raises(ValidationError) as error:
            services.build_loan_request(**self._request(**overrides))
        return error.value.code

    def test_prices_the_lines(self):
        loan_request = services.build_loan_request(
            **self._request(quantities={self.projector.pk: 2, self.screen.pk: 1})
        )

        # Monday to Thursday are four days
        assert loan_request.days == 4  # noqa: PLR2004
        assert [
            (line.item, line.quantity, line.daily_rate, line.total_amount)
            for line in loan_request.lines
        ] == [
            (self.projector, 2, Decimal("5.00"), Decimal("40.00")),
            (self.screen, 1, None, Decimal("0.00")),
        ]
        assert loan_request.total_amount == Decimal("40.00")

    def test_items_without_quantity_are_left_out(self):
        loan_request = services.build_loan_request(
            **self._request(quantities={self.projector.pk: 1, self.screen.pk: 0})
        )

        assert [line.item for line in loan_request.lines] == [self.projector]

    def test_no_item_selected(self):
        assert self._code(quantities={self.projector.pk: 0}) == "no_items"

    def test_unknown_item_is_ignored(self):
        assert self._code(quantities={999999: 1}) == "no_items"

    def test_not_logged_in(self):
        assert self._code(user=AnonymousUser()) == "login_required"

    def test_no_confirmed_booking_permission(self):
        stranger = UserFactory()
        BookingPermissionFactory(
            user=stranger,
            organization=self.organization,
            status=BookingPermission.Status.PENDING,
        )

        with pytest.raises(PermissionDenied):
            services.build_loan_request(**self._request(user=stranger))

    def test_organization_not_eligible(self):
        organization = OrganizationFactory()
        BookingPermissionFactory(user=self.user, organization=organization)

        assert self._code(organization=organization) == "not_eligible"

    def test_manager_lends_to_any_organization(self):
        loan_request = services.build_loan_request(
            **self._request(user=create_manager(), organization=OrganizationFactory())
        )

        assert len(loan_request.lines) == 1

    def test_pickup_on_a_day_without_slot(self):
        assert self._code(pickup_date=upcoming(1)) == "invalid_pickup_date"

    def test_return_on_a_day_without_slot(self):
        assert self._code(return_date=upcoming(2)) == "invalid_return_date"

    def test_pickup_on_a_closure_day(self):
        LendingClosureFactory(start_date=self.monday, end_date=self.monday)

        assert self._code() == "invalid_pickup_date"

    def test_closure_between_pickup_and_return_does_not_matter(self):
        tuesday = upcoming(1)
        LendingClosureFactory(start_date=tuesday, end_date=tuesday)

        assert services.build_loan_request(**self._request()).days == 4  # noqa: PLR2004

    def test_return_must_be_after_pickup(self):
        assert (
            self._code(pickup_date=self.thursday, return_date=self.monday)
            == "return_before_pickup"
        )
        assert (
            self._code(pickup_date=self.monday, return_date=self.monday)
            == "return_before_pickup"
        )

    def test_more_than_available(self):
        LoanLineFactory(
            loan=LoanFactory(
                pickup_from=timezone.now(),
                return_until=timezone.now() + timedelta(days=30),
            ),
            item=self.projector,
            quantity=2,
        )

        with pytest.raises(ValidationError) as error:
            services.build_loan_request(**self._request())

        assert error.value.code == "not_available"
        assert "Only 1 available for Projector" in str(error.value)

    def test_managers_only_item_is_refused_for_users(self):
        internal = ItemFactory(managers_only=True)

        assert self._code(quantities={internal.pk: 1}) == "item_not_available"

    def test_managers_only_item_for_a_manager(self):
        internal = ItemFactory(managers_only=True)

        loan_request = services.build_loan_request(
            **self._request(user=create_manager(), quantities={internal.pk: 1})
        )

        assert [line.item for line in loan_request.lines] == [internal]


class TestCreateLoan(LoanRequestTestCase):
    def test_creates_a_confirmed_loan_with_a_line_per_item(self):
        loan = services.create_loan(
            **self._request(quantities={self.projector.pk: 2, self.screen.pk: 1})
        )

        assert loan.status == Loan.Status.CONFIRMED
        assert loan.organization == self.organization
        assert loan.user == self.user
        assert (loan.pickup_date, loan.return_date) == (self.monday, self.thursday)
        assert [
            (line.item, line.quantity, line.daily_rate, line.total_amount)
            for line in loan.loanlines_of_loan.all()
        ] == [
            (self.projector, 2, Decimal("5.00"), Decimal("40.00")),
            (self.screen, 1, None, Decimal("0.00")),
        ]
        assert loan.total_amount == Decimal("40.00")

    def test_loan_has_the_amounts_of_the_request(self):
        loan_request = services.build_loan_request(**self._request())

        loan = services.create_loan(**self._request())

        assert loan.total_amount == loan_request.total_amount

    def test_later_price_change_leaves_the_loan_unchanged(self):
        loan = services.create_loan(**self._request())

        self.projector.daily_rate = Decimal("9.00")
        self.projector.save()

        line = loan.loanlines_of_loan.get()
        assert (line.daily_rate, line.total_amount) == (
            Decimal("5.00"),
            Decimal("40.00"),
        )

    def test_refused_request_creates_nothing(self):
        with pytest.raises(ValidationError):
            services.create_loan(**self._request(quantities={self.projector.pk: 4}))

        assert not Loan.objects.exists()
        assert not LoanLine.objects.exists()

    def test_second_request_for_the_last_unit_is_refused(self):
        services.create_loan(**self._request(quantities={self.screen.pk: 1}))

        with pytest.raises(ValidationError) as error:
            services.create_loan(**self._request(quantities={self.screen.pk: 1}))

        assert error.value.code == "not_available"
        assert Loan.objects.count() == 1

    def test_requested_items_are_locked_before_the_availability_check(self):
        with CaptureQueriesContext(connection) as queries:
            services.create_loan(**self._request())

        statements = [query["sql"] for query in queries]
        lock = next(
            index
            for index, sql in enumerate(statements)
            if "FOR UPDATE" in sql and "lending_item" in sql
        )
        availability = next(
            index for index, sql in enumerate(statements) if "SUM(" in sql
        )
        assert lock < availability

    def test_creates_no_booking(self):
        booking_model = apps.get_model("bookings", "Booking")

        services.create_loan(**self._request())

        assert not booking_model.objects.exists()


class TestCancel(TestCase):
    def setUp(self):
        self.user, self.organization = create_borrower()
        self.loan = LoanFactory(organization=self.organization, user=self.user)
        self.line = LoanLineFactory(loan=self.loan, total_amount=Decimal("30.00"))
        self.other_line = LoanLineFactory(loan=self.loan, total_amount=Decimal("20.00"))

    def test_cancel_loan_cancels_the_loan_and_its_lines(self):
        loan = services.cancel_loan(user=self.user, slug=self.loan.slug)

        assert loan.status == Loan.Status.CANCELLED
        assert all(line.is_cancelled for line in loan.loanlines_of_loan.all())

    def test_cancel_line_leaves_the_loan_confirmed(self):
        line = services.cancel_loan_line(
            user=self.user, slug=self.loan.slug, line_id=self.line.pk
        )

        self.loan.refresh_from_db()
        assert line.is_cancelled
        assert self.loan.status == Loan.Status.CONFIRMED
        assert self.loan.total_amount == Decimal("20.00")

    def test_member_of_the_organization_can_cancel(self):
        member, _organization = create_borrower(self.organization)

        services.cancel_loan(user=member, slug=self.loan.slug)

        self.loan.refresh_from_db()
        assert self.loan.status == Loan.Status.CANCELLED

    def test_other_user_cannot_cancel(self):
        with pytest.raises(PermissionDenied):
            services.cancel_loan(user=UserFactory(), slug=self.loan.slug)
        with pytest.raises(PermissionDenied):
            services.cancel_loan_line(
                user=UserFactory(), slug=self.loan.slug, line_id=self.line.pk
            )

    def test_not_after_the_period_has_started(self):
        Loan.objects.filter(pk=self.loan.pk).update(
            pickup_from=timezone.now() - timedelta(hours=1)
        )

        with pytest.raises(ValidationError):
            services.cancel_loan(user=self.user, slug=self.loan.slug)
        with pytest.raises(ValidationError):
            services.cancel_loan_line(
                user=self.user, slug=self.loan.slug, line_id=self.line.pk
            )

    def test_cancelled_loan_and_line_cannot_be_cancelled_again(self):
        services.cancel_loan_line(
            user=self.user, slug=self.loan.slug, line_id=self.line.pk
        )
        with pytest.raises(ValidationError):
            services.cancel_loan_line(
                user=self.user, slug=self.loan.slug, line_id=self.line.pk
            )

        services.cancel_loan(user=self.user, slug=self.loan.slug)
        with pytest.raises(ValidationError):
            services.cancel_loan(user=self.user, slug=self.loan.slug)

    def test_line_of_another_loan_is_not_found(self):
        foreign_line = LoanLineFactory()

        with pytest.raises(Http404):
            services.cancel_loan_line(
                user=self.user, slug=self.loan.slug, line_id=foreign_line.pk
            )

    def test_cancelling_keeps_the_time_a_line_was_cancelled_earlier(self):
        earlier = timezone.now() - timedelta(days=1)
        LoanLine.objects.filter(pk=self.line.pk).update(cancelled_at=earlier)

        services.cancel_loan(user=self.user, slug=self.loan.slug)

        self.line.refresh_from_db()
        assert self.line.cancelled_at == earlier


class TestManagerActions(TestCase):
    def setUp(self):
        self.manager = create_manager()
        self.loan = LoanFactory(status=Loan.Status.PENDING)
        self.line = LoanLineFactory(loan=self.loan)
        self.cancelled_line = LoanLineFactory(
            loan=self.loan, cancelled_at=timezone.now()
        )

    def test_confirm_leaves_cancelled_lines_cancelled(self):
        loan = services.manager_confirm_loan(user=self.manager, slug=self.loan.slug)

        self.cancelled_line.refresh_from_db()
        assert loan.status == Loan.Status.CONFIRMED
        assert self.cancelled_line.is_cancelled

    def test_only_pending_loans_can_be_confirmed(self):
        services.manager_confirm_loan(user=self.manager, slug=self.loan.slug)

        with pytest.raises(ValidationError):
            services.manager_confirm_loan(user=self.manager, slug=self.loan.slug)

    def test_cancel_loan_of_any_organization(self):
        loan = services.manager_cancel_loan(user=self.manager, slug=self.loan.slug)

        assert loan.status == Loan.Status.CANCELLED
        assert all(line.is_cancelled for line in loan.loanlines_of_loan.all())

    def test_cancel_line_keeps_the_status_of_the_loan(self):
        line = services.manager_cancel_loan_line(
            user=self.manager, slug=self.loan.slug, line_id=self.line.pk
        )

        self.loan.refresh_from_db()
        assert line.is_cancelled
        assert self.loan.status == Loan.Status.PENDING

    def _move_pickup(self, **ago):
        pickup_from = timezone.now() - timedelta(**ago)
        Loan.objects.filter(pk=self.loan.pk).update(
            pickup_from=pickup_from, return_until=pickup_from + timedelta(days=2)
        )

    def test_confirm_not_after_the_period_has_started(self):
        self._move_pickup(hours=1)

        with pytest.raises(ValidationError):
            services.manager_confirm_loan(user=self.manager, slug=self.loan.slug)

    def test_cancel_loan_after_the_period_has_started_or_ended(self):
        for ago in ({"hours": 1}, {"days": 9}):
            with self.subTest(ago=ago):
                loan = LoanFactory(pickup_from=timezone.now() - timedelta(**ago))
                line = LoanLineFactory(loan=loan)

                services.manager_cancel_loan(user=self.manager, slug=loan.slug)

                loan.refresh_from_db()
                line.refresh_from_db()
                assert loan.status == Loan.Status.CANCELLED
                assert line.is_cancelled

    def test_cancel_line_after_the_period_has_started_or_ended(self):
        for ago in ({"hours": 1}, {"days": 9}):
            with self.subTest(ago=ago):
                loan = LoanFactory(pickup_from=timezone.now() - timedelta(**ago))
                line = LoanLineFactory(loan=loan, total_amount=Decimal("30.00"))
                LoanLineFactory(loan=loan, total_amount=Decimal("20.00"))

                services.manager_cancel_loan_line(
                    user=self.manager, slug=loan.slug, line_id=line.pk
                )

                loan.refresh_from_db()
                line.refresh_from_db()
                assert line.is_cancelled
                assert loan.status == Loan.Status.CONFIRMED
                assert loan.total_amount == Decimal("20.00")

    def test_cancelled_loan_and_line_cannot_be_cancelled_again(self):
        self._move_pickup(days=9)

        with pytest.raises(ValidationError):
            services.manager_cancel_loan_line(
                user=self.manager, slug=self.loan.slug, line_id=self.cancelled_line.pk
            )

        services.manager_cancel_loan(user=self.manager, slug=self.loan.slug)
        with pytest.raises(ValidationError):
            services.manager_cancel_loan(user=self.manager, slug=self.loan.slug)
        with pytest.raises(ValidationError):
            services.manager_cancel_loan_line(
                user=self.manager, slug=self.loan.slug, line_id=self.line.pk
            )

    def test_not_for_users_who_are_not_managers(self):
        user = self.loan.user

        with pytest.raises(PermissionDenied):
            services.manager_confirm_loan(user=user, slug=self.loan.slug)
        with pytest.raises(PermissionDenied):
            services.manager_cancel_loan(user=user, slug=self.loan.slug)
        with pytest.raises(PermissionDenied):
            services.manager_cancel_loan_line(
                user=user, slug=self.loan.slug, line_id=self.line.pk
            )
        self.loan.refresh_from_db()
        assert self.loan.status == Loan.Status.PENDING


def _at_noon(day):
    return timezone.make_aware(datetime.combine(day, time(12)))


class ManagerCorrectionTestCase(TestCase):
    """A confirmed loan from Monday to Wednesday, three days, with one line."""

    def setUp(self):
        self.manager = create_manager()
        self.monday = upcoming(MONDAY)
        self.loan = self._loan_from(self.monday)
        self.projector = ItemFactory(
            name="Projector", quantity=5, daily_rate=Decimal("5.00")
        )
        self.line = LoanLineFactory(
            loan=self.loan,
            item=self.projector,
            quantity=2,
            daily_rate=Decimal("5.00"),
            total_amount=Decimal("30.00"),
        )

    def _loan_from(self, pickup_date, **kwargs):
        return LoanFactory(
            pickup_from=_at_noon(pickup_date),
            return_until=_at_noon(pickup_date + timedelta(days=2)),
            **kwargs,
        )


class TestManagerAddsLine(ManagerCorrectionTestCase):
    def setUp(self):
        super().setUp()
        self.screen = ItemFactory(name="Screen", quantity=1, daily_rate=None)

    def _add(self, **overrides):
        arguments = {
            "user": self.manager,
            "slug": self.loan.slug,
            "item_id": self.screen.pk,
            "quantity": 1,
        }
        arguments.update(overrides)
        return services.manager_add_loan_line(**arguments)

    def test_with_an_amount(self):
        line = self._add(quantity=2, total_amount=Decimal("12.00"))

        self.loan.refresh_from_db()
        assert (line.loan, line.item, line.quantity) == (self.loan, self.screen, 2)
        assert line.total_amount == Decimal("12.00")
        assert not line.is_cancelled
        assert self.loan.total_amount == Decimal("42.00")

    def test_without_an_amount_is_priced_by_rate_quantity_and_days(self):
        line = self._add(item_id=self.projector.pk, quantity=1)

        assert line.total_amount == Decimal("15.00")
        assert line.daily_rate == Decimal("5.00")

    def test_item_without_a_price_costs_nothing(self):
        line = self._add()

        assert line.total_amount == Decimal("0.00")
        assert line.daily_rate is None

    def test_daily_rate_is_stored_only_when_it_gives_the_amount(self):
        explained = self._add(
            item_id=self.projector.pk, quantity=2, total_amount=Decimal("30.00")
        )
        agreed = self._add(
            item_id=self.projector.pk, quantity=2, total_amount=Decimal("12.00")
        )

        assert explained.daily_rate == Decimal("5.00")
        assert agreed.daily_rate is None

    def test_item_already_on_the_loan_gets_a_line_of_its_own(self):
        self._add(item_id=self.projector.pk, quantity=1)

        assert [
            (line.item, line.quantity) for line in self.loan.loanlines_of_loan.all()
        ] == [(self.projector, 2), (self.projector, 1)]

    def test_past_loan_and_nothing_in_stock(self):
        past = self._loan_from(self.monday - timedelta(weeks=4))
        LoanLineFactory(
            loan=self._loan_from(self.monday - timedelta(weeks=4)),
            item=self.screen,
            quantity=1,
        )
        period = (past.pickup_from, past.return_until)
        assert selectors.get_available_quantity(self.screen, *period) == 0

        line = self._add(slug=past.slug)

        assert line.loan == past
        assert selectors.get_available_quantity(self.screen, *period) == 0

    def test_pending_loan(self):
        pending = self._loan_from(self.monday, status=Loan.Status.PENDING)

        line = self._add(slug=pending.slug)

        assert line.status == Loan.Status.PENDING

    def test_while_lending_is_paused_and_closed(self):
        LendingPauseFactory()
        LendingClosureFactory()

        assert self._add().pk

    def test_managers_only_item(self):
        tools = ItemFactory(managers_only=True)

        assert self._add(item_id=tools.pk).item == tools

    def test_line_of_a_confirmed_loan_counts_for_the_availability(self):
        period = (self.loan.pickup_from, self.loan.return_until)
        assert selectors.get_available_quantity(self.projector, *period) == 3  # noqa: PLR2004

        self._add(item_id=self.projector.pk, quantity=2)

        assert selectors.get_available_quantity(self.projector, *period) == 1

    def test_cancelled_loan_is_refused(self):
        cancelled = self._loan_from(self.monday, status=Loan.Status.CANCELLED)

        with pytest.raises(ValidationError):
            self._add(slug=cancelled.slug)
        assert not cancelled.loanlines_of_loan.exists()

    def test_quantity_below_one_is_refused(self):
        for quantity in (0, -1):
            with pytest.raises(ValidationError):
                self._add(quantity=quantity)
        assert self.loan.loanlines_of_loan.count() == 1

    def test_negative_amount_is_refused(self):
        with pytest.raises(ValidationError):
            self._add(total_amount=Decimal("-1.00"))
        assert self.loan.loanlines_of_loan.count() == 1

    def test_amount_beyond_what_a_line_can_hold_is_refused(self):
        with pytest.raises(ValidationError):
            self._add(total_amount=Decimal("1000000.00"))
        assert self.loan.loanlines_of_loan.count() == 1

    def test_unknown_item_and_unknown_loan_are_not_found(self):
        with pytest.raises(Http404):
            self._add(item_id=0)
        with pytest.raises(Http404):
            self._add(slug="no-such-loan")

    def test_not_for_users_who_are_not_managers(self):
        with pytest.raises(PermissionDenied):
            self._add(user=self.loan.user)
        assert self.loan.loanlines_of_loan.count() == 1


class TestManagerSetsAmount(ManagerCorrectionTestCase):
    def setUp(self):
        super().setUp()
        self.other_line = LoanLineFactory(loan=self.loan, total_amount=Decimal("20.00"))

    def _set(self, amount, **overrides):
        arguments = {
            "user": self.manager,
            "slug": self.loan.slug,
            "line_id": self.line.pk,
            "total_amount": Decimal(amount),
        }
        arguments.update(overrides)
        return services.manager_set_loan_line_amount(**arguments)

    def _assert_unchanged(self):
        self.line.refresh_from_db()
        assert self.line.total_amount == Decimal("30.00")
        assert self.line.daily_rate == Decimal("5.00")

    def test_new_amount_and_total(self):
        line = self._set("20.00")

        self.line.refresh_from_db()
        self.loan.refresh_from_db()
        assert line == self.line
        assert self.line.total_amount == Decimal("20.00")
        assert self.loan.total_amount == Decimal("40.00")

    def test_free_of_charge(self):
        self._set("0.00")

        self.line.refresh_from_db()
        assert self.line.total_amount == Decimal("0.00")
        assert self.line.daily_rate is None

    def test_daily_rate_is_emptied_when_it_no_longer_gives_the_amount(self):
        self._set("20.00")

        self.line.refresh_from_db()
        assert self.line.daily_rate is None

    def test_daily_rate_is_kept_when_it_still_gives_the_amount(self):
        self._set("30.00")

        self.line.refresh_from_db()
        assert self.line.daily_rate == Decimal("5.00")

    def test_line_without_daily_rate_stays_without(self):
        LoanLine.objects.filter(pk=self.other_line.pk).update(daily_rate=None)

        self._set("0.00", line_id=self.other_line.pk)

        self.other_line.refresh_from_db()
        assert self.other_line.daily_rate is None

    def test_past_loan(self):
        Loan.objects.filter(pk=self.loan.pk).update(
            pickup_from=self.loan.pickup_from - timedelta(weeks=4),
            return_until=self.loan.return_until - timedelta(weeks=4),
        )

        self._set("20.00")

        self.line.refresh_from_db()
        assert self.line.total_amount == Decimal("20.00")

    def test_negative_amount_is_refused(self):
        with pytest.raises(ValidationError):
            self._set("-0.01")
        self._assert_unchanged()

    def test_amount_beyond_what_a_line_can_hold_is_refused(self):
        with pytest.raises(ValidationError):
            self._set("1000000.00")
        self._assert_unchanged()

    def test_cancelled_line_is_refused(self):
        LoanLine.objects.filter(pk=self.line.pk).update(cancelled_at=timezone.now())

        with pytest.raises(ValidationError):
            self._set("20.00")
        self._assert_unchanged()

    def test_line_of_another_loan_is_not_found(self):
        foreign_line = LoanLineFactory(total_amount=Decimal("15.00"))

        with pytest.raises(Http404):
            self._set("20.00", line_id=foreign_line.pk)
        foreign_line.refresh_from_db()
        assert foreign_line.total_amount == Decimal("15.00")

    def test_not_for_users_who_are_not_managers(self):
        with pytest.raises(PermissionDenied):
            self._set("20.00", user=self.loan.user)
        self._assert_unchanged()


class TestManagerComments(TestCase):
    def setUp(self):
        self.manager = create_manager()
        self.loan = LoanFactory()

    def _comment(self, text="Returned a day late", **overrides):
        arguments = {"user": self.manager, "slug": self.loan.slug, "text": text}
        arguments.update(overrides)
        return services.manager_add_loan_comment(**arguments)

    def test_comment_is_created_with_its_author(self):
        comment = self._comment()

        assert LoanComment.objects.get() == comment
        assert (comment.loan, comment.user, comment.text) == (
            self.loan,
            self.manager,
            "Returned a day late",
        )

    def test_on_a_cancelled_loan(self):
        cancelled = LoanFactory(status=Loan.Status.CANCELLED)

        assert self._comment(slug=cancelled.slug).loan == cancelled

    def test_text_is_stored_without_surrounding_blanks(self):
        assert self._comment("  One cable is missing \n").text == (
            "One cable is missing"
        )

    def test_empty_text_is_refused(self):
        for text in ("", "   "):
            with pytest.raises(ValidationError):
                self._comment(text)
        assert not LoanComment.objects.exists()

    def test_text_that_is_too_long_is_refused(self):
        with pytest.raises(ValidationError):
            self._comment("x" * 2049)
        assert not LoanComment.objects.exists()

    def test_unknown_loan_is_not_found(self):
        with pytest.raises(Http404):
            self._comment(slug="no-such-loan")

    def test_not_for_users_who_are_not_managers(self):
        with pytest.raises(PermissionDenied):
            self._comment(user=self.loan.user)
        assert not LoanComment.objects.exists()
