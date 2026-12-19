"""Agreement lifecycle and SEPA mandates.

Collections, runs and returns live in ``services_collections``.
"""

import re
from datetime import datetime
from datetime import time

from auditlog.context import set_actor
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.db import IntegrityError
from django.db import transaction
from django.utils import formats
from django.utils import timezone
from django.utils.translation import gettext as _
from pypdf.errors import PyPdfError

from re_sharing.organizations.models import Organization
from re_sharing.utils.signing import Signature
from re_sharing.utils.signing import append_signature_page

from . import documents
from .models import Agreement
from .models import Collection
from .models import SepaMandate
from .selectors import contract_can_be_signed_online
from .selectors import is_confirmed_member
from .selectors import manager_can_manage_agreement
from .selectors import manager_can_manage_kind
from .selectors import member_can_sign_mandate
from .selectors import signatory_title

MANDATE_SAVE_ATTEMPTS = 3


class AgreementError(Exception):
    """An action is not possible in the agreement's current state."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


# =============================================================================
# References
# =============================================================================


def generate_mandate_reference() -> str:
    """``<prefix>-<running number, three digits>``, after the highest number
    with that prefix. References in other formats are ignored."""
    prefix = settings.SEPA_MANDATE_REFERENCE_PREFIX
    pattern = re.compile(rf"{re.escape(prefix)}-(\d+)")
    references = SepaMandate.objects.filter(
        reference__startswith=f"{prefix}-"
    ).values_list("reference", flat=True)
    numbers = [
        int(match.group(1))
        for reference in references
        if (match := pattern.fullmatch(reference))
    ]
    return f"{prefix}-{max(numbers, default=0) + 1:03d}"


def generate_collection_reference(collection: Collection) -> str:
    """``<prefix>-C-<collection id, six digits>``, the SEPA end-to-end id."""
    return f"{settings.SEPA_MANDATE_PREFIX}-C-{collection.id:06d}"


# =============================================================================
# Mandates
# =============================================================================


def _new_mandate(agreement: Agreement, form, reference: str = "") -> SepaMandate:
    """The unsaved mandate with the bank data of a valid form, and with
    ``reference`` or else the next free one, which saving assigns."""
    if agreement.status not in (Agreement.Status.SUBMITTED, Agreement.Status.ACTIVE):
        msg = _("Mandates can only be added to submitted or active agreements.")
        raise AgreementError(msg)
    if agreement.open_mandate is not None:
        msg = _(
            "This agreement already has a mandate. Ask a manager to revoke it before "
            "adding a new one."
        )
        raise AgreementError(msg)

    data = form.cleaned_data
    return SepaMandate(
        agreement=agreement,
        reference=reference or generate_mandate_reference(),
        account_holder=data["account_holder"],
        iban=data["iban"],
        bic=data.get("bic", ""),
        bank_name=data.get("bank_name", ""),
    )


def _sign_mandate(user, mandate: SepaMandate, signature: Signature, place: str) -> None:
    """Make the generated mandate, signed for the organization at ``place``
    today, the mandate's signed document."""
    agreement = mandate.agreement
    if not is_confirmed_member(user, agreement.organization):
        raise PermissionDenied
    today = timezone.localdate()
    signing = documents.MandateSigning(
        place=place, signed_on=today, name=signature.name
    )
    content = append_signature_page(
        documents.render_mandate(mandate, signing),
        signature,
        document_name=f"SEPA-Lastschriftmandat {mandate.reference}",
        on_behalf_of=agreement.organization.name,
        function=agreement.contact_person_function,
        user=user,
        place=place,
    )
    mandate.signed_on = today
    mandate.signing_place = place
    mandate.signed_document = ContentFile(content, name="mandate.pdf")


