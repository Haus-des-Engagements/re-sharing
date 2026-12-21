## Why

Other websites want to show the organizations that agreed to be public, and they want to show which of them belong to certain groups, for example the members of the association or the co-workers. The application has no machine-readable interface, and the public list shows names only. Most groups exist for internal reasons (pricing, auto-confirmation, lending), so group membership cannot simply be published as a whole.

## What Changes

- An organization group gets a switch **Membership is publicly visible**, off by default, editable in the admin.
- The public list of organizations shows the public groups of every organization as badges next to its name. The public card on the organization page shows them as well.
- A new public, read-only JSON endpoint `GET /api/v1/organizations/` returns all confirmed public organizations in one response, with their area of activity and public groups, plus the list of all areas and all public groups for filters and labels.
- The endpoint may be read from a browser on any website.
- An organization group gets a second switch **Exclude from the public API**, off by default. The API leaves out every organization that belongs to such a group, and the group itself. The HTML list is not affected.
- The consent text for "listed publicly" in the organization form and on the model names the affiliation to public groups.

### Non-goals

- No logo and no free-text field beyond the description; the organization model has neither.
- No filtering, search or pagination in the API; a client filters the one response.
- No authentication, no write access, no API framework.
- The HTML list keeps showing public organizations of every status; only the API is limited to confirmed ones.
- Managers cannot change the switch; it is an admin setting.

## Capabilities

### New Capabilities

- `public-organization-directory`: which organization data and which group memberships are public, how the public list shows them, and the JSON endpoint that publishes them.

### Modified Capabilities

None.

## Impact

- **Data model:** `OrganizationGroup.is_public` and `OrganizationGroup.exclude_from_public_api`, migrations `0028` and `0029`. No data migration; every group starts as not public and not excluded.
- **Code:** `re_sharing/organizations/selectors.py` (`with_public_groups`, `get_public_organizations`, `get_public_organization_groups`, `get_public_api_organization_groups`), new `re_sharing/organizations/apis.py`, `filter_organizations` in `services.py`, `show_organization_view`, the group admin, `config/urls.py`.
- **Templates:** `organizations/list_organizations.html`, `organizations/show_organization.html`.
- **API:** first public endpoint of the application, versioned in the path.
- **Privacy:** switching a group on publishes the membership of organizations that agreed to be public under the previous wording.
- **Docs:** ADR 32.
- **Translations:** four new and two changed strings in German and French.
- **Dependencies:** none.
