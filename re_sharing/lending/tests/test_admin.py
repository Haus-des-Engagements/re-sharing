from http import HTTPStatus

from django.test import TestCase
from django.urls import reverse

from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import ItemImageFactory
from re_sharing.lending.tests.factories import LendingClosureFactory
from re_sharing.lending.tests.factories import LendingTimeSlotFactory
from re_sharing.lending.tests.factories import LoanCommentFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.organizations.tests.factories import OrganizationGroupFactory
from re_sharing.users.tests.factories import UserFactory


class LendingAdminTest(TestCase):
    def setUp(self):
        self.client.force_login(UserFactory(is_staff=True, is_superuser=True))

    def _list(self, model, **query):
        return self.client.get(reverse(f"admin:lending_{model}_changelist"), query)

    def test_items_are_listed_and_searched_by_name(self):
        ItemFactory(name="Projector")
        ItemFactory(name="Screen")

        response = self._list("item", q="Projector")

        assert response.status_code == HTTPStatus.OK
        assert "Projector" in response.content.decode()
        assert "Screen" not in response.content.decode()

    def test_item_page_shows_its_images(self):
        image = ItemImageFactory(description="From the front")

        response = self.client.get(
            reverse("admin:lending_item_change", args=[image.item.pk])
        )

        assert response.status_code == HTTPStatus.OK
        assert "From the front" in response.content.decode()

    def test_loans_are_listed_and_searched_by_organization(self):
        LoanFactory(organization=OrganizationFactory(name="Garden Club"))
        LoanFactory(organization=OrganizationFactory(name="Choir"))

        response = self._list("loan", q="Garden")

        assert response.status_code == HTTPStatus.OK
        assert "Garden Club" in response.content.decode()
        assert "Choir" not in response.content.decode()

    def test_loan_page_shows_its_lines(self):
        line = LoanLineFactory(item=ItemFactory(name="Projector"))

        response = self.client.get(
            reverse("admin:lending_loan_change", args=[line.loan.pk])
        )

        assert response.status_code == HTTPStatus.OK
        assert "Projector" in response.content.decode()

    def test_loan_page_shows_its_comments(self):
        comment = LoanCommentFactory(text="Returned a day late")

        response = self.client.get(
            reverse("admin:lending_loan_change", args=[comment.loan.pk])
        )

        assert response.status_code == HTTPStatus.OK
        assert "Returned a day late" in response.content.decode()

    def test_time_slots_and_closures_are_listed(self):
        LendingTimeSlotFactory()
        LendingClosureFactory(message="Summer break")

        slots = self._list("lendingtimeslot")
        closures = self._list("lendingclosure")

        assert slots.status_code == HTTPStatus.OK
        assert closures.status_code == HTTPStatus.OK
        assert "Summer break" in closures.content.decode()


class OrganizationGroupAdminTest(TestCase):
    def setUp(self):
        self.client.force_login(UserFactory(is_staff=True, is_superuser=True))
        self.url = reverse("admin:organizations_organizationgroup_changelist")

    def test_groups_can_be_filtered_by_whether_they_may_borrow(self):
        borrowers = OrganizationGroupFactory(can_borrow_equipment=True)
        OrganizationGroupFactory()

        response = self.client.get(self.url, {"can_borrow_equipment__exact": "1"})

        assert response.status_code == HTTPStatus.OK
        assert list(response.context["cl"].result_list) == [borrowers]

    def test_the_mark_can_be_set_on_the_group(self):
        group = OrganizationGroupFactory()

        response = self.client.get(
            reverse("admin:organizations_organizationgroup_change", args=[group.pk])
        )

        assert 'name="can_borrow_equipment"' in response.content.decode()