def _save_new_mandate(user, mandate: SepaMandate, signing=None) -> SepaMandate:
    """Save with the next free reference, also when another mandate took the
    number in the meantime. ``signing`` is the signature and the place of a
    mandate that is signed online."""
    for _attempt in range(MANDATE_SAVE_ATTEMPTS - 1):
        try:
            return _save_mandate(user, mandate, signing)
        except IntegrityError:
            mandate.reference = generate_mandate_reference()
    return _save_mandate(user, mandate, signing)


def _save_mandate(user, mandate: SepaMandate, signing=None) -> SepaMandate:
    if signing:
        # Signed on every attempt, since the PDF shows the reference.
        _sign_mandate(user, mandate, *signing)
    with transaction.atomic(), set_actor(user):
        mandate.save()
    return mandate


def create_mandate(user, agreement: Agreement, form) -> SepaMandate:
    """A member of the organization adds a mandate by signing it online."""
    if not is_confirmed_member(user, agreement.organization):
        raise PermissionDenied
    if not form.signature:
        msg = _("Sign the mandate to save it.")
        raise AgreementError(msg)
    signing = (form.signature, form.cleaned_data["signing_place"])
    return _save_new_mandate(user, _new_mandate(agreement, form), signing)


def sign_mandate(
    user, mandate: SepaMandate, signature: Signature, place: str
) -> SepaMandate:
    """A member of the organization signs a mandate online at ``place``: one
    that has no signed document yet, or again while the agreement is
    submitted."""
    if not is_confirmed_member(user, mandate.agreement.organization):
        raise PermissionDenied
    if mandate.revoked_on is not None:
        msg = _("A revoked mandate cannot be changed.")
        raise AgreementError(msg)
    if not member_can_sign_mandate(user, mandate):
        msg = _(
            "The signed mandate of a decided agreement can only be replaced by a "
            "manager."
        )
        raise AgreementError(msg)

    with set_actor(user):
        _sign_mandate(user, mandate, signature, place)
        mandate.save()
    return mandate


def manager_mandate_from_form(user, agreement: Agreement, form) -> SepaMandate:
    """The unsaved mandate a manager's form describes, with the reference
    and the scan if it has them. Used for saving and for the prefilled
    mandate to print."""
    if not manager_can_manage_agreement(user, agreement):
        raise PermissionDenied
    mandate = _new_mandate(agreement, form, form.cleaned_data.get("reference", ""))
    mandate.signed_document = form.cleaned_data.get("signed_document") or None
    mandate.signed_on = form.cleaned_data.get("signed_on")
    return mandate


def manager_create_mandate(user, agreement: Agreement, form) -> SepaMandate:
    """A manager enters a mandate that is signed on paper: with the scan, or
    with the bank data first and the scan later. A mandate that exists on
    paper keeps the reference the manager enters."""
    mandate = manager_mandate_from_form(user, agreement, form)
    if not form.cleaned_data.get("reference"):
        return _save_new_mandate(user, mandate)
    try:
        return _save_mandate(user, mandate)
    except IntegrityError as error:
        # Taken since the form was checked. An entered reference is the one
        # on the paper, so no other is assigned in its place.
        msg = _("A mandate with this reference already exists.")
        raise AgreementError(msg) from error


def upload_signed_mandate(user, mandate: SepaMandate, form) -> SepaMandate:
    """A manager uploads the scan of a mandate that was signed by hand."""
    if not manager_can_manage_agreement(user, mandate.agreement):
        raise PermissionDenied
    if mandate.revoked_on is not None:
        msg = _("A revoked mandate cannot be changed.")
        raise AgreementError(msg)

    with set_actor(user):
        mandate.signed_document = form.cleaned_data["signed_document"]
        mandate.signed_on = form.cleaned_data["signed_on"]
        # The place belonged to the online signature that the scan replaces.
        mandate.signing_place = ""
        mandate.save()
    return mandate


