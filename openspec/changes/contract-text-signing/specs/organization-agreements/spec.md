## MODIFIED Requirements

### Requirement: Agreement kinds are configuration

The system SHALL provide an agreement kind model edited by staff in the admin. A kind SHALL define the organization group it grants, a billing interval of yearly or monthly, whether a deposit is required, a notice period, whether an end date is required, an optional minimum amount, the entrances granted on approval (none for kinds without an entrance code), a notification mode of per collection or once at approval, the collection day, for yearly kinds the collection month, an intro text shown on the application page, a contract text as described in `agreement-documents`, its application fields, an active flag and an accepting-applications flag. Kinds SHALL NOT be editable outside the admin. A kind with agreements SHALL NOT be deletable; it is deactivated instead.

#### Scenario: Kind not accepting applications is hidden

- **WHEN** a kind has its accepting-applications flag unset
- **THEN** it is not offered on the application page
- **AND** managers can still create agreements of that kind

#### Scenario: Inactive kind

- **WHEN** a kind has its active flag unset
- **THEN** it is not offered on the application page, managers cannot create agreements of it, and no new collections are created for its agreements

#### Scenario: Kind in use cannot be deleted

- **WHEN** staff try to delete a kind that has agreements in the admin
- **THEN** the deletion is not offered

### Requirement: Organization members can apply

The system SHALL allow a user with a confirmed booking permission of any role on an organization with status `Confirmed` to submit an application for a kind that is active and accepting applications. An application SHALL record start date, an amount not below the kind's minimum amount where one is set, the answers to the kind's active application fields and SHALL have status `Submitted`. An application SHALL require the applicant's online signature, the place of signing, a typed name and a drawn signature, for every kind; without it the system SHALL reject the application and create nothing. The system SHALL reject applications from users without a confirmed booking permission, for organizations that are not confirmed, and for kinds for which the organization already has a submitted or active agreement. The organization page SHALL show the open kinds as available actions.

#### Scenario: Confirmed organization applies

- **WHEN** a confirmed admin of a confirmed organization submits a valid membership application with their signature
- **THEN** an agreement with status `Submitted` is created
- **AND** the organization and the responsible managers receive an application email

#### Scenario: Application without signature

- **WHEN** an admin submits an otherwise valid application without a drawn signature
- **THEN** the form is rejected with a message at the signature and no agreement exists

#### Scenario: Application without place of signing

- **WHEN** an admin submits an application with a signature but without the place of signing
- **THEN** the form is rejected and no agreement exists

#### Scenario: Signature without name

- **WHEN** an admin submits an application with a drawn signature but without the typed name
- **THEN** the form is rejected and no agreement exists

#### Scenario: Pending organization

- **WHEN** an admin of a pending organization opens the application page
- **THEN** the action is denied with a hint that the organization must be confirmed first

#### Scenario: Deactivated organization

- **WHEN** an admin of a deactivated organization opens the application page
- **THEN** the action is denied

#### Scenario: Booker applies

- **WHEN** a user with a confirmed booker permission submits a valid application with their signature
- **THEN** an agreement with status `Submitted` is created with that user as contact person

#### Scenario: Unconfirmed permission

- **WHEN** a user whose booking permission is still pending submits an application
- **THEN** the action is denied

#### Scenario: Duplicate application for the same kind

- **WHEN** an organization already has a submitted or active agreement of a kind and applies for it again
- **THEN** the form is rejected with a message naming the existing agreement

### Requirement: Signed document

An agreement SHALL carry a signed document (PDF, private storage) with its signing date. For an application it SHALL be the generated contract described in `agreement-documents` followed by the applicant's signature page, with the day of the application as signing date and the place the applicant gave as place of signing. The place of an online signature SHALL be stored with the agreement and shown on the agreement page next to the signing date; an uploaded scan SHALL clear it. The application page SHALL show the kind's intro text and contract text and SHALL NOT offer the upload of a signed PDF, a signing date or a download of the contract. While an agreement is submitted, a confirmed member of its organization SHALL be able to sign the contract on the agreement page, which adds a missing signed document or replaces the stored one; members SHALL NOT upload a signed document. A manager within scope SHALL be able to upload a signed PDF with its signing date while the agreement is submitted or active, and when creating an agreement as described in `manager-agreement-management`. An agreement SHALL record the applicant as its contact person. Signing and uploading SHALL be separate forms with separate addresses: the signature in the contract section of the agreement page, the upload among the manager's actions. A stored signed document SHALL count as complete. Approval SHALL require a complete signed document.

#### Scenario: Application page

- **WHEN** an admin opens the application page of a kind
- **THEN** the kind's intro text and contract text are shown
- **AND** the form has no field for a signed PDF or a signing date and the page offers no contract download

#### Scenario: Signed with the application

- **WHEN** an admin submits a valid application with their signature
- **THEN** the agreement's signed document is the generated contract followed by a signature page naming the admin and the organization
- **AND** its signing date is today

#### Scenario: Member signs a submitted agreement without contract

- **WHEN** a member signs on the agreement page of a submitted agreement that has no signed document
- **THEN** the agreement has the generated contract with the member's signature page as signed document and today as signing date

#### Scenario: Member signs again

- **WHEN** a member signs on the agreement page of a submitted agreement that has a signed document
- **THEN** the newly signed contract replaces the stored one

#### Scenario: Member uploads

- **WHEN** a member who is not a manager posts a signed PDF to the signing form or to the manager's upload
- **THEN** nothing is stored and the upload is denied

#### Scenario: Member of an active agreement

- **WHEN** a member opens their active agreement
- **THEN** the page offers neither signing nor an upload of the contract, and a posted signature is refused

#### Scenario: Manager uploads

- **WHEN** a manager within scope uploads a signed PDF with a signing date to a submitted or active agreement
- **THEN** the document and date are stored on the agreement

#### Scenario: Manager is offered no signature

- **WHEN** a manager who is not a member of the organization opens the agreement page
- **THEN** the manager's actions offer the upload and the page offers no signature

#### Scenario: Member who is a manager

- **WHEN** a member of the organization who is also a manager within scope opens a submitted agreement
- **THEN** the contract section offers the signature and the manager's actions offer the upload, as two forms

#### Scenario: Non-PDF rejected

- **WHEN** a manager uploads a non-PDF file as signed document
- **THEN** the form is rejected

#### Scenario: Contact person recorded

- **WHEN** an admin submits an application
- **THEN** the agreement records that admin as its contact person
