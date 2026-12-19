from datetime import timedelta
from decimal import Decimal
from http import HTTPStatus

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from re_sharing.lending.models import Loan
from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import ItemImageFactory
from re_sharing.lending.tests.factories import LoanCommentFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory
from re_sharing.lending.tests.helpers import MONDAY
from re_sharing.lending.tests.helpers import THURSDAY
from re_sharing.lending.tests.helpers import create_borrower
from re_sharing.lending.tests.helpers import create_manager
from re_sharing.lending.tests.helpers import create_slots
from re_sharing.lending.tests.helpers import upcoming
from re_sharing.organizations.tests.factories import BookingPermissionFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.users.tests.factories import UserFactory

HTMX = {"HX-Request": "true"}
BORROW_URL = reverse("lending:create-loan")
PREVIEW_URL = reverse("lending:preview-loan")
LOGIN_URL = reverse("account_login")


class BorrowTestCase(TestCase):
    def setUp(self):
        create_slots()
        self.user, self.organization = create_borrower()
        self.projector = ItemFactory(
            name="Projector", quantity=3, daily_rate=Decimal("5.00")
        )
        self.screen = ItemFactory(name="Screen", quantity=1, daily_rate=None)
        self.monday, self.thursday = upcoming(MONDAY), upcoming(THURSDAY)

    def _form(self, **overrides):
        data = {
            "pickup_date": self.monday.isoformat(),
            "return_date": self.thursday.isoformat(),
            "organization": self.organization.pk,
            f"quantity_{self.projector.pk}": "2",
            f"quantity_{self.screen.pk}": "0",
        }
        data.update(overrides)
        return data

    def _lend(self, item, quantity):
        loan = LoanFactory(
            pickup_from=timezone.now(), return_until=timezone.now() + timedelta(days=30)
        )
        return LoanLineFactory(loan=loan, item=item, quantity=quantity)


class TestBorrowPage(BorrowTestCase):
    def test_visitor_sees_the_items_and_a_login_notice(self):
        response = self.client.get(BORROW_URL)

        assert response.status_code == HTTPStatus.OK
        content = response.content.decode()
        assert "Projector" in content
        assert "Screen" in content
        assert "item-booking-login-notice" in content

    def test_borrower_sees_their_organizations_and_no_login_notice(self):
        OrganizationFactory(name="Somebody else")
        self.client.force_login(self.user)

        response = self.client.get(BORROW_URL)

        assert list(response.context["organizations"]) == [self.organization]
        assert "item-booking-login-notice" not in response.content.decode()

    def test_manager_lends_to_every_organization(self):
        other = OrganizationFactory()
        self.client.force_login(create_manager())

        response = self.client.get(BORROW_URL)

        assert set(response.context["organizations"]) == {self.organization, other}

    def test_managers_only_items_are_hidden_from_users(self):
        ItemFactory(name="Stage lighting", managers_only=True)
        self.client.force_login(self.user)

        response = self.client.get(BORROW_URL)

        assert "Stage lighting" not in response.content.decode()

    def test_managers_only_items_are_listed_for_managers(self):
        ItemFactory(name="Stage lighting", managers_only=True)
        self.client.force_login(create_manager())

        response = self.client.get(BORROW_URL)

        assert "Stage lighting" in response.content.decode()

    def test_row_shows_the_first_image_and_details_show_all(self):
        self.projector.description = "<p>Bright and silent</p>"
        self.projector.save()
        first = ItemImageFactory(item=self.projector)
        second = ItemImageFactory(item=self.projector)

        content = self.client.get(BORROW_URL).content.decode()

        assert content.count(first.image.url) == 2  # noqa: PLR2004
        assert content.count(second.image.url) == 1
        assert "<p>Bright and silent</p>" in content

    def test_stock_without_dates(self):
        self._lend(self.projector, 2)

        response = self.client.get(BORROW_URL)

        row = next(r for r in response.context["items"] if r["item"] == self.projector)
        assert (row["available"], row["total"]) == (3, 3)

    def test_dates_update_the_item_list_only(self):
        self._lend(self.projector, 2)

        response = self.client.get(
            BORROW_URL,
            {"pickup_date": self.monday, "return_date": self.thursday},
            headers=HTMX,
        )

        content = response.content.decode()
        assert "1 / 3" in content
        assert "<html" not in content

    def test_unreadable_dates_show_the_stock(self):
        response = self.client.get(
            BORROW_URL, {"pickup_date": "soon", "return_date": "later"}
        )

        assert response.status_code == HTTPStatus.OK
        assert response.context["pickup_date"] is None

    def test_days_and_closures_for_the_date_picker(self):
        response = self.client.get(BORROW_URL)

        assert response.context["pickup_days"] == [MONDAY, THURSDAY]
        assert response.context["return_days"] == [MONDAY, THURSDAY]
        assert response.context["closure_ranges"] == []