def revoke_mandate(user, mandate: SepaMandate, revoked_on) -> SepaMandate:
    if not manager_can_manage_agreement(user, mandate.agreement):
        raise PermissionDenied
    if mandate.revoked_on is not None:
        msg = _("This mandate is already revoked.")
        raise AgreementError(msg)

    with set_actor(user):
        mandate.revoked_on = revoked_on
        mandate.save()
    return mandate


# =============================================================================
# Agreement lifecycle
# =============================================================================


def _refuse_duplicate(organization, kind):
    existing = Agreement.objects.filter(
        organization=organization,
        kind=kind,
        status__in=[Agreement.Status.SUBMITTED, Agreement.Status.ACTIVE],
    ).first()
    if existing:
        msg = _("The organization already has this agreement: %(agreement)s") % {
            "agreement": existing
        }
        raise AgreementError(msg)


def agreement_from_application(organization, kind, form, user) -> Agreement:
    """The unsaved agreement a valid application form describes."""
    data = form.cleaned_data
    return Agreement(
        organization=organization,
        kind=kind,
        amount=data["amount"],
        deposit_amount=data.get("deposit_amount"),
        start_date=data["start_date"],
        end_date=data.get("end_date"),
        contact_person_function=data.get("contact_person_function", ""),
        details=form.details(),
        contact_person=user,
    )


def _sign_contract(
    user, agreement: Agreement, signature: Signature, place: str
) -> None:
    """Make the generated contract, signed for the organization at ``place``
    today, the agreement's signed document. The contract holds the kind's
    contract text as it stands now."""
    if not contract_can_be_signed_online(user, agreement):
        raise PermissionDenied
    content = append_signature_page(
        documents.render_contract(agreement, user),
        signature,
        document_name=agreement.kind.name,
        on_behalf_of=agreement.organization.name,
        function=agreement.contact_person_function,
        user=user,
        place=place,
    )
    agreement.signed_on = timezone.localdate()
    agreement.signing_place = place
    agreement.signed_document = ContentFile(content, name="contract.pdf")


def create_agreement(user, organization, kind, form) -> Agreement:
    """A confirmed member of an organization applies for a kind by signing its
    contract."""
    from .mails import send_agreement_application_emails

    if not is_confirmed_member(user, organization):
        raise PermissionDenied
    if organization.status != Organization.Status.CONFIRMED:
        msg = _(
            "Your organization must be confirmed before it can apply for an agreement."
        )
        raise AgreementError(msg)
    if not (kind.is_active and kind.accepting_applications):
        msg = _("Applications for this kind of agreement are closed.")
        raise AgreementError(msg)
    _refuse_duplicate(organization, kind)
    if not form.signature:
        msg = _("Sign the contract to apply.")
        raise AgreementError(msg)

    agreement = agreement_from_application(organization, kind, form, user)
    _sign_contract(user, agreement, form.signature, form.cleaned_data["signing_place"])
    with transaction.atomic(), set_actor(user):
        agreement.save()
        transaction.on_commit(
            lambda: send_agreement_application_emails.enqueue(agreement.id)
        )
    return agreement


def _refuse_closed_contract(agreement: Agreement) -> None:
    if agreement.status not in (Agreement.Status.SUBMITTED, Agreement.Status.ACTIVE):
        msg = _("The contract of a closed agreement cannot be changed.")
        raise AgreementError(msg)


def sign_contract(
    user, agreement: Agreement, signature: Signature, place: str
) -> Agreement:
    """A member of the organization signs the contract online at ``place``,
    also again, while the agreement is submitted."""
    if not is_confirmed_member(user, agreement.organization):
        raise PermissionDenied
    _refuse_closed_contract(agreement)
    if agreement.status != Agreement.Status.SUBMITTED:
        msg = _("The contract of an active agreement can only be changed by a manager.")
        raise AgreementError(msg)

    with set_actor(user):
        _sign_contract(user, agreement, signature, place)
        agreement.save()
    return agreement


