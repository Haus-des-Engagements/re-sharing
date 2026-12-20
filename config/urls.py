# ruff: noqa
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include
from django.urls import path
from django.views import defaults as default_views
from django.views.generic import RedirectView
from django.views.generic import TemplateView

from re_sharing.dashboards.views import home_view
from re_sharing.lending.decorators import lending_enabled_required
from re_sharing.organizations.apis import list_public_organizations_api

urlpatterns = [
    path("", home_view, name="home"),
    path("hijack/", include("hijack.urls")),
    path(
        "about/",
        TemplateView.as_view(template_name="pages/about.html"),
        name="about",
    ),
    # Django Admin, use {% url 'admin:index' %}
    path(settings.ADMIN_URL, admin.site.urls),
    # User management
    path("users/", include("re_sharing.users.urls", namespace="users")),
    path("resources/", include("re_sharing.resources.urls", namespace="resources")),
    path("accounts/", include("allauth.urls")),
    # Your stuff: custom urls includes go here
    # Lending moved from the bookings into an app of its own; old links keep
    # working, unless lending is switched off.
    *[
        path(
            old_route,
            lending_enabled_required(
                RedirectView.as_view(
                    pattern_name=new_name, permanent=True, query_string=True
                )
            ),
        )
        for old_route, new_name in [
            ("bookings/items/", "lending:create-loan"),
            ("bookings/items/preview/", "lending:preview-loan"),
            ("bookings/items/<slug:slug>/", "lending:show-loan"),
            ("bookings/manager/items/", "lending:manager-list-loans"),
            ("bookings/manager/items/<slug:slug>/", "lending:manager-show-loan"),
        ]
    ],
    path("bookings/", include("re_sharing.bookings.urls", namespace="bookings")),
    path(
        "organizations/",
        include("re_sharing.organizations.urls", namespace="organizations"),
    ),
    path(
        "api/v1/organizations/",
        list_public_organizations_api,
        name="api-list-organizations",
    ),
    path("tinymce/", include("tinymce.urls")),
    path("dashboard/", include("re_sharing.dashboards.urls", namespace="dashboards")),
    path("agreements/", include("re_sharing.agreements.urls", namespace="agreements")),
    path("emails/", include("re_sharing.emails.urls", namespace="emails")),
    path("lending/", include("re_sharing.lending.urls", namespace="lending")),
    # Media files
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),
]

if settings.DEBUG:
    # This allows the error pages to be debugged during development, just visit
    # these url in browser to see how these error pages look like.
    urlpatterns += [
        path(
            "400/",
            default_views.bad_request,
            kwargs={"exception": Exception("Bad Request!")},
        ),
        path(
            "403/",
            default_views.permission_denied,
            kwargs={"exception": Exception("Permission Denied")},
        ),
        path(
            "404/",
            default_views.page_not_found,
            kwargs={"exception": Exception("Page not Found")},
        ),
        path("500/", default_views.server_error),
    ]
    if "debug_toolbar" in settings.INSTALLED_APPS:
        import debug_toolbar

        urlpatterns = [path("__debug__/", include(debug_toolbar.urls))] + urlpatterns
