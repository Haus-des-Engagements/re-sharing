"""
Tests for the logo of an organization: upload, resizing, removal and where
it is shown.
"""

from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from re_sharing.organizations.forms import OrganizationForm
from re_sharing.organizations.models import LOGO_MAX_UPLOAD_SIZE
from re_sharing.organizations.models import BookingPermission
from re_sharing.organizations.models import Organization
from re_sharing.organizations.services import update_organization
from re_sharing.organizations.tests.factories import BookingPermissionFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.users.tests.factories import UserFactory
from re_sharing.utils.tests.helpers import image_file
from re_sharing.utils.tests.helpers import readable_pdf_file

LOGO_MAX_EDGE = 512


def organization_form_data(organization: Organization) -> dict:
    return {
        "name": organization.name,
        "description": organization.description,
        "street_and_housenb": organization.street_and_housenb,
        "zip_code": organization.zip_code,
        "city": organization.city,
        "legal_form": organization.legal_form,
        "email": organization.email,
        "phone": organization.phone,
        "area_of_activity": organization.area_of_activity,
        "values_approval": True,
        "usage_agreement_date": date(2026, 1, 1),
    }


class TestOrganizationLogoModel(TestCase):
    def test_organization_has_no_logo_by_default(self):
        organization = OrganizationFactory()

        assert not organization.logo

    def test_uploaded_logo_is_stored_scaled_down_as_webp(self):
        organization = OrganizationFactory()

        organization.logo = image_file(size=(2000, 1000))
        organization.save()

        organization.refresh_from_db()
        assert organization.logo.name.startswith("organization_logos/")
        assert organization.logo.name.endswith(".webp")
        with Image.open(organization.logo) as image:
            assert image.format == "WEBP"
            assert image.size == (LOGO_MAX_EDGE, LOGO_MAX_EDGE // 2)

    def test_file_name_of_the_upload_is_not_kept(self):
        organization = OrganizationFactory()

        organization.logo = image_file(name="secret-draft.png")
        organization.save()

        assert "secret-draft" not in organization.logo.name

    def test_stored_logo_is_not_processed_again(self):
        organization = OrganizationFactory()
        organization.logo = image_file(size=(2000, 1000))
        organization.save()
        name = organization.logo.name

        organization = Organization.objects.get(pk=organization.pk)
        organization.city = "Elsewhere"
        organization.save()

        assert organization.logo.name == name

    def test_logo_over_the_upload_limit_is_refused(self):
        organization = OrganizationFactory()
        logo = image_file()
        logo.size = LOGO_MAX_UPLOAD_SIZE + 1
        organization.logo = logo

        with pytest.raises(ValidationError) as raised:
            organization.full_clean()

        assert "logo" in raised.value.message_dict

    def test_logo_of_another_file_type_is_refused(self):
        organization = OrganizationFactory()
        organization.logo = image_file(name="logo.svg")

        with pytest.raises(ValidationError) as raised:
            organization.full_clean()

        assert "logo" in raised.value.message_dict

    def test_deleting_the_organization_deletes_the_logo_file(self):
        organization = OrganizationFactory()
        organization.logo = image_file()
        organization.save()
        name = organization.logo.name

        with self.captureOnCommitCallbacks(execute=True):
            organization.delete()

        assert not default_storage.exists(name)


class TestOrganizationLogoForm(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.organization = OrganizationFactory()
        BookingPermissionFactory(
            user=self.user,
            organization=self.organization,
            role=BookingPermission.Role.ADMIN,
            status=BookingPermission.Status.CONFIRMED,
        )

    def form(self, data=None, **files):
        return OrganizationForm(
            data={**organization_form_data(self.organization), **(data or {})},
            files={"usage_agreement": readable_pdf_file(), **files},
            instance=self.organization,
            user=self.user,
        )

    def test_logo_is_optional(self):
        form = self.form()

        assert form.is_valid(), form.errors

    def test_logo_is_saved_with_the_organization(self):
        form = self.form(logo=image_file(size=(1200, 1200)))
        assert form.is_valid(), form.errors

        organization = update_organization(self.user, form, self.organization)

        with Image.open(organization.logo) as image:
            assert image.size == (LOGO_MAX_EDGE, LOGO_MAX_EDGE)

    def test_file_that_is_no_image_is_refused(self):
        form = self.form(logo=readable_pdf_file(name="logo.png"))

        assert not form.is_valid()
        assert "logo" in form.errors

    def test_replacing_the_logo_deletes_the_old_file(self):
        self.organization.logo = image_file()
        self.organization.save()
        old_name = self.organization.logo.name
        form = self.form(logo=image_file(size=(60, 60)))
        assert form.is_valid(), form.errors

        with self.captureOnCommitCallbacks(execute=True):
            organization = update_organization(self.user, form, self.organization)

        assert organization.logo.name != old_name
        assert default_storage.exists(organization.logo.name)
        assert not default_storage.exists(old_name)

    def test_removing_the_logo_deletes_the_file(self):
        self.organization.logo = image_file()
        self.organization.save()
        old_name = self.organization.logo.name
        form = self.form(data={"logo-clear": "on"})
        assert form.is_valid(), form.errors

        with self.captureOnCommitCallbacks(execute=True):
            organization = update_organization(self.user, form, self.organization)

        organization.refresh_from_db()
        assert not organization.logo
        assert not default_storage.exists(old_name)

    def test_saving_without_touching_the_logo_keeps_the_file(self):
        self.organization.logo = image_file()
        self.organization.save()
        name = self.organization.logo.name
        form = self.form()
        assert form.is_valid(), form.errors

        with self.captureOnCommitCallbacks(execute=True):
            organization = update_organization(self.user, form, self.organization)

        assert organization.logo.name == name
        assert default_storage.exists(name)


class TestOrganizationLogoInPublicApi(TestCase):
    def setUp(self):
        self.url = reverse("api-list-organizations")
        self.organization = OrganizationFactory(
            status=Organization.Status.CONFIRMED, is_public=True
        )

    def test_logo_is_null_without_a_logo(self):
        data = self.client.get(self.url).json()

        assert data["organizations"][0]["logo"] is None

    def test_logo_is_the_address_of_the_stored_file(self):
        self.organization.logo = image_file()
        self.organization.save()

        data = self.client.get(self.url).json()

        assert data["organizations"][0]["logo"] == self.organization.logo.url
        assert data["organizations"][0]["logo"].startswith("http")


class TestOrganizationLogoOnOrganizationPage(TestCase):
    def test_public_card_shows_the_logo(self):
        organization = OrganizationFactory(is_public=True)
        organization.logo = image_file()
        organization.save()

        response = self.client.get(
            reverse("organizations:show-organization", args=[organization.slug])
        )

        self.assertContains(response, organization.logo.url)
