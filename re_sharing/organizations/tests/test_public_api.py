"""
Tests for the public organization data: which organizations and groups are
public, and the JSON endpoint that publishes them.
"""

from datetime import datetime
from http import HTTPStatus

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from re_sharing.organizations.models import Organization
from re_sharing.organizations.selectors import get_public_api_organization_groups
from re_sharing.organizations.selectors import get_public_organization_groups
from re_sharing.organizations.selectors import get_public_organizations
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.organizations.tests.factories import OrganizationGroupFactory


class TestOrganizationGroupIsPublic(TestCase):
    def test_group_is_not_public_by_default(self):
        group = OrganizationGroupFactory()

        assert group.is_public is False

    def test_group_is_not_excluded_from_the_public_api_by_default(self):
        group = OrganizationGroupFactory()

        assert group.exclude_from_public_api is False


class TestGetPublicOrganizationGroups(TestCase):
    def test_returns_only_public_groups_ordered_by_name(self):
        members = OrganizationGroupFactory(name="Members", is_public=True)
        co_workers = OrganizationGroupFactory(name="Co-Workers", is_public=True)
        OrganizationGroupFactory(name="Internal", is_public=False)

        assert list(get_public_organization_groups()) == [co_workers, members]


class TestGetPublicApiOrganizationGroups(TestCase):
    def test_leaves_out_public_groups_excluded_from_the_api(self):
        members = OrganizationGroupFactory(name="Members", is_public=True)
        OrganizationGroupFactory(
            name="Tenants", is_public=True, exclude_from_public_api=True
        )
        OrganizationGroupFactory(name="Internal", is_public=False)

        assert list(get_public_api_organization_groups()) == [members]


class TestGetPublicOrganizations(TestCase):
    def test_returns_confirmed_public_organizations_ordered_by_name(self):
        beta = OrganizationFactory(
            name="beta", status=Organization.Status.CONFIRMED, is_public=True
        )
        alpha = OrganizationFactory(
            name="Alpha", status=Organization.Status.CONFIRMED, is_public=True
        )

        assert list(get_public_organizations()) == [alpha, beta]

    def test_excludes_organizations_that_are_not_public(self):
        OrganizationFactory(status=Organization.Status.CONFIRMED, is_public=False)

        assert list(get_public_organizations()) == []

    def test_excludes_organizations_that_are_not_confirmed(self):
        for status in (
            Organization.Status.PENDING,
            Organization.Status.REJECTED,
            Organization.Status.DEACTIVATED,
        ):
            OrganizationFactory(status=status, is_public=True)

        assert list(get_public_organizations()) == []

    def test_excludes_organizations_of_a_group_excluded_from_the_api(self):
        excluded_group = OrganizationGroupFactory(exclude_from_public_api=True)
        other_group = OrganizationGroupFactory()
        listed = OrganizationFactory(
            name="Listed", status=Organization.Status.CONFIRMED, is_public=True
        )
        listed.organization_groups.set([other_group])
        only_excluded = OrganizationFactory(
            name="Only excluded", status=Organization.Status.CONFIRMED, is_public=True
        )
        only_excluded.organization_groups.set([excluded_group])
        also_excluded = OrganizationFactory(
            name="Also excluded", status=Organization.Status.CONFIRMED, is_public=True
        )
        also_excluded.organization_groups.set([other_group, excluded_group])

        assert list(get_public_organizations()) == [listed]

    def test_public_groups_holds_only_the_public_groups(self):
        organization = OrganizationFactory(
            status=Organization.Status.CONFIRMED, is_public=True
        )
        members = OrganizationGroupFactory(name="Members", is_public=True)
        co_workers = OrganizationGroupFactory(name="Co-Workers", is_public=True)
        internal = OrganizationGroupFactory(name="Internal", is_public=False)
        organization.organization_groups.set([members, co_workers, internal])

        result = get_public_organizations().get()

        assert result.public_groups == [co_workers, members]


