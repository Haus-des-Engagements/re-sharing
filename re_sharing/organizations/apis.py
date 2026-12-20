"""
Public JSON API of the organizations app.

Read-only and without authentication: it publishes only what the public list
of organizations shows as well. See ADR 32.
"""

from django.http import HttpRequest
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from .models import Organization
from .selectors import get_public_api_organization_groups
from .selectors import get_public_organizations

API_VERSION = 1


def _area_slug(area: Organization.ActivityArea) -> str:
    """A stable identifier that does not change with the language or label."""
    return area.name.lower().replace("_", "-")


def _serialize_organization(request: HttpRequest, organization: Organization) -> dict:
    area = Organization.ActivityArea(organization.area_of_activity)
    return {
        "id": organization.id,
        "slug": organization.slug,
        "name": organization.name,
        "description": organization.description,
        "city": organization.city,
        "area": [_area_slug(area)],
        "groups": [group.slug for group in organization.public_groups],
        "website": organization.website or None,
        "profile_url": request.build_absolute_uri(organization.get_absolute_url()),
        "updated_at": timezone.localtime(organization.updated).isoformat(),
    }


@require_GET
def list_public_organizations_api(request: HttpRequest) -> JsonResponse:
    organizations = [
        _serialize_organization(request, organization)
        for organization in get_public_organizations()
    ]
    response = JsonResponse(
        {
            "version": API_VERSION,
            "generated_at": timezone.localtime().isoformat(timespec="seconds"),
            "count": len(organizations),
            "areas": [
                {"slug": _area_slug(area), "name": str(area.label)}
                for area in Organization.ActivityArea
            ],
            "groups": [
                {"slug": group.slug, "name": group.name}
                for group in get_public_api_organization_groups()
            ],
            "organizations": organizations,
        }
    )
    # Public data without cookies or credentials, so any website may read it.
    response["Access-Control-Allow-Origin"] = "*"
    return response