def upload_signed_contract(user, agreement: Agreement, form) -> Agreement:
    """A manager uploads the scan of a contract that was signed by hand."""
    if not manager_can_manage_agreement(user, agreement):
        raise PermissionDenied
    _refuse_closed_contract(agreement)

    with set_actor(user):
        agreement.signed_document = form.cleaned_data["signed_document"]
        agreement.signed_on = form.cleaned_data["signed_on"]
        # The place belonged to the online signature that the scan replaces.
        agreement.signing_place = ""
        agreement.save()
    return agreement


def _require_decision_rights(user, agreement):
    if not manager_can_manage_agreement(user, agreement):
        raise PermissionDenied
    if agreement.status != Agreement.Status.SUBMITTED:
        msg = _("Only submitted agreements can be decided.")
        raise AgreementError(msg)


def operator_name() -> str:
    """The party a countersignature is made for."""
    return settings.SEPA_CREDITOR_NAME or _("the operator")


def _countersigned_contract(user, agreement: Agreement, signature) -> ContentFile:
    """The stored contract, signed online or uploaded, followed by the
    signature page of the approving manager."""
    title = signatory_title(user)
    if not title:
        msg = _("Only an authorized signatory can approve this kind of agreement.")
        raise AgreementError(msg)
    if signature is None:
        msg = _("Sign the contract to approve this agreement.")
        raise AgreementError(msg)
    try:
        with agreement.signed_document.open("rb") as stored:
            content = append_signature_page(
                stored.read(),
                signature,
                document_name=agreement.kind.name,
                on_behalf_of=operator_name(),
                function=title,
                user=user,
            )
    except PyPdfError as error:
        msg = _("The signed contract cannot be read. Upload it again as PDF.")
        raise AgreementError(msg) from error
    return ContentFile(content, name="contract.pdf")


def approve_agreement(
    user, agreement: Agreement, decided_at, signature: Signature | None = None
) -> Agreement:
    """Record the board's approval: group, code, deposit, first period, email.
    Kinds that require a countersignature get the manager's signature page.

    A SEPA mandate is not required. Collections of an agreement without an
    active mandate are created all the same and wait for one: they enter no
    run until a mandate is signed."""
    from re_sharing.resources.services_permanent_code import (
        create_permanent_code_for_organization,
    )

    from .mails import send_agreement_approved_email
    from .services_collections import create_deposit_collection
    from .services_collections import create_first_period_collection

    _require_decision_rights(user, agreement)
    if not agreement.has_complete_signed_document:
        msg = _("The signed contract is missing.")
        raise AgreementError(msg)

    organization = agreement.organization
    kind = agreement.kind
    countersigned = None
    if kind.requires_countersignature:
        countersigned = _countersigned_contract(user, agreement, signature)
    with transaction.atomic(), set_actor(user):
        if countersigned:
            agreement.signed_document = countersigned
        agreement.status = Agreement.Status.ACTIVE
        agreement.decided_at = decided_at
        agreement.decided_by = user
        organization.organization_groups.add(kind.organization_group)
        accesses = list(kind.accesses.all())
        if accesses:
            agreement.permanent_code = create_permanent_code_for_organization(
                organization.slug,
                user,
                name=f"{kind.name} {organization.name}",
                accesses=accesses,
            )
        agreement.save()
        create_deposit_collection(agreement)
        create_first_period_collection(agreement, decided_at)
        transaction.on_commit(
            lambda: send_agreement_approved_email.enqueue(agreement.id)
        )
    return agreement


def reject_agreement(user, agreement: Agreement, decided_at) -> Agreement:
    from .mails import send_agreement_rejected_email

    _require_decision_rights(user, agreement)
    with transaction.atomic(), set_actor(user):
        agreement.status = Agreement.Status.REJECTED
        agreement.decided_at = decided_at
        agreement.decided_by = user
        agreement.save()
        transaction.on_commit(
            lambda: send_agreement_rejected_email.enqueue(agreement.id)
        )
    return agreement


