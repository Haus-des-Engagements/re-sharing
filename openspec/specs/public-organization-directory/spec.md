# public-organization-directory Specification

## Purpose
Which organization data and group memberships are public, how the public list of organizations shows them, and the public JSON API that publishes them to other websites.
## Requirements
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

The public list of organizations SHALL show every listed organization as a card with all its public information: logo if it has one, name, names of its public groups ordered by name, description, city, area of activity and website if it has one. It SHALL show neither contact data nor groups that are not public. A visitor who is not logged in SHALL NOT need and SHALL NOT be offered a further page per organization; a logged-in user SHALL get a link to the organization's page. The list SHALL show the number of organizations. The card on the organization page that shows what others can see SHALL show the logo and the public groups of the organization. Loading the list SHALL NOT take one query per organization.

#### Scenario: Member of a public group

- **WHEN** a visitor opens the public list and an organization on it belongs to the public group `Members`
- **THEN** `Members` is shown on the card of that organization

#### Scenario: Searching keeps the groups

- **WHEN** a visitor filters the public list
- **THEN** the organizations found are shown with their public groups

#### Scenario: Organization without public groups

- **WHEN** an organization on the public list belongs to no public group
- **THEN** its card shows no group

#### Scenario: Card content

- **WHEN** the listed organization `Garden Club` in `Springfield` has the description `We grow vegetables.`, the website `https://garden.example` and a logo
- **THEN** its card shows the name, the description, `Springfield`, its area of activity, a link to the website and the logo

#### Scenario: Contact data stays private

- **WHEN** a visitor opens the public list
- **THEN** no card shows the e-mail address or phone number of an organization

#### Scenario: Visitor

- **WHEN** a visitor who is not logged in opens the public list
- **THEN** the cards do not link to pages of the organizations

#### Scenario: Logged-in user

- **WHEN** a logged-in user opens the public list
- **THEN** every card links to the organization's page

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

The response SHALL be an object with `version` (the number 1), `generated_at` (ISO 8601 with offset, project time zone), `count` (number of organizations), `areas`, `groups` and `organizations`. `areas` SHALL list every area of activity and `groups` every public group, each entry with `slug` and `name`. Every organization SHALL carry exactly `id`, `slug`, `name`, `description`, `city`, `area`, `groups`, `website`, `profile_url`, `logo` and `updated_at`. `area` SHALL be a list of area slugs, `groups` the list of slugs of the organization's public groups, `website` `null` when the organization has none, `profile_url` the absolute address of the organization page, `logo` the absolute address of the stored logo or `null` when the organization has none, and `updated_at` ISO 8601 with offset in the project time zone. The slug of an area SHALL NOT depend on the language of the request. Address, e-mail, phone, notes and other fields of the organization SHALL NOT be part of the response.

#### Scenario: Organization entry

- **WHEN** the confirmed public organization `Garden Club` in `Springfield` with area `School or nursery area` and website `https://garden.example` belongs to the public group `Members`
- **THEN** its entry has `name` `Garden Club`, `city` `Springfield`, `area` `["school-nursery"]`, `groups` `["members"]`, `website` `https://garden.example` and a `profile_url` ending in `/organizations/garden-club/`

#### Scenario: Organization without website

- **WHEN** a listed organization has no website
- **THEN** its `website` is `null`

#### Scenario: Organization with logo

- **WHEN** a listed organization has a logo
- **THEN** its `logo` is the absolute address of the stored file

#### Scenario: Organization without logo

- **WHEN** a listed organization has no logo
- **THEN** its `logo` is `null`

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

### Requirement: Organization logo

An organization SHALL be able to have one logo. A user who may edit the organization SHALL be able to upload, replace and remove it in the organization form; the logo SHALL be optional. An upload SHALL be accepted when it is a PNG, JPEG, WebP or GIF image of at most 5 MB and SHALL be refused otherwise.

#### Scenario: Organization without logo

- **WHEN** an organization is created without a logo
- **THEN** it is saved and has no logo

#### Scenario: Upload

- **WHEN** an administrator of the organization uploads a PNG image as logo
- **THEN** the organization has a logo

#### Scenario: File that is no image

- **WHEN** a file that is not an image is uploaded as logo
- **THEN** the form is rejected with an error on the logo

#### Scenario: File of another type

- **WHEN** a file with the extension `svg` is given as logo
- **THEN** it is refused

#### Scenario: File over the limit

