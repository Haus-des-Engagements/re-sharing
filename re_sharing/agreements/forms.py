import re
from decimal import Decimal

from django import forms
from django.utils.formats import localize
from django.utils.translation import gettext_lazy as _

from re_sharing.organizations.models import Organization
from re_sharing.organizations.models import validate_is_pdf
from re_sharing.utils.signing import SignatureFields

from .fields import add_detail_fields
from .fields import details_from
from .iban import normalize_iban
from .iban import validate_iban
from .models import Agreement

BIC_PATTERN = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")
DATE_INPUT = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
SMALLEST_AMOUNT = Decimal("0.01")


class SignedDocumentFields(SignatureFields):
    """A signed PDF and its signing date, given together or not at all.

    Created with ``signing_for``, the form also takes a signature drawn
    online instead of the PDF; the signing date is then the day of signing.
    Created with ``offers_upload=False``, it has no upload: where a document
    is required, the signature then is.
    """

    document_required = False
    upload_field = "signed_document"

    signed_document = forms.FileField(
        label=_("Signed PDF"), required=False, validators=[validate_is_pdf]
    )
    signed_on = forms.DateField(label=_("Signed on"), widget=DATE_INPUT, required=False)

    def __init__(self, *args, offers_upload=True, **kwargs):
        signature_required = self.document_required and not offers_upload
        super().__init__(*args, signature_required=signature_required, **kwargs)
        if not offers_upload:
            del self.fields["signed_document"]
            del self.fields["signed_on"]

    def clean(self):
        cleaned = super().clean()
        if "signed_document" not in self.fields:
            return cleaned
        document = cleaned.get("signed_document")
        signed_on = cleaned.get("signed_on")
        signing = bool(cleaned.get("signature_name") or cleaned.get("signature_image"))
        if document and not signed_on:
            self.add_error("signed_on", _("Enter the date of the signature."))
        if not document and not signing and (signed_on or self.document_required):
            if "signature_image" in self.fields:
                message = _("Upload the signed PDF or sign online.")
            else:
                message = _("Upload the signed PDF.")
            self.add_error("signed_document", message)
        return cleaned


class SignedDocumentForm(SignedDocumentFields):
    document_required = True


class MandateForm(SignedDocumentFields):
    account_holder = forms.CharField(label=_("Account holder"), max_length=70)
    iban = forms.CharField(label=_("IBAN"), max_length=42)
    bic = forms.CharField(label=_("BIC"), max_length=11, required=False)
    bank_name = forms.CharField(label=_("Bank"), max_length=100, required=False)

    field_order = [
        "account_holder",
        "iban",
        "bic",
        "bank_name",
        "signed_document",
        "signed_on",
    ]

    def clean_iban(self):
        iban = normalize_iban(self.cleaned_data["iban"])
        validate_iban(iban)
        return iban

    def clean_bic(self):
        bic = normalize_iban(self.cleaned_data.get("bic", ""))
        if bic and not BIC_PATTERN.match(bic):
            raise forms.ValidationError(_("This is not a valid BIC."))
        return bic


class RevokeMandateForm(forms.Form):
    revoked_on = forms.DateField(label=_("Revoked on"), widget=DATE_INPUT)