class TestPublicOrganizationsApiView(TestCase):
    def setUp(self):
        self.url = reverse("api-list-organizations")
        self.members = OrganizationGroupFactory(name="Members", is_public=True)
        self.internal = OrganizationGroupFactory(name="Internal", is_public=False)
        self.organization = OrganizationFactory(
            name="Garden Club",
            description="We grow vegetables.",
            city="Springfield",
            website="https://garden.example",
            area_of_activity=Organization.ActivityArea.SCHOOL_NURSERY,
            status=Organization.Status.CONFIRMED,
            is_public=True,
        )
        self.organization.organization_groups.set([self.members, self.internal])

    def test_url(self):
        assert self.url == "/api/v1/organizations/"

    def test_is_available_without_login(self):
        response = self.client.get(self.url)

        assert response.status_code == HTTPStatus.OK
        assert response["Content-Type"] == "application/json"

    def test_envelope(self):
        data = self.client.get(self.url).json()

        assert data["version"] == 1
        assert data["count"] == 1
        assert len(data["organizations"]) == 1
        assert datetime.fromisoformat(data["generated_at"]).tzinfo is not None

    def test_organization_fields(self):
        data = self.client.get(self.url).json()

        assert data["organizations"] == [
            {
                "id": self.organization.id,
                "slug": self.organization.slug,
                "name": "Garden Club",
                "description": "We grow vegetables.",
                "city": "Springfield",
                "area": ["school-nursery"],
                "groups": [self.members.slug],
                "website": "https://garden.example",
                "profile_url": (
                    f"http://testserver/organizations/{self.organization.slug}/"
                ),
                "logo": None,
                "updated_at": timezone.localtime(self.organization.updated).isoformat(),
            }
        ]

    def test_updated_at_is_in_the_project_time_zone(self):
        data = self.client.get(self.url).json()

        updated_at = datetime.fromisoformat(data["organizations"][0]["updated_at"])
        assert updated_at == self.organization.updated
        # Europe/Berlin is one or two hours ahead of UTC, never at UTC.
        assert updated_at.utcoffset().total_seconds() > 0

    def test_website_is_null_when_empty(self):
        self.organization.website = ""
        self.organization.save()

        data = self.client.get(self.url).json()

        assert data["organizations"][0]["website"] is None

    def test_does_not_expose_internal_fields(self):
        content = self.client.get(self.url).content.decode()

        for value in (
            self.organization.email,
            self.organization.phone,
            self.organization.street_and_housenb,
            self.internal.slug,
            self.internal.name,
        ):
            assert value not in content

    def test_lists_only_confirmed_public_organizations(self):
        OrganizationFactory(status=Organization.Status.CONFIRMED, is_public=False)
        OrganizationFactory(status=Organization.Status.PENDING, is_public=True)

        data = self.client.get(self.url).json()

        assert data["count"] == 1
        assert [o["slug"] for o in data["organizations"]] == [self.organization.slug]

    def test_areas_list_every_area_of_activity(self):
        data = self.client.get(self.url).json()

        assert len(data["areas"]) == len(Organization.ActivityArea)
        assert {
            "slug": "school-nursery",
            "name": str(Organization.ActivityArea.SCHOOL_NURSERY.label),
        } in data["areas"]

    def test_groups_list_only_public_groups(self):
        data = self.client.get(self.url).json()

        assert data["groups"] == [{"slug": self.members.slug, "name": "Members"}]

    def test_leaves_out_organizations_of_a_group_excluded_from_the_api(self):
        tenants = OrganizationGroupFactory(
            name="Tenants", is_public=True, exclude_from_public_api=True
        )
        tenant = OrganizationFactory(
            status=Organization.Status.CONFIRMED, is_public=True
        )
        tenant.organization_groups.set([self.members, tenants])

        data = self.client.get(self.url).json()

        assert data["count"] == 1
        assert [o["slug"] for o in data["organizations"]] == [self.organization.slug]
        assert data["groups"] == [{"slug": self.members.slug, "name": "Members"}]

    def test_allows_cross_origin_requests(self):
        response = self.client.get(self.url)

        assert response["Access-Control-Allow-Origin"] == "*"

    def test_rejects_other_methods_than_get(self):
        response = self.client.post(self.url)

        assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED

    def test_number_of_queries_does_not_grow_with_organizations(self):
        for _ in range(3):
            organization = OrganizationFactory(
                status=Organization.Status.CONFIRMED, is_public=True
            )
            organization.organization_groups.set([self.members])

        # organizations, their public groups, the list of public groups and
        # the savepoint of the request's transaction
        with self.assertNumQueries(5):
            self.client.get(self.url)
