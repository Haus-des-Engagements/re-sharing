"""Signing online: contracts, SEPA mandates and the countersignature."""

from datetime import date
from http import HTTPStatus
from io import BytesIO
from unittest.mock import patch

import pytest
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.test import override_settings
from django.urls import reverse
from django.utils import formats
from django.utils import timezone
from pypdf import PdfReader

from re_sharing.agreements.forms import ApplicationForm
from re_sharing.agreements.forms import DecisionForm
from re_sharing.agreements.forms import ManagerAgreementEditForm
from re_sharing.agreements.forms import ManagerAgreementForm
from re_sharing.agreements.forms import ManagerMandateForm
from re_sharing.agreements.forms import MandateForm
from re_sharing.agreements.forms import SignDocumentForm
from re_sharing.agreements.forms import UploadSignedDocumentForm
from re_sharing.agreements.models import Agreement
from re_sharing.agreements.models import SepaMandate
from re_sharing.agreements.services import AgreementError
from re_sharing.agreements.services import approve_agreement
from re_sharing.agreements.services import create_agreement
from re_sharing.agreements.services import create_mandate
from re_sharing.agreements.services import manager_create_mandate
from re_sharing.agreements.services import reject_agreement
from re_sharing.agreements.services import sign_contract
from re_sharing.agreements.services import sign_mandate
from re_sharing.agreements.services import upload_signed_contract
from re_sharing.agreements.services import upload_signed_mandate
from re_sharing.agreements.tests.factories import VALID_IBAN
from re_sharing.agreements.tests.factories import AgreementFactory
from re_sharing.agreements.tests.factories import MembershipKindFactory
from re_sharing.agreements.tests.factories import SepaMandateFactory
from re_sharing.agreements.tests.factories import pdf_file
from re_sharing.agreements.tests.helpers import PLACE
from re_sharing.agreements.tests.helpers import make_admin
from re_sharing.agreements.tests.helpers import make_booker
from re_sharing.agreements.tests.helpers import make_manager
from re_sharing.agreements.tests.helpers import signing_data
from re_sharing.organizations.models import Organization
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.organizations.tests.factories import OrganizationGroupFactory
from re_sharing.providers.tests.factories import ManagerFactory
from re_sharing.utils.signing import Signature
from re_sharing.utils.tests.helpers import readable_pdf_file

CREDITOR = {
    "SEPA_CREDITOR_NAME": "Example Creditor e.V.",
    "SEPA_CREDITOR_ADDRESS": "Example Street 1, 12345 Example City",
    "SEPA_CREDITOR_ID": "DE98ZZZ09999999999",
}
APPLICATION = {
    "start_date": "2027-10-10",
    "amount": "80",
    "contact_person_function": "Board",
}
BANK_DATA = {"account_holder": "Example e.V.", "iban": VALID_IBAN}
CONTRACT_TEXT = "<p>The parties agree on the terms.</p>"


def _kind(**kwargs):
    return MembershipKindFactory(
        name="Membership", contract_text=CONTRACT_TEXT, **kwargs
    )


def _stored(file_field) -> PdfReader:
    with file_field.open("rb") as stored:
        return PdfReader(BytesIO(stored.read()))


def _last_page(file_field) -> str:
    return _stored(file_field).pages[-1].extract_text()


def _valid(form):
    assert form.is_valid(), form.errors
    return form


def _signed_application(kind, organization):
    data = {**APPLICATION, **signing_data()}
    return _valid(ApplicationForm(data=data, kind=kind, signing_for=organization.name))


def _signature(name="Ada Example") -> Signature:
    """What a member's signing form hands to the services."""
    return _valid(
        SignDocumentForm(data=signing_data(name), signing_for="Example")
    ).signature


def _upload_form(file=None):
    """The form with which a manager uploads a scan."""
    return _valid(
        UploadSignedDocumentForm(
            data={"signed_on": "2027-02-01"},
            files={"signed_document": file or pdf_file()},
        )
    )


def _signed_mandate_data(**data) -> dict:
    """What a member posts to add a mandate: bank data, place and signature."""
    return {**BANK_DATA, **signing_data(), **data}


def _mandate_form(organization, **data):
    """The mandate form of a member: bank data and the signature."""
    return _valid(
        MandateForm(
            data={**_signed_mandate_data(), **data},
            signing_for=organization.name,
        )
    )


def _manager_mandate_form(file=None):
    """The mandate form of a manager: bank data, with or without a scan."""
    if file is None:
        return _valid(ManagerMandateForm(data=BANK_DATA))
    return _valid(
        ManagerMandateForm(
            data={**BANK_DATA, "signed_on": "2027-02-01"},
            files={"signed_document": file},
        )
    )


# =============================================================================
# Forms
# =============================================================================


class SigningFormsTest(TestCase):
    def setUp(self):
        self.kind = _kind()

    def test_application_form_ends_with_the_signature(self):
        form = ApplicationForm(kind=self.kind, signing_for="Example Organization")

        assert list(form.fields)[-2:] == ["signature_name", "signature_image"]
        assert list(form.fields)[-3] == "signing_place"
        description = form.fields["signature_image"].widget.description
        assert "Example Organization" in description

    def test_manager_forms_offer_no_signature(self):
        agreement = AgreementFactory(kind=self.kind)
        forms = [
            ManagerAgreementForm(kind=self.kind),
            ManagerAgreementEditForm(agreement=agreement),
            ManagerMandateForm(),
            UploadSignedDocumentForm(),
        ]

        for form in forms:
            assert "signature_name" not in form.fields
            assert "signature_image" not in form.fields

    def test_member_forms_offer_no_upload(self):
        forms = [
            ApplicationForm(kind=self.kind, signing_for="Example"),
            MandateForm(signing_for="Example"),
            SignDocumentForm(signing_for="Example"),
        ]

        for form in forms:
            assert "signed_document" not in form.fields
            assert "signed_on" not in form.fields

    def test_sign_form_requires_name_and_drawing(self):
        form = SignDocumentForm(data={}, signing_for="Example")

        assert not form.is_valid()
        assert form.errors["signature_name"] == ["Type your name to sign."]
        assert form.errors["signature_image"] == ["Draw your signature."]

    def test_sign_form_ignores_a_posted_file(self):
        form = SignDocumentForm(
            data={"signed_on": "2027-02-01", **signing_data()},
            files={"signed_document": pdf_file()},
            signing_for="Example",
        )

        assert form.is_valid(), form.errors
        assert form.signature is not None
        assert "signed_document" not in form.cleaned_data

    def test_mandate_form_requires_the_signature(self):
        form = MandateForm(data=BANK_DATA, signing_for="Example")

        assert not form.is_valid()
        assert form.errors["signature_image"] == ["Draw your signature."]

    def test_member_forms_ask_for_the_place_of_signing(self):
        forms = [
            ApplicationForm(kind=self.kind, signing_for="Example"),
            MandateForm(signing_for="Example"),
            SignDocumentForm(signing_for="Example"),
        ]
        without_place = SignDocumentForm(
            data=signing_data(place=""), signing_for="Example"
        )

        for form in forms:
            assert list(form.fields)[-3:] == [
                "signing_place",
                "signature_name",
                "signature_image",
            ]
        assert set(without_place.errors) == {"signing_place"}

    def test_manager_forms_do_not_ask_for_the_place(self):
        forms = [
            ManagerAgreementForm(kind=self.kind),
            ManagerMandateForm(),
            UploadSignedDocumentForm(),
            DecisionForm(signing_for="Example"),
        ]

        for form in forms:
            assert "signing_place" not in form.fields

    def test_manager_mandate_form_takes_the_scan_or_none(self):
        without = ManagerMandateForm(data={**BANK_DATA, **signing_data()})
        with_scan = _manager_mandate_form(pdf_file())
        without_date = ManagerMandateForm(
            data=BANK_DATA, files={"signed_document": pdf_file()}
        )

        assert without.is_valid(), without.errors
        assert with_scan.cleaned_data["signed_on"] == date(2027, 2, 1)
        assert "signed_on" in without_date.errors

    def test_upload_form_requires_the_scan(self):
        form = UploadSignedDocumentForm(data={})

        assert not form.is_valid()
        assert form.errors["signed_document"] == ["Upload the signed PDF."]

    def test_decision_form_takes_a_signature_only_when_countersigning(self):
        assert "signature_image" not in DecisionForm().fields
        assert "signature_image" in DecisionForm(signing_for="Example").fields


