"""Lending can be paused: the borrow page says why and nobody gets a new loan."""

from decimal import Decimal
from http import HTTPStatus

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from re_sharing.lending import selectors
from re_sharing.lending import services
from re_sharing.lending.models import LendingPause
from re_sharing.lending.models import Loan
from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import LendingPauseFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory
from re_sharing.lending.tests.helpers import MONDAY
from re_sharing.lending.tests.helpers import THURSDAY
from re_sharing.lending.tests.helpers import create_borrower
from re_sharing.lending.tests.helpers import create_manager
from re_sharing.lending.tests.helpers import create_slots
from re_sharing.lending.tests.helpers import upcoming
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.users.tests.factories import UserFactory

HTMX = {"HX-Request": "true"}
BORROW_URL = reverse("lending:create-loan")
PREVIEW_URL = reverse("lending:preview-loan")
MESSAGE = "Back in January"


def _tag(content: str, marker: str) -> str:
    """The opening tag that carries the marker."""
    start = content.rindex("<", 0, content.index(marker))
    return content[start : content.index(">", start) + 1]


class TestLendingPause(TestCase):
    def test_is_active_unless_said_otherwise(self):
        pause = LendingPause.objects.create(message=MESSAGE)

        assert pause.is_active is True

    def test_text_is_the_message(self):
        assert str(LendingPauseFactory(message=MESSAGE)) == MESSAGE


class TestActivePauses(TestCase):
    def test_no_pause(self):
        assert list(selectors.get_active_pauses()) == []

    def test_pauses_that_are_not_active_are_left_out(self):
        first = LendingPauseFactory()
        LendingPauseFactory(is_active=False)
        second = LendingPauseFactory()

        assert list(selectors.get_active_pauses()) == [first, second]


class PauseTestCase(TestCase):
    def setUp(self):
        create_slots()
        self.user, self.organization = create_borrower()
        self.projector = ItemFactory(
            name="Projector", quantity=3, daily_rate=Decimal("5.00")
        )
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

    def _form(self):
        return {
            "pickup_date": self.monday.isoformat(),
            "return_date": self.thursday.isoformat(),
            "organization": self.organization.pk,
            f"quantity_{self.projector.pk}": "2",
        }


class TestLoanRequestWhilePaused(PauseTestCase):
    def _refusal(self, **overrides) -> ValidationError:
        with pytest.raises(ValidationError) as error:
            services.build_loan_request(**self._request(**overrides))
        return error.value

    def test_borrower_is_refused_with_the_message(self):
        LendingPauseFactory(message=MESSAGE)

        refusal = self._refusal()

        assert refusal.code == "paused"
        assert refusal.messages == [MESSAGE]

    def test_manager_is_refused(self):
        LendingPauseFactory()

        refusal = self._refusal(
            user=create_manager(), organization=OrganizationFactory()
        )

        assert refusal.code == "paused"

    def test_visitor_is_told_about_the_pause_and_not_to_log_in(self):
        LendingPauseFactory()

        assert self._refusal(user=AnonymousUser()).code == "paused"

    def test_pause_that_is_not_active_changes_nothing(self):
        LendingPauseFactory(is_active=False)

        loan_request = services.build_loan_request(**self._request())

        assert len(loan_request.lines) == 1

    def test_no_loan_is_created(self):
        LendingPauseFactory()

        with pytest.raises(ValidationError) as error:
            services.create_loan(**self._request())

        assert error.value.code == "paused"
        assert not Loan.objects.exists()

    def test_existing_loan_can_still_be_cancelled(self):
        loan = LoanFactory(organization=self.organization, user=self.user)
        LoanLineFactory(loan=loan, item=self.projector)
        LendingPauseFactory()

        services.cancel_loan(user=self.user, slug=loan.slug)

        loan.refresh_from_db()
        assert loan.status == Loan.Status.CANCELLED


