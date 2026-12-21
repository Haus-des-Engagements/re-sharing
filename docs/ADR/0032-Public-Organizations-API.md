# 32. Public organizations API

Date: 2026-12-20

## Status

Accepted

## Context

Organizations decide with `is_public` whether name, description, city, website and area of activity are shown to everybody. Other websites want to show the same list, and they also want to show which organizations belong to certain groups, for example the members of the association behind the house.

Until now the application had no machine-readable interface: everything was an HTML page. Most organization groups exist for internal reasons (pricing, auto-confirmation, lending), so their names and memberships are not meant for the public.

## Decision

**Groups opt in to being public.** An organization group gets a boolean `is_public`, default false, editable in the admin. Only the name and slug of a public group, and the membership of public organizations in it, are shown. `with_public_groups()` in `organizations/selectors.py` is the one place that loads them; the public list, the public card on the organization page and the API all use it or the same filter.

**Groups can keep their organizations out of the API.** A second boolean on the group, `exclude_from_public_api`, default false. An organization in at least one such group is not in the API, whatever its other groups are, and the group is not in the list of groups. The switch does not touch the HTML list: there the organization decided itself to be shown, while the API feeds other websites, and staff decide which kinds of organizations those present. A switch that excludes was chosen over one that includes, so a new group needs no setting to be listed.

**One read-only JSON endpoint**, `GET /api/v1/organizations/`, without authentication. It returns every organization that is confirmed, public and in no excluded group in one response:

- an envelope with `version`, `generated_at`, `count`,
- `areas` and `groups`: slug and display name of every area of activity and every public group that is not excluded, so a client can build filters and labels,
- `organizations`: `id`, `slug`, `name`, `description`, `city`, `area`, `groups`, `website`, `profile_url`, `logo`, `updated_at`. `logo` was added with [ADR 33](0033-Organization-Logos.md).

`area` is a list although an organization has one area today, so a second area later does not break clients. Area slugs come from the enum member name (`SCHOOL_NURSERY` becomes `school-nursery`); they do not change with the language or with a reworded label. The public list uses the same slugs for its area filter.

**Plain Django, no API framework.** The view lives in `organizations/apis.py` and builds the response with `JsonResponse`. One endpoint with a fixed shape does not justify a new dependency. The version is in the path and in the payload; an incompatible change gets a new path.

**Open to every origin.** The response carries `Access-Control-Allow-Origin: *`. It does not depend on cookies or credentials and contains only public data, so a browser on any website may read it.

## Consequences

- Nothing changes on deployment: every group starts as not public, and the list looks as before until a group is switched on.
- Switching a group on publishes the membership of organizations that agreed to be public before group membership was part of that agreement. The wording of the consent in the organization form now names it; whoever switches a group on has to judge whether the existing organizations need to be told.
- The endpoint has no pagination and no caching. With a few hundred organizations the response takes three queries; a larger installation would need both.
- The API lists confirmed organizations only. The HTML list at first still showed every public organization whatever its status; since the list was rebuilt as cards it shows confirmed organizations only as well.
- An organization excluded from the API through a group is still on the HTML list and its page is still public. The exclusion decides what other websites get, it does not hide an organization.
- A second endpoint, authentication or write access would be the point to reconsider an API framework.