# =============================================================================
# Contracts
# =============================================================================


class SignContractTest(TestCase):
    def setUp(self):
        self.kind = _kind()
        self.organization = OrganizationFactory(
            name="Example Organization", status=Organization.Status.CONFIRMED
        )
        self.member = make_booker(self.organization)

    def _agreement(self, **kwargs):
        return AgreementFactory(
            kind=self.kind, organization=self.organization, **kwargs
        )

    def test_signed_with_the_application(self):
        form = _signed_application(self.kind, self.organization)

        agreement = create_agreement(self.member, self.organization, self.kind, form)

        agreement.refresh_from_db()
        assert agreement.has_complete_signed_document
        assert agreement.signed_on == timezone.localdate()
        assert agreement.signing_place == PLACE
        contract = _stored(agreement.signed_document)
        expected_pages = 2
        assert len(contract.pages) == expected_pages
        first = contract.pages[0].extract_text()
        for expected in (
            "80,00",
            "Example Organization",
            self.member.get_full_name(),
            "The parties agree on the terms.",
        ):
            assert expected in first
        page = contract.pages[-1].extract_text()
        for expected in (
            "Membership",
            "Example Organization",
            "Ada Example",
            "Board",
            self.member.email,
            PLACE,
        ):
            assert expected in page

    def test_application_without_signature_is_not_valid(self):
        form = ApplicationForm(
            data=APPLICATION, kind=self.kind, signing_for=self.organization.name
        )

        assert not form.is_valid()
        assert form.signature is None

    def test_signed_later(self):
        agreement = self._agreement()

        sign_contract(self.member, agreement, _signature(), PLACE)

        agreement.refresh_from_db()
        assert agreement.signed_on == timezone.localdate()
        assert agreement.signing_place == PLACE
        page = _last_page(agreement.signed_document)
        assert "Ada Example" in page
        assert PLACE in page

    def test_signing_again_replaces_the_stored_contract(self):
        agreement = self._agreement()
        sign_contract(self.member, agreement, _signature(), PLACE)
        before = agreement.signed_document.name

        sign_contract(self.member, agreement, _signature("Grace Example"), PLACE)

        agreement.refresh_from_db()
        assert agreement.signed_document.name != before
        contract = _stored(agreement.signed_document)
        expected_pages = 2
        assert len(contract.pages) == expected_pages
        assert "Grace Example" in contract.pages[-1].extract_text()

    def test_manager_upload_replaces_a_contract_signed_online(self):
        agreement = self._agreement()
        sign_contract(self.member, agreement, _signature(), PLACE)

        upload_signed_contract(
            make_manager(), agreement, _upload_form(readable_pdf_file(pages=3))
        )

        agreement.refresh_from_db()
        assert agreement.signed_on == date(2027, 2, 1)
        assert agreement.signing_place == ""
        expected_pages = 3
        assert len(_stored(agreement.signed_document).pages) == expected_pages

    def test_member_who_is_manager_signs_and_uploads(self):
        ManagerFactory(user=self.member)
        signed = self._agreement()
        uploaded = AgreementFactory(organization=self.organization)

        sign_contract(self.member, signed, _signature(), PLACE)
        upload_signed_contract(self.member, uploaded, _upload_form())

        assert "Ada Example" in _last_page(signed.signed_document)
        assert uploaded.signed_on == date(2027, 2, 1)

    def test_manager_cannot_sign_for_the_organization(self):
        agreement = self._agreement()

        with pytest.raises(PermissionDenied):
            sign_contract(make_manager(), agreement, _signature(), PLACE)

        assert not agreement.signed_document

    def test_member_cannot_upload(self):
        agreement = self._agreement()

        with pytest.raises(PermissionDenied):
            upload_signed_contract(self.member, agreement, _upload_form())

        assert not agreement.signed_document

    def test_active_agreement_cannot_be_signed(self):
        agreement = self._agreement(status=Agreement.Status.ACTIVE)

        with pytest.raises(AgreementError, match="changed by a manager"):
            sign_contract(self.member, agreement, _signature(), PLACE)

        assert not agreement.signed_document

    def test_closed_agreement_cannot_be_signed(self):
        agreement = self._agreement(status=Agreement.Status.ENDED)

        with pytest.raises(AgreementError, match="closed agreement"):
            sign_contract(self.member, agreement, _signature(), PLACE)

    def test_kind_without_contract_text_is_signed_on_its_data(self):
        kind = MembershipKindFactory(contract_text="")
        agreement = AgreementFactory(kind=kind, organization=self.organization)

        sign_contract(self.member, agreement, _signature(), PLACE)

        agreement.refresh_from_db()
        contract = _stored(agreement.signed_document)
        expected_pages = 2
        assert len(contract.pages) == expected_pages
        assert "Example Organization" in contract.pages[0].extract_text()


