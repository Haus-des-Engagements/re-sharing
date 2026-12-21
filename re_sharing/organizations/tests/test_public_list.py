"""
Tests for the public list of organizations: the cards and their filters.
"""

import re
from http import HTTPStatus

from django.test import TestCase
from django.urls import reverse

from re_sharing.organizations.models import Organization
from re_sharing.organizations.selectors import get_listed_organization_cities
from re_sharing.organizations.selectors import get_listed_organizations
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.organizations.tests.factories import OrganizationGroupFactory
from re_sharing.users.tests.factories import UserFactory
from re_sharing.utils.tests.helpers import image_file

Area = Organization.ActivityArea
CONFIRMED = Organization.Status.CONFIRMED


class TestActivityAreaSlug(TestCase):
    def test_slug_comes_from_the_name_of_the_member(self):
        assert Area.SCHOOL_NURSERY.slug == "school-nursery"

    def test_from_slug_finds_the_area(self):
        assert Area.from_slug("school-nursery") == Area.SCHOOL_NURSERY

    def test_from_slug_is_none_for_an_unknown_slug(self):
        assert Area.from_slug("unknown") is None
        assert Area.from_slug("") is None


class TestGetListedOrganizations(TestCase):
    def setUp(self):
        self.members = OrganizationGroupFactory(name="Members", is_public=True)
        self.co_workers = OrganizationGroupFactory(name="Co-Workers", is_public=True)
        self.garden = OrganizationFactory(
            name="Garden Club",
            city="Springfield",
            area_of_activity=Area.SOCIAL,
            status=CONFIRMED,
        )
        self.garden.organization_groups.set([self.members, self.co_workers])
        self.choir = OrganizationFactory(
            name="City Choir",
            city="Shelbyville",
            area_of_activity=Area.CULTURE_MUSIC,
            status=CONFIRMED,
        )
        self.choir.organization_groups.set([self.members])

    def test_lists_public_organizations_by_name(self):
        OrganizationFactory(name="Hidden", status=CONFIRMED, is_public=False)

        assert list(get_listed_organizations()) == [self.choir, self.garden]

    def test_lists_only_confirmed_organizations(self):
        for status in (
            Organization.Status.PENDING,
            Organization.Status.REJECTED,
            Organization.Status.DEACTIVATED,
        ):
            OrganizationFactory(status=status, is_public=True)

        assert list(get_listed_organizations()) == [self.choir, self.garden]

    def test_filters_by_part_of_the_name_without_regard_to_case(self):
        assert list(get_listed_organizations(name="gArDen")) == [self.garden]

    def test_filters_by_area(self):
        assert list(get_listed_organizations(area=Area.CULTURE_MUSIC)) == [self.choir]

    def test_filters_by_city_without_regard_to_case(self):
        assert list(get_listed_organizations(city="springfield")) == [self.garden]

    def test_filters_by_group(self):
        result = get_listed_organizations(groups=[self.co_workers])

        assert list(result) == [self.garden]

    def test_several_groups_narrow_the_list(self):
        result = get_listed_organizations(groups=[self.members, self.co_workers])

        assert list(result) == [self.garden]

    def test_filters_combine(self):
        result = get_listed_organizations(
            name="c", area=Area.SOCIAL, city="Springfield", groups=[self.members]
        )

        assert list(result) == [self.garden]

    def test_public_groups_are_loaded(self):
        result = get_listed_organizations(name="Choir").get()

        assert result.public_groups == [self.members]


class TestGetListedOrganizationCities(TestCase):
    def test_cities_of_public_organizations_once_each_in_order(self):
        OrganizationFactory(city="Springfield", status=CONFIRMED)
        OrganizationFactory(city="springfield", status=CONFIRMED)
        OrganizationFactory(city="Capital City", status=CONFIRMED)
        OrganizationFactory(city="Hidden Town", status=CONFIRMED, is_public=False)
        OrganizationFactory(city="Pending Town", status=Organization.Status.PENDING)

        assert get_listed_organization_cities() == ["Capital City", "Springfield"]


