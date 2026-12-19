from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.test import override_settings
from django.utils import timezone

from re_sharing.agreements.forms import ManagerMandateForm
from re_sharing.agreements.forms import MandateForm
from re_sharing.agreements.forms import SignDocumentForm
from re_sharing.agreements.forms import UploadSignedDocumentForm
from re_sharing.agreements.models import Agreement
from re_sharing.agreements.services import AgreementError
from re_sharing.agreements.services import create_mandate
from re_sharing.agreements.services import generate_collection_reference
from re_sharing.agreements.services import generate_mandate_reference
from re_sharing.agreements.services import manager_create_mandate
from re_sharing.agreements.services import revoke_mandate
from re_sharing.agreements.services import sign_mandate
from re_sharing.agreements.services import upload_signed_mandate
from re_sharing.agreements.tests.factories import VALID_IBAN
from re_sharing.agreements.tests.factories import AgreementFactory
from re_sharing.agreements.tests.factories import CollectionFactory
from re_sharing.agreements.tests.factories import SepaMandateFactory
from re_sharing.agreements.tests.factories import pdf_file
from re_sharing.agreements.tests.helpers import make_admin
from re_sharing.agreements.tests.helpers import make_booker
from re_sharing.agreements.tests.helpers import make_manager
from re_sharing.agreements.tests.helpers import make_pending_booker
from re_sharing.agreements.tests.helpers import signing_data
from re_sharing.organizations.tests.factories import OrganizationGroupFactory


def _signed_mandate_form(**posted):
    """The mandate form of a member: bank data and the signature."""
    data = {
        "account_holder": "Example e.V.",
        "iban": VALID_IBAN,
        **signing_data(),
        **posted,
    }
    form = MandateForm(data=data, signing_for="Example e.V.")
    assert form.is_valid(), form.errors
    return form


def _mandate_form(with_pdf=False, reference=""):  # noqa: FBT002
    """The mandate form of a manager: bank data, with or without a scan and
    an entered reference."""
    data = {
        "account_holder": "Example e.V.",
        "iban": VALID_IBAN,
        "reference": reference,
    }
    files = {}
    if with_pdf:
        data["signed_on"] = "2027-02-01"
        files["signed_document"] = pdf_file()
    form = ManagerMandateForm(data=data, files=files)
    assert form.is_valid(), form.errors
    return form


@override_settings(SEPA_MANDATE_PREFIX="RS", SEPA_MANDATE_REFERENCE_PREFIX="RS-VM")
class ReferenceTest(TestCase):
    def test_first_mandate_reference(self):
        assert generate_mandate_reference() == "RS-VM-001"

    def test_continues_after_highest_number(self):
        SepaMandateFactory(reference="RS-VM-007")
        SepaMandateFactory(reference="RS-VM-008", revoked_on=date(2027, 1, 1))

        assert generate_mandate_reference() == "RS-VM-009"

    def test_ignores_other_formats(self):
        SepaMandateFactory(reference="RS-000042-1")
        SepaMandateFactory(reference="RS-VM-12a")
        SepaMandateFactory(reference="RS-VMX-050")

        assert generate_mandate_reference() == "RS-VM-001"

    def test_grows_beyond_three_digits(self):
        SepaMandateFactory(reference="RS-VM-999")

        assert generate_mandate_reference() == "RS-VM-1000"

    def test_create_retries_when_the_number_is_taken(self):
        agreement = AgreementFactory()
        SepaMandateFactory(reference="RS-VM-001")
        with patch(
            "re_sharing.agreements.services.generate_mandate_reference",
            side_effect=["RS-VM-001", "RS-VM-002"],
        ):
            mandate = manager_create_mandate(make_manager(), agreement, _mandate_form())

        mandate.refresh_from_db()
        assert mandate.reference == "RS-VM-002"

    def test_manager_enters_the_reference(self):
        mandate = manager_create_mandate(
            make_manager(), AgreementFactory(), _mandate_form(reference="OLD-0042")
        )

        mandate.refresh_from_db()
        assert mandate.reference == "OLD-0042"

    def test_entered_reference_is_not_replaced_by_a_generated_one(self):
        with patch(
            "re_sharing.agreements.services.generate_mandate_reference"
        ) as generate:
            manager_create_mandate(
                make_manager(), AgreementFactory(), _mandate_form(reference="OLD-0042")
            )

        generate.assert_not_called()

    def test_numbering_continues_after_an_entered_reference(self):
        manager_create_mandate(
            make_manager(), AgreementFactory(), _mandate_form(reference="RS-VM-050")
        )

        mandate = manager_create_mandate(
            make_manager(), AgreementFactory(), _mandate_form()
        )

        assert mandate.reference == "RS-VM-051"

    def test_entered_reference_taken_in_the_meantime_is_refused(self):
        agreement = AgreementFactory()
        form = _mandate_form(reference="OLD-0042")
        SepaMandateFactory(reference="OLD-0042")

        with pytest.raises(AgreementError, match="already exists"):
            manager_create_mandate(make_manager(), agreement, form)

        assert not agreement.mandates_of_agreement.exists()

    def test_member_cannot_choose_the_reference(self):
        agreement = AgreementFactory()
        form = _signed_mandate_form(reference="OLD-0042")

        mandate = create_mandate(make_admin(agreement.organization), agreement, form)

        assert "reference" not in form.fields
        assert mandate.reference == "RS-VM-001"

    def test_collection_reference(self):
        collection = CollectionFactory()

        assert generate_collection_reference(collection) == (
            f"RS-C-{collection.id:06d}"
        )


