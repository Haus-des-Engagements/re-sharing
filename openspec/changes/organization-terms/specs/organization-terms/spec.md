## ADDED Requirements

### Requirement: Registration is signed online

A user SHALL register an organization by signing the registration document online. The registration page SHALL show the text of the current version of the signed document, then the organization's data, one required checkbox naming every active clicked terms document with the registration scope with a link to its current version, and at the end the signer's function, the place of signing, a typed name and a drawn signature, all required. The form SHALL NOT take an uploaded document, a signing date or a values approval checkbox. On creation the system SHALL store the generated signed document with today's date and the place of signing, and SHALL record an acceptance of the current version of each registration document for the organization with the creating user, the signed document included.

#### Scenario: Registration with documents configured

- **WHEN** a user creates an organization with valid data, the terms checkbox checked, function, place, name and drawing, while privacy, platform and internet terms carry the registration scope
- **THEN** the organization stores a signed registration document, today as its date and the place of signing
- **AND** an acceptance of the current version of each registration document, the signed one included, exists for the organization with that user

#### Scenario: Page order

- **WHEN** a user opens the registration page
- **THEN** the text of the signed document stands above the organization's data, and the signing fields end the form

#### Scenario: Registration without signature

- **WHEN** a user submits the registration form without a drawn signature
- **THEN** the form is rejected with a message at the signature and no organization exists

#### Scenario: Registration without place of signing

- **WHEN** a user submits the registration form with a signature and without the place of signing
- **THEN** the form is rejected and no organization exists

#### Scenario: Missing checkbox

- **WHEN** a user submits the registration form without checking the terms checkbox
- **THEN** the form is rejected naming the documents

#### Scenario: Posted file

- **WHEN** a user posts a PDF and a signing date to the registration form together with a signature
- **THEN** the file is ignored and the stored document is the generated one with today's date

#### Scenario: No registration documents configured

- **WHEN** no active document has the registration scope
- **THEN** the registration form shows no text and no terms checkbox, still requires the signature, and the signed document holds the organization's data alone

### Requirement: Generated registration document

The signed registration document SHALL be a generated PDF: the name of the signed document with the label and publication date of the version that is signed, the organization's name, legal form, address, email and phone, the signer's name and function, the text of that version as it stands at signing, and a signature page with the drawn signature, the typed name, the function, the organization, the place of signing, date and time and the account that signed. It SHALL be stored in private storage. The function and the typed name SHALL NOT be stored outside the document.

#### Scenario: Content of the signed document

- **WHEN** a user registers "Example Club" in "Example City" as "Board" while the values sheet's current version is "2026-01"
- **THEN** the stored PDF names the values sheet with "2026-01", "Example Club" with its address, the user and "Board", contains the version's text, and ends with a signature page naming "Example City"

#### Scenario: Later version

- **WHEN** a new version of the signed document is published after an organization signed
- **THEN** the organization's stored document and its acceptance are unchanged and it is not asked to sign again

### Requirement: Signing the registration document later

A user with a confirmed admin permission on the organization SHALL be able to sign the registration document online from the organization page while the organization is pending, also again, and whenever the organization has no registration document. The page SHALL show the text above the signing fields and suggest the organization's city as place. Signing SHALL replace the stored document, date and place and record the acceptance of the version signed. Once a confirmed organization has a registration document, members SHALL NOT replace it. Managers who are not admins of the organization SHALL NOT sign for it.

#### Scenario: Signed again while pending

- **WHEN** an admin of a pending organization signs the registration document again
- **THEN** the stored document is the newly generated one with today's date

#### Scenario: Organization without registration document

- **WHEN** an admin of a confirmed organization that has no registration document signs online
- **THEN** the organization has a signed registration document with today's date and the place given

#### Scenario: Confirmed organization with a document

- **WHEN** an admin of a confirmed organization that has a registration document posts a signature
- **THEN** it is refused and the stored document is unchanged
- **AND** the organization page offers them no form to sign

#### Scenario: Manager who is no admin of the organization

- **WHEN** a manager without a booking permission on the organization posts a signature for it
- **THEN** access is denied

### Requirement: Managers record registrations on paper

Uploading a signed registration document SHALL be a manager's. A manager SHALL be able to enter an organization on a form of their own with the organization's data and, optionally, a signed PDF with its signing date, given together or not at all; that form SHALL have neither signature nor terms checkbox. A manager who can manage an organization SHALL be able to upload a signed PDF with its signing date from the manager's actions on the organization page, at any status of the organization, replacing a stored document, including one signed online; the upload SHALL clear the stored place of signing and SHALL record no acceptance. Members SHALL NOT upload a registration document, neither when registering nor when editing the organization, and no form SHALL offer a signature and an upload together.

#### Scenario: Manager enters a paper registration

- **WHEN** a manager creates an organization on the manager's form with a signed PDF and its date
- **THEN** the organization stores that file and date and has no place of signing

#### Scenario: Scan uploaded later

- **WHEN** a manager creates an organization without a scan and later uploads one with its date from the organization page
- **THEN** the organization's registration document is the uploaded file with that date

#### Scenario: Upload replaces an online signature

- **WHEN** a manager uploads a scan for an organization whose registration document was signed online
- **THEN** the stored document is the scan with the entered date and the place of signing is empty

#### Scenario: Clicked terms after a paper registration

- **WHEN** a user of an organization that a manager entered opens its first room booking preview
- **THEN** the interstitial lists the clicked registration documents and the room booking documents

#### Scenario: Member denied the manager's forms

- **WHEN** a user who is not a manager opens the manager's creation form or posts a file to the manager's upload
- **THEN** access is denied and nothing is stored