class AgreementDataForm(forms.Form):
    """The data of an agreement: the common fields plus the kind's active
    application fields, whose answers are stored in ``Agreement.details``."""

    start_date = forms.DateField(label=_("Start date"), widget=DATE_INPUT)
    end_date = forms.DateField(label=_("End date"), widget=DATE_INPUT, required=False)
    amount = forms.DecimalField(
        label=_("Amount per period in €"),
        max_digits=10,
        decimal_places=2,
        min_value=Decimal(0),
    )
    deposit_amount = forms.DecimalField(
        label=_("Deposit in €"),
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
    )
    contact_person_function = forms.CharField(
        label=_("Your function in the organization"), max_length=100
    )

    leading_fields: tuple[str, ...] = ()
    enforce_minimum = True
    trailing_fields: tuple[str, ...] = ()

    def __init__(self, *args, kind, details=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.kind = kind
        if kind.requires_deposit:
            self.fields["deposit_amount"].required = True
        else:
            del self.fields["deposit_amount"]
        if kind.requires_end_date:
            self.fields["end_date"].required = True
        else:
            del self.fields["end_date"]
        interval = kind.get_billing_interval_display().lower()
        help_text = _("Charged %(interval)s.") % {"interval": interval}
        if kind.minimum_amount is not None:
            help_text += " " + _("At least %(minimum)s €.") % {
                "minimum": localize(kind.minimum_amount)
            }
        if self.enforce_minimum:
            # Applicants enter at least a cent; managers may enter zero.
            self.fields["amount"].widget.attrs["min"] = max(
                kind.minimum_amount or SMALLEST_AMOUNT, SMALLEST_AMOUNT
            )
        self.fields["amount"].help_text = help_text
        self.detail_field_names = add_detail_fields(self, kind, details=details)
        core = [
            "start_date",
            "end_date",
            "amount",
            "deposit_amount",
            "contact_person_function",
        ]
        self.order_fields(
            [
                *self.leading_fields,
                *core,
                *self.detail_field_names,
                *self.trailing_fields,
            ]
        )

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if start and end and end <= start:
            self.add_error("end_date", _("The end date must be after the start."))
        return cleaned

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if not self.enforce_minimum:
            return amount
        if amount < SMALLEST_AMOUNT:
            raise forms.ValidationError(_("The amount must be above zero."))
        minimum = self.kind.minimum_amount
        if minimum is not None and amount < minimum:
            raise forms.ValidationError(
                _("The amount must be at least %(minimum)s €.")
                % {"minimum": localize(minimum)}
            )
        return amount

    def details(self) -> dict:
        return details_from(self, self.kind)


class ApplicationForm(SignatureFields, AgreementDataForm):
    """An organization applies by signing: the signature for ``signing_for``,
    the organization, ends the form and is required. There is no upload."""

    def __init__(self, *args, kind, signing_for, **kwargs):
        super().__init__(
            *args,
            kind=kind,
            signing_for=signing_for,
            signature_required=True,
            **kwargs,
        )


class ManagerAgreementForm(SignedDocumentFields, AgreementDataForm):
    """A manager enters an agreement: a paper application or an existing one,
    with the PDF that was signed by hand. Signing online is the applicant's."""

    enforce_minimum = False

    STATUS_CHOICES = [
        (Agreement.Status.SUBMITTED, _("Submitted, decision pending")),
        (Agreement.Status.ACTIVE, _("Active, already agreed")),
    ]

    organization = forms.ModelChoiceField(
        label=_("Organization"),
        queryset=Organization.objects.filter(
            status=Organization.Status.CONFIRMED
        ).order_by("name"),
    )
    status = forms.TypedChoiceField(
        label=_("Status"), choices=STATUS_CHOICES, coerce=int
    )
    decided_at = forms.DateField(
        label=_("Date of the board decision"),
        widget=DATE_INPUT,
        required=False,
        help_text=_("Active agreements only. Leave empty for today."),
    )
    notes = forms.CharField(
        label=_("Internal notes"),
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )

    leading_fields = ("organization", "status", "decided_at")
    trailing_fields = ("signed_document", "signed_on", "notes")

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, kind=kind, signing_for=None, **kwargs)
        field = self.fields["contact_person_function"]
        field.label = _("Function of the contact person")
        field.required = False


class ManagerAgreementEditForm(AgreementDataForm):
    """Edits the data of an agreement; status, kind and organization stay, and
    so does its signed document."""

    enforce_minimum = False

    notes = forms.CharField(
        label=_("Internal notes"),
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )

    trailing_fields = ("notes",)

    def __init__(self, *args, agreement, **kwargs):
        kwargs.setdefault(
            "initial",
            {
                "start_date": agreement.start_date,
                "end_date": agreement.end_date,
                "amount": agreement.amount,
                "deposit_amount": agreement.deposit_amount,
                "contact_person_function": agreement.contact_person_function,
                "notes": agreement.notes,
            },
        )
        super().__init__(
            *args, kind=agreement.kind, details=agreement.details, **kwargs
        )
        field = self.fields["contact_person_function"]
        field.label = _("Function of the contact person")
        field.required = False


class DecisionForm(SignatureFields):
    """The decision date; created with ``signing_for``, also the
    countersignature of the approving manager."""

    decided_at = forms.DateField(
        label=_("Date of the board decision"), widget=DATE_INPUT
    )


class EndAgreementForm(forms.Form):
    end_date = forms.DateField(
        label=_("End date"),
        widget=DATE_INPUT,
        required=False,
        help_text=_(
            "Leave empty to end today. A future date keeps the agreement active "
            "until then."
        ),
    )


class CollectionNoteForm(forms.Form):
    note = forms.CharField(label=_("Note"), widget=forms.Textarea(attrs={"rows": 2}))


class BuildRunForm(forms.Form):
    collection_date = forms.DateField(label=_("Collection date"), widget=DATE_INPUT)