- **WHEN** an image of more than 5 MB is given as logo
- **THEN** it is refused

### Requirement: Logos are stored scaled down

The system SHALL store a logo, however it is saved, as a WebP image whose longer edge is at most 512 pixels, keeping its proportions and its transparency and applying the orientation set by a camera. An image smaller than that SHALL NOT be enlarged. The stored file SHALL carry no metadata of the upload and SHALL NOT be named after the uploaded file. A logo that is already stored SHALL NOT be processed again when the organization is saved.

#### Scenario: Large upload

- **WHEN** an image of 2000 by 1000 pixels is saved as logo
- **THEN** the stored logo is a WebP image of 512 by 256 pixels

#### Scenario: Small upload

- **WHEN** an image of 100 by 60 pixels is saved as logo
- **THEN** the stored logo has 100 by 60 pixels

#### Scenario: Transparent background

- **WHEN** an image with a transparent background is saved as logo
- **THEN** the background of the stored logo is transparent

#### Scenario: Name of the upload

- **WHEN** a file named `secret-draft.png` is saved as logo
- **THEN** the name of the stored file does not contain `secret-draft`

#### Scenario: Saving again

- **WHEN** an organization with a stored logo is saved without a new upload
- **THEN** the stored file is the same as before

### Requirement: Files of removed logos are deleted

The system SHALL delete the stored file of a logo when the logo is replaced or removed in the organization form and when the organization is deleted, once the change is committed. Saving the form without touching the logo SHALL keep the file.

#### Scenario: Replace

- **WHEN** an administrator uploads a new logo for an organization that has one
- **THEN** the new file is stored and the previous file is deleted

#### Scenario: Remove

- **WHEN** an administrator removes the logo in the organization form
- **THEN** the organization has no logo and the file is deleted

#### Scenario: Unchanged

- **WHEN** an administrator saves the organization form without touching the logo
- **THEN** the logo and its file are kept

#### Scenario: Organization deleted

- **WHEN** an organization with a logo is deleted
- **THEN** the file is deleted

### Requirement: Public list shows confirmed public organizations

The public list of organizations SHALL show every organization that is confirmed and public, ordered by name without regard to case, and no other organization. The city options of its filter SHALL come from these organizations only.

#### Scenario: Confirmed public organization

- **WHEN** an organization is confirmed and public
- **THEN** it is on the public list

#### Scenario: Organization that is not public

- **WHEN** a confirmed organization is not public
- **THEN** it is not on the public list

#### Scenario: Organization that is not confirmed

- **WHEN** a public organization is pending, rejected or deactivated
- **THEN** it is not on the public list

### Requirement: Public list can be filtered

The public list of organizations SHALL be filterable by part of the name without regard to case, by area of activity, by city without regard to case and by public groups. Every filter SHALL narrow the list, and several chosen groups SHALL show the organizations that belong to all of them. The filters SHALL be part of the address of the page, and the chosen filters SHALL stay selected. The city options SHALL be the cities of the listed organizations, each once. Only public groups SHALL be offered and SHALL filter; an unknown area or a group that is not public SHALL NOT filter. Changing a filter SHALL update the list without loading the whole page. When nothing matches, the list SHALL say so.

#### Scenario: Name

- **WHEN** a visitor enters `choir` and the organizations `City Choir` and `Garden Club` are listed
- **THEN** only `City Choir` is shown

#### Scenario: Area

- **WHEN** a visitor opens the list with `area=social`
- **THEN** only organizations with the area `Social area` are shown

#### Scenario: City in another case

- **WHEN** a visitor opens the list with `city=shelbyville` and an organization is in `Shelbyville`
- **THEN** that organization is shown and `Shelbyville` is selected

#### Scenario: Two groups

- **WHEN** a visitor chooses the public groups `Members` and `Co-Workers`
- **THEN** only organizations that belong to both are shown

#### Scenario: Group that is not public

- **WHEN** the list is opened with the slug of a group that is not public as `group`
- **THEN** the list is not filtered by it

#### Scenario: Cities offered

- **WHEN** listed organizations are in `Springfield`, `springfield` and `Capital City` and an organization that is not public is in `Hidden Town`
- **THEN** the city options are `Capital City` and `Springfield`

#### Scenario: Nothing matches

- **WHEN** no organization matches the filters
- **THEN** the list shows a message instead of cards

#### Scenario: Update without reload

- **WHEN** a filter is changed in the browser
- **THEN** only the list is requested and replaced