#### Scenario: Editing an organization

- **WHEN** an admin opens the form to edit their organization
- **THEN** it holds the organization's data and no field for the registration document

#### Scenario: Member who is a manager

- **WHEN** an admin of a pending organization who is also a manager that can manage it opens the organization page
- **THEN** the page offers the signature and, under the manager's actions, the upload, as two forms

### Requirement: Terms documents, scopes and versions are configuration

Staff SHALL manage terms documents with scopes (registration, room booking, item lending, any combination or none), an optional location and a signature flag, and versions with label, file or link, text, publication date, change summary and a re-acceptance flag. The signature flag SHALL be allowed only on registration documents and on at most one active document; versions of such a document SHALL have a text, which is what is shown and signed. The current version SHALL be the latest version whose publication date is not in the future. Inactive documents and documents without a current version SHALL never be required.

#### Scenario: Future version not yet current

- **WHEN** a document has version 1 published last year and version 2 published next month
- **THEN** version 1 is the current version

#### Scenario: Inactive document

- **WHEN** a document is marked inactive
- **THEN** no organization is asked to accept it

#### Scenario: Location-specific document

- **WHEN** a house rules document is bound to location A
- **THEN** it is required for room bookings at location A and not at location B

#### Scenario: Second signed document refused

- **WHEN** staff set the signature flag on a second active document
- **THEN** the document is not saved and a validation error is shown

#### Scenario: Signed document without text

- **WHEN** staff save a version of the signed document without a text
- **THEN** the version is not saved and a validation error is shown

### Requirement: Missing terms are determined per organization and scope

The system SHALL determine, for an organization and a scope, the current versions it must accept: every active clicked document carrying that scope or the registration scope is missing when the organization accepted no version of it, or when a version with the re-acceptance flag was published after the latest version the organization accepted. A version without the flag SHALL NOT make a document missing for organizations that accepted an earlier version. The signed registration document SHALL never be missing.

#### Scenario: Never accepted

- **WHEN** an organization has no acceptance of a room terms document
- **THEN** its current version is missing for the room booking scope

#### Scenario: New version without re-acceptance

- **WHEN** an organization accepted version 1 and version 2 is published without the flag
- **THEN** nothing is missing for that document

#### Scenario: New version with re-acceptance

- **WHEN** an organization accepted version 1 and version 2 is published with the flag
- **THEN** version 2 is missing

#### Scenario: Accepted after re-acceptance

- **WHEN** an organization accepts version 2
- **THEN** nothing is missing for that document

#### Scenario: Changed registration document at a booking gate

- **WHEN** the privacy policy receives a version with the flag and the organization accepted the current room terms
- **THEN** only the privacy policy is missing for the room booking scope

### Requirement: Interstitial at room booking and loan previews

Room booking previews SHALL check the room booking scope with the booking's location, and the loan preview SHALL check the item lending scope, when it is shown and when the loan is confirmed. When documents are missing, the system SHALL show an interstitial listing each missing document with its link and a checkbox, SHALL store one acceptance per document on submit with the acting user, and SHALL then return to the preview with the entered booking or loan request intact. When nothing is missing the preview SHALL open directly.

#### Scenario: Booker accepts room terms

- **WHEN** a booker of an organization that never accepted the room terms opens a room booking preview
- **THEN** the interstitial lists the room terms
- **AND** after checking and submitting, acceptances with that user exist and the preview shows the originally entered booking

#### Scenario: Nothing missing

- **WHEN** a booker of an organization that accepted all current room booking documents opens a preview
- **THEN** no interstitial is shown

#### Scenario: Item lending terms

- **WHEN** a user of an organization that never accepted the lending terms opens the loan preview
- **THEN** the interstitial lists the lending terms and not the room terms

#### Scenario: Unsafe next URL

- **WHEN** the interstitial is called with an external next URL
- **THEN** the system redirects to the organization page after acceptance instead

### Requirement: Announcing a version

Staff SHALL be able to trigger an announcement email for a version to the admins of all confirmed organizations, naming the document, the change summary and whether re-acceptance is required. Publishing a version SHALL NOT send an email by itself.

#### Scenario: Announcement triggered

- **WHEN** staff run the announce action on a version with the re-acceptance flag
- **THEN** every admin of a confirmed organization receives one email naming the document and that re-acceptance is required

#### Scenario: Publication without announcement

- **WHEN** a version is created
- **THEN** no email is sent

### Requirement: Visibility

The organization page SHALL show the registration document with its date and, when it was signed online, the place of signing, and SHALL list the organization's acceptances with version, user and time, to its confirmed users and to managers. The admin SHALL list acceptances read-only, filterable by organization and document.

#### Scenario: Acceptances on the organization page

- **WHEN** a confirmed user opens the organization page
- **THEN** the accepted documents with version label, user and time are listed

#### Scenario: Place of signing

- **WHEN** a confirmed user opens the page of an organization that signed its registration document in "Example City"
- **THEN** the page shows "Example City" next to the date of the registration document

### Requirement: Existing data is kept

The fields holding the former usage agreement SHALL be renamed and keep their files and dates. The values approval boolean SHALL be removed. Existing organizations SHALL NOT receive acceptances by migration, SHALL be asked for the current clicked documents at their next gated action, and SHALL NOT be asked to sign when they hold a registration document.

#### Scenario: Existing upload preserved

- **WHEN** the migration runs for an organization with a usage agreement dated 2025-09-01
- **THEN** the organization's registration document and date are that file and date and its place of signing is empty

#### Scenario: Existing organization at next booking

- **WHEN** an organization registered before this change opens a room booking preview
- **THEN** the interstitial lists the current room booking and clicked registration documents and not the signed document
