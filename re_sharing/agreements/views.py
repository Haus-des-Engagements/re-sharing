from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import formats
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from re_sharing.organizations.models import Organization
from re_sharing.providers.decorators import manager_required

from . import documents
from . import selectors
from . import services
from . import services_collections
from .fields import detail_items
from .forms import ApplicationForm
from .forms import BuildRunForm
from .forms import CollectionNoteForm
from .forms import DecisionForm
from .forms import EndAgreementForm
from .forms import ManagerAgreementEditForm
from .forms import ManagerAgreementForm
from .forms import ManagerMandateForm
from .forms import MandateForm
from .forms import RevokeMandateForm
from .forms import SignDocumentForm
from .forms import UploadSignedDocumentForm
from .models import Agreement
from .models import AgreementKind
from .models import Collection
from .models import CollectionRun
from .models import SepaMandate
from .models import UnmatchedReturn
from .services import AgreementError


def _refused(request, error: AgreementError):
    messages.error(request, error.message)


# =============================================================================
# Organization users
# =============================================================================


@login_required
def organization_agreements_view(request, organization):
    organization = get_object_or_404(Organization, slug=organization)
    if not selectors.user_can_view_organization_agreements(request.user, organization):
        raise PermissionDenied

    is_member = selectors.is_confirmed_member(request.user, organization)
    can_apply = is_member and organization.status == Organization.Status.CONFIRMED
    context = {
        "organization": organization,
        "agreements": selectors.organization_agreements(organization),
        "open_kinds": (
            selectors.open_kinds_for_organization(organization) if can_apply else []
        ),
        "is_member": is_member,
    }
    return render(request, "agreements/organization_agreements.html", context)


@login_required
def apply_view(request, organization, kind):
    organization = get_object_or_404(Organization, slug=organization)
    kind = get_object_or_404(AgreementKind, slug=kind)
    if not selectors.is_confirmed_member(request.user, organization):
        raise PermissionDenied
    if organization.status != Organization.Status.CONFIRMED:
        messages.error(
            request,
            _(
                "Your organization must be confirmed before it can apply for an "
                "agreement."
            ),
        )
        return redirect("organizations:show-organization", organization.slug)
    if not (kind.is_active and kind.accepting_applications):
        raise PermissionDenied

    form = ApplicationForm(kind=kind, signing_for=organization.name)
    if request.method == "POST":
        form = ApplicationForm(
            data=request.POST, kind=kind, signing_for=organization.name
        )
        response = _submit_application(request, organization, kind, form)
        if response is not None:
            return response

    context = {"organization": organization, "kind": kind, "form": form}
    return render(request, "agreements/apply.html", context)


def _submit_application(request, organization, kind, form):
    if not form.is_valid():
        return None
    try:
        agreement = services.create_agreement(request.user, organization, kind, form)
    except AgreementError as error:
        form.add_error(None, error.message)
        return None
    messages.success(request, _("Your application was submitted."))
    return redirect(agreement.get_absolute_url())


def _agreement_for(request, agreement_uuid) -> Agreement:
    agreement = get_object_or_404(
        Agreement.objects.select_related("organization", "kind"), uuid=agreement_uuid
    )
    if not selectors.user_can_view_agreement(request.user, agreement):
        raise PermissionDenied
    return agreement


@login_required
def show_agreement_view(request, agreement):
    agreement = _agreement_for(request, agreement)
    is_manager = selectors.manager_can_manage_agreement(request.user, agreement)
    can_administer = selectors.user_can_administer_agreement(request.user, agreement)
    organization = agreement.organization
    is_member = selectors.is_confirmed_member(request.user, organization)
    # Members sign, managers upload: two forms that never share a page part.
    can_sign = selectors.contract_can_be_signed_online(request.user, agreement)
    can_upload = selectors.contract_can_be_uploaded(request.user, agreement)
    context = {
        "agreement": agreement,
        "details": detail_items(agreement),
        "collections": agreement.collections_of_agreement.all(),
        "mandates": agreement.mandates_of_agreement.all(),
        "open_mandate": agreement.open_mandate,
        "is_manager": is_manager,
        "can_delete": is_manager and selectors.agreement_can_be_deleted(agreement),
        "can_administer": can_administer,
        "is_member": is_member,
        "sign_form": SignDocumentForm(signing_for=organization.name)
        if can_sign
        else None,
        "upload_form": UploadSignedDocumentForm() if can_upload else None,
        "decision_form": _decision_form(
            agreement, initial={"decided_at": timezone.localdate()}
        ),
        "signatory_missing": agreement.kind.requires_countersignature
        and not selectors.signatory_title(request.user),
        "end_form": EndAgreementForm(initial={"end_date": agreement.end_date}),
        "end_scheduled": agreement.status == Agreement.Status.ACTIVE
        and agreement.end_date is not None,
        "is_open": agreement.status
        in (Agreement.Status.SUBMITTED, Agreement.Status.ACTIVE),
    }
    return render(request, "agreements/show_agreement.html", context)