class TestRequestLoan(BorrowTestCase):
    def _post(self, **overrides):
        return self.client.post(PREVIEW_URL, self._form(**overrides), headers=HTMX)

    def _refused(self, response, text, existing_loans=0):
        content = response.content.decode()
        assert response.status_code == HTTPStatus.OK
        assert "item-booking-restriction-modal" in content
        assert text in content
        assert "loan_request" not in self.client.session
        assert Loan.objects.count() == existing_loans

    def test_valid_request_leads_to_the_preview(self):
        self.client.force_login(self.user)

        response = self._post()

        assert response.headers["HX-Redirect"] == PREVIEW_URL
        assert self.client.session["loan_request"] == {
            "pickup_date": self.monday.isoformat(),
            "return_date": self.thursday.isoformat(),
            "organization_id": self.organization.pk,
            "quantities": {str(self.projector.pk): 2},
        }

    def test_valid_request_without_htmx_redirects(self):
        self.client.force_login(self.user)

        response = self.client.post(PREVIEW_URL, self._form())

        self.assertRedirects(response, PREVIEW_URL)

    def test_refused_request_without_htmx_returns_to_the_borrow_page(self):
        self.client.force_login(self.user)

        response = self.client.post(
            PREVIEW_URL,
            self._form(**{f"quantity_{self.projector.pk}": "0"}),
            follow=True,
        )

        self.assertRedirects(response, BORROW_URL)
        assert "Please select at least one item." in response.content.decode()

    def test_visitor_is_asked_to_log_in(self):
        self._refused(self._post(), "You need to log in before you can borrow")

    def test_missing_fields(self):
        self.client.force_login(self.user)

        self._refused(self._post(return_date=""), "Please fill in all required fields.")

    def test_unreadable_data(self):
        self.client.force_login(self.user)

        self._refused(self._post(pickup_date="soon"), "Invalid data provided.")
        self._refused(self._post(organization="999999"), "Invalid data provided.")

    def test_organization_outside_the_eligible_groups(self):
        organization = OrganizationFactory()
        BookingPermissionFactory(user=self.user, organization=organization)
        self.client.force_login(self.user)

        response = self._post(organization=organization.pk)

        self._refused(response, "Your organisation is not eligible to borrow")
        assert "Borrowing not available" in response.content.decode()

    def test_organization_without_booking_permission(self):
        self.client.force_login(UserFactory())

        self._refused(self._post(), "have permission to book for this organization")

    def test_manager_lends_to_an_organization_outside_the_groups(self):
        self.client.force_login(create_manager())

        response = self._post(organization=OrganizationFactory().pk)

        assert response.headers["HX-Redirect"] == PREVIEW_URL

    def test_day_without_pickup_slot(self):
        self.client.force_login(self.user)

        self._refused(
            self._post(pickup_date=upcoming(1).isoformat()),
            "Pickup not available on this date.",
        )

    def test_no_item_selected(self):
        self.client.force_login(self.user)

        self._refused(
            self._post(**{f"quantity_{self.projector.pk}": ""}),
            "Please select at least one item.",
        )

    def test_more_than_available(self):
        self._lend(self.projector, 2)
        self.client.force_login(self.user)

        self._refused(self._post(), "Only 1 available for Projector", existing_loans=1)

    def test_managers_only_item_requested_by_a_user(self):
        internal = ItemFactory(name="Stage lighting", managers_only=True)
        self.client.force_login(self.user)

        self._refused(
            self._post(**{f"quantity_{internal.pk}": "1"}),
            "Stage lighting is not available for your organization",
        )


