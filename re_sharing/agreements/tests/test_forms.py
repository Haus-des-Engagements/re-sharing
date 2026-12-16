from datetime import date
from decimal import Decimal

from django.test import TestCase

from re_sharing.agreements.forms import ApplicationForm
from re_sharing.agreements.forms import ManagerAgreementEditForm
from re_sharing.agreements.forms import ManagerAgreementForm
from re_sharing.agreements.models import Agreement
from re_sharing.agreements.models import AgreementKindField
from re_sharing.agreements.tests.factories import AgreementFactory
from re_sharing.agreements.tests.factories import AgreementKindFactory
from re_sharing.agreements.tests.factories import AgreementKindFieldFactory
from re_sharing.agreements.tests.factories import CoworkingKindFactory
from re_sharing.agreements.tests.factories import MembershipKindFactory
from re_sharing.agreements.tests.factories import pdf_file
from re_sharing.agreements.tests.helpers import signing_data
from re_sharing.organizations.models import Organization
from re_sharing.organizations.tests.factories import OrganizationFactory

BASE = {"start_date": "2027-03-01", "amount": "120", "contact_person_function": "Chair"}
PARTY = "Example Organization"


def _application(*, kind, data=None, **kwargs):
    """The form of the application page, signed when it is given data."""
    if data is not None:
        data = {**signing_data(), **data}
    return ApplicationForm(data=data, kind=kind, signing_for=PARTY, **kwargs)


class ApplicationFormTest(TestCase):
    def test_kind_without_fields(self):
        kind = MembershipKindFactory()
        form = _application(data=BASE, kind=kind)

        assert form.is_valid(), form.errors
        assert form.details() == {}
        assert "deposit_amount" not in form.fields
        assert "end_date" not in form.fields
        assert "yearly" in str(form.fields["amount"].help_text)

    def test_coworking_requires_details_and_deposit(self):
        kind = CoworkingKindFactory(requires_deposit=True)

        form = _application(data=BASE, kind=kind)
        assert not form.is_valid()
        assert {"desks", "hours_per_week", "deposit_amount"} <= set(form.errors)

        form = _application(
            data={
                **BASE,
                "desks": "2",
                "hours_per_week": "10",
                "deposit_amount": "360",
            },
            kind=kind,
        )
        assert form.is_valid(), form.errors
        assert form.details() == {"desks": 2, "hours_per_week": 10}
        assert form.cleaned_data["deposit_amount"] == Decimal(360)

    def test_minimum_enforced(self):
        kind = CoworkingKindFactory()

        form = _application(
            data={**BASE, "desks": "0", "hours_per_week": "10"}, kind=kind
        )

        assert "desks" in form.errors

    def test_type_validated(self):
        kind = CoworkingKindFactory()

        form = _application(
            data={**BASE, "desks": "abc", "hours_per_week": "10"}, kind=kind
        )

        assert "desks" in form.errors

    def test_end_date_required_and_after_start(self):
        kind = AgreementKindFactory(requires_end_date=True)

        assert "end_date" in _application(data=BASE, kind=kind).errors
        form = _application(data={**BASE, "end_date": "2027-02-01"}, kind=kind)
        assert "end_date" in form.errors

        form = _application(data={**BASE, "end_date": "2029-02-28"}, kind=kind)
        assert form.is_valid(), form.errors
        assert form.cleaned_data["end_date"] == date(2029, 2, 28)

    def test_detail_fields_follow_core_fields(self):
        kind = CoworkingKindFactory()

        names = list(_application(kind=kind).fields)

        assert names.index("desks") > names.index("contact_person_function")
        assert names.index("hours_per_week") < names.index("signature_name")

    def test_amount_must_be_positive(self):
        form = _application(data={**BASE, "amount": "0"}, kind=MembershipKindFactory())

        assert "amount" in form.errors

    def test_signature_ends_the_form_and_no_upload_is_offered(self):
        form = _application(kind=CoworkingKindFactory())

        assert list(form.fields)[-3:] == [
            "signing_place",
            "signature_name",
            "signature_image",
        ]
        assert "signed_document" not in form.fields
        assert "signed_on" not in form.fields
        assert PARTY in form.fields["signature_image"].widget.description

    def test_signature_required_for_every_kind(self):
        for kind in [
            MembershipKindFactory(contract_text="<p>Terms.</p>"),
            MembershipKindFactory(contract_text=""),
        ]:
            form = ApplicationForm(data=BASE, kind=kind, signing_for=PARTY)

            assert not form.is_valid()
            assert form.errors["signature_name"] == ["Type your name to sign."]
            assert form.errors["signature_image"] == ["Draw your signature."]

    def test_name_without_drawing_and_drawing_without_name(self):
        kind = MembershipKindFactory()

        no_drawing = _application(data={**BASE, "signature_image": ""}, kind=kind)
        no_name = _application(data={**BASE, "signature_name": ""}, kind=kind)

        assert set(no_drawing.errors) == {"signature_image"}
        assert set(no_name.errors) == {"signature_name"}

    def test_place_of_signing_is_required(self):
        form = _application(
            data={**BASE, "signing_place": ""}, kind=MembershipKindFactory()
        )

        assert set(form.errors) == {"signing_place"}

    def test_signed_application_carries_the_signature(self):
        form = _application(data=BASE, kind=MembershipKindFactory())

        assert form.is_valid(), form.errors
        assert form.signature.name == "Ada Example"
        assert form.cleaned_data["signing_place"] == "Example City"

    def test_posted_file_is_ignored(self):
        form = _application(
            data={**BASE, "signed_on": "2027-02-01"},
            files={"signed_document": pdf_file()},
            kind=MembershipKindFactory(),
        )

        assert form.is_valid(), form.errors
        assert "signed_document" not in form.cleaned_data
        assert "signed_on" not in form.cleaned_data