def _end_of_day(day):
    end = datetime.combine(day, time.max)
    return timezone.make_aware(end, timezone.get_current_timezone())


def end_agreement(user, agreement: Agreement, end_date=None) -> Agreement:
    """End an active agreement. ``user`` is ``None`` for the daily command."""
    from .mails import send_agreement_ended_email

    if user is not None and not manager_can_manage_agreement(user, agreement):
        raise PermissionDenied
    if agreement.status != Agreement.Status.ACTIVE:
        msg = _("Only active agreements can be ended.")
        raise AgreementError(msg)
    end_date = end_date or agreement.end_date or timezone.localdate()

    organization = agreement.organization
    group = agreement.kind.organization_group
    with transaction.atomic(), set_actor(user):
        agreement.end_date = end_date
        agreement.status = Agreement.Status.ENDED
        agreement.save()

        still_granted = (
            Agreement.objects.filter(
                organization=organization,
                status=Agreement.Status.ACTIVE,
                kind__organization_group=group,
            )
            .exclude(id=agreement.id)
            .exists()
        )
        if not still_granted:
            organization.organization_groups.remove(group)

        code = agreement.permanent_code
        if code is not None:
            code_end = _end_of_day(agreement.end_date)
            if code.validity_end is None or code.validity_end > code_end:
                code.validity_end = code_end
                code.save(update_fields=["validity_end"])

        _drop_collections_after(agreement)

        _create_deposit_refund(agreement)
        transaction.on_commit(lambda: send_agreement_ended_email.enqueue(agreement.id))
    return agreement


def _require_end_not_before_start(agreement: Agreement, end_date):
    if end_date < agreement.start_date:
        msg = _("The end date cannot be before the start date.")
        raise AgreementError(msg)


def _drop_collections_after(agreement: Agreement) -> None:
    """Remove collections for periods after the end date. Planned ones are
    deleted so they come back if the date moves later; notified ones were
    announced to the organization and are cancelled instead."""
    later = agreement.collections_of_agreement.filter(
        period_start__gt=agreement.end_date
    )
    later.filter(status=Collection.Status.PLANNED).delete()
    later.filter(status=Collection.Status.NOTIFIED).update(
        status=Collection.Status.CANCELLED,
        status_note=_("The agreement ends on %(date)s.")
        % {"date": formats.date_format(agreement.end_date, "SHORT_DATE_FORMAT")},
    )


def schedule_agreement_end(user, agreement: Agreement, end_date) -> Agreement:
    """Save a future end date. The agreement stays active with its group and
    code; the daily command ends it after the date."""
    if not manager_can_manage_agreement(user, agreement):
        raise PermissionDenied
    if agreement.status != Agreement.Status.ACTIVE:
        msg = _("Only active agreements can be ended.")
        raise AgreementError(msg)
    if end_date <= timezone.localdate():
        msg = _("A scheduled end date must be in the future.")
        raise AgreementError(msg)
    _require_end_not_before_start(agreement, end_date)

    with transaction.atomic(), set_actor(user):
        agreement.end_date = end_date
        agreement.save()
        _drop_collections_after(agreement)
    return agreement


def _create_deposit_refund(agreement: Agreement) -> Collection | None:
    deposit = agreement.collections_of_agreement.filter(
        kind=Collection.Kind.DEPOSIT,
        status__in=[Collection.Status.COLLECTED, Collection.Status.PAID],
    ).first()
    if deposit is None:
        return None
    return Collection.objects.get_or_create(
        agreement=agreement,
        kind=Collection.Kind.DEPOSIT_REFUND,
        period_start=agreement.end_date,
        defaults={
            "period_end": agreement.end_date,
            "due_date": agreement.end_date,
            "amount": deposit.amount,
            "mandate": None,
        },
    )[0]