class TestPreviewAndConfirm(BorrowTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def _request_loan(self, **overrides):
        return self.client.post(PREVIEW_URL, self._form(**overrides))

    def test_preview_without_a_request_shows_the_borrow_page(self):
        self.assertRedirects(self.client.get(PREVIEW_URL), BORROW_URL)

    def test_preview_shows_the_lines_and_amounts(self):
        self._request_loan(**{f"quantity_{self.screen.pk}": "1"})

        response = self.client.get(PREVIEW_URL)

        loan_request = response.context["loan_request"]
        # 2 projectors at 5.00 from Monday to Thursday, the screen is free
        assert loan_request.days == 4  # noqa: PLR2004
        assert loan_request.total_amount == Decimal("40.00")
        content = response.content.decode()
        assert "Projector" in content
        assert "Screen" in content
        assert "40.00" in content or "40,00" in content

    def test_preview_of_a_request_that_is_no_longer_possible(self):
        self._request_loan()
        self._lend(self.projector, 2)

        response = self.client.get(PREVIEW_URL, follow=True)

        self.assertRedirects(response, BORROW_URL)
        assert "Only 1 available for Projector" in response.content.decode()

    def test_confirming_creates_the_loan_and_shows_it(self):
        self._request_loan(**{f"quantity_{self.screen.pk}": "1"})
        previewed = self.client.get(PREVIEW_URL).context["loan_request"]

        response = self.client.post(PREVIEW_URL, {"confirm": "1"}, follow=True)

        loan = Loan.objects.get()
        self.assertRedirects(response, loan.get_absolute_url())
        assert loan.status == Loan.Status.CONFIRMED
        assert loan.organization == self.organization
        assert loan.user == self.user
        assert loan.loanlines_of_loan.count() == 2  # noqa: PLR2004
        assert loan.total_amount == previewed.total_amount
        assert "loan_request" not in self.client.session

    def test_confirming_without_a_request_shows_the_borrow_page(self):
        response = self.client.post(PREVIEW_URL, {"confirm": "1"})

        self.assertRedirects(response, BORROW_URL)
        assert not Loan.objects.exists()

    def test_confirming_requires_login(self):
        self._request_loan()
        self.client.logout()

        response = self.client.post(PREVIEW_URL, {"confirm": "1"})

        assert response.status_code == HTTPStatus.FOUND
        assert response.url.startswith(LOGIN_URL)
        assert not Loan.objects.exists()

    def test_confirming_what_was_lent_meanwhile_is_refused(self):
        self._request_loan()
        self._lend(self.projector, 2)

        response = self.client.post(PREVIEW_URL, {"confirm": "1"}, follow=True)

        self.assertRedirects(response, BORROW_URL)
        assert "Only 1 available for Projector" in response.content.decode()
        assert Loan.objects.count() == 1


class TestLoanPage(TestCase):
    def setUp(self):
        self.user, self.organization = create_borrower()
        self.loan = LoanFactory(organization=self.organization)
        self.line = LoanLineFactory(
            loan=self.loan,
            item=ItemFactory(name="Projector"),
            quantity=2,
            total_amount=Decimal("30.00"),
        )
        self.url = self.loan.get_absolute_url()

    def test_member_of_the_organization_sees_the_loan(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        assert response.status_code == HTTPStatus.OK
        content = response.content.decode()
        assert escape(self.organization.name) in content
        assert self.loan.user.email in content
        assert "Projector" in content
        assert "Cancel Entire Booking" in content

    def test_borrower_and_staff_see_the_loan(self):
        for user in (self.loan.user, UserFactory(is_staff=True)):
            self.client.force_login(user)
            assert self.client.get(self.url).status_code == HTTPStatus.OK

    def test_other_user_is_denied(self):
        self.client.force_login(UserFactory())

        assert self.client.get(self.url).status_code == HTTPStatus.FORBIDDEN

    def test_visitor_is_sent_to_the_login(self):
        response = self.client.get(self.url)

        assert response.status_code == HTTPStatus.FOUND
        assert response.url.startswith(LOGIN_URL)

    def test_total_leaves_out_cancelled_lines(self):
        LoanLineFactory(
            loan=self.loan, total_amount=Decimal("20.00"), cancelled_at=timezone.now()
        )
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        assert response.context["loan"].total_amount == Decimal("30.00")

    def test_started_loan_offers_no_cancelling(self):
        Loan.objects.filter(pk=self.loan.pk).update(
            pickup_from=timezone.now() - timedelta(hours=1)
        )
        self.client.force_login(self.user)

        content = self.client.get(self.url).content.decode()

        assert "Cancel Entire Booking" not in content
        assert reverse("lending:cancel-loan", args=[self.loan.slug]) not in content

    def test_comments_of_managers_are_shown_oldest_first(self):
        later = LoanCommentFactory(loan=self.loan, text="One cable is missing")
        earlier = LoanCommentFactory(loan=self.loan, text="Returned a day late")
        type(earlier).objects.filter(pk=earlier.pk).update(
            created=timezone.now() - timedelta(days=1)
        )
        LoanCommentFactory(text="On another loan")
        earlier.refresh_from_db()
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        content = response.content.decode()
        assert list(response.context["comments"]) == [earlier, later]
        assert content.index("Returned a day late") < content.index(
            "One cable is missing"
        )
        assert escape(earlier.user.get_full_name()) in content
        assert timezone.localtime(earlier.created).strftime("%d.%m.%Y %H:%M") in content
        assert "On another loan" not in content

    def test_page_offers_no_comment_form(self):
        LoanCommentFactory(loan=self.loan)
        self.client.force_login(self.user)

        content = self.client.get(self.url).content.decode()

        assert "<textarea" not in content
        assert (
            reverse("lending:manager-add-loan-comment", args=[self.loan.slug])
            not in content
        )

    def test_no_comments_section_without_comments(self):
        self.client.force_login(self.user)

        content = self.client.get(self.url).content.decode()

        assert 'id="loan-comments"' not in content
        assert "Comments" not in content


class TestCancelViews(TestCase):
    def setUp(self):
        self.user, self.organization = create_borrower()
        self.loan = LoanFactory(organization=self.organization)
        self.line = LoanLineFactory(loan=self.loan, total_amount=Decimal("30.00"))
        self.other_line = LoanLineFactory(loan=self.loan, total_amount=Decimal("20.00"))
        self.cancel_url = reverse("lending:cancel-loan", args=[self.loan.slug])
        self.cancel_line_url = reverse(
            "lending:cancel-loan-line", args=[self.loan.slug, self.line.pk]
        )
        self.client.force_login(self.user)

    def test_cancel_the_loan(self):
        response = self.client.post(self.cancel_url, follow=True)

        self.loan.refresh_from_db()
        self.assertRedirects(response, self.loan.get_absolute_url())
        assert self.loan.status == Loan.Status.CANCELLED
        assert "Equipment booking cancelled successfully." in response.content.decode()

    def test_cancel_the_loan_with_htmx_reloads_the_loan_page(self):
        response = self.client.post(self.cancel_url, headers=HTMX)

        assert response.headers["HX-Redirect"] == self.loan.get_absolute_url()

    def test_cancel_a_line(self):
        response = self.client.post(self.cancel_line_url, follow=True)

        self.line.refresh_from_db()
        self.loan.refresh_from_db()
        self.assertRedirects(response, self.loan.get_absolute_url())
        assert self.line.is_cancelled
        assert self.loan.status == Loan.Status.CONFIRMED
        assert response.context["loan"].total_amount == Decimal("20.00")

    def test_cancel_a_line_with_htmx_reloads_the_loan_page(self):
        response = self.client.post(self.cancel_line_url, headers=HTMX)

        assert response.headers["HX-Redirect"] == self.loan.get_absolute_url()

    def test_not_after_the_period_has_started(self):
        Loan.objects.filter(pk=self.loan.pk).update(
            pickup_from=timezone.now() - timedelta(hours=1)
        )

        response = self.client.post(self.cancel_url, follow=True)
        self.client.post(self.cancel_line_url)

        self.loan.refresh_from_db()
        self.line.refresh_from_db()
        assert "This booking cannot be cancelled" in response.content.decode()
        assert self.loan.status == Loan.Status.CONFIRMED
        assert not self.line.is_cancelled

    def test_other_user_is_denied(self):
        self.client.force_login(UserFactory())

        assert self.client.post(self.cancel_url).status_code == HTTPStatus.FORBIDDEN
        assert (
            self.client.post(self.cancel_line_url).status_code == HTTPStatus.FORBIDDEN
        )
        self.loan.refresh_from_db()
        assert self.loan.status == Loan.Status.CONFIRMED

    def test_only_by_post(self):
        assert (
            self.client.get(self.cancel_url).status_code
            == HTTPStatus.METHOD_NOT_ALLOWED
        )


class TestListOfLoans(TestCase):
    def setUp(self):
        self.user, self.organization = create_borrower()
        self.url = reverse("lending:list-loans")

    def test_lists_the_loans_of_the_users_organizations(self):
        past = LoanFactory(
            organization=self.organization,
            pickup_from=timezone.now() - timedelta(days=9),
            return_until=timezone.now() - timedelta(days=7),
        )
        cancelled = LoanFactory(
            organization=self.organization, status=Loan.Status.CANCELLED
        )
        coming = LoanFactory(organization=self.organization)
        LoanLineFactory(
            loan=coming,
            item=ItemFactory(name="Projector"),
            quantity=2,
            total_amount=Decimal("30.00"),
        )
        foreign = LoanFactory()
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        assert response.status_code == HTTPStatus.OK
        assert list(response.context["loans"]) == [coming, cancelled, past]
        content = response.content.decode()
        assert "2 Projector" in content
        assert escape(self.organization.name) in content
        assert coming.get_absolute_url() in content
        assert foreign.get_absolute_url() not in content

    def test_long_lists_are_split_into_pages(self):
        LoanFactory.create_batch(21, organization=self.organization)
        self.client.force_login(self.user)

        first = self.client.get(self.url)
        second = self.client.get(self.url, {"page": 2})

        assert len(first.context["loans"]) == 20  # noqa: PLR2004
        assert len(second.context["loans"]) == 1

    def test_visitor_is_sent_to_the_login(self):
        response = self.client.get(self.url)

        assert response.status_code == HTTPStatus.FOUND
        assert response.url.startswith(LOGIN_URL)
