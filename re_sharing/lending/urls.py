from django.urls import path

from . import views
from . import views_manager
from .decorators import lending_enabled_required

app_name = "lending"


def lending_path(route: str, view, name: str):
    """A route that answers "not found" when lending is switched off."""
    return path(route, lending_enabled_required(view), name=name)


urlpatterns = [
    lending_path("", views.create_loan_view, name="create-loan"),
    lending_path("preview/", views.preview_loan_view, name="preview-loan"),
    lending_path("loans/", views.list_loans_view, name="list-loans"),
    lending_path("loans/<slug:slug>/", views.show_loan_view, name="show-loan"),
    lending_path(
        "loans/<slug:slug>/cancel/", views.cancel_loan_view, name="cancel-loan"
    ),
    lending_path(
        "loans/<slug:slug>/lines/<int:line_id>/cancel/",
        views.cancel_loan_line_view,
        name="cancel-loan-line",
    ),
    lending_path(
        "manager/loans/",
        views_manager.manager_list_loans_view,
        name="manager-list-loans",
    ),
    lending_path(
        "manager/loans/<slug:slug>/",
        views_manager.manager_show_loan_view,
        name="manager-show-loan",
    ),
    lending_path(
        "manager/loans/<slug:slug>/confirm/",
        views_manager.manager_confirm_loan_view,
        name="manager-confirm-loan",
    ),
    lending_path(
        "manager/loans/<slug:slug>/cancel/",
        views_manager.manager_cancel_loan_view,
        name="manager-cancel-loan",
    ),
    lending_path(
        "manager/loans/<slug:slug>/lines/add/",
        views_manager.manager_add_loan_line_view,
        name="manager-add-loan-line",
    ),
    lending_path(
        "manager/loans/<slug:slug>/lines/<int:line_id>/cancel/",
        views_manager.manager_cancel_loan_line_view,
        name="manager-cancel-loan-line",
    ),
    lending_path(
        "manager/loans/<slug:slug>/lines/<int:line_id>/amount/",
        views_manager.manager_set_loan_line_amount_view,
        name="manager-set-loan-line-amount",
    ),
    lending_path(
        "manager/loans/<slug:slug>/comments/add/",
        views_manager.manager_add_loan_comment_view,
        name="manager-add-loan-comment",
    ),
    lending_path(
        "manager/items/",
        views_manager.manager_list_items_view,
        name="manager-list-items",
    ),
    lending_path(
        "manager/items/new/",
        views_manager.manager_create_item_view,
        name="manager-create-item",
    ),
    lending_path(
        "manager/items/<slug:slug>/",
        views_manager.manager_show_item_view,
        name="manager-show-item",
    ),
    lending_path(
        "manager/items/<slug:slug>/edit/",
        views_manager.manager_edit_item_view,
        name="manager-edit-item",
    ),
    lending_path(
        "manager/items/<slug:slug>/images/add/",
        views_manager.manager_add_item_image_view,
        name="manager-add-item-image",
    ),
    lending_path(
        "manager/items/<slug:slug>/images/<int:image_id>/delete/",
        views_manager.manager_delete_item_image_view,
        name="manager-delete-item-image",
    ),
    lending_path("manager/report/", views_manager.show_report_view, name="show-report"),
]