class SignContractViewTest(TestCase):
    def setUp(self):
        self.kind = _kind()
        self.organization = OrganizationFactory(status=Organization.Status.CONFIRMED)
        self.member = make_admin(self.organization)
        self.client.force_login(self.member)

    def _agreement(self, **kwargs):
        return AgreementFactory(
            kind=self.kind, organization=self.organization, **kwargs
        )

    def _sign_url(self, agreement):
        return reverse("agreements:sign-contract", kwargs={"agreement": agreement.uuid})

    def _upload_url(self, agreement):
        return reverse(
            "agreements:manager-upload-contract", kwargs={"agreement": agreement.uuid}
        )

    def _page(self, agreement):
        return self.client.get(agreement.get_absolute_url()).content.decode()

    def test_application_page_shows_the_pad(self):
        url = reverse(
            "agreements:apply",
            kwargs={"organization": self.organization.slug, "kind": self.kind.slug},
        )

        content = self.client.get(url).content.decode()

        assert 'name="signature_image"' in content
        assert "signature_pad" in content

    def test_apply_and_sign(self):
        url = reverse(
            "agreements:apply",
            kwargs={"organization": self.organization.slug, "kind": self.kind.slug},
        )

        response = self.client.post(url, {**APPLICATION, **signing_data()}, follow=True)

        agreement = Agreement.objects.get()
        assert agreement.signed_on == timezone.localdate()
        assert "Ada Example" in _last_page(agreement.signed_document)
        assert "Your application was submitted." in response.content.decode()

    def test_member_signs_on_the_agreement_page_while_submitted(self):
        agreement = self._agreement()

        content = self._page(agreement)

        assert "Sign the contract" in content
        assert self._sign_url(agreement) in content
        assert 'name="signature_image"' in content
        assert 'name="signed_document"' not in content
        assert 'name="signed_on"' not in content
        assert self._upload_url(agreement) not in content

    def test_place_of_signing_is_suggested_and_required_for_the_contract(self):
        self.organization.city = "Example City"
        self.organization.save()
        agreement = self._agreement()

        content = self._page(agreement)
        self.client.post(self._sign_url(agreement), signing_data(place=""))

        assert 'name="signing_place"' in content
        assert 'value="Example City"' in content
        agreement.refresh_from_db()
        assert not agreement.signed_document

    def test_agreement_page_shows_where_the_contract_was_signed(self):
        agreement = self._agreement()

        self.client.post(self._sign_url(agreement), signing_data(place="Bonn"))

        agreement.refresh_from_db()
        assert agreement.signing_place == "Bonn"
        today = formats.date_format(timezone.localdate())
        assert f"({today}, Bonn)" in self._page(agreement)

    def test_contract_text_stands_above_the_pad(self):
        content = self._page(self._agreement())

        positions = [
            content.index("The parties agree on the terms."),
            content.index("may sign it on behalf of"),
            content.index("<canvas"),
        ]
        assert positions == sorted(positions)

    def test_open_form_while_the_contract_is_missing(self):
        content = self._page(self._agreement())

        assert '<div id="contract-form"' in content
        assert 'class="collapse"' not in content
        assert "Replace the contract" not in content

    def test_form_is_collapsed_once_a_contract_is_stored(self):
        content = self._page(self._agreement(with_signed_document=True))

        assert "Replace the contract" in content
        assert 'data-bs-target="#contract-form"' in content
        assert 'class="collapse"' in content
        assert "Signing again replaces the stored contract." in content
        assert "The parties agree on the terms." in content
        assert 'name="signature_image"' in content
        assert 'name="signed_document"' not in content

    def test_member_of_an_active_agreement_sees_no_contract_form(self):
        for stored in [False, True]:
            agreement = self._agreement(
                status=Agreement.Status.ACTIVE, with_signed_document=stored
            )

            content = self._page(agreement)

            assert 'id="contract-form"' not in content
            assert 'name="signature_image"' not in content
            assert 'name="signed_document"' not in content
            agreement.delete()

    def test_manager_uploads_among_the_manager_actions(self):
        agreement = self._agreement()
        self.client.force_login(make_manager())

        content = self._page(agreement)

        positions = [
            content.index(">Manage</h2>"),
            content.index("Upload signed contract"),
            content.index(self._upload_url(agreement)),
            content.index('name="signed_document"'),
            content.index('name="signed_on"'),
        ]
        assert positions == sorted(positions)
        assert 'name="signature_image"' not in content
        assert self._sign_url(agreement) not in content
        assert "The parties agree on the terms." not in content
        assert "An upload replaces the stored contract." not in content

    def test_manager_replaces_by_upload(self):
        agreement = self._agreement(
            status=Agreement.Status.ACTIVE, with_signed_document=True
        )
        self.client.force_login(make_manager())

        content = self._page(agreement)

        assert "An upload replaces the stored contract." in content
        assert self._upload_url(agreement) in content
        assert "Replace the contract" not in content

    def test_member_who_is_manager_gets_two_separate_forms(self):
        ManagerFactory(user=self.member)
        agreement = self._agreement()

        content = self._page(agreement)

        positions = [
            content.index(self._sign_url(agreement)),
            content.index("<canvas"),
            content.index(">Manage</h2>"),
            content.index(self._upload_url(agreement)),
            content.index('name="signed_document"'),
        ]
        assert positions == sorted(positions)
        assert "Sign or upload" not in content

    def test_no_download_of_an_unsigned_contract(self):
        agreement = self._agreement()
        pages = [self._page(agreement)]
        self.client.force_login(make_manager())
        pages.append(self._page(agreement))

        for content in pages:
            assert "prefilled" not in content
            assert "Not signed yet." in content

    def test_sign_later(self):
        agreement = self._agreement()

        response = self.client.post(
            self._sign_url(agreement), signing_data(), follow=True
        )

        agreement.refresh_from_db()
        assert agreement.signed_document
        assert agreement.signed_on == timezone.localdate()
        assert "The contract was signed." in response.content.decode()

    def test_sign_again(self):
        agreement = self._agreement(with_signed_document=True)
        before = agreement.signed_document.name

        self.client.post(self._sign_url(agreement), signing_data("Grace Example"))

        agreement.refresh_from_db()
        assert agreement.signed_document.name != before
        assert "Grace Example" in _last_page(agreement.signed_document)

    def test_unreadable_drawing_signs_nothing(self):
        agreement = self._agreement()

        response = self.client.post(
            self._sign_url(agreement),
            {"signature_name": "Ada Example", "signature_image": "data:,broken"},
            follow=True,
        )

        agreement.refresh_from_db()
        assert not agreement.signed_document
        assert "could not be read" in response.content.decode()

    def test_file_posted_to_the_sign_route_is_not_stored(self):
        agreement = self._agreement()

        response = self.client.post(
            self._sign_url(agreement),
            {"signed_on": "2027-02-01", "signed_document": pdf_file()},
            follow=True,
        )

        agreement.refresh_from_db()
        assert not agreement.signed_document
        assert agreement.signed_on is None
        assert "Draw your signature." in response.content.decode()

    def test_member_is_denied_the_upload_route(self):
        agreement = self._agreement()

        response = self.client.post(
            self._upload_url(agreement),
            {"signed_on": "2027-02-01", "signed_document": pdf_file()},
        )

        assert response.status_code == HTTPStatus.FORBIDDEN
        agreement.refresh_from_db()
        assert not agreement.signed_document

    def test_signature_posted_to_an_active_agreement_is_refused(self):
        agreement = self._agreement(status=Agreement.Status.ACTIVE)

        response = self.client.post(
            self._sign_url(agreement), signing_data(), follow=True
        )

        agreement.refresh_from_db()
        assert not agreement.signed_document
        assert "can only be changed by a manager" in response.content.decode()

    def test_manager_uploads(self):
        self.client.force_login(make_manager())
        for status in [Agreement.Status.SUBMITTED, Agreement.Status.ACTIVE]:
            agreement = self._agreement(status=status)

            response = self.client.post(
                self._upload_url(agreement),
                {"signed_on": "2027-02-01", "signed_document": pdf_file()},
                follow=True,
            )

            agreement.refresh_from_db()
            assert agreement.signed_on == date(2027, 2, 1)
            assert "The signed contract was uploaded." in response.content.decode()
            agreement.delete()

    def test_manager_upload_without_a_file(self):
        agreement = self._agreement()
        self.client.force_login(make_manager())

        response = self.client.post(
            self._upload_url(agreement), signing_data(), follow=True
        )

        agreement.refresh_from_db()
        assert not agreement.signed_document
        assert "Upload the signed PDF." in response.content.decode()

    def test_manager_is_denied_signing_for_the_organization(self):
        agreement = self._agreement()
        self.client.force_login(make_manager())

        response = self.client.post(self._sign_url(agreement), signing_data())

        assert response.status_code == HTTPStatus.FORBIDDEN
        agreement.refresh_from_db()
        assert not agreement.signed_document

    def test_manager_out_of_scope_is_denied_the_upload(self):
        agreement = self._agreement()
        self.client.force_login(make_manager(OrganizationGroupFactory()))

        response = self.client.post(
            self._upload_url(agreement),
            {"signed_on": "2027-02-01", "signed_document": pdf_file()},
        )

        assert response.status_code == HTTPStatus.FORBIDDEN