class CreateMandateTest(TestCase):
    def setUp(self):
        self.agreement = AgreementFactory()
        self.admin = make_admin(self.agreement.organization)

    def test_admin_signs_mandate(self):
        mandate = create_mandate(self.admin, self.agreement, _signed_mandate_form())

        assert mandate.reference == f"{settings.SEPA_MANDATE_REFERENCE_PREFIX}-001"
        assert mandate.iban == VALID_IBAN
        assert mandate.is_active
        assert mandate.signed_on == timezone.localdate()

    def test_booker_signs_mandate(self):
        booker = make_booker(self.agreement.organization)

        mandate = create_mandate(booker, self.agreement, _signed_mandate_form())

        assert mandate.agreement == self.agreement
        assert mandate.is_active

    def test_member_cannot_enter_a_paper_mandate(self):
        for form in [_mandate_form(), _mandate_form(with_pdf=True)]:
            with pytest.raises(PermissionDenied):
                manager_create_mandate(self.admin, self.agreement, form)

        assert not self.agreement.mandates_of_agreement.exists()

    def test_unsigned_form_refused(self):
        signed = _signed_mandate_form()
        unsigned = SimpleNamespace(cleaned_data=signed.cleaned_data, signature=None)

        with pytest.raises(AgreementError, match="Sign the mandate"):
            create_mandate(self.admin, self.agreement, unsigned)

        assert not self.agreement.mandates_of_agreement.exists()

    def test_manager_saves_mandate_without_pdf(self):
        mandate = manager_create_mandate(
            make_manager(), self.agreement, _mandate_form()
        )

        assert mandate.iban == VALID_IBAN
        assert not mandate.is_active

    def test_manager_saves_mandate_with_pdf(self):
        mandate = manager_create_mandate(
            make_manager(), self.agreement, _mandate_form(with_pdf=True)
        )

        assert mandate.is_active
        assert mandate.signed_on == date(2027, 2, 1)

    def test_manager_out_of_scope_denied(self):
        manager = make_manager(OrganizationGroupFactory())

        with pytest.raises(PermissionDenied):
            manager_create_mandate(manager, self.agreement, _mandate_form())

    def test_manager_cannot_sign_for_the_organization(self):
        with pytest.raises(PermissionDenied):
            create_mandate(make_manager(), self.agreement, _signed_mandate_form())

        assert not self.agreement.mandates_of_agreement.exists()

    def test_second_open_mandate_refused(self):
        create_mandate(self.admin, self.agreement, _signed_mandate_form())

        with pytest.raises(AgreementError, match="revoke"):
            create_mandate(self.admin, self.agreement, _signed_mandate_form())

    def test_pending_member_denied(self):
        member = make_pending_booker(self.agreement.organization)

        with pytest.raises(PermissionDenied):
            create_mandate(member, self.agreement, _signed_mandate_form())

    def test_manager_in_scope_allowed(self):
        manager = make_manager(self.agreement.kind.organization_group)

        assert manager_create_mandate(manager, self.agreement, _mandate_form())

    def test_ended_agreement_refused(self):
        self.agreement.status = Agreement.Status.ENDED
        self.agreement.save()

        with pytest.raises(AgreementError):
            create_mandate(self.admin, self.agreement, _signed_mandate_form())
        with pytest.raises(AgreementError):
            manager_create_mandate(make_manager(), self.agreement, _mandate_form())


