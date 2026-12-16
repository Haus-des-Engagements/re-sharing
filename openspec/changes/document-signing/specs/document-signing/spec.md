## ADDED Requirements

### Requirement: Signing input

Forms that offer online signing SHALL ask for the typed name and a drawn signature, and SHALL show, above the drawing area, a sentence stating that the signer agrees to the content of the document and may sign on behalf of the named party. The signature page SHALL record the same statement. Name and drawing SHALL be required together. A form SHALL be able to require the signature and is then invalid without name and drawing. A drawing that is not a PNG image or exceeds 200 KB SHALL be refused. A form that also takes an uploaded PDF SHALL refuse a drawn signature together with an upload. The signer's function SHALL be taken from the data the form or the agreement already holds.

#### Scenario: Name and drawing accepted

- **WHEN** a user submits a typed name and a drawn signature
- **THEN** the form is valid

#### Scenario: Drawing without name

- **WHEN** a user submits a drawn signature without a name
- **THEN** the form is invalid and nothing is signed

#### Scenario: Required signature missing

- **WHEN** a user submits a form that requires the signature without name and drawing
- **THEN** the form is invalid with a message at the name and at the drawing

#### Scenario: Not an image

- **WHEN** the submitted drawing is not a PNG image
- **THEN** the form is invalid and nothing is signed

#### Scenario: Upload and signature

- **WHEN** a user submits an uploaded PDF and a drawn signature
- **THEN** the form is invalid with a message to choose one

#### Scenario: Sentence above the drawing area

- **WHEN** a form that offers online signing is shown
- **THEN** the sentence naming the party stands above the drawing area and nothing follows below it but the button to clear the drawing

### Requirement: Signature page

Signing SHALL produce a PDF consisting of the unchanged source pages followed by one signature page. The page SHALL show the document name, the party signed for, the drawn signature, the typed name, the function, the place of signing where the form asked for it, date and time in Europe/Berlin, and the email address of the account that signed. The result SHALL be stored in the file field an upload would fill, with the day of signing as signing date. Signing a PDF that already ends with a signature page SHALL append a further page.

#### Scenario: Page appended

- **WHEN** a user signs a three-page document
- **THEN** the stored PDF has four pages, the first three those of the source
- **AND** the fourth shows the signer's name, function, party, account and signing time

#### Scenario: Second signature

- **WHEN** a PDF that ends with a signature page is signed again
- **THEN** the stored PDF has one more page and the earlier pages are unchanged

### Requirement: Agreement contract signed online

The application form SHALL require online signing, for every kind, and SHALL NOT offer an upload. Signing SHALL use the contract generated from the agreement's data and the kind's contract text with the signer as representative, as described in `agreement-documents`, on behalf of the organization and with the agreement's contact person function. The result SHALL be the agreement's signed document. While the agreement is submitted, members of its organization SHALL be able to sign on the agreement page, which adds a missing signed document or replaces the stored one. The manager forms for entering agreements SHALL NOT offer signing.

#### Scenario: Signed with the application

- **WHEN** a confirmed member applies for a membership with 80 € and the function "Board" and signs online
- **THEN** the agreement's signed document is the generated contract with the amount `80,00` and the kind's contract text, followed by a signature page naming the member, "Board" and the organization
- **AND** its signing date is today

#### Scenario: Application without signature

- **WHEN** a member submits an application without name and drawing
- **THEN** the form is invalid and no agreement exists

#### Scenario: Signed later

- **WHEN** a member signs the contract of a submitted agreement without signed document on the agreement page
- **THEN** the agreement has a signed document and signing date as with the application

#### Scenario: Signed again

- **WHEN** a member signs the contract of a submitted agreement that has a signed document
- **THEN** the newly signed contract replaces the stored one

#### Scenario: Active agreement

- **WHEN** a member opens their active agreement
- **THEN** the page offers neither signing nor an upload of the contract

#### Scenario: Kind without contract text

- **WHEN** an application for a kind without contract text is signed
- **THEN** the signed document is the contract with the agreement's data followed by the signature page

#### Scenario: Manager form

- **WHEN** a manager enters an agreement
- **THEN** the form offers the upload of a signed PDF and no signature

### Requirement: SEPA mandate signed online

A member of the organization SHALL add a mandate by signing it online; the mandate form SHALL require the signature for members and SHALL show the mandate's wording above the bank data. Signing SHALL use the generated mandate with its reference and bank data, on behalf of the organization and with the agreement's contact person function. The result SHALL be the mandate's signed document, which makes the mandate active. A mandate that has no signed document SHALL be signed by a member from its page.

#### Scenario: Signed when saving

- **WHEN** a member saves valid bank data and signs online
- **THEN** an active mandate exists whose signed document shows the mandate reference, the creditor identifier and the full IBAN, followed by a signature page

#### Scenario: Saved without signature

- **WHEN** a member submits valid bank data without name and drawing
- **THEN** the form is invalid and no mandate exists

#### Scenario: Signed later

- **WHEN** a member signs a mandate without signed PDF online from its page
- **THEN** the mandate is active with the signed PDF and today's signing date

#### Scenario: Invalid IBAN

- **WHEN** a mandate is submitted with a signature and an invalid IBAN
- **THEN** the form is invalid and no mandate exists

