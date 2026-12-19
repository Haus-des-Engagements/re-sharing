"""Pages of the lending app for managers and staff."""

from datetime import date

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.http import HttpRequest
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_http_methods

from re_sharing.lending import selectors
from re_sharing.lending import services
from re_sharing.lending.forms import ItemForm
from re_sharing.lending.forms import ItemImageForm
from re_sharing.lending.forms import LoanCommentForm
from re_sharing.lending.forms import LoanLineAmountForm
from re_sharing.lending.forms import LoanLineForm
from re_sharing.lending.models import Item
from re_sharing.lending.models import ItemImage
from re_sharing.lending.models import Loan
from re_sharing.lending.views import is_htmx
from re_sharing.lending.views import redirect_also_for_htmx
from re_sharing.providers.decorators import manager_required

STATUS_FILTERS = {*(str(status.value) for status in Loan.Status), "all"}
DEFAULT_STATUS_FILTER = str(Loan.Status.CONFIRMED.value)

# ---- loans ------------------------------------------------------------------


@require_http_methods(["GET"])
@manager_required
def manager_list_loans_view(request: HttpRequest) -> HttpResponse:
    """The loans of all organizations with filters."""
    status = request.GET.get("status", DEFAULT_STATUS_FILTER)
    if status not in STATUS_FILTERS:
        status = DEFAULT_STATUS_FILTER
    organization_search = request.GET.get("organization_search", "")
    period_type = request.GET.get("period_type", "all")
    date_filter = request.GET.get("date_filter", "")
    show_past = bool(request.GET.get("show_past_bookings"))
    try:
        day = date.fromisoformat(date_filter)
    except ValueError:
        day = None

    context = {
        "loans": selectors.manager_filter_loans(
            status=status,
            organization_search=organization_search,
            period_type=period_type,
            date_filter=day,
            show_past=show_past,
        ),
        "selected_status": status,
        "organization_search": organization_search,
        "period_type": period_type,
        "date_filter": date_filter,
        "show_past_bookings": show_past,
    }
    if is_htmx(request):
        return render(request, "lending/manager-list-loans.html#loan-list", context)
    return render(request, "lending/manager-list-loans.html", context)


def _get_loan(slug: str) -> Loan:
    loan = selectors.get_loan_with_lines(slug)
    if loan is None:
        raise Http404
    return loan


@require_http_methods(["GET"])
@manager_required
def manager_show_loan_view(request: HttpRequest, slug: str) -> HttpResponse:
    loan = _get_loan(slug)
    return render(
        request,
        "lending/manager-show-loan.html",
        {
            "loan": loan,
            "lines": loan.loanlines_of_loan.all(),
            "line_form": None if _is_cancelled(loan) else LoanLineForm(),
            "comments": selectors.get_loan_comments(loan),
            "comment_form": LoanCommentForm(),
        },
    )


def _is_cancelled(loan: Loan) -> bool:
    return loan.status == Loan.Status.CANCELLED


def _act_on_loan(request: HttpRequest, slug: str, action, success) -> HttpResponse:
    """Confirm or cancel a loan. From the list (htmx) the row is rendered anew,
    otherwise the page of the loan is shown."""
    try:
        action(user=request.user, slug=slug)
        outcome = (messages.SUCCESS, success)
    except ValidationError as error:
        outcome = (messages.ERROR, error.messages[0])
    if is_htmx(request):
        # the row shows the outcome; a message would only appear on a later page
        return render(
            request,
            "lending/manager-list-loans.html#loan-row",
            {"loan": _get_loan(slug)},
        )
    messages.add_message(request, *outcome)
    return redirect("lending:manager-show-loan", slug=slug)


@require_http_methods(["POST"])
@manager_required
def manager_confirm_loan_view(request: HttpRequest, slug: str) -> HttpResponse:
    return _act_on_loan(
        request, slug, services.manager_confirm_loan, _("Equipment booking confirmed.")
    )


@require_http_methods(["POST"])
@manager_required
def manager_cancel_loan_view(request: HttpRequest, slug: str) -> HttpResponse:
    return _act_on_loan(
        request, slug, services.manager_cancel_loan, _("Equipment booking cancelled.")
    )


@require_http_methods(["POST"])
@manager_required
def manager_cancel_loan_line_view(
    request: HttpRequest, slug: str, line_id: int
) -> HttpResponse:
    try:
        services.manager_cancel_loan_line(user=request.user, slug=slug, line_id=line_id)
        messages.success(request, _("Item cancelled."))
    except ValidationError as error:
        messages.error(request, error.messages[0])
    return redirect_also_for_htmx(
        request, reverse("lending:manager-show-loan", args=[slug])
    )