# =============================================================================
# Mandates
# =============================================================================


@override_settings(
    SEPA_MANDATE_PREFIX="RS", SEPA_MANDATE_REFERENCE_PREFIX="RS-VM", **CREDITOR
)
class SignMandateTest(TestCase):
    def setUp(self):
        self.organization = OrganizationFactory(
            name="Example Organization", status=Organization.Status.CONFIRMED
        )
        self.agreement = AgreementFactory(
            organization=self.organization, contact_person_function="Treasurer"
        )
        self.member = make_admin(self.organization)

    def _unsigned_mandate(self):
        return SepaMandateFactory(
            agreement=self.agreement, signed_document=None, signed_on=None
        )

    def test_signed_when_saving(self):
        form = _mandate_form(self.organization)

        mandate = create_mandate(self.member, self.agreement, form)

        mandate.refresh_from_db()
        assert mandate.is_active
        assert mandate.signed_on == timezone.localdate()
        assert mandate.signing_place == PLACE
        document = _stored(mandate.signed_document)
        expected_pages = 2
        assert len(document.pages) == expected_pages
        first = document.pages[0].extract_text()
        assert mandate.reference in first
        assert "DE98ZZZ09999999999" in first
        assert "DE89 3704 0044 0532 0130 00" in first
        assert f"Example City, {timezone.localdate():%d.%m.%Y}" in first
        assert "Elektronisch unterzeichnet von Ada Example" in first
        last = document.pages[1].extract_text()
        for expected in (
            mandate.reference,
            "Example Organization",
            "Ada Example",
            "Treasurer",
            self.member.email,
        ):
            assert expected in last

    def test_signed_document_shows_the_reference_of_a_retry(self):
        SepaMandateFactory(reference="RS-VM-001")
        form = _mandate_form(self.organization)

        with patch(
            "re_sharing.agreements.services.generate_mandate_reference",
            side_effect=["RS-VM-001", "RS-VM-002"],
        ):
            mandate = create_mandate(self.member, self.agreement, form)

        mandate.refresh_from_db()
        assert mandate.reference == "RS-VM-002"
        document = _stored(mandate.signed_document)
        assert "RS-VM-002" in document.pages[0].extract_text()
        assert "RS-VM-002" in document.pages[1].extract_text()

    def test_manager_cannot_sign_for_the_organization(self):
        form = _mandate_form(self.organization)

        with pytest.raises(PermissionDenied):
            create_mandate(make_manager(), self.agreement, form)

        assert not SepaMandate.objects.exists()

    def test_member_cannot_enter_a_paper_mandate(self):
        for form in [_manager_mandate_form(), _manager_mandate_form(pdf_file())]:
            with pytest.raises(PermissionDenied):
                manager_create_mandate(self.member, self.agreement, form)

        assert not SepaMandate.objects.exists()

    def test_manager_adds_a_paper_mandate(self):
        mandate = manager_create_mandate(
            make_manager(), self.agreement, _manager_mandate_form(pdf_file())
        )

        assert mandate.is_active
        assert mandate.signed_on == date(2027, 2, 1)

    def test_manager_saves_bank_data_before_the_scan(self):
        mandate = manager_create_mandate(
            make_manager(), self.agreement, _manager_mandate_form()
        )

        assert not mandate.signed_document
        assert not mandate.is_active

    def test_member_who_is_manager_does_either(self):
        ManagerFactory(user=self.member)
        other = AgreementFactory(organization=self.organization)

        signed = create_mandate(
            self.member, self.agreement, _mandate_form(self.organization)
        )
        paper = manager_create_mandate(self.member, other, _manager_mandate_form())

        assert signed.is_active
        assert not paper.is_active

    def test_signed_later(self):
        mandate = self._unsigned_mandate()

        sign_mandate(self.member, mandate, _signature(), PLACE)

        mandate.refresh_from_db()
        assert mandate.is_active
        assert mandate.signed_on == timezone.localdate()
        assert mandate.signing_place == PLACE
        assert "Ada Example" in _last_page(mandate.signed_document)
        assert PLACE in _last_page(mandate.signed_document)
        first = _stored(mandate.signed_document).pages[0].extract_text()
        assert f"Example City, {timezone.localdate():%d.%m.%Y}" in first

    def test_member_cannot_upload_later(self):
        mandate = self._unsigned_mandate()

        with pytest.raises(PermissionDenied):
            upload_signed_mandate(self.member, mandate, _upload_form())

        mandate.refresh_from_db()
        assert not mandate.signed_document

    def test_manager_uploads_later(self):
        mandate = self._unsigned_mandate()

        upload_signed_mandate(make_manager(), mandate, _upload_form())

        mandate.refresh_from_db()
        assert mandate.is_active
        assert mandate.signed_on == date(2027, 2, 1)

    def test_upload_clears_the_place_of_an_online_signature(self):
        mandate = SepaMandateFactory(agreement=self.agreement, signing_place="Bonn")

        upload_signed_mandate(make_manager(), mandate, _upload_form())

        mandate.refresh_from_db()
        assert mandate.signing_place == ""

    def test_manager_cannot_sign_later(self):
        mandate = self._unsigned_mandate()

        with pytest.raises(PermissionDenied):
            sign_mandate(make_manager(), mandate, _signature(), PLACE)

        mandate.refresh_from_db()
        assert not mandate.signed_document