class TestBorrowPageWhilePaused(PauseTestCase):
    def _quantity_input(self, content: str) -> str:
        return _tag(content, f'name="quantity_{self.projector.pk}"')

    def test_notice_with_the_message_heads_the_items(self):
        LendingPauseFactory(message=MESSAGE)

        response = self.client.get(BORROW_URL)

        content = response.content.decode()
        assert response.status_code == HTTPStatus.OK
        assert MESSAGE in content
        assert content.index('id="lending-pause-notice"') < content.index(
            'id="items-list"'
        )

    def test_items_are_still_listed_with_their_stock(self):
        LendingPauseFactory()

        content = self.client.get(BORROW_URL).content.decode()

        assert "Projector" in content
        assert "3 / 3" in content

    def test_quantities_and_the_way_on_are_disabled(self):
        LendingPauseFactory()
        self.client.force_login(self.user)

        content = self.client.get(BORROW_URL).content.decode()

        assert "disabled" in self._quantity_input(content)
        assert "disabled" in _tag(content, 'id="continue-to-preview"')

    def test_item_list_for_chosen_dates_is_disabled_too(self):
        LendingPauseFactory()

        response = self.client.get(
            BORROW_URL,
            {"pickup_date": self.monday, "return_date": self.thursday},
            headers=HTMX,
        )

        content = response.content.decode()
        assert "<html" not in content
        assert "disabled" in self._quantity_input(content)

    def test_messages_of_all_active_pauses_are_shown(self):
        LendingPauseFactory(message="Inventory")
        LendingPauseFactory(message="Shelves are being rebuilt")
        LendingPauseFactory(message="Long ago", is_active=False)

        content = self.client.get(BORROW_URL).content.decode()

        assert "Inventory" in content
        assert "Shelves are being rebuilt" in content
        assert "Long ago" not in content

    def test_nothing_changes_without_an_active_pause(self):
        LendingPauseFactory(message=MESSAGE, is_active=False)
        self.client.force_login(self.user)

        content = self.client.get(BORROW_URL).content.decode()

        assert "lending-pause-notice" not in content
        assert MESSAGE not in content
        assert "disabled" not in self._quantity_input(content)
        assert "disabled" not in _tag(content, 'id="continue-to-preview"')


class TestBorrowingWhilePaused(PauseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def _refused_on_the_borrow_page(self, response):
        self.assertRedirects(response, BORROW_URL)
        assert MESSAGE in response.content.decode()
        assert "loan_request" not in self.client.session
        assert not Loan.objects.exists()

    def test_request_is_refused_with_the_message(self):
        LendingPauseFactory(message=MESSAGE)

        response = self.client.post(PREVIEW_URL, self._form(), headers=HTMX)

        content = response.content.decode()
        assert response.status_code == HTTPStatus.OK
        assert "item-booking-restriction-modal" in content
        assert "Lending is paused" in content
        assert MESSAGE in content
        assert "loan_request" not in self.client.session

    def test_manager_is_refused(self):
        LendingPauseFactory(message=MESSAGE)
        self.client.force_login(create_manager())

        response = self.client.post(PREVIEW_URL, self._form(), headers=HTMX)

        assert MESSAGE in response.content.decode()
        assert "loan_request" not in self.client.session

    def test_preview_of_a_request_made_before_the_pause_is_refused(self):
        self.client.post(PREVIEW_URL, self._form())
        LendingPauseFactory(message=MESSAGE)

        response = self.client.get(PREVIEW_URL, follow=True)

        self._refused_on_the_borrow_page(response)

    def test_confirming_a_preview_opened_before_the_pause_is_refused(self):
        self.client.post(PREVIEW_URL, self._form())
        assert self.client.get(PREVIEW_URL).status_code == HTTPStatus.OK
        LendingPauseFactory(message=MESSAGE)

        response = self.client.post(PREVIEW_URL, {"confirm": "1"}, follow=True)

        self._refused_on_the_borrow_page(response)


class TestLendingPauseAdmin(TestCase):
    def setUp(self):
        self.client.force_login(UserFactory(is_staff=True, is_superuser=True))
        self.url = reverse("admin:lending_lendingpause_changelist")

    def test_pauses_are_listed_with_their_message(self):
        LendingPauseFactory(message=MESSAGE)

        response = self.client.get(self.url)

        assert response.status_code == HTTPStatus.OK
        assert MESSAGE in response.content.decode()

    def test_pauses_can_be_filtered_by_whether_they_are_active(self):
        active = LendingPauseFactory()
        LendingPauseFactory(is_active=False)

        response = self.client.get(self.url, {"is_active__exact": "1"})

        assert list(response.context["cl"].result_list) == [active]
