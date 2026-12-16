"""Lending in the navigation, the old addresses, and the switch that turns it off."""

from http import HTTPStatus

from django.test import TestCase
from django.test import override_settings
from django.urls import reverse

from re_sharing.lending import urls
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.providers.tests.factories import ManagerFactory
from re_sharing.users.tests.factories import UserFactory

ANY_PAGE = reverse("about")
BORROW_URL = reverse("lending:create-loan")
MANAGER_LINKS = [
    reverse("lending:manager-list-loans"),
    reverse("lending:manager-list-items"),
]


class TestNavigation(TestCase):
    def _page_of_a_manager(self):
        self.client.force_login(ManagerFactory().user)
        return self.client.get(ANY_PAGE)

    def test_visitor_finds_the_borrow_page(self):
        response = self.client.get(ANY_PAGE)

        self.assertContains(response, f'href="{BORROW_URL}"')
        for link in MANAGER_LINKS:
            self.assertNotContains(response, f'href="{link}"')

    def test_manager_finds_loans_and_items(self):
        response = self._page_of_a_manager()

        for link in MANAGER_LINKS:
            self.assertContains(response, f'href="{link}"')

    @override_settings(LENDING_ENABLED=False)
    def test_no_lending_links_when_lending_is_off(self):
        response = self._page_of_a_manager()

        assert response.status_code == HTTPStatus.OK
        self.assertNotContains(response, "/lending/")


class TestOldAddresses(TestCase):
    def _assert_moved(self, old, new):
        response = self.client.get(old)

        assert response.status_code == HTTPStatus.MOVED_PERMANENTLY
        assert response.url == new

    def test_borrow_page_and_preview(self):
        self._assert_moved("/bookings/items/", BORROW_URL)
        self._assert_moved("/bookings/items/preview/", reverse("lending:preview-loan"))

    def test_booking_group_leads_to_the_loan_with_its_slug(self):
        loan = LoanFactory()

        self._assert_moved(f"/bookings/items/{loan.slug}/", loan.get_absolute_url())

    def test_manager_pages(self):
        loan = LoanFactory()

        self._assert_moved(
            "/bookings/manager/items/?status=all&show_past_bookings=on",
            reverse("lending:manager-list-loans") + "?status=all&show_past_bookings=on",
        )
        self._assert_moved(
            f"/bookings/manager/items/{loan.slug}/",
            reverse("lending:manager-show-loan", args=[loan.slug]),
        )

    def test_old_address_shows_the_loan_to_its_borrower(self):
        loan = LoanFactory()
        self.client.force_login(loan.user)

        response = self.client.get(f"/bookings/items/{loan.slug}/", follow=True)

        assert response.status_code == HTTPStatus.OK
        assert response.context["loan"] == loan


def _lending_urls():
    """An address for every route of the lending app."""
    samples = {"slug": "anything", "line_id": 1, "image_id": 1}
    for pattern in urls.urlpatterns:
        arguments = {name: samples[name] for name in pattern.pattern.converters}
        yield reverse(f"lending:{pattern.name}", kwargs=arguments)


@override_settings(LENDING_ENABLED=False)
class TestLendingSwitchedOff(TestCase):
    def _assert_not_found_everywhere(self):
        addresses = list(_lending_urls())
        assert len(addresses) == len(urls.urlpatterns) > 0
        for address in addresses:
            for response in (self.client.get(address), self.client.post(address)):
                assert response.status_code == HTTPStatus.NOT_FOUND, address

    def test_every_page_is_not_found_for_visitors(self):
        self._assert_not_found_everywhere()

    def test_old_addresses_are_not_found(self):
        loan = LoanFactory()
        for address in (
            "/bookings/items/",
            "/bookings/items/preview/",
            f"/bookings/items/{loan.slug}/",
            "/bookings/manager/items/",
            f"/bookings/manager/items/{loan.slug}/",
        ):
            response = self.client.get(address)
            assert response.status_code == HTTPStatus.NOT_FOUND, address

    def test_every_page_is_not_found_for_managers_and_staff(self):
        user = ManagerFactory(user=UserFactory(is_staff=True, is_superuser=True)).user
        self.client.force_login(user)

        self._assert_not_found_everywhere()
