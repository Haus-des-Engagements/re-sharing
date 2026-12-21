## Why

The public list of organizations shows a name per organization and sends visitors to a page per organization for the rest. Visitors cannot narrow the list except by name, and organizations have no logo, neither on the list nor in the public API that other websites read.

## What Changes

- An organization can have a **logo**. The administrators of the organization upload, replace and remove it in the organization form; staff can do so in the admin.
- Every uploaded logo is scaled down and re-encoded before it is stored, so a large upload ends up as a small file. The original is not kept.
- The public API gets the field `logo` for every organization: the address of the file, or `null`.
- The public list of organizations is rebuilt as **cards**. A card shows everything that is public about an organization: logo, name, public groups, description, city, area of activity and website. Visitors need no further page.
- The list can be **filtered** by part of the name, area of activity, city and public groups. Filters combine, the address of the page reflects them, and the list updates without loading the page again.
- The list shows **confirmed** organizations only. Until now it also showed public organizations that were pending, rejected or deactivated.
- Logged-in users still get a link from the card to the organization's page, where they request a booking permission and members manage the organization.
- The consent text for "listed publicly" names the logo.

### Non-goals

- No cropping or editing of a logo in the browser, and no SVG.
- No second image size and no original file.
- No pagination of the list.
- No filters in the API; a client filters the one response.
- The page of an organization stays as it is, apart from showing the logo.
- Old logo files replaced in the admin or removed by a bulk delete are not cleaned up.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `public-organization-directory`: organizations have a logo that is stored scaled down and published in the list and the API; the list shows cards with all public information and can be filtered. The capability is introduced by the change `public-organizations-api`, which has to be archived first.

## Impact

- **Data model:** `Organization.logo`, migration `0030`. No data migration.
- **Code:** new `re_sharing/utils/images.py`; `Organization.save`, `Organization.delete` and `ActivityArea.slug` in `organizations/models.py`; `get_listed_organizations` and `get_listed_organization_cities` in the selectors replace `filter_organizations` in the services; `list_organizations_view`, `update_organization`, `OrganizationForm`, `organizations/apis.py`.
- **Templates and assets:** `organizations/list_organizations.html` rewritten, logo on `organizations/show_organization.html`, a few lines in `project.css` and `project.js`.
- **API:** one added field, no change to existing fields.
- **Storage:** logos lie in the public storage under `organization_logos/`.
- **Breaking for links:** the list's query parameter `organization_name` becomes `name`.
- **Docs:** ADR 33, ADR 32 amended.
- **Translations:** German and French.
- **Dependencies:** none; Pillow is already used.
