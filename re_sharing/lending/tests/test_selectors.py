from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.test import override_settings
from django.utils import timezone

from re_sharing.lending import selectors
from re_sharing.lending.models import LendingTimeSlot
from re_sharing.lending.models import Loan
from re_sharing.lending.models import LoanComment
from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import ItemImageFactory
from re_sharing.lending.tests.factories import LendingClosureFactory
from re_sharing.lending.tests.factories import LoanCommentFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory
from re_sharing.lending.tests.helpers import MONDAY
from re_sharing.lending.tests.helpers import THURSDAY
from re_sharing.lending.tests.helpers import create_borrower
from re_sharing.lending.tests.helpers import create_eligible_organization
from re_sharing.lending.tests.helpers import create_manager
from re_sharing.lending.tests.helpers import create_slots
from re_sharing.lending.tests.helpers import upcoming
from re_sharing.organizations.models import BookingPermission
from re_sharing.organizations.tests.factories import BookingPermissionFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.organizations.tests.factories import OrganizationGroupFactory
from re_sharing.users.tests.factories import UserFactory


class TestEligibility(TestCase):
    def test_organization_in_an_eligible_group_can_borrow(self):
        assert selectors.organization_can_borrow(create_eligible_organization())

    def test_organization_in_other_groups_cannot_borrow(self):
        organization = OrganizationFactory()
        organization.organization_groups.add(OrganizationGroupFactory())

        assert not selectors.organization_can_borrow(organization)

    def test_nobody_can_borrow_without_an_eligible_group(self):
        assert not selectors.organization_can_borrow(OrganizationFactory())

    def test_new_groups_are_not_eligible(self):
        assert OrganizationGroupFactory().can_borrow_equipment is False

    def test_manager_borrows_for_all_organizations(self):
        OrganizationFactory.create_batch(2)

        assert selectors.get_organizations_to_borrow_for(create_manager()).count() == 2  # noqa: PLR2004

    def test_user_borrows_for_organizations_with_confirmed_permission(self):
        user, organization = create_borrower()
        BookingPermissionFactory(user=user, status=BookingPermission.Status.PENDING)

        assert list(selectors.get_organizations_to_borrow_for(user)) == [organization]

    def test_user_sees_lending_when_an_organization_may_borrow(self):
        user, _organization = create_borrower()
        other = UserFactory()
        BookingPermissionFactory(user=other)

        assert selectors.user_can_see_lending(user)
        assert selectors.user_can_see_lending(create_manager())
        assert not selectors.user_can_see_lending(other)

    @override_settings(LENDING_ENABLED=False)
    def test_nobody_sees_lending_when_it_is_off(self):
        assert not selectors.user_can_see_lending(create_manager())


class TestItems(TestCase):
    def test_managers_only_items_are_listed_for_managers_only(self):
        public = ItemFactory()
        internal = ItemFactory(managers_only=True)

        assert list(selectors.get_items(UserFactory())) == [public]
        assert set(selectors.get_items(create_manager())) == {public, internal}

    def test_items_with_availability_without_dates_show_the_stock(self):
        item = ItemFactory(quantity=4, daily_rate=Decimal("2.50"))
        ItemImageFactory(item=item)

        (row,) = selectors.get_items_with_availability(UserFactory())

        assert row["item"] == item
        assert row["available"] == row["total"] == 4  # noqa: PLR2004
        assert row["daily_rate"] == Decimal("2.50")


class TestDates(TestCase):
    def setUp(self):
        create_slots()

    def test_weekday_with_an_active_slot_is_valid(self):
        assert selectors.is_valid_pickup_date(upcoming(MONDAY))
        assert selectors.is_valid_return_date(upcoming(THURSDAY))

    def test_weekday_without_slot_is_not_valid(self):
        tuesday = upcoming(1)

        assert not selectors.is_valid_pickup_date(tuesday)
        assert not selectors.is_valid_return_date(tuesday)

    def test_inactive_slot_does_not_count(self):
        LendingTimeSlot.objects.filter(
            slot_type=LendingTimeSlot.SlotType.PICKUP, weekday=MONDAY
        ).update(is_active=False)

        assert not selectors.is_valid_pickup_date(upcoming(MONDAY))
        assert selectors.is_valid_return_date(upcoming(MONDAY))

    def test_closure_day_is_not_valid(self):
        monday = upcoming(MONDAY)
        LendingClosureFactory(start_date=monday, end_date=monday)

        assert not selectors.is_valid_pickup_date(monday)
        assert selectors.is_valid_pickup_date(upcoming(THURSDAY))

    def test_inactive_closure_is_ignored(self):
        monday = upcoming(MONDAY)
        LendingClosureFactory(start_date=monday, end_date=monday, is_active=False)

        assert selectors.is_valid_pickup_date(monday)

    def test_period_runs_from_pickup_start_to_return_end(self):
        monday, thursday = upcoming(MONDAY), upcoming(THURSDAY)

        pickup_from, return_until = selectors.get_loan_period(monday, thursday)

        assert timezone.localtime(pickup_from).strftime("%Y-%m-%d %H:%M") == (
            f"{monday} 12:00"
        )
        assert timezone.localtime(return_until).strftime("%Y-%m-%d %H:%M") == (
            f"{thursday} 15:00"
        )

    def test_no_period_without_slots(self):
        assert selectors.get_loan_period(upcoming(1), upcoming(THURSDAY)) is None

    def test_closure_ranges_for_the_date_picker(self):
        monday = upcoming(MONDAY)
        LendingClosureFactory(start_date=monday, end_date=None, days_of_week="0,3")
        LendingClosureFactory(is_active=False)

        assert selectors.get_closure_ranges() == [
            {"start_date": monday.isoformat(), "end_date": None, "days": [0, 3]}
        ]