class MinimumAmountTest(TestCase):
    def setUp(self):
        self.kind = MembershipKindFactory(minimum_amount=Decimal(60))

    def test_below_minimum_rejected_with_hint(self):
        form = _application(data={**BASE, "amount": "40"}, kind=self.kind)

        assert "60" in form.errors["amount"][0]
        assert "60" in str(form.fields["amount"].help_text)
        assert form.fields["amount"].widget.attrs["min"] == Decimal(60)

    def test_minimum_accepted(self):
        form = _application(data={**BASE, "amount": "60"}, kind=self.kind)

        assert form.is_valid(), form.errors

    def test_no_minimum_no_hint(self):
        form = _application(kind=MembershipKindFactory())

        assert "least" not in str(form.fields["amount"].help_text)

    def test_managers_may_enter_less(self):
        organization = OrganizationFactory(status=Organization.Status.CONFIRMED)
        create = ManagerAgreementForm(
            data={
                "organization": organization.id,
                "status": Agreement.Status.ACTIVE,
                "start_date": "2026-01-01",
                "amount": "40",
            },
            kind=self.kind,
        )
        edit = ManagerAgreementEditForm(
            data={**BASE, "amount": "40"},
            agreement=AgreementFactory(kind=self.kind, amount=Decimal(40)),
        )

        assert create.is_valid(), create.errors
        assert edit.is_valid(), edit.errors
        assert "60" in str(create.fields["amount"].help_text)
        assert create.fields["amount"].widget.attrs["min"] == Decimal(0)

    def test_managers_may_enter_zero(self):
        organization = OrganizationFactory(status=Organization.Status.CONFIRMED)
        create = ManagerAgreementForm(
            data={
                "organization": organization.id,
                "status": Agreement.Status.ACTIVE,
                "start_date": "2026-01-01",
                "amount": "0",
            },
            kind=self.kind,
        )
        edit = ManagerAgreementEditForm(
            data={**BASE, "amount": "0"},
            agreement=AgreementFactory(kind=self.kind, amount=Decimal(0)),
        )

        assert create.is_valid(), create.errors
        assert edit.is_valid(), edit.errors

    def test_managers_may_not_enter_a_negative_amount(self):
        edit = ManagerAgreementEditForm(
            data={**BASE, "amount": "-1"},
            agreement=AgreementFactory(kind=self.kind, amount=Decimal(40)),
        )

        assert not edit.is_valid()
        assert "amount" in edit.errors

    def test_applicants_may_not_enter_zero(self):
        form = _application(data={**BASE, "amount": "0"}, kind=MembershipKindFactory())

        assert not form.is_valid()
        assert form.errors["amount"] == ["The amount must be above zero."]
        assert form.fields["amount"].widget.attrs["min"] == Decimal("0.01")