@override_settings(
    SEPA_MANDATE_PREFIX="RS", SEPA_MANDATE_REFERENCE_PREFIX="RS-VM", **CREDITOR
)
class SignMandateViewTest(TestCase):
    def setUp(self):
        self.agreement = AgreementFactory()
        self.member = make_admin(self.agreement.organization)
        self.client.force_login(self.member)
        self.create_url = reverse(
            "agreements:create-mandate", kwargs={"agreement": self.agreement.uuid}
        )
        self.manager_create_url = reverse(
            "agreements:manager-create-mandate",
            kwargs={"agreement": self.agreement.uuid},
        )
        self.scan = {"signed_on": "2027-02-01"}

    def _unsigned_mandate(self):
        return SepaMandateFactory(
            agreement=self.agreement, signed_document=None, signed_on=None
        )

    def _url(self, name, mandate):
        return reverse(f"agreements:{name}", kwargs={"mandate": mandate.uuid})

    # ---- adding a mandate: members

    def test_member_reads_the_mandate_then_enters_bank_data_and_signs(self):
        content = self.client.get(self.create_url).content.decode()

        positions = [
            content.index("DE98ZZZ09999999999"),
            content.index("mittels Lastschrift"),
            content.index("acht Wochen"),
            content.index('name="account_holder"'),
            content.index('name="signature_name"'),
            content.index("<canvas"),
        ]
        assert positions == sorted(positions)

    def test_member_is_offered_no_upload_and_no_download(self):
        content = self.client.get(self.create_url).content.decode()

        assert 'name="signed_document"' not in content
        assert 'name="signed_on"' not in content
        assert 'name="preview"' not in content
        assert "prefilled" not in content
        assert "multipart/form-data" not in content

    def test_agreement_page_links_the_member_to_the_signing_form(self):
        content = self.client.get(self.agreement.get_absolute_url()).content.decode()

        assert self.create_url in content
        assert self.manager_create_url not in content

    def test_save_and_sign(self):
        self.client.post(self.create_url, _signed_mandate_data(signing_place="Bonn"))

        mandate = SepaMandate.objects.get()
        assert mandate.is_active
        assert "Ada Example" in _last_page(mandate.signed_document)
        first = _stored(mandate.signed_document).pages[0].extract_text()
        assert f"Bonn, {timezone.localdate():%d.%m.%Y}" in first

    def test_place_of_signing_is_prefilled_with_the_organizations_city(self):
        organization = self.agreement.organization
        organization.city = "Example City"
        organization.save()

        content = self.client.get(self.create_url).content.decode()

        assert 'name="signing_place"' in content
        assert 'value="Example City"' in content
        assert content.index('name="iban"') < content.index('name="signing_place"')
        assert content.index('name="signing_place"') < content.index("<canvas")

    def test_member_without_place_creates_nothing(self):
        response = self.client.post(
            self.create_url, _signed_mandate_data(signing_place="")
        )

        assert not SepaMandate.objects.exists()
        assert "signing_place" in response.context["form"].errors

    def test_member_without_signature_creates_nothing(self):
        response = self.client.post(self.create_url, BANK_DATA)

        assert not SepaMandate.objects.exists()
        assert "Draw your signature." in response.content.decode()

    def test_file_posted_by_a_member_is_not_stored(self):
        self.client.post(
            self.create_url, {**BANK_DATA, **self.scan, "signed_document": pdf_file()}
        )
        assert not SepaMandate.objects.exists()

        self.client.post(
            self.create_url,
            _signed_mandate_data(signed_on="2020-01-01", signed_document=pdf_file()),
        )

        mandate = SepaMandate.objects.get()
        assert mandate.signed_on == timezone.localdate()
        assert "Ada Example" in _last_page(mandate.signed_document)

    def test_preview_posted_by_a_member_is_no_download(self):
        response = self.client.post(self.create_url, _signed_mandate_data(preview="1"))

        mandate = SepaMandate.objects.get()
        self.assertRedirects(response, mandate.get_absolute_url())
        assert mandate.is_active

    def test_invalid_iban_creates_nothing(self):
        response = self.client.post(self.create_url, _signed_mandate_data(iban="DE00"))

        assert not SepaMandate.objects.exists()
        assert "iban" in response.context["form"].errors

    def test_manager_who_is_no_member_is_denied_the_signing_form(self):
        self.client.force_login(make_manager())

        assert self.client.get(self.create_url).status_code == HTTPStatus.FORBIDDEN
        response = self.client.post(self.create_url, _signed_mandate_data())
        assert response.status_code == HTTPStatus.FORBIDDEN
        assert not SepaMandate.objects.exists()

    # ---- adding a mandate: managers

    def test_manager_enters_a_paper_mandate_on_a_form_of_its_own(self):
        self.client.force_login(make_manager())

        content = self.client.get(self.manager_create_url).content.decode()

        assert "Add paper mandate" in content
        assert 'name="signed_document"' in content
        assert 'name="signed_on"' in content
        assert 'name="preview"' in content
        assert 'name="signature_image"' not in content
        assert "mittels Lastschrift" not in content

    def test_agreement_page_links_the_manager_to_the_paper_form(self):
        self.client.force_login(make_manager())

        content = self.client.get(self.agreement.get_absolute_url()).content.decode()

        assert self.manager_create_url in content
        assert content.index(">Manage</h2>") < content.index(self.manager_create_url)
        assert self.create_url not in content

    def test_member_is_denied_the_paper_form(self):
        assert (
            self.client.get(self.manager_create_url).status_code == HTTPStatus.FORBIDDEN
        )
        response = self.client.post(
            self.manager_create_url,
            {**BANK_DATA, **self.scan, "signed_document": pdf_file()},
        )
        assert response.status_code == HTTPStatus.FORBIDDEN
        assert not SepaMandate.objects.exists()

    def test_manager_downloads_the_prefilled_mandate(self):
        self.client.force_login(make_manager())

        response = self.client.post(
            self.manager_create_url, {**BANK_DATA, "preview": "1"}
        )

        assert response["Content-Type"] == "application/pdf"
        assert not SepaMandate.objects.exists()

    def test_manager_saves_a_paper_mandate(self):
        self.client.force_login(make_manager())

        response = self.client.post(
            self.manager_create_url,
            {**BANK_DATA, **self.scan, "signed_document": pdf_file()},
        )

        mandate = SepaMandate.objects.get()
        self.assertRedirects(response, mandate.get_absolute_url())
        assert mandate.is_active

    def test_manager_saves_bank_data_before_the_scan(self):
        self.client.force_login(make_manager())

        self.client.post(self.manager_create_url, {**BANK_DATA, **signing_data()})

        mandate = SepaMandate.objects.get()
        assert not mandate.signed_document
        assert not mandate.is_active

    def test_paper_form_with_an_open_mandate_leads_to_it(self):
        mandate = self._unsigned_mandate()
        self.client.force_login(make_manager())

        self.assertRedirects(
            self.client.get(self.manager_create_url), mandate.get_absolute_url()
        )

    def test_paper_form_of_a_closed_agreement_shows_the_error(self):
        self.agreement.status = Agreement.Status.ENDED
        self.agreement.save()
        self.client.force_login(make_manager())

        for data in [BANK_DATA, {**BANK_DATA, "preview": "1"}]:
            response = self.client.post(self.manager_create_url, data)

            assert response["Content-Type"].startswith("text/html")
            assert response.context["form"].non_field_errors()
        assert not SepaMandate.objects.exists()

    # ---- the mandate page

    def test_mandate_page_of_a_member(self):
        mandate = self._unsigned_mandate()

        content = self.client.get(mandate.get_absolute_url()).content.decode()

        positions = [
            content.index("Sign the mandate"),
            content.index("mittels Lastschrift"),
            content.index(self._url("sign-mandate", mandate)),
            content.index("<canvas"),
        ]
        assert positions == sorted(positions)
        assert 'name="signed_document"' not in content
        assert self._url("manager-mandate-document", mandate) not in content
        assert self._url("manager-upload-mandate", mandate) not in content
        assert "Not signed yet." in content

    def test_mandate_page_of_a_manager(self):
        mandate = self._unsigned_mandate()
        self.client.force_login(make_manager())

        content = self.client.get(mandate.get_absolute_url()).content.decode()

        assert "Upload signed mandate" in content
        assert self._url("manager-mandate-document", mandate) in content
        assert self._url("manager-upload-mandate", mandate) in content
        assert 'name="signed_document"' in content
        assert 'name="signature_image"' not in content
        assert self._url("sign-mandate", mandate) not in content
        assert "mittels Lastschrift" not in content

    def test_mandate_page_of_a_member_who_is_manager_has_two_forms(self):
        ManagerFactory(user=self.member)
        mandate = self._unsigned_mandate()

        content = self.client.get(mandate.get_absolute_url()).content.decode()

        positions = [
            content.index(self._url("sign-mandate", mandate)),
            content.index("<canvas"),
            content.index(self._url("manager-upload-mandate", mandate)),
            content.index('name="signed_document"'),
        ]
        assert positions == sorted(positions)
        assert "Sign or upload" not in content

    def test_signed_mandate_offers_neither_form(self):
        mandate = SepaMandateFactory(agreement=self.agreement)
        ManagerFactory(user=self.member)

        content = self.client.get(mandate.get_absolute_url()).content.decode()

        assert self._url("sign-mandate", mandate) not in content
        assert self._url("manager-upload-mandate", mandate) not in content

    def test_unsigned_mandate_document_is_a_managers(self):
        mandate = self._unsigned_mandate()
        url = self._url("manager-mandate-document", mandate)

        assert self.client.get(url).status_code == HTTPStatus.FORBIDDEN
        self.client.force_login(make_manager())
        assert self.client.get(url).status_code == HTTPStatus.OK

    def test_sign_later_from_the_mandate_page(self):
        mandate = self._unsigned_mandate()

        response = self.client.post(
            self._url("sign-mandate", mandate), signing_data(), follow=True
        )

        mandate.refresh_from_db()
        assert mandate.is_active
        assert "The mandate was signed." in response.content.decode()
        first = _stored(mandate.signed_document).pages[0].extract_text()
        assert f"Example City, {timezone.localdate():%d.%m.%Y}" in first

    def test_signing_later_needs_the_place(self):
        mandate = self._unsigned_mandate()

        self.client.post(self._url("sign-mandate", mandate), signing_data(place=""))

        mandate.refresh_from_db()
        assert not mandate.signed_document

    def test_mandate_page_shows_where_the_mandate_was_signed(self):
        mandate = self._unsigned_mandate()
        assert 'name="signing_place"' in (
            self.client.get(mandate.get_absolute_url()).content.decode()
        )

        self.client.post(self._url("sign-mandate", mandate), signing_data(place="Bonn"))

        mandate.refresh_from_db()
        assert mandate.signing_place == "Bonn"
        today = formats.date_format(timezone.localdate())
        content = self.client.get(mandate.get_absolute_url()).content.decode()
        assert f"({today}, Bonn)" in content

    def test_missing_name_signs_nothing(self):
        mandate = self._unsigned_mandate()
        data = signing_data()
        del data["signature_name"]

        response = self.client.post(
            self._url("sign-mandate", mandate), data, follow=True
        )

        mandate.refresh_from_db()
        assert not mandate.signed_document
        assert "Type your name to sign." in response.content.decode()

    def test_file_posted_to_the_sign_route_is_not_stored(self):
        mandate = self._unsigned_mandate()

        response = self.client.post(
            self._url("sign-mandate", mandate),
            {**self.scan, "signed_document": pdf_file()},
            follow=True,
        )

        mandate.refresh_from_db()
        assert not mandate.signed_document
        assert "Draw your signature." in response.content.decode()

    def test_member_is_denied_the_upload_route(self):
        mandate = self._unsigned_mandate()

        response = self.client.post(
            self._url("manager-upload-mandate", mandate),
            {**self.scan, "signed_document": pdf_file()},
        )

        assert response.status_code == HTTPStatus.FORBIDDEN
        mandate.refresh_from_db()
        assert not mandate.signed_document

    def test_manager_uploads_from_the_mandate_page(self):
        mandate = self._unsigned_mandate()
        self.client.force_login(make_manager())

        response = self.client.post(
            self._url("manager-upload-mandate", mandate),
            {**self.scan, "signed_document": pdf_file()},
            follow=True,
        )

        mandate.refresh_from_db()
        assert mandate.is_active
        assert "The signed mandate was uploaded." in response.content.decode()

    def test_manager_upload_without_a_file(self):
        mandate = self._unsigned_mandate()
        self.client.force_login(make_manager())

        response = self.client.post(
            self._url("manager-upload-mandate", mandate), self.scan, follow=True
        )

        mandate.refresh_from_db()
        assert not mandate.signed_document
        assert "Upload the signed PDF." in response.content.decode()

    def test_manager_out_of_scope_is_denied_the_manager_routes(self):
        mandate = self._unsigned_mandate()
        self.client.force_login(make_manager(OrganizationGroupFactory()))

        document = self.client.get(self._url("manager-mandate-document", mandate))
        upload = self.client.post(
            self._url("manager-upload-mandate", mandate),
            {**self.scan, "signed_document": pdf_file()},
        )

        assert document.status_code == HTTPStatus.FORBIDDEN
        assert upload.status_code == HTTPStatus.FORBIDDEN
        mandate.refresh_from_db()
        assert not mandate.signed_document

    def test_manager_upload_to_a_revoked_mandate_is_refused(self):
        mandate = SepaMandateFactory(
            agreement=self.agreement,
            signed_document=None,
            signed_on=None,
            revoked_on=date(2027, 1, 1),
        )
        self.client.force_login(make_manager())

        response = self.client.post(
            self._url("manager-upload-mandate", mandate),
            {**self.scan, "signed_document": pdf_file()},
            follow=True,
        )

        assert "revoked mandate" in response.content.decode()
        mandate.refresh_from_db()
        assert not mandate.signed_document

    def test_manager_is_denied_signing_for_the_organization(self):
        mandate = self._unsigned_mandate()
        self.client.force_login(make_manager())

        response = self.client.post(self._url("sign-mandate", mandate), signing_data())

        assert response.status_code == HTTPStatus.FORBIDDEN
        mandate.refresh_from_db()
        assert not mandate.signed_document


