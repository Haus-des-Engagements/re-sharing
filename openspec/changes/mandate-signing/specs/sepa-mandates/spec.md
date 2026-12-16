## MODIFIED Requirements

### Requirement: One active mandate per agreement

The system SHALL allow a mandate to be added to an agreement, capturing account holder, IBAN, BIC and bank name. A confirmed member of the organization SHALL add a mandate by signing it online, giving the place of signing, which the form suggests from the organization's city; place and signature SHALL be required, the place SHALL be stored with the mandate and shown on its page next to the signing date, and members SHALL NOT upload a signed mandate or save one without signing. A manager within scope SHALL add a mandate with a signed mandate PDF and its signature date, either at once or later. A mandate SHALL be active when it has a signed PDF and is not revoked. At most one non-revoked mandate SHALL exist per agreement. A mandate without signed PDF SHALL show its reference and bank data on its page, to a member of the organization together with the mandate's wording and the online signature, and to a manager together with a download of the generated mandate document, prefilled with reference and bank data as described in `agreement-documents`, and an upload for the signed PDF. Signing and the manager's actions SHALL be separate forms with separate addresses; no form SHALL offer a signature and an upload together.

#### Scenario: Applicant adds a mandate

- **WHEN** a confirmed admin of the organization adds a mandate with valid bank data and their signature to a submitted agreement
- **THEN** an active mandate exists for the agreement
- **AND** its signed document is the generated mandate, which names the place and today's date of signing and the signer, followed by the signature page, with today as signing date

#### Scenario: Place of signing kept

- **WHEN** a member signs a mandate in "Example City"
- **THEN** the mandate page shows "Example City" next to the signing date
- **AND** a scan uploaded later by a manager clears the stored place

#### Scenario: Member without place of signing

- **WHEN** a confirmed admin submits bank data and a signature without a place of signing
- **THEN** the form is rejected and no mandate exists

#### Scenario: Member without signature

- **WHEN** a confirmed admin submits valid bank data without a drawn signature
- **THEN** the form is rejected with a message at the signature and no mandate exists

#### Scenario: Member uploads

- **WHEN** a member who is not a manager posts a signed PDF with the bank data or to a mandate
- **THEN** the file is not stored

#### Scenario: Manager adds a paper mandate

- **WHEN** a manager within scope adds a mandate with valid bank data, a signed PDF and its signature date
- **THEN** an active mandate exists for the agreement

#### Scenario: Mandate saved before signing

- **WHEN** a manager within scope adds a mandate with valid bank data and no signed PDF
- **THEN** a mandate with a generated reference exists and is not active
- **AND** its page shows the manager the reference, a download of the prefilled mandate document and an upload

#### Scenario: Signed mandate uploaded later

- **WHEN** the manager uploads the signed PDF with its signature date to that mandate
- **THEN** the mandate is active

#### Scenario: Member signs a mandate that awaits its signed document

- **WHEN** a member of the organization opens a mandate without signed PDF
- **THEN** the page shows the mandate's wording and the signature, and neither an upload nor a download of the unsigned mandate
- **AND** signing makes the mandate active

#### Scenario: Member who is a manager

- **WHEN** a member of the organization who is also a manager within scope opens a mandate without signed PDF
- **THEN** the page offers the signature and the upload as two forms

#### Scenario: Manager on the member's form

- **WHEN** a manager who is not a member of the organization opens the form on which members add a mandate
- **THEN** access is denied, and the manager's own form for a paper mandate is offered on the agreement page

#### Scenario: Second active mandate refused

- **WHEN** a mandate is added to an agreement that already has a non-revoked mandate
- **THEN** the action is refused with a message pointing to revoking the existing mandate