class TestListOrganizationsView(TestCase):
    def setUp(self):
        self.url = reverse("organizations:list-organizations")
        self.members = OrganizationGroupFactory(name="Members", is_public=True)
        self.internal = OrganizationGroupFactory(name="Internal", is_public=False)
        self.garden = OrganizationFactory(
            name="Garden Club",
            description="We grow vegetables.",
            city="Springfield",
            website="https://garden.example",
            area_of_activity=Area.SOCIAL,
            status=CONFIRMED,
        )
        self.garden.organization_groups.set([self.members, self.internal])
        self.choir = OrganizationFactory(
            name="City Choir",
            description="We sing.",
            city="Shelbyville",
            website="",
            area_of_activity=Area.CULTURE_MUSIC,
            status=CONFIRMED,
        )

    def get(self, **params):
        return self.client.get(self.url, params)

    def listed(self, **params):
        return list(self.get(**params).context["organizations"])

    def test_page_lists_the_public_organizations(self):
        OrganizationFactory(name="Hidden", status=CONFIRMED, is_public=False)

        response = self.get()

        assert response.status_code == HTTPStatus.OK
        self.assertTemplateUsed(response, "organizations/list_organizations.html")
        assert list(response.context["organizations"]) == [self.choir, self.garden]
        self.assertNotContains(response, "Hidden")

    def test_page_does_not_list_organizations_that_are_not_confirmed(self):
        OrganizationFactory(name="Waiting", status=Organization.Status.PENDING)
        OrganizationFactory(name="Turned down", status=Organization.Status.REJECTED)

        response = self.get()

        assert list(response.context["organizations"]) == [self.choir, self.garden]
        self.assertNotContains(response, "Waiting")
        self.assertNotContains(response, "Turned down")

    def test_card_shows_the_public_information(self):
        response = self.get()

        for text in (
            "Garden Club",
            "We grow vegetables.",
            "Springfield",
            "https://garden.example",
            str(Area.SOCIAL.label),
            "Members",
        ):
            self.assertContains(response, text)

    def test_card_shows_neither_contact_data_nor_internal_groups(self):
        response = self.get()

        for text in (self.garden.email, self.garden.phone, "Internal"):
            self.assertNotContains(response, text)

    def test_card_shows_the_logo(self):
        self.garden.logo = image_file()
        self.garden.save()

        response = self.get()

        self.assertContains(response, self.garden.logo.url)

    def test_visitor_gets_no_link_to_a_page_of_the_organization(self):
        response = self.get()

        self.assertNotContains(response, self.garden.get_absolute_url())

    def test_logged_in_user_gets_the_link_to_the_organization_page(self):
        self.client.force_login(UserFactory())

        response = self.get()

        self.assertContains(response, self.garden.get_absolute_url())

    def test_number_of_organizations_is_shown(self):
        response = self.get()

        assert response.context["organizations"].count() == 2  # noqa: PLR2004
        self.assertContains(response, 'id="organization-count"')

    def test_filter_by_name(self):
        assert self.listed(name="choir") == [self.choir]

    def test_filter_by_area(self):
        assert self.listed(area="social") == [self.garden]

    def test_unknown_area_does_not_filter(self):
        assert self.listed(area="nonsense") == [self.choir, self.garden]

    def test_filter_by_city(self):
        assert self.listed(city="shelbyville") == [self.choir]

    def test_filter_by_group(self):
        assert self.listed(group=self.members.slug) == [self.garden]

    def test_group_that_is_not_public_does_not_filter(self):
        assert self.listed(group=self.internal.slug) == [self.choir, self.garden]

    def test_lists_organizations_of_a_group_excluded_from_the_api(self):
        tenants = OrganizationGroupFactory(
            name="Tenants", is_public=True, exclude_from_public_api=True
        )
        self.choir.organization_groups.set([tenants])

        response = self.get()

        assert self.choir in response.context["organizations"]
        self.assertContains(response, "Tenants")

    def test_no_match_shows_a_message(self):
        response = self.get(name="nothing like this")

        assert list(response.context["organizations"]) == []
        self.assertContains(response, 'id="no-organizations"')

    def test_filter_options(self):
        context = self.get().context

        assert context["cities"] == ["Shelbyville", "Springfield"]
        assert list(context["groups"]) == [self.members]
        assert list(context["areas"]) == list(Area)

    def test_chosen_filters_stay_selected(self):
        response = self.get(
            name="Garden", area="social", city="springfield", group=self.members.slug
        )

        content = response.content.decode()
        for pattern in (
            r'name="name"[^>]*value="Garden"',
            r'<option value="social"\s+selected>',
            r'<option value="Springfield"\s+selected>',
            rf'value="{self.members.slug}"\s+checked',
        ):
            assert re.search(pattern, content), pattern

    def test_filters_that_are_not_chosen_are_not_selected(self):
        content = self.get().content.decode()

        assert not re.search(r"<option[^>]*\sselected>", content)
        assert not re.search(r'type="checkbox"[^>]*\schecked', content)

    def test_hx_request_returns_only_the_list(self):
        response = self.client.get(
            self.url, {"name": "choir"}, headers={"hx-request": "true"}
        )

        self.assertContains(response, "City Choir")
        self.assertNotContains(response, "Garden Club")
        self.assertNotContains(response, "<html")

    def test_number_of_queries_does_not_grow_with_organizations(self):
        for _ in range(3):
            OrganizationFactory(status=CONFIRMED).organization_groups.set(
                [self.members]
            )

        # public groups, organizations, their public groups and the savepoint
        # of the request's transaction
        with self.assertNumQueries(5):
            self.client.get(self.url, headers={"hx-request": "true"})