# =============================================================================
# Countersignature
# =============================================================================


def _countersignature(name="Maxi Director"):
    return _valid(
        DecisionForm(
            data={"decided_at": "2027-03-10", **signing_data(name)},
            signing_for="Example Creditor e.V.",
        )
    ).signature


@override_settings(PRE_NOTIFICATION_DAYS=14, **CREDITOR)
class CountersignOnApprovalTest(TestCase):
    def setUp(self):
        self.kind = _kind(requires_countersignature=True)
        self.agreement = AgreementFactory(kind=self.kind)
        self.agreement.signed_document = readable_pdf_file(pages=2)
        self.agreement.signed_on = date(2027, 3, 1)
        self.agreement.save()
        SepaMandateFactory(agreement=self.agreement)
        self.signatory = make_manager(self.kind.organization_group)
        self.signatory.manager.signatory_title = "Managing director"
        self.signatory.manager.save()
        self.decided_at = date(2027, 3, 10)

    def _approve(self, user=None, signature="default"):
        if signature == "default":
            signature = _countersignature()
        return approve_agreement(
            user or self.signatory, self.agreement, self.decided_at, signature
        )

    def _assert_untouched(self):
        self.agreement.refresh_from_db()
        assert self.agreement.status == Agreement.Status.SUBMITTED
        expected_pages = 2
        assert len(_stored(self.agreement.signed_document).pages) == expected_pages

    def test_approve_and_countersign_an_uploaded_contract(self):
        self._approve()

        self.agreement.refresh_from_db()
        assert self.agreement.status == Agreement.Status.ACTIVE
        assert self.agreement.decided_at == self.decided_at
        assert self.agreement.decided_by == self.signatory
        assert self.agreement.signed_on == date(2027, 3, 1)
        assert self.kind.organization_group in (
            self.agreement.organization.organization_groups.all()
        )
        contract = _stored(self.agreement.signed_document)
        expected_pages = 3
        assert len(contract.pages) == expected_pages
        assert "Source page 2" in contract.pages[1].extract_text()
        page = contract.pages[2].extract_text()
        for expected in (
            "Maxi Director",
            "Managing director",
            "Example Creditor e.V.",
            self.signatory.email,
        ):
            assert expected in page

    def test_contract_signed_online_gets_a_second_signature_page(self):
        organization = self.agreement.organization
        sign_contract(make_admin(organization), self.agreement, _signature(), PLACE)

        self._approve()

        contract = _stored(self.agreement.signed_document)
        expected_pages = 3
        assert len(contract.pages) == expected_pages
        assert "Ada Example" in contract.pages[1].extract_text()
        assert "Maxi Director" in contract.pages[2].extract_text()

    def test_manager_without_title_refused(self):
        manager = make_manager(self.kind.organization_group)

        with pytest.raises(AgreementError) as refused:
            self._approve(user=manager)

        assert "authorized signatory" in refused.value.message
        self._assert_untouched()

    def test_approval_without_signature_refused(self):
        with pytest.raises(AgreementError) as refused:
            self._approve(signature=None)

        assert "Sign the contract" in refused.value.message
        self._assert_untouched()

    def test_unreadable_upload_refused(self):
        self.agreement.signed_document = pdf_file()
        self.agreement.save()

        with pytest.raises(AgreementError) as refused:
            self._approve()

        assert "cannot be read" in refused.value.message
        self.agreement.refresh_from_db()
        assert self.agreement.status == Agreement.Status.SUBMITTED

    def test_failing_approval_leaves_the_document_unchanged(self):
        with (
            patch(
                "re_sharing.agreements.services_collections."
                "create_first_period_collection",
                side_effect=RuntimeError,
            ),
            pytest.raises(RuntimeError),
        ):
            self._approve()

        self._assert_untouched()

    def test_countersigned_without_mandate(self):
        SepaMandate.objects.all().delete()

        self._approve()

        self.agreement.refresh_from_db()
        assert self.agreement.status == Agreement.Status.ACTIVE
        expected_pages = 3
        assert len(_stored(self.agreement.signed_document).pages) == expected_pages

    def test_missing_signature_is_named_also_without_mandate(self):
        SepaMandate.objects.all().delete()

        with pytest.raises(AgreementError) as refused:
            self._approve(signature=None)

        assert "Sign the contract" in refused.value.message
        self._assert_untouched()

    def test_kind_without_countersignature_is_approved_as_before(self):
        self.kind.requires_countersignature = False
        self.kind.save()
        manager = make_manager(self.kind.organization_group)

        self._approve(user=manager, signature=None)

        self.agreement.refresh_from_db()
        assert self.agreement.status == Agreement.Status.ACTIVE
        expected_pages = 2
        assert len(_stored(self.agreement.signed_document).pages) == expected_pages

    def test_rejection_needs_neither_title_nor_signature(self):
        manager = make_manager(self.kind.organization_group)

        reject_agreement(manager, self.agreement, self.decided_at)

        self.agreement.refresh_from_db()
        assert self.agreement.status == Agreement.Status.REJECTED

    @override_settings(SEPA_CREDITOR_NAME="")
    def test_operator_without_configured_name(self):
        self._approve()

        assert "the operator" in _last_page(self.agreement.signed_document)


