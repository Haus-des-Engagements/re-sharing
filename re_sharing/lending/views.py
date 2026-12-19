"""Pages of the lending app for borrowers."""

from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import HttpRequest
from django.http import HttpResponse
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_http_methods

from re_sharing.lending import selectors
from re_sharing.lending import services
from re_sharing.organizations.models import Organization

SESSION_KEY = "loan_request"
LOANS_PER_PAGE = 20
ERROR_TITLES = {
    "login_required": _("Login required"),
    "not_eligible": _("Borrowing not available"),
    "paused": _("Lending is paused"),
}


def is_htmx(request: HttpRequest) -> bool:
    return bool(request.headers.get("HX-Request"))


def redirect_also_for_htmx(request: HttpRequest, url: str) -> HttpResponse:
    """Redirect the whole page, also when the request came from htmx."""
    if is_htmx(request):
        response = HttpResponse()
        response["HX-Redirect"] = url
        return response
    return redirect(url)


def _parse_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        return None


@require_http_methods(["GET"])
def create_loan_view(request: HttpRequest) -> HttpResponse:
    """The borrow page: dates, organization and the items with their stock.
    Visitors see it too; borrowing needs a login. While lending is paused it
    shows why and offers no way on."""
    pickup_date = _parse_date(request.GET.get("pickup_date"))
    return_date = _parse_date(request.GET.get("return_date"))
    if not (pickup_date and return_date):
        pickup_date = return_date = None

    organizations = selectors.get_organizations_to_borrow_for(request.user)
    pickup_slots = selectors.get_pickup_slots()
    return_slots = selectors.get_return_slots()
    context = {
        "items": selectors.get_items_with_availability(
            request.user, pickup_date, return_date
        ),
        "organizations": organizations,
        "pickup_slots": pickup_slots,
        "return_slots": return_slots,
        "pickup_days": [slot.weekday for slot in pickup_slots],
        "return_days": [slot.weekday for slot in return_slots],
        "pickup_date": pickup_date.isoformat() if pickup_date else None,
        "return_date": return_date.isoformat() if return_date else None,
        "closure_ranges": selectors.get_closure_ranges(),
        "show_login_notice": not organizations.exists(),
        "pauses": list(selectors.get_active_pauses()),
    }
    if is_htmx(request):
        return render(request, "lending/create-loan.html#item-list", context)
    return render(request, "lending/create-loan.html", context)


@require_http_methods(["GET", "POST"])
def preview_loan_view(request: HttpRequest) -> HttpResponse:
    """
    POST from the borrow page: check the request and keep it in the session.
    GET: show the preview of the kept request.
    POST with `confirm`: create the loan.
    """
    if request.method == "GET":
        return _show_preview(request)
    if request.POST.get("confirm"):
        return _confirm_loan(request)
    return _keep_loan_request(request)


def _refuse(request: HttpRequest, title, message) -> HttpResponse:
    if is_htmx(request):
        return render(
            request,
            "lending/loan-refused-modal.html",
            {"modal_title": title, "modal_message": message},
        )
    messages.error(request, message)
    return redirect("lending:create-loan")


def _refuse_for(request: HttpRequest, error: Exception) -> HttpResponse:
    if isinstance(error, ValidationError):
        title = ERROR_TITLES.get(error.code, _("Booking error"))
        return _refuse(request, title, error.messages[0])
    return _refuse(request, _("Booking error"), str(error))


def _parse_quantities(data) -> dict[int, int]:
    quantities = {}
    for key, value in data.items():
        if key.startswith("quantity_"):
            try:
                quantities[int(key.removeprefix("quantity_"))] = int(value)
            except ValueError:
                continue
    return {item_id: qty for item_id, qty in quantities.items() if qty > 0}