class ManagerAgreementFormTest(TestCase):
    def setUp(self):
        self.organization = OrganizationFactory(status=Organization.Status.CONFIRMED)
        self.kind = MembershipKindFactory()

    def test_offers_only_confirmed_organizations(self):
        pending = OrganizationFactory(status=Organization.Status.PENDING)

        queryset = ManagerAgreementForm(kind=self.kind).fields["organization"].queryset

        assert self.organization in queryset
        assert pending not in queryset

    def test_valid_without_contact_function(self):
        form = ManagerAgreementForm(
            data={
                "organization": self.organization.id,
                "status": Agreement.Status.ACTIVE,
                "decided_at": "2026-03-01",
                "start_date": "2026-01-01",
                "amount": "60",
                "notes": "Paper mandate",
            },
            kind=self.kind,
        )

        assert form.is_valid(), form.errors
        assert form.cleaned_data["status"] == Agreement.Status.ACTIVE
        assert list(form.fields)[:3] == ["organization", "status", "decided_at"]
        assert list(form.fields)[-1] == "notes"

    def test_keeps_the_upload_with_its_date(self):
        data = {
            "organization": self.organization.id,
            "status": Agreement.Status.ACTIVE,
            "start_date": "2026-01-01",
            "amount": "60",
        }
        files = {"signed_document": pdf_file()}

        without_date = ManagerAgreementForm(data=data, files=files, kind=self.kind)
        form = ManagerAgreementForm(
            data={**data, "signed_on": "2025-12-01"},
            files={"signed_document": pdf_file()},
            kind=self.kind,
        )

        assert "signed_on" in without_date.errors
        assert form.is_valid(), form.errors
        assert form.cleaned_data["signed_document"]
        assert form.cleaned_data["signed_on"] == date(2025, 12, 1)

    def test_offers_no_signature(self):
        form = ManagerAgreementForm(
            data={
                "organization": self.organization.id,
                "status": Agreement.Status.SUBMITTED,
                "start_date": "2026-01-01",
                "amount": "60",
                **signing_data(),
            },
            kind=self.kind,
        )

        assert "signature_name" not in form.fields
        assert "signature_image" not in form.fields
        assert "signing_place" not in form.fields
        assert form.is_valid(), form.errors
        assert not hasattr(form, "signature")

    def test_status_limited_to_submitted_and_active(self):
        form = ManagerAgreementForm(
            data={
                "organization": self.organization.id,
                "status": Agreement.Status.ENDED,
                "start_date": "2026-01-01",
                "amount": "60",
            },
            kind=self.kind,
        )

        assert "status" in form.errors


class ManagerAgreementEditFormTest(TestCase):
    def test_prefilled_from_agreement(self):
        kind = CoworkingKindFactory()
        agreement = AgreementFactory(
            kind=kind,
            details={"desks": 2, "hours_per_week": 10},
            notes="Note",
        )

        form = ManagerAgreementEditForm(agreement=agreement)

        assert form.initial["amount"] == agreement.amount
        assert form.initial["notes"] == "Note"
        assert form.fields["desks"].initial == 2  # noqa: PLR2004
        assert "signed_document" not in form.fields
        assert "signed_on" not in form.fields
        assert "signature_name" not in form.fields
        assert "signature_image" not in form.fields
        assert "status" not in form.fields

    def test_removed_choice_kept(self):
        kind = AgreementKindFactory()
        AgreementKindFieldFactory(
            kind=kind,
            key="size",
            field_type=AgreementKindField.FieldType.CHOICE,
            choices="small\nlarge",
        )
        agreement = AgreementFactory(kind=kind, details={"size": "medium"})

        form = ManagerAgreementEditForm(
            data={**BASE, "size": "medium"}, agreement=agreement
        )

        assert form.is_valid(), form.errors
        assert form.details() == {"size": "medium"}