class TestAvailability(TestCase):
    def setUp(self):
        create_slots()
        self.item = ItemFactory(quantity=5)
        self.period = selectors.get_loan_period(upcoming(MONDAY), upcoming(THURSDAY))

    def _lend(self, quantity, status=Loan.Status.CONFIRMED, period=None, **line):
        pickup_from, return_until = period or self.period
        loan = LoanFactory(
            status=status, pickup_from=pickup_from, return_until=return_until
        )
        return LoanLineFactory(loan=loan, item=self.item, quantity=quantity, **line)

    def test_full_stock_without_loans(self):
        assert selectors.get_available_quantity(self.item, *self.period) == 5  # noqa: PLR2004

    def test_overlapping_confirmed_loan_reduces_the_stock(self):
        self._lend(2)

        assert selectors.get_available_quantity(self.item, *self.period) == 3  # noqa: PLR2004

    def test_cancelled_line_does_not_count(self):
        self._lend(2, cancelled_at=timezone.now())

        assert selectors.get_available_quantity(self.item, *self.period) == 5  # noqa: PLR2004

    def test_pending_and_cancelled_loans_do_not_count(self):
        self._lend(2, status=Loan.Status.PENDING)
        self._lend(2, status=Loan.Status.CANCELLED)

        assert selectors.get_available_quantity(self.item, *self.period) == 5  # noqa: PLR2004

    def test_loan_of_another_item_does_not_count(self):
        LoanLineFactory(
            loan=LoanFactory(pickup_from=self.period[0], return_until=self.period[1]),
            quantity=3,
        )

        assert selectors.get_available_quantity(self.item, *self.period) == 5  # noqa: PLR2004

    def test_return_and_pickup_in_adjoining_slots_do_not_overlap(self):
        # returned until Monday 12:00, picked up from Monday 12:00
        earlier = selectors.get_loan_period(
            upcoming(THURSDAY, weeks_ahead=1), upcoming(MONDAY, weeks_ahead=2)
        )
        later = selectors.get_loan_period(
            upcoming(MONDAY, weeks_ahead=2), upcoming(THURSDAY, weeks_ahead=2)
        )
        self._lend(5, period=earlier)

        assert selectors.get_available_quantity(self.item, *later) == 5  # noqa: PLR2004
        assert selectors.get_available_quantity(self.item, *earlier) == 0

    def test_never_negative_when_more_is_lent_than_in_stock(self):
        self._lend(4)
        self._lend(4)

        assert selectors.get_available_quantity(self.item, *self.period) == 0

    def test_items_with_availability_for_dates(self):
        self._lend(2)

        (row,) = selectors.get_items_with_availability(
            UserFactory(), upcoming(MONDAY), upcoming(THURSDAY)
        )

        assert (row["available"], row["total"]) == (3, 5)


class TestPrice(TestCase):
    def test_both_days_count(self):
        # Monday to Wednesday are three days
        assert selectors.count_days(upcoming(MONDAY), upcoming(2)) == 3  # noqa: PLR2004

    def test_line_total(self):
        assert selectors.calculate_line_total(Decimal("5.00"), 2, 3) == Decimal("30.00")

    def test_item_without_price_costs_nothing(self):
        assert selectors.calculate_line_total(None, 2, 3) == Decimal("0.00")


class TestLoans(TestCase):
    def test_loan_is_visible_to_borrower_members_and_staff(self):
        user, organization = create_borrower()
        loan = LoanFactory(organization=organization)

        assert selectors.user_can_see_loan(user, loan)
        assert selectors.user_can_see_loan(loan.user, loan)
        assert selectors.user_can_see_loan(UserFactory(is_staff=True), loan)
        assert not selectors.user_can_see_loan(UserFactory(), loan)

    def test_loans_of_the_users_organizations_newest_first(self):
        user, organization = create_borrower()
        past = LoanFactory(
            organization=organization,
            pickup_from=timezone.now() - timedelta(days=9),
            return_until=timezone.now() - timedelta(days=7),
        )
        cancelled = LoanFactory(organization=organization, status=Loan.Status.CANCELLED)
        upcoming_loan = LoanFactory(organization=organization)
        LoanFactory()

        assert list(selectors.get_loans_of_user_organizations(user)) == [
            upcoming_loan,
            cancelled,
            past,
        ]

    def test_dashboard_shows_pending_and_confirmed_loans(self):
        user, organization = create_borrower()
        confirmed = LoanFactory(organization=organization)
        pending = LoanFactory(organization=organization, status=Loan.Status.PENDING)
        LoanFactory(organization=organization, status=Loan.Status.CANCELLED)

        assert list(selectors.get_dashboard_loans(user=user)) == [pending, confirmed]

    def test_dashboard_shows_at_most_five_loans(self):
        user, organization = create_borrower()
        LoanFactory.create_batch(6, organization=organization)

        assert len(selectors.get_dashboard_loans(user=user)) == 5  # noqa: PLR2004

    @override_settings(LENDING_ENABLED=False)
    def test_dashboard_shows_no_loans_when_lending_is_off(self):
        user, organization = create_borrower()
        LoanFactory(organization=organization)

        assert list(selectors.get_dashboard_loans(user=user)) == []


class TestLoanComments(TestCase):
    def test_comments_of_the_loan_oldest_first(self):
        loan = LoanFactory()
        later = LoanCommentFactory(loan=loan)
        earlier = LoanCommentFactory(loan=loan)
        LoanComment.objects.filter(pk=earlier.pk).update(
            created=timezone.now() - timedelta(days=1)
        )
        LoanCommentFactory()

        assert list(selectors.get_loan_comments(loan)) == [earlier, later]

    def test_loan_without_comments(self):
        assert not selectors.get_loan_comments(LoanFactory()).exists()
