# agreement-documents Specification

## Purpose
TBD - created by archiving change agreement-documents. Update Purpose after archive.
## Requirements
### Requirement: Contract template per kind

An agreement kind SHALL optionally carry a contract template, a fillable PDF uploaded in the admin and kept in private storage. The admin SHALL list the template's form fields and mark which of them the system fills.

#### Scenario: Template uploaded

- **WHEN** staff upload a fillable PDF as a kind's contract template
- **THEN** the kind's admin page lists its field names, marking `organization_name` as filled and an unknown name such as `place_date` as left empty

#### Scenario: Non-PDF refused

- **WHEN** staff upload a file that is not a PDF as contract template
- **THEN** the admin rejects it

### Requirement: Prefilled contract

The system SHALL offer the organization's confirmed members and managers in scope a download of the kind's contract template filled with the agreement's data while the agreement is submitted or active. Form fields SHALL be filled by name: organization name, address, phone, email and website; a ticked representation checkbox; representative name, function and email; amount, start date, end date and deposit formatted in German; the kind's name; and the answers of the kind's application fields under `detail_<key>`. Other fields SHALL stay empty, and all fields SHALL stay editable. The representative SHALL be the agreement's contact person, or without one the downloading organization member. The document SHALL be generated on request and not stored.

#### Scenario: Applicant downloads the prefilled contract

- **WHEN** the admin who applied for a membership with 80 € opens the prefilled contract
- **THEN** the PDF contains the organization's name, address, phone, email and website, the admin's name and email, the function from the application and the amount `80,00`

#### Scenario: Kind without template

- **WHEN** an agreement's kind has no contract template
- **THEN** the agreement page offers no prefilled contract and the download returns not found

#### Scenario: Closed agreement

- **WHEN** an agreement is ended or rejected
- **THEN** the prefilled contract is no longer offered

#### Scenario: Other users

- **WHEN** a booker of the organization or a manager out of scope requests the prefilled contract
- **THEN** access is denied

### Requirement: Generated SEPA mandate

The system SHALL generate the SEPA mandate as a separate PDF containing the creditor's name, address and identifier, the mandate reference, the standard wording of a recurring core direct debit mandate including the refund notice, the agreement's kind, the debtor organization and its address, account holder, bank, IBAN and BIC. Generated to be signed on paper, it SHALL end with empty lines for place, date and signature. Signed online, it SHALL show the place and date of signing and name the signer with a reference to the signature page instead of those lines. The mandate page SHALL offer it for download to managers within scope, as long as the mandate is not revoked; members of the organization SHALL NOT be offered the unsigned mandate. Where a member signs a mandate online, the page SHALL show the creditor's name, address and identifier, the agreement's kind and the mandate's wording including the refund notice above the signature. The mandate SHALL be generated on request, not stored, and never attached to emails.

#### Scenario: Manager downloads the mandate before it is signed

- **WHEN** a manager within scope opens the mandate document of a mandate saved without signed PDF
- **THEN** the PDF contains the mandate reference, the creditor identifier, the account holder and the full IBAN

#### Scenario: Mandate signed online

- **WHEN** a member signs a mandate online in "Example City"
- **THEN** the first page of the signed mandate shows "Example City" with the date of signing and the signer's name, and no empty signature line

#### Scenario: Wording where a member signs

- **WHEN** a member of the organization opens the mandate form
- **THEN** the page shows the creditor identifier, the authorization and the refund notice above the bank data and the signature

#### Scenario: Revoked mandate

- **WHEN** a mandate is revoked
- **THEN** its mandate document is no longer offered

#### Scenario: Other users

- **WHEN** a member of the organization who is not a manager requests the mandate document
- **THEN** access is denied

### Requirement: Prefilled contract before applying

The application page of a kind with a contract template SHALL offer a download of the contract prefilled with the values entered in the application form, the organization's data and the applying member as representative. The system SHALL validate the entered values like a submission and show the form's errors instead of a document when they are invalid. The download SHALL NOT create an agreement or send emails, and SHALL leave the entered values in the form.

#### Scenario: Download before submitting

- **WHEN** an organization admin enters 80 € and the function "Board" on the membership application and requests the prefilled contract
- **THEN** the response is a PDF containing the organization's name, the admin's name, "Board" and the amount `80,00`, and no agreement exists

#### Scenario: Invalid input

- **WHEN** the admin requests the prefilled contract with an amount below the kind's minimum
- **THEN** the application form is shown again with the amount error and no document

#### Scenario: Kind without template

- **WHEN** the kind has no contract template
- **THEN** the application page offers no prefilled contract download and a preview request returns not found

### Requirement: Prefilled mandate before saving

The mandate form SHALL offer managers within scope a download of the generated mandate filled with the entered bank data and the reference the mandate will get when saved. The system SHALL validate the entered values like saving and show the form's errors instead of a document when they are invalid, and SHALL refuse the download where saving the mandate would be refused. The download SHALL NOT create a mandate and SHALL leave the entered values in the form. Members of the organization SHALL NOT be offered the download.

#### Scenario: Download before saving

- **WHEN** a manager within scope enters valid bank data on the mandate form of a submitted agreement and requests the prefilled mandate
- **THEN** the response is a PDF containing the account holder, the full IBAN and the reference the mandate gets when saved, and no mandate exists

#### Scenario: Invalid IBAN

- **WHEN** the manager requests the prefilled mandate with an invalid IBAN
- **THEN** the mandate form is shown again with the IBAN error and no document

#### Scenario: Closed agreement

- **WHEN** the agreement is ended or rejected
- **THEN** the prefilled mandate is refused like saving a mandate

#### Scenario: Member

- **WHEN** a member of the organization who is not a manager opens the mandate form
- **THEN** it offers no download of the prefilled mandate
