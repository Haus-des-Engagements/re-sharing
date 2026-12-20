## 1. Public groups (red, then green)

- [x] 1.1 Add tests: a group is not public by default; `get_public_organization_groups` returns only public groups by name; the public list and its search response show public groups and hide other groups without a query per organization; the public card on the organization page shows only public groups
- [x] 1.2 Add `OrganizationGroup.is_public` with migration, show and filter it in the group admin
- [x] 1.3 Add `get_public_organization_groups` and `with_public_groups` to the selectors, use them in `filter_organizations` and `show_organization_view`, add the badges to the list and the public card

## 2. Public API (red, then green)

- [x] 2.1 Add tests: `get_public_organizations` returns confirmed public organizations by name with `public_groups`; the endpoint answers without login, has the envelope, the organization fields, `areas` and `groups`, times in the project time zone, `null` for an empty website, no contact data and no internal groups, the cross-origin header, refuses other methods and keeps its number of queries
- [x] 2.2 Add `get_public_organizations` to the selectors, `list_public_organizations_api` in `organizations/apis.py` and the route `api/v1/organizations/`

## 3. Groups excluded from the API (red, then green)

- [x] 3.1 Add tests: a group is not excluded by default; `get_public_organizations` leaves out organizations in an excluded group, also when they are in another group; `get_public_api_organization_groups` and the `groups` list of the endpoint leave out an excluded public group; the public list still shows the organization and the group
- [x] 3.2 Add `OrganizationGroup.exclude_from_public_api` with migration, show and filter it in the group admin; exclude in `get_public_organizations`; add `get_public_api_organization_groups` and use it in the endpoint

## 4. Wrap-up

- [x] 4.1 Name the affiliation to public groups in the consent texts of the organization form and model; update the German and French translations
- [x] 4.2 Record the decisions in ADR 32
- [ ] 4.3 Run the full test suite with coverage; run pre-commit on all changed files and fix all errors