@override_settings(PRE_NOTIFICATION_DAYS=14, **CREDITOR)
class CountersignViewTest(TestCase):
    def setUp(self):
        self.kind = _kind(requires_countersignature=True)
        self.agreement = AgreementFactory(kind=self.kind)
        self.agreement.signed_document = readable_pdf_file()
        self.agreement.signed_on = date(2027, 3, 1)
        self.agreement.save()
        SepaMandateFactory(agreement=self.agreement)
        self.signatory = make_manager(self.kind.organization_group)
        self.signatory.manager.signatory_title = "Managing director"
        self.signatory.manager.save()
        self.client.force_login(self.signatory)

    def _post(self, name, data):
        url = reverse(name, kwargs={"agreement": self.agreement.uuid})
        response = self.client.post(url, data, follow=True)
        self.agreement.refresh_from_db()
        return response.content.decode()

    def test_approval_form_shows_the_pad(self):
        content = self.client.get(self.agreement.get_absolute_url()).content.decode()

        assert 'name="signature_image"' in content
        assert "Example Creditor e.V." in content

    def test_kind_without_countersignature_shows_no_pad(self):
        self.kind.requires_countersignature = False
        self.kind.save()

        content = self.client.get(self.agreement.get_absolute_url()).content.decode()

        assert 'name="signature_image"' not in content

    def test_manager_without_title_sees_no_approval(self):
        self.client.force_login(make_manager(self.kind.organization_group))

        content = self.client.get(self.agreement.get_absolute_url()).content.decode()

        assert "Only managers with a signatory title can approve it" in content
        assert 'name="signature_image"' not in content
        assert "btn btn-success" not in content
        assert "/reject/" in content

    def test_approve_and_countersign(self):
        content = self._post(
            "agreements:manager-approve-agreement",
            {"decided_at": "2027-03-10", **signing_data("Maxi Director")},
        )

        assert self.agreement.status == Agreement.Status.ACTIVE
        assert "The decision was recorded." in content
        assert "Maxi Director" in _last_page(self.agreement.signed_document)

    def test_approve_without_signature_refused(self):
        content = self._post(
            "agreements:manager-approve-agreement", {"decided_at": "2027-03-10"}
        )

        assert self.agreement.status == Agreement.Status.SUBMITTED
        assert "Sign the contract to approve this agreement." in content

    def test_approve_with_drawing_but_no_name_refused(self):
        data = signing_data()
        del data["signature_name"]

        content = self._post(
            "agreements:manager-approve-agreement", {"decided_at": "2027-03-10", **data}
        )

        assert self.agreement.status == Agreement.Status.SUBMITTED
        assert "Type your name to sign." in content

    def test_approve_without_date(self):
        content = self._post("agreements:manager-approve-agreement", signing_data())

        assert self.agreement.status == Agreement.Status.SUBMITTED
        assert "Enter the date of the board decision." in content

    def test_manager_without_title_refused(self):
        self.client.force_login(make_manager(self.kind.organization_group))

        content = self._post(
            "agreements:manager-approve-agreement",
            {"decided_at": "2027-03-10", **signing_data()},
        )

        assert self.agreement.status == Agreement.Status.SUBMITTED
        assert "authorized signatory" in content

    def test_reject_without_signature(self):
        self.client.force_login(make_manager(self.kind.organization_group))

        self._post("agreements:manager-reject-agreement", {"decided_at": "2027-03-10"})

        assert self.agreement.status == Agreement.Status.REJECTED

    def test_reject_ignores_a_half_filled_signature(self):
        self._post(
            "agreements:manager-reject-agreement",
            {"decided_at": "2027-03-10", "signature_name": "Maxi Director"},
        )

        assert self.agreement.status == Agreement.Status.REJECTED


