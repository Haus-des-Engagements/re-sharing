## Context

Organizations opt in to being public with `is_public`. The public list at `/organizations/` shows their names; the organization page shows name, description, city, website and area of activity. Groups are a many-to-many relation used for pricing, auto-confirmation, private resources, free bookings and lending. There is no JSON interface and no API framework in the project.

The decisions are recorded in [ADR 32](../../../docs/ADR/0032-Public-Organizations-API.md); this document summarizes them.

## Goals / Non-Goals

**Goals:**

- Staff decide per group whether membership is public.
- One place decides what is public, used by the list, the organization page and the API.
- A stable, versioned response that a static site or a browser can read.

**Non-Goals:**

- A general API layer, authentication, pagination or caching.
- New organization fields.

## Decisions

**A flag on the group, not on the membership.** `OrganizationGroup.is_public`, default false. A per-organization choice would need a through model and a form for every organization; the organization already consents with its own `is_public`. Alternative considered: a separate list of public labels on the organization — rejected, because it duplicates the groups staff already maintain.

**One selector for public groups.** `with_public_groups(queryset)` prefetches the public groups into `public_groups`, ordered by name, with one query for the whole list. `filter_organizations` (HTML list) and `get_public_organizations` (API) both use it, so the list and the API cannot disagree about which groups are shown.

**Plain Django view.** `list_public_organizations_api` in `organizations/apis.py` builds a dict and returns a `JsonResponse`. One endpoint with a fixed shape does not justify a dependency. The route lives in `config/urls.py` under `api/v1/`, outside the `organizations/<slug>/` routes.

**Response shape.** Envelope `version`, `generated_at`, `count`; lookup lists `areas` and `groups` with `slug` and `name`; `organizations` with `id`, `slug`, `name`, `description`, `city`, `area`, `groups`, `website`, `profile_url`, `updated_at`. `area` is a list with one entry so a second area later does not break clients. Times are ISO 8601 in the project time zone. An empty website is `null`.

**Area slugs from the enum member name.** `SCHOOL_NURSERY` becomes `school-nursery`. Slugs made from the translated label would change with the language of the request and with every rewording.

**Confirmed organizations only in the API.** Pending, rejected and deactivated organizations are not handed to other websites. The HTML list is left as it is.

**A group can keep its organizations out of the API.** `OrganizationGroup.exclude_from_public_api`, default false. `get_public_organizations` excludes every organization in at least one such group, with a subquery, so the number of queries stays the same; `get_public_api_organization_groups` leaves the group out of the `groups` list. The HTML list ignores the switch: there the organization chose to be shown, while the API decides what other websites present. Alternatives considered: a switch that includes (every new group would need it set before its organizations appear) and a query parameter for the caller (the decision belongs to staff, not to the client).

**Open to every origin.** `Access-Control-Allow-Origin: *`; the response does not depend on cookies and holds only public data.

## Risks / Trade-offs

- [Membership becomes public for organizations that consented before it was part of the wording] → The switch is off by default, the consent text is updated, and the ADR tells whoever switches a group on to judge whether organizations need to be told.
- [Response grows with the number of organizations; no pagination or caching] → Three queries regardless of size; acceptable for a few hundred organizations. Revisit with a cache header first.
- [API and HTML list differ in the status filter] → Documented as a non-goal; aligning the list is a separate decision.
- [An organization in an excluded group vanishes from the API although it is in a listed group too] → Intended and stated in the help text of the switch; exclusion wins.
- [Group names are shown as entered in the admin] → Staff name public groups for the public before switching them on.

## Migration Plan

Deploy and migrate; nothing changes until a group is switched on. Rollback: switch the groups off, or revert the migration, which drops the column.