def end_expired_agreements(today) -> list[Agreement]:
    expired = Agreement.objects.filter(
        status=Agreement.Status.ACTIVE, end_date__lt=today
    ).select_related("kind", "organization", "permanent_code")
    return [end_agreement(None, agreement) for agreement in expired]


# =============================================================================
# Managers: create, edit, delete
# =============================================================================


def manager_create_agreement(user, organization, kind, form) -> Agreement:
    """Enter a paper application (submitted) or an existing agreement (active).

    An active agreement only gets the kind's group; no code, no collections and
    no email, since it already runs outside the system. The daily job bills
    periods due after it was created.
    """
    if not manager_can_manage_kind(user, kind):
        raise PermissionDenied
    if not kind.is_active:
        msg = _("This kind of agreement is inactive.")
        raise AgreementError(msg)
    if organization.status != Organization.Status.CONFIRMED:
        msg = _("Only confirmed organizations can have agreements.")
        raise AgreementError(msg)
    _refuse_duplicate(organization, kind)

    data = form.cleaned_data
    status = data["status"]
    is_active = status == Agreement.Status.ACTIVE
    with transaction.atomic(), set_actor(user):
        agreement = Agreement.objects.create(
            organization=organization,
            kind=kind,
            status=status,
            amount=data["amount"],
            deposit_amount=data.get("deposit_amount"),
            start_date=data["start_date"],
            end_date=data.get("end_date"),
            contact_person_function=data.get("contact_person_function", ""),
            details=form.details(),
            signed_document=data.get("signed_document") or None,
            signed_on=data.get("signed_on"),
            notes=data.get("notes", ""),
            decided_at=(data.get("decided_at") or timezone.localdate())
            if is_active
            else None,
            decided_by=user if is_active else None,
        )
        if is_active:
            organization.organization_groups.add(kind.organization_group)
    return agreement


def manager_update_agreement(user, agreement: Agreement, form) -> Agreement:
    """Change the data of an open agreement. Existing collections keep their
    amounts; a new amount applies to collections created afterwards."""
    if not manager_can_manage_agreement(user, agreement):
        raise PermissionDenied
    if agreement.status not in (Agreement.Status.SUBMITTED, Agreement.Status.ACTIVE):
        msg = _("Closed agreements cannot be edited.")
        raise AgreementError(msg)

    data = form.cleaned_data
    previous_end = agreement.end_date
    with transaction.atomic(), set_actor(user):
        agreement.start_date = data["start_date"]
        agreement.amount = data["amount"]
        if "end_date" in form.fields:
            agreement.end_date = data.get("end_date")
        if "deposit_amount" in form.fields:
            agreement.deposit_amount = data.get("deposit_amount")
        agreement.contact_person_function = data.get("contact_person_function", "")
        agreement.notes = data.get("notes", "")
        agreement.details = {**agreement.details, **form.details()}
        agreement.save()
        if agreement.end_date and agreement.end_date != previous_end:
            _drop_collections_after(agreement)
    return agreement


def delete_agreement(user, agreement: Agreement) -> None:
    """Delete an untouched agreement with its mandates and stored documents."""
    from .selectors import agreement_can_be_deleted

    if not manager_can_manage_agreement(user, agreement):
        raise PermissionDenied
    if not agreement_can_be_deleted(agreement):
        msg = _(
            "Only submitted agreements without collections can be deleted. "
            "Reject or end it instead."
        )
        raise AgreementError(msg)

    mandates = list(agreement.mandates_of_agreement.all())
    files = [
        document
        for document in [agreement.signed_document]
        + [mandate.signed_document for mandate in mandates]
        if document
    ]
    stored = [(document.storage, document.name) for document in files]

    def remove_files():
        for storage, name in stored:
            storage.delete(name)

    with transaction.atomic(), set_actor(user):
        for mandate in mandates:
            mandate.delete()
        agreement.delete()
        transaction.on_commit(remove_files)