def _correct_loan(
    request: HttpRequest, slug: str, form, correct, success
) -> HttpResponse:
    """Apply a correction with the data of a form and show the page of the
    loan with a message: the success, the first error of the form or the
    refusal of the service."""
    if form.is_valid():
        try:
            correct(form.cleaned_data)
            messages.success(request, success)
        except ValidationError as error:
            messages.error(request, error.messages[0])
    else:
        field, errors = next(iter(form.errors.items()))
        messages.error(request, f"{form[field].label}: {errors[0]}")
    return redirect("lending:manager-show-loan", slug=slug)


@require_http_methods(["POST"])
@manager_required
def manager_add_loan_line_view(request: HttpRequest, slug: str) -> HttpResponse:
    def add_line(data: dict) -> None:
        services.manager_add_loan_line(
            user=request.user,
            slug=slug,
            item_id=data["item"].pk,
            quantity=data["quantity"],
            total_amount=data["total_amount"],
        )

    return _correct_loan(
        request, slug, LoanLineForm(request.POST), add_line, _("Item added.")
    )


@require_http_methods(["POST"])
@manager_required
def manager_set_loan_line_amount_view(
    request: HttpRequest, slug: str, line_id: int
) -> HttpResponse:
    def set_amount(data: dict) -> None:
        services.manager_set_loan_line_amount(
            user=request.user,
            slug=slug,
            line_id=line_id,
            total_amount=data["total_amount"],
        )

    return _correct_loan(
        request,
        slug,
        LoanLineAmountForm(request.POST),
        set_amount,
        _("Amount changed."),
    )


@require_http_methods(["POST"])
@manager_required
def manager_add_loan_comment_view(request: HttpRequest, slug: str) -> HttpResponse:
    def add_comment(data: dict) -> None:
        services.manager_add_loan_comment(
            user=request.user, slug=slug, text=data["text"]
        )

    return _correct_loan(
        request, slug, LoanCommentForm(request.POST), add_comment, _("Comment added.")
    )


# ---- items ------------------------------------------------------------------


@require_http_methods(["GET"])
@manager_required
def manager_list_items_view(request: HttpRequest) -> HttpResponse:
    return render(
        request, "lending/manager-list-items.html", {"items": Item.objects.all()}
    )


@require_http_methods(["GET"])
@manager_required
def manager_show_item_view(request: HttpRequest, slug: str) -> HttpResponse:
    item = get_object_or_404(Item, slug=slug)
    return render(
        request,
        "lending/manager-show-item.html",
        {
            "item": item,
            "images": item.itemimages_of_item.all(),
            "image_form": ItemImageForm(),
        },
    )


@require_http_methods(["GET", "POST"])
@manager_required
def manager_create_item_view(request: HttpRequest) -> HttpResponse:
    form = ItemForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        messages.success(request, _("Item created."))
        return redirect(item)
    return render(request, "lending/manager-edit-item.html", {"form": form})


@require_http_methods(["GET", "POST"])
@manager_required
def manager_edit_item_view(request: HttpRequest, slug: str) -> HttpResponse:
    item = get_object_or_404(Item, slug=slug)
    form = ItemForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        messages.success(request, _("Item updated."))
        return redirect(item)
    return render(
        request, "lending/manager-edit-item.html", {"form": form, "item": item}
    )


@require_http_methods(["POST"])
@manager_required
def manager_add_item_image_view(request: HttpRequest, slug: str) -> HttpResponse:
    item = get_object_or_404(Item, slug=slug)
    form = ItemImageForm(request.POST, request.FILES)
    if form.is_valid():
        image = form.save(commit=False)
        image.item = item
        image.save()
        messages.success(request, _("Image uploaded."))
    else:
        messages.error(request, _("Invalid image."))
    return redirect(item)


@require_http_methods(["POST"])
@manager_required
def manager_delete_item_image_view(
    request: HttpRequest, slug: str, image_id: int
) -> HttpResponse:
    item = get_object_or_404(Item, slug=slug)
    get_object_or_404(ItemImage, pk=image_id, item=item).delete()
    messages.success(request, _("Image deleted."))
    return redirect(item)


# ---- report -----------------------------------------------------------------


@require_http_methods(["GET"])
@staff_member_required
def show_report_view(request: HttpRequest) -> HttpResponse:
    """What was lent per item and month of a year."""
    try:
        selected_year = int(request.GET.get("year", ""))
    except ValueError:
        selected_year = timezone.localdate().year

    context = {
        "available_years": selectors.get_report_years(),
        "selected_year": selected_year,
        "months": range(1, 13),
        **selectors.get_lending_report(year=selected_year),
    }
    if is_htmx(request):
        return render(request, "lending/show-report.html#report-content", context)
    return render(request, "lending/show-report.html", context)