# =============================================================================
# Replacing signed documents once the agreement is decided
# =============================================================================


class ReplaceSignedDocumentsTest(TestCase):
    def setUp(self):
        self.agreement = AgreementFactory(
            status=Agreement.Status.ACTIVE, with_signed_document=True
        )
        self.organization = self.agreement.organization
        self.member = make_admin(self.organization)
        self.manager = make_manager()

    def _contract_name(self):
        self.agreement.refresh_from_db()
        return self.agreement.signed_document.name

    def test_member_cannot_sign_the_contract_of_an_active_agreement_again(self):
        before = self._contract_name()

        with pytest.raises(AgreementError) as refused:
            sign_contract(self.member, self.agreement, _signature(), PLACE)

        assert "can only be changed by a manager" in refused.value.message
        assert self._contract_name() == before

    def test_manager_replaces_the_contract_of_an_active_agreement(self):
        before = self._contract_name()

        upload_signed_contract(self.manager, self.agreement, _upload_form())

        assert self._contract_name() != before

    def test_member_cannot_add_a_missing_contract_to_an_active_agreement(self):
        agreement = AgreementFactory(
            status=Agreement.Status.ACTIVE, organization=self.organization
        )

        with pytest.raises(AgreementError):
            sign_contract(self.member, agreement, _signature(), PLACE)
        with pytest.raises(PermissionDenied):
            upload_signed_contract(self.member, agreement, _upload_form())

        agreement.refresh_from_db()
        assert not agreement.signed_document

    def test_member_signs_the_contract_again_while_submitted(self):
        agreement = AgreementFactory(
            organization=self.organization, with_signed_document=True
        )
        before = agreement.signed_document.name

        sign_contract(self.member, agreement, _signature(), PLACE)

        agreement.refresh_from_db()
        assert agreement.signed_document.name != before

    def test_member_cannot_sign_the_mandate_of_an_active_agreement_again(self):
        mandate = SepaMandateFactory(agreement=self.agreement)
        before = mandate.signed_document.name

        with pytest.raises(AgreementError) as refused:
            sign_mandate(self.member, mandate, _signature(), PLACE)

        assert "only be replaced by a manager" in refused.value.message
        mandate.refresh_from_db()
        assert mandate.signed_document.name == before

    def test_manager_replaces_the_mandate_of_an_active_agreement(self):
        mandate = SepaMandateFactory(agreement=self.agreement)
        before = mandate.signed_document.name

        upload_signed_mandate(self.manager, mandate, _upload_form())

        mandate.refresh_from_db()
        assert mandate.signed_document.name != before

    def test_member_signs_a_new_mandate_of_an_active_agreement(self):
        mandate = SepaMandateFactory(
            agreement=self.agreement, signed_document=None, signed_on=None
        )

        sign_mandate(self.member, mandate, _signature(), PLACE)

        mandate.refresh_from_db()
        assert mandate.is_active

    def test_member_signs_the_mandate_again_while_submitted(self):
        mandate = SepaMandateFactory(
            agreement=AgreementFactory(organization=self.organization)
        )
        before = mandate.signed_document.name

        sign_mandate(self.member, mandate, _signature(), PLACE)

        mandate.refresh_from_db()
        assert mandate.signed_document.name != before

    def test_member_sees_no_contract_form_on_an_active_agreement(self):
        self.client.force_login(self.member)

        content = self.client.get(self.agreement.get_absolute_url()).content.decode()

        assert "Replace the contract" not in content
        assert 'name="signature_image"' not in content
        assert 'name="signed_document"' not in content

    def test_manager_replaces_from_the_manager_actions(self):
        self.client.force_login(self.manager)

        content = self.client.get(self.agreement.get_absolute_url()).content.decode()

        assert "An upload replaces the stored contract." in content
        assert 'name="signed_document"' in content

    def test_refused_signature_shows_a_message(self):
        self.client.force_login(self.member)
        url = reverse(
            "agreements:sign-contract", kwargs={"agreement": self.agreement.uuid}
        )

        response = self.client.post(url, signing_data(), follow=True)

        assert "can only be changed by a manager" in response.content.decode()