class UploadAndRevokeMandateTest(TestCase):
    def setUp(self):
        self.mandate = SepaMandateFactory(signed_document=None, signed_on=None)
        self.admin = make_admin(self.mandate.agreement.organization)

    def _upload_form(self):
        form = UploadSignedDocumentForm(
            data={"signed_on": "2027-02-03"}, files={"signed_document": pdf_file()}
        )
        assert form.is_valid()
        return form

    def _signature(self):
        form = SignDocumentForm(data=signing_data(), signing_for="Example e.V.")
        assert form.is_valid(), form.errors
        return form.signature

    def test_member_signs(self):
        sign_mandate(self.admin, self.mandate, self._signature(), "Example City")

        self.mandate.refresh_from_db()
        assert self.mandate.is_active
        assert self.mandate.signed_on == timezone.localdate()

    def test_upload_by_a_member_denied(self):
        with pytest.raises(PermissionDenied):
            upload_signed_mandate(self.admin, self.mandate, self._upload_form())

        self.mandate.refresh_from_db()
        assert not self.mandate.is_active

    def test_manager_upload_makes_mandate_active(self):
        upload_signed_mandate(make_manager(), self.mandate, self._upload_form())

        self.mandate.refresh_from_db()
        assert self.mandate.is_active
        assert self.mandate.signed_on == date(2027, 2, 3)

    def test_manager_cannot_sign_for_the_organization(self):
        with pytest.raises(PermissionDenied):
            sign_mandate(
                make_manager(), self.mandate, self._signature(), "Example City"
            )

    def test_denied_for_foreign_users(self):
        other = make_admin(AgreementFactory().organization)

        with pytest.raises(PermissionDenied):
            sign_mandate(other, self.mandate, self._signature(), "Example City")
        with pytest.raises(PermissionDenied):
            upload_signed_mandate(other, self.mandate, self._upload_form())

    def test_revoked_mandate_refused(self):
        self.mandate.revoked_on = date(2027, 1, 1)
        self.mandate.save()

        with pytest.raises(AgreementError):
            sign_mandate(self.admin, self.mandate, self._signature(), "Example City")
        with pytest.raises(AgreementError):
            upload_signed_mandate(make_manager(), self.mandate, self._upload_form())

    def test_manager_revokes(self):
        manager = make_manager()

        revoke_mandate(manager, self.mandate, date(2027, 4, 1))

        self.mandate.refresh_from_db()
        assert self.mandate.revoked_on == date(2027, 4, 1)

    def test_revoke_twice_refused(self):
        manager = make_manager()
        revoke_mandate(manager, self.mandate, date(2027, 4, 1))

        with pytest.raises(AgreementError):
            revoke_mandate(manager, self.mandate, date(2027, 4, 2))

    def test_admin_cannot_revoke(self):
        with pytest.raises(PermissionDenied):
            revoke_mandate(self.admin, self.mandate, date(2027, 4, 1))

    def test_manager_out_of_scope_cannot_revoke(self):
        manager = make_manager(OrganizationGroupFactory())

        with pytest.raises(PermissionDenied):
            revoke_mandate(manager, self.mandate, date(2027, 4, 1))
