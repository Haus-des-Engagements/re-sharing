## ADDED Requirements

### Requirement: Group membership is public only for public groups

An organization group SHALL have a switch that makes membership in it publicly visible. The switch SHALL be off for new and existing groups and SHALL be editable in the admin. The name, the slug and the members of a group that is not public SHALL NOT appear on the public list of organizations, on the public card of an organization or in the public API.

#### Scenario: Groups start as not public

- **WHEN** an organization group is created without setting the switch
- **THEN** its membership is not publicly visible

#### Scenario: Internal group stays hidden

- **WHEN** a public organization belongs to a public group `Members` and to a group `Internal` that is not public
- **THEN** the public list, the public card and the public API show `Members` for that organization
- **AND** none of them shows `Internal`

### Requirement: Public list shows public groups

The public list of organizations SHALL show, next to the name of every organization, the names of its public groups, ordered by name. The same SHALL hold for the list returned while searching. The card on the organization page that shows what others can see SHALL list the public groups of the organization. Loading the groups SHALL NOT take one query per organization.

#### Scenario: Member of a public group

- **WHEN** a visitor opens the public list and an organization on it belongs to the public group `Members`
- **THEN** `Members` is shown next to that organization

#### Scenario: Searching keeps the groups

- **WHEN** a visitor searches the public list by name
- **THEN** the organizations found are shown with their public groups

#### Scenario: Organization without public groups

- **WHEN** an organization on the public list belongs to no public group
- **THEN** only its name is shown

### Requirement: Public API lists public organizations

The system SHALL offer `GET /api/v1/organizations/` without authentication. The response SHALL be JSON and SHALL contain every organization that is confirmed, public and in no group excluded from the public API, ordered by name without regard to case, and no other organization. Requests with another method SHALL be refused.

#### Scenario: Anonymous request

- **WHEN** a client without a session requests `GET /api/v1/organizations/`
- **THEN** the response has status 200 and content type `application/json`

#### Scenario: Organization that is not public

- **WHEN** a confirmed organization is not public
- **THEN** it is not in the response

#### Scenario: Organization that is not confirmed

- **WHEN** a public organization is pending, rejected or deactivated
- **THEN** it is not in the response

#### Scenario: Other method

- **WHEN** a client sends `POST /api/v1/organizations/`
- **THEN** the response has status 405

### Requirement: Groups can be excluded from the public API

An organization group SHALL have a switch that excludes it from the public API. The switch SHALL be off for new and existing groups and SHALL be editable in the admin. The public API SHALL leave out every organization that belongs to at least one excluded group, whatever other groups it belongs to, and SHALL NOT list an excluded group in `groups`. The switch SHALL NOT change the public list of organizations or the organization page.

#### Scenario: Groups start as not excluded

- **WHEN** an organization group is created without setting the switch
- **THEN** its organizations are not excluded from the public API

#### Scenario: Organization of an excluded group

- **WHEN** a confirmed public organization belongs only to a group that is excluded from the public API
- **THEN** it is not in the response

#### Scenario: Exclusion wins over other groups

- **WHEN** a confirmed public organization belongs to the public group `Members` and to a group that is excluded from the public API
- **THEN** it is not in the response

#### Scenario: Excluded public group is not named

- **WHEN** a group is public and excluded from the public API
- **THEN** `groups` in the response has no entry for it

#### Scenario: Public list is unchanged

- **WHEN** a public organization belongs to a public group that is excluded from the public API
- **THEN** the public list of organizations shows the organization with that group

### Requirement: Shape of the public API response

The response SHALL be an object with `version` (the number 1), `generated_at` (ISO 8601 with offset, project time zone), `count` (number of organizations), `areas`, `groups` and `organizations`. `areas` SHALL list every area of activity and `groups` every public group, each entry with `slug` and `name`. Every organization SHALL carry exactly `id`, `slug`, `name`, `description`, `city`, `area`, `groups`, `website`, `profile_url` and `updated_at`. `area` SHALL be a list of area slugs, `groups` the list of slugs of the organization's public groups, `website` `null` when the organization has none, `profile_url` the absolute address of the organization page, and `updated_at` ISO 8601 with offset in the project time zone. The slug of an area SHALL NOT depend on the language of the request. Address, e-mail, phone, notes and other fields of the organization SHALL NOT be part of the response.

#### Scenario: Organization entry

- **WHEN** the confirmed public organization `Garden Club` in `Springfield` with area `School or nursery area` and website `https://garden.example` belongs to the public group `Members`
- **THEN** its entry has `name` `Garden Club`, `city` `Springfield`, `area` `["school-nursery"]`, `groups` `["members"]`, `website` `https://garden.example` and a `profile_url` ending in `/organizations/garden-club/`

#### Scenario: Organization without website

- **WHEN** a listed organization has no website
- **THEN** its `website` is `null`

#### Scenario: Lookup lists

- **WHEN** the response is generated
- **THEN** `areas` has one entry for each area of activity
- **AND** `groups` has one entry for each public group and none for other groups

#### Scenario: Contact data stays private

- **WHEN** the response is generated
- **THEN** it contains neither the e-mail address, the phone number nor the street of any organization

### Requirement: Public API is readable from other websites

The response of the public API SHALL allow cross-origin reads from every origin. The number of database queries for a response SHALL NOT grow with the number of organizations.

#### Scenario: Browser on another website

- **WHEN** a page on another origin requests the API
- **THEN** the response carries `Access-Control-Allow-Origin: *`

#### Scenario: Many organizations

- **WHEN** the number of listed organizations grows
- **THEN** the number of database queries for the response stays the same
