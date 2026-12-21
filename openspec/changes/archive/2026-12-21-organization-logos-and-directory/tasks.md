## 1. Image resizing (red, then green)

- [x] 1.1 Add tests for `resize_image`: a large image is scaled down keeping its proportions, a small one is not enlarged, the result is WebP and much smaller than a large upload, transparency is kept, a palette image is converted, the camera orientation is applied, metadata is dropped, a file that is no image is refused
- [x] 1.2 Add `re_sharing/utils/images.py` and the test helper `image_file`

## 2. Organization logo (red, then green)

- [x] 2.1 Add tests: no logo by default; an uploaded logo is stored scaled down as WebP under a name that is not the uploaded one; a stored logo is not processed again; a logo over the limit or of another type is refused; the form takes an optional logo and refuses a file that is no image; replacing and removing delete the old file, an untouched logo is kept; deleting the organization deletes the file
- [x] 2.2 Add `Organization.logo` with migration, resize in `save()`, delete the file in `delete()` and in `update_organization`, add the field to `OrganizationForm`
- [x] 2.3 Add tests and code for `logo` in the public API and on the public card of the organization page

## 3. Public list as filterable cards (red, then green)

- [x] 3.1 Add tests: `ActivityArea.slug` and `from_slug`; `get_listed_organizations` filters by name, area, city, one and several groups and their combination and loads the public groups; `get_listed_organization_cities` lists each city once in order
- [x] 3.2 Add `ActivityArea.slug`, the two selectors, and remove the service `filter_organizations`
- [x] 3.3 Add tests for the page: cards show logo, name, public groups, description, city, area and website, but neither contact data nor internal groups; no link to the organization's page for visitors, a link for logged-in users; every filter, an unknown area and a group that is not public; the filter options; chosen filters stay selected; an htmx request returns only the list; the message when nothing matches; the number of queries
- [x] 3.4 Rewrite `list_organizations_view` and `organizations/list_organizations.html`, add the styles and the "Show more" toggle

## 4. Confirmed organizations only (red, then green)

- [x] 4.1 Add tests: the selectors and the page leave out public organizations that are pending, rejected or deactivated; the city options come from confirmed organizations only
- [x] 4.2 Start `get_listed_organizations`, `get_listed_organization_cities` and `get_public_organizations` from one queryset of confirmed public organizations

## 5. Wrap-up

- [x] 5.1 Name the logo in the consent texts; update the German and French translations
- [x] 5.2 Record the decisions in ADR 33 and amend ADR 32
- [x] 5.3 Check the page in a browser at desktop and phone width with sample organizations
- [x] 5.4 Run the full test suite with coverage; run pre-commit on all changed files and fix all errors
