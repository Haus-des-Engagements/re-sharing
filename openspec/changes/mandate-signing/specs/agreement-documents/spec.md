## MODIFIED Requirements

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