### Requirement: Countersignature on approval

An agreement kind SHALL optionally require a countersignature, and a manager SHALL optionally carry a signatory title. Approving an agreement of such a kind SHALL require a manager with a signatory title and that manager's online signature, in addition to the existing conditions. Approval SHALL then append a signature page on behalf of the operator with the manager's name and title to the agreement's signed document, whether that document was signed online or uploaded. Rejection SHALL remain open to every manager within scope. Kinds without the requirement SHALL be approved as before.

#### Scenario: Approve and countersign

- **WHEN** a manager with the title "Managing director" approves a submitted coworking agreement with signed contract and active mandate, signing in the approval form
- **THEN** the agreement is active with all effects of approval
- **AND** its signed document ends with a page showing the manager's name, "Managing director" and the operator

#### Scenario: Manager without title

- **WHEN** a manager without signatory title approves a coworking agreement
- **THEN** the approval is refused and the signed document is unchanged

#### Scenario: Approval without signature

- **WHEN** a manager with a title approves a coworking agreement without signing
- **THEN** the approval is refused and the signed document is unchanged

#### Scenario: Uploaded contract

- **WHEN** a manager with a title approves and signs a coworking agreement whose contract was uploaded
- **THEN** the uploaded PDF is followed by the manager's signature page and the agreement is active

#### Scenario: Kind without countersignature

- **WHEN** a manager approves a membership agreement
- **THEN** it is approved as before and its signed document is unchanged

#### Scenario: Rejection

- **WHEN** a manager without signatory title rejects a coworking agreement
- **THEN** the agreement is rejected

### Requirement: Registration document signed online

When the registration document has a current version with a file, the organization creation form SHALL offer online signing next to the upload, together with a field for the signer's function. Exactly one of the two SHALL be provided. With a signature, the system SHALL sign that file on behalf of the new organization, named with its address, and store the result as the organization's registration document with today's date. Without such a file the form SHALL offer only the upload.

#### Scenario: Registration signed online

- **WHEN** a user creates an organization signing online with name, function and drawing
- **THEN** the organization's registration document is the current version's PDF followed by a signature page naming the user, the function and the organization with its address
- **AND** its registration document date is today

#### Scenario: Registration uploaded

- **WHEN** a user creates an organization with an uploaded PDF and signing date
- **THEN** the organization is created as before

#### Scenario: Neither upload nor signature

- **WHEN** a user submits the creation form with neither an upload nor a signature
- **THEN** the form is invalid

#### Scenario: No file to sign

- **WHEN** the registration document has no current version with a file
- **THEN** the creation form offers only the upload

### Requirement: Signing by hand stays possible

The organization creation form SHALL keep its upload of a hand-signed PDF next to online signing. For agreement contracts and SEPA mandates the upload SHALL be a manager's: when entering an agreement or adding a mandate and, while the agreement is submitted or active, on the agreement page and the mandate page, where it SHALL replace a stored document, including one signed online. Members SHALL NOT upload a contract or a mandate.

#### Scenario: Manager uploads after an online signature

- **WHEN** a manager within scope uploads a hand-signed contract for a submitted agreement whose contract was signed online
- **THEN** the agreement's signed document is the uploaded file with the entered signing date

#### Scenario: Member uploads a contract

- **WHEN** a member who is not a manager posts a PDF as contract of their submitted agreement
- **THEN** the upload is refused and the stored contract is unchanged

#### Scenario: Mandate signed by hand

- **WHEN** a manager within scope uploads a hand-signed mandate with its signing date
- **THEN** the mandate is active with the uploaded file

#### Scenario: Member uploads a mandate

- **WHEN** a member who is not a manager posts a PDF as signed mandate
- **THEN** the upload is refused and the mandate is unchanged

### Requirement: Signed documents of decided agreements

Once an agreement is no longer submitted, members of the organization SHALL NOT sign or replace its contract, also when none is stored, and SHALL NOT replace a stored signed mandate; only a manager within scope SHALL. Members SHALL still provide a signed mandate that is missing, by signing it online. The agreement page SHALL show a stored contract's form collapsed behind a replace action, and only to those who may replace it.

#### Scenario: Member replaces the contract of an active agreement

- **WHEN** a member posts a signature or a PDF for an active agreement that has a signed contract
- **THEN** it is refused, and the stored contract is unchanged

#### Scenario: Member adds a missing contract to an active agreement

- **WHEN** a member posts a signature or a PDF for an active agreement without signed contract
- **THEN** it is refused and the agreement still has no signed contract

#### Scenario: Manager replaces the contract of an active agreement

- **WHEN** a manager within scope uploads a PDF for an active agreement that has a signed contract
- **THEN** the uploaded file is the agreement's signed document

#### Scenario: Member replaces the mandate of an active agreement

- **WHEN** a member posts a signature or a PDF for the signed mandate of an active agreement
- **THEN** it is refused and the stored mandate is unchanged

#### Scenario: New mandate of an active agreement

- **WHEN** a member signs a mandate that was saved without signed PDF for an active agreement
- **THEN** the mandate is active

#### Scenario: Replace action on the agreement page

- **WHEN** a member opens a submitted agreement that has a signed contract
- **THEN** the page shows a replace action instead of the open form
- **AND** on an active agreement the member sees neither