def _keep_loan_request(request: HttpRequest) -> HttpResponse:
    pickup_date = request.POST.get("pickup_date")
    return_date = request.POST.get("return_date")
    organization_id = request.POST.get("organization")
    if not (pickup_date and return_date and organization_id):
        return _refuse(
            request, _("Booking error"), _("Please fill in all required fields.")
        )
    try:
        loan_request = {
            "pickup_date": date.fromisoformat(pickup_date).isoformat(),
            "return_date": date.fromisoformat(return_date).isoformat(),
            "organization_id": Organization.objects.get(pk=organization_id).pk,
            "quantities": {
                str(item_id): quantity
                for item_id, quantity in _parse_quantities(request.POST).items()
            },
        }
        services.build_loan_request(user=request.user, **_arguments(loan_request))
    except (ValueError, Organization.DoesNotExist):
        return _refuse(request, _("Booking error"), _("Invalid data provided."))
    except (ValidationError, PermissionDenied) as error:
        return _refuse_for(request, error)

    request.session[SESSION_KEY] = loan_request
    return redirect_also_for_htmx(request, reverse("lending:preview-loan"))


def _arguments(loan_request: dict) -> dict:
    """The kept request in the form the services take it."""
    return {
        "organization": Organization.objects.get(pk=loan_request["organization_id"]),
        "pickup_date": date.fromisoformat(loan_request["pickup_date"]),
        "return_date": date.fromisoformat(loan_request["return_date"]),
        "quantities": {
            int(item_id): quantity
            for item_id, quantity in loan_request["quantities"].items()
        },
    }


def _show_preview(request: HttpRequest) -> HttpResponse:
    kept = request.session.get(SESSION_KEY)
    if not kept:
        return redirect("lending:create-loan")
    try:
        loan_request = services.build_loan_request(
            user=request.user, **_arguments(kept)
        )
    except (ValidationError, PermissionDenied, Organization.DoesNotExist) as error:
        del request.session[SESSION_KEY]
        return _refuse_for(request, error)
    return render(request, "lending/preview-loan.html", {"loan_request": loan_request})


@login_required
def _confirm_loan(request: HttpRequest) -> HttpResponse:
    kept = request.session.pop(SESSION_KEY, None)
    if not kept:
        return redirect("lending:create-loan")
    try:
        loan = services.create_loan(user=request.user, **_arguments(kept))
    except (ValidationError, PermissionDenied, Organization.DoesNotExist) as error:
        return _refuse_for(request, error)
    messages.success(request, _("Equipment booking successfully!"))
    return redirect(loan)


@require_http_methods(["GET"])
@login_required
def list_loans_view(request: HttpRequest) -> HttpResponse:
    """All loans of the user's organizations, newest first."""
    paginator = Paginator(
        selectors.get_loans_of_user_organizations(request.user), LOANS_PER_PAGE
    )
    loans = paginator.get_page(request.GET.get("page"))
    return render(request, "lending/list-loans.html", {"loans": loans})


@require_http_methods(["GET"])
@login_required
def show_loan_view(request: HttpRequest, slug: str) -> HttpResponse:
    loan = services.get_loan_for_user(user=request.user, slug=slug)
    return render(
        request,
        "lending/show-loan.html",
        {
            "loan": loan,
            "lines": loan.loanlines_of_loan.select_related("item"),
            "comments": selectors.get_loan_comments(loan),
        },
    )


@require_http_methods(["POST"])
@login_required
def cancel_loan_view(request: HttpRequest, slug: str) -> HttpResponse:
    try:
        services.cancel_loan(user=request.user, slug=slug)
        messages.success(request, _("Equipment booking cancelled successfully."))
    except ValidationError as error:
        messages.error(request, error.messages[0])
    return redirect_also_for_htmx(request, reverse("lending:show-loan", args=[slug]))


@require_http_methods(["POST"])
@login_required
def cancel_loan_line_view(
    request: HttpRequest, slug: str, line_id: int
) -> HttpResponse:
    try:
        services.cancel_loan_line(user=request.user, slug=slug, line_id=line_id)
        messages.success(request, _("Item cancelled successfully."))
    except ValidationError as error:
        messages.error(request, error.messages[0])
    return redirect_also_for_htmx(request, reverse("lending:show-loan", args=[slug]))