def _decision_form(agreement, **kwargs) -> DecisionForm:
    """Kinds that require a countersignature are approved with a signature."""
    countersigned = agreement.kind.requires_countersignature
    signing_for = services.operator_name() if countersigned else None
    return DecisionForm(signing_for=signing_for, **kwargs)


def _show_form_errors(request, form):
    for errors in form.errors.values():
        for error in errors:
            messages.error(request, error)


@login_required
@require_POST
def sign_contract_view(request, agreement):
    """A member of the organization signs the contract online."""
    agreement = _agreement_for(request, agreement)
    form = SignDocumentForm(data=request.POST, signing_for=agreement.organization.name)
    if not form.is_valid():
        _show_form_errors(request, form)
        return redirect(agreement.get_absolute_url())
    try:
        services.sign_contract(request.user, agreement, form.signature)
    except AgreementError as error:
        _refused(request, error)
    else:
        messages.success(request, _("The contract was signed."))
    return redirect(agreement.get_absolute_url())


def _pdf_response(content: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = content_disposition_header(
        as_attachment=True, filename=filename
    )
    response["Cache-Control"] = "no-store"
    return response


@login_required
def contract_document_view(request, agreement):
    """The kind's contract template, prefilled with the agreement's data."""
    agreement = _agreement_for(request, agreement)
    if not selectors.user_can_administer_agreement(request.user, agreement):
        raise PermissionDenied
    if not selectors.contract_document_available(agreement):
        raise Http404
    person = agreement.contact_person
    if person is None and selectors.is_confirmed_member(
        request.user, agreement.organization
    ):
        person = request.user
    content = documents.prefilled_contract(agreement, person)
    filename = f"{agreement.kind.slug}-{agreement.organization.slug}.pdf"
    return _pdf_response(content, filename)


@login_required
def create_mandate_view(request, agreement):
    """A member of the organization adds a mandate by signing it."""
    agreement = _agreement_for(request, agreement)
    organization = agreement.organization
    if not selectors.is_confirmed_member(request.user, organization):
        raise PermissionDenied
    if agreement.open_mandate is not None:
        return redirect(agreement.open_mandate.get_absolute_url())

    form = MandateForm(signing_for=organization.name)
    if request.method == "POST":
        form = MandateForm(data=request.POST, signing_for=organization.name)
        if form.is_valid():
            try:
                mandate = services.create_mandate(request.user, agreement, form)
            except AgreementError as error:
                form.add_error(None, error.message)
            else:
                messages.success(request, _("The mandate was saved."))
                return redirect(mandate.get_absolute_url())

    context = {
        "agreement": agreement,
        "form": form,
        "mandate_statement": documents.mandate_statement(agreement),
    }
    return render(request, "agreements/create_mandate.html", context)


def _mandate_for(request, mandate_uuid) -> SepaMandate:
    mandate = get_object_or_404(
        SepaMandate.objects.select_related(
            "agreement__organization", "agreement__kind"
        ),
        uuid=mandate_uuid,
    )
    if not selectors.user_can_administer_agreement(request.user, mandate.agreement):
        raise PermissionDenied
    return mandate


@login_required
def show_mandate_view(request, mandate):
    mandate = _mandate_for(request, mandate)
    agreement = mandate.agreement
    is_manager = selectors.manager_can_manage_agreement(request.user, agreement)
    awaits_document = not mandate.signed_document and mandate.revoked_on is None
    # Members sign, managers upload: two forms that never share a page part.
    can_sign = awaits_document and selectors.member_can_sign_mandate(
        request.user, mandate
    )
    context = {
        "mandate": mandate,
        "agreement": agreement,
        "iban": mandate.iban if is_manager else mandate.masked_iban,
        "is_manager": is_manager,
        "sign_form": SignDocumentForm(signing_for=agreement.organization.name)
        if can_sign
        else None,
        "mandate_statement": documents.mandate_statement(agreement),
        "upload_form": UploadSignedDocumentForm()
        if is_manager and awaits_document
        else None,
        "revoke_form": RevokeMandateForm(initial={"revoked_on": timezone.localdate()}),
    }
    return render(request, "agreements/show_mandate.html", context)


@login_required
@require_POST
def sign_mandate_view(request, mandate):
    """A member of the organization signs the mandate online."""
    mandate = _mandate_for(request, mandate)
    form = SignDocumentForm(
        data=request.POST, signing_for=mandate.agreement.organization.name
    )
    if not form.is_valid():
        _show_form_errors(request, form)
        return redirect(mandate.get_absolute_url())
    try:
        services.sign_mandate(request.user, mandate, form.signature)
    except AgreementError as error:
        _refused(request, error)
    else:
        messages.success(request, _("The mandate was signed."))
    return redirect(mandate.get_absolute_url())


# =============================================================================
# Managers
# =============================================================================


@manager_required
def manager_list_agreements_view(request):
    status = request.GET.get("status") or None
    kind = request.GET.get("kind") or None
    mandate = request.GET.get("mandate") or None
    context = {
        "agreements": selectors.manager_agreements(
            request.user, status=status, kind=kind, mandate=mandate
        ),
        "kinds": selectors.manager_kinds(request.user),
        "statuses": Agreement.Status.choices,
        "mandate_choices": [
            (selectors.WITH_MANDATE, _("with SEPA mandate")),
            (selectors.WITHOUT_MANDATE, _("without SEPA mandate")),
        ],
        "selected_status": status,
        "selected_kind": kind,
        "selected_mandate": mandate,
        "submitted_count": selectors.manager_submitted_agreements_count(request.user),
    }
    return render(request, "agreements/manager_list_agreements.html", context)


@manager_required
def manager_new_agreement_view(request):
    """Step one: the kind decides which fields the agreement has."""
    context = {
        "kinds": selectors.manager_creatable_kinds(request.user),
        "organization": request.GET.get("organization", ""),
    }
    return render(request, "agreements/manager_new_agreement.html", context)


@manager_required
def manager_create_agreement_view(request, kind):
    kind = get_object_or_404(selectors.manager_creatable_kinds(request.user), slug=kind)
    initial = {"decided_at": timezone.localdate()}
    organization_slug = request.GET.get("organization")
    if organization_slug:
        initial["organization"] = Organization.objects.filter(
            slug=organization_slug
        ).first()

    form = ManagerAgreementForm(kind=kind, initial=initial)
    if request.method == "POST":
        form = ManagerAgreementForm(data=request.POST, files=request.FILES, kind=kind)
        if form.is_valid():
            try:
                agreement = services.manager_create_agreement(
                    request.user, form.cleaned_data["organization"], kind, form
                )
            except AgreementError as error:
                form.add_error(None, error.message)
            else:
                messages.success(request, _("The agreement was created."))
                return redirect(agreement.get_absolute_url())

    context = {"kind": kind, "form": form}
    return render(request, "agreements/manager_agreement_form.html", context)


def _managed_agreement(request, agreement_uuid) -> Agreement:
    agreement = get_object_or_404(
        Agreement.objects.select_related("organization", "kind"), uuid=agreement_uuid
    )
    if not selectors.manager_can_manage_agreement(request.user, agreement):
        raise PermissionDenied
    return agreement


@manager_required
def manager_edit_agreement_view(request, agreement):
    agreement = _managed_agreement(request, agreement)
    if agreement.status not in (Agreement.Status.SUBMITTED, Agreement.Status.ACTIVE):
        messages.error(request, _("Closed agreements cannot be edited."))
        return redirect(agreement.get_absolute_url())

    form = ManagerAgreementEditForm(agreement=agreement)
    if request.method == "POST":
        form = ManagerAgreementEditForm(data=request.POST, agreement=agreement)
        if form.is_valid():
            try:
                services.manager_update_agreement(request.user, agreement, form)
            except AgreementError as error:
                form.add_error(None, error.message)
            else:
                messages.success(request, _("The agreement was saved."))
                return redirect(agreement.get_absolute_url())

    context = {"kind": agreement.kind, "agreement": agreement, "form": form}
    return render(request, "agreements/manager_agreement_form.html", context)


@manager_required
def manager_delete_agreement_view(request, agreement):
    agreement = _managed_agreement(request, agreement)
    if not selectors.agreement_can_be_deleted(agreement):
        messages.error(
            request,
            _(
                "Only submitted agreements without collections can be deleted. "
                "Reject or end it instead."
            ),
        )
        return redirect(agreement.get_absolute_url())

    if request.method == "POST":
        organization = agreement.organization
        services.delete_agreement(request.user, agreement)
        messages.success(request, _("The agreement was deleted."))
        return redirect(
            "agreements:organization-agreements", organization=organization.slug
        )

    context = {
        "agreement": agreement,
        "mandates": agreement.mandates_of_agreement.all(),
    }
    return render(request, "agreements/manager_delete_agreement.html", context)


def _manager_action(request, agreement_uuid, action):
    agreement = get_object_or_404(Agreement, uuid=agreement_uuid)
    try:
        action(agreement)
    except AgreementError as error:
        _refused(request, error)
    return redirect(agreement.get_absolute_url())


@manager_required
@require_POST
def manager_decide_agreement_view(request, agreement, decision):
    approving = decision == "approve"
    item = get_object_or_404(Agreement.objects.select_related("kind"), uuid=agreement)
    # Only an approval is countersigned; a rejection needs the date alone.
    form = (
        _decision_form(item, data=request.POST)
        if approving
        else DecisionForm(data=request.POST)
    )
    if not form.is_valid():
        if "decided_at" in form.errors:
            messages.error(request, _("Enter the date of the board decision."))
        else:
            _show_form_errors(request, form)
        return redirect("agreements:show-agreement", agreement)
    decided_at = form.cleaned_data["decided_at"]

    def decide(item):
        if approving:
            services.approve_agreement(request.user, item, decided_at, form.signature)
        else:
            services.reject_agreement(request.user, item, decided_at)
        messages.success(request, _("The decision was recorded."))

    return _manager_action(request, agreement, decide)


@manager_required
@require_POST
def manager_end_agreement_view(request, agreement):
    form = EndAgreementForm(data=request.POST)
    if not form.is_valid():
        messages.error(request, _("Enter a valid end date."))
        return redirect("agreements:show-agreement", agreement)
    end_date = form.cleaned_data["end_date"] or timezone.localdate()

    def end(item):
        if end_date > timezone.localdate():
            services.schedule_agreement_end(request.user, item, end_date)
            messages.success(
                request,
                _("The agreement ends on %(date)s and stays active until then.")
                % {"date": formats.date_format(end_date, "SHORT_DATE_FORMAT")},
            )
        else:
            services.end_agreement(request.user, item, end_date)
            messages.success(request, _("The agreement was ended."))

    return _manager_action(request, agreement, end)


@manager_required
@require_POST
def manager_upload_contract_view(request, agreement):
    """The scan of a contract that was signed by hand."""
    agreement = _managed_agreement(request, agreement)
    form = UploadSignedDocumentForm(data=request.POST, files=request.FILES)
    if not form.is_valid():
        _show_form_errors(request, form)
        return redirect(agreement.get_absolute_url())
    try:
        services.upload_signed_contract(request.user, agreement, form)
    except AgreementError as error:
        _refused(request, error)
    else:
        messages.success(request, _("The signed contract was uploaded."))
    return redirect(agreement.get_absolute_url())


@manager_required
def manager_create_mandate_view(request, agreement):
    """A mandate that is signed on paper: with the scan, or the bank data
    first, the mandate to print with its reference and the scan later."""
    agreement = _managed_agreement(request, agreement)
    if agreement.open_mandate is not None:
        return redirect(agreement.open_mandate.get_absolute_url())

    form = ManagerMandateForm()
    if request.method == "POST":
        form = ManagerMandateForm(data=request.POST, files=request.FILES)
        if form.is_valid():
            try:
                if "preview" in request.POST:
                    # The generated mandate with the entered data; nothing is saved.
                    mandate = services.manager_mandate_from_form(
                        request.user, agreement, form
                    )
                    return _mandate_pdf(mandate)
                mandate = services.manager_create_mandate(request.user, agreement, form)
            except AgreementError as error:
                form.add_error(None, error.message)
            else:
                messages.success(request, _("The mandate was saved."))
                return redirect(mandate.get_absolute_url())

    context = {"agreement": agreement, "form": form}
    return render(request, "agreements/manager_create_mandate.html", context)


def _mandate_pdf(mandate) -> HttpResponse:
    content = documents.render_mandate(mandate)
    return _pdf_response(content, mandate.document_filename(timezone.localdate()))


def _managed_mandate(request, mandate_uuid) -> SepaMandate:
    mandate = get_object_or_404(
        SepaMandate.objects.select_related(
            "agreement__organization", "agreement__kind"
        ),
        uuid=mandate_uuid,
    )
    if not selectors.manager_can_manage_agreement(request.user, mandate.agreement):
        raise PermissionDenied
    return mandate


@manager_required
def manager_mandate_document_view(request, mandate):
    """The generated mandate with reference and bank data, to have it signed
    on paper. Carries the IBAN."""
    mandate = _managed_mandate(request, mandate)
    if mandate.revoked_on is not None:
        raise Http404
    return _mandate_pdf(mandate)


@manager_required
@require_POST
def manager_upload_mandate_view(request, mandate):
    """The scan of a mandate that was signed by hand."""
    mandate = _managed_mandate(request, mandate)
    form = UploadSignedDocumentForm(data=request.POST, files=request.FILES)
    if not form.is_valid():
        _show_form_errors(request, form)
        return redirect(mandate.get_absolute_url())
    try:
        services.upload_signed_mandate(request.user, mandate, form)
    except AgreementError as error:
        _refused(request, error)
    else:
        messages.success(request, _("The signed mandate was uploaded."))
    return redirect(mandate.get_absolute_url())


@manager_required
@require_POST
def manager_revoke_mandate_view(request, mandate):
    mandate = get_object_or_404(SepaMandate, uuid=mandate)
    form = RevokeMandateForm(data=request.POST)
    if form.is_valid():
        try:
            services.revoke_mandate(
                request.user, mandate, form.cleaned_data["revoked_on"]
            )
        except AgreementError as error:
            _refused(request, error)
        else:
            messages.success(request, _("The mandate was revoked."))
    return redirect(mandate.get_absolute_url())


@manager_required
def manager_collections_view(request):
    status = request.GET.get("status") or None
    kind = request.GET.get("kind") or None
    agreement_kind = request.GET.get("agreement_kind") or None
    today = timezone.localdate()
    context = {
        "collections": selectors.manager_collections(
            request.user, status=status, kind=kind, agreement_kind=agreement_kind
        ),
        "attention": selectors.manager_attention_collections(request.user, today=today),
        "runs_not_uploaded": selectors.runs_not_uploaded(),
        "unmatched_returns": UnmatchedReturn.objects.filter(resolved=False),
        "statuses": Collection.Status.choices,
        "kinds": Collection.Kind.choices,
        "agreement_kinds": selectors.manager_kinds(request.user),
        "selected": {
            "status": status,
            "kind": kind,
            "agreement_kind": agreement_kind,
        },
        "note_form": CollectionNoteForm(),
    }
    return render(request, "agreements/manager_collections.html", context)


@manager_required
@require_POST
def manager_collection_action_view(request, collection, action):
    collection = get_object_or_404(Collection, uuid=collection)
    note = request.POST.get("note", "")
    try:
        if action == "paid":
            services_collections.mark_collection_paid(request.user, collection, note)
        elif action == "cancel":
            services_collections.cancel_collection(request.user, collection, note)
        else:
            services_collections.invoice_returned_collection(request.user, collection)
    except AgreementError as error:
        _refused(request, error)
    else:
        messages.success(request, _("The collection was updated."))
    return redirect("agreements:manager-collections")


@manager_required
def manager_runs_view(request):
    form = BuildRunForm(initial={"collection_date": timezone.localdate()})
    if request.method == "POST":
        form = BuildRunForm(data=request.POST)
        if form.is_valid():
            try:
                services_collections.build_collection_run(
                    request.user, form.cleaned_data["collection_date"]
                )
            except AgreementError as error:
                _refused(request, error)
            else:
                messages.success(request, _("The SEPA file was created."))
                return redirect("agreements:manager-runs")

    context = {"runs": selectors.manager_runs(), "form": form}
    return render(request, "agreements/manager_runs.html", context)


@manager_required
@require_POST
def manager_run_action_view(request, run, action):
    run = get_object_or_404(CollectionRun, uuid=run)
    try:
        if action == "uploaded":
            services_collections.mark_run_uploaded(request.user, run)
            messages.success(request, _("The run is marked as uploaded."))
        else:
            services_collections.delete_collection_run(request.user, run)
            messages.success(request, _("The run was deleted."))
    except AgreementError as error:
        _refused(request, error)
    return redirect("agreements:manager-runs")
