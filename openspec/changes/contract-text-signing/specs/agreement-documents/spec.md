## ADDED Requirements

### Requirement: Contract text per kind

An agreement kind SHALL optionally carry a contract text, written by staff in the admin with paragraphs, bold, italics, lists and links. The application page SHALL show the contract text after the kind's intro text and before the form. The agreement page SHALL show it above the signature where a member signs the contract there. The intro text SHALL NOT be part of the contract.

#### Scenario: Contract text on the application page

- **WHEN** an organization admin opens the application page of a kind with an intro text and a contract text
- **THEN** the page shows the intro text, then the contract text, then the form

#### Scenario: Kind without contract text

- **WHEN** a kind has no contract text
- **THEN** its application page shows no contract section and still asks for the signature

#### Scenario: Contract text where a member signs later

- **WHEN** a member opens a submitted agreement that has no signed document
- **THEN** the agreement page shows the kind's contract text above the signature

### Requirement: Generated contract

The system SHALL generate the contract of an agreement as a PDF when it is signed online. The contract SHALL contain the kind's name; the organization's name, address, email and phone; the signing member as representative with name, function and email; the amount with the billing interval, the start date, the end date and the deposit, formatted in German; the answers of the kind's application fields under their labels; and the kind's contract text as it stands at signing, with its paragraphs, emphasis and lists. Values that are not set SHALL be left out. A contract text longer than a page SHALL continue on further pages. A kind without contract text SHALL yield a contract with the data only. The contract SHALL NOT be offered for download before it is signed. Changing a kind's contract text SHALL NOT change signed documents that are already stored.

#### Scenario: Data of the application

- **WHEN** an organization admin applies for a membership with 80 € and the function "Board" and signs
- **THEN** the signed document contains the kind's name, the organization's name and address, the admin's name and email, "Board" and the amount `80,00`

#### Scenario: Contract text in the document

- **WHEN** the kind's contract text has a paragraph with a bold phrase and a list of three items
- **THEN** the signed document contains the paragraph and the three items in their order

#### Scenario: Kind-specific answers

- **WHEN** a coworking kind defines the field desks and an application with 2 desks is signed
- **THEN** the signed document shows the field's label with the value 2

#### Scenario: Kind without contract text

- **WHEN** an application for a kind without contract text is signed
- **THEN** the signed document consists of the data and the signature page

#### Scenario: Long contract text

- **WHEN** the contract text does not fit on one page
- **THEN** the signed document has as many contract pages as the text needs, followed by the signature page

#### Scenario: Text changed afterwards

- **WHEN** staff change a kind's contract text after an agreement of that kind was signed
- **THEN** the agreement's stored signed document still contains the earlier text

#### Scenario: No unsigned download

- **WHEN** a member or manager opens the agreement page
- **THEN** the page offers no download of an unsigned contract

## REMOVED Requirements

### Requirement: Contract template per kind

**Reason**: The contract is written as text on the kind and the signed PDF is generated from it. A fillable PDF with exactly named form fields no longer has a use.

**Migration**: Write the contract of each kind into its contract text before applications are signed against it. The template files stay in private storage and can be removed by hand.

### Requirement: Prefilled contract

**Reason**: The prefilled contract existed to be printed and signed by hand, or to be read before signing online. Applicants no longer upload, and they read the contract on the page.

**Migration**: Members sign on the application page or, while the agreement is submitted, on the agreement page. Managers upload contracts that were signed on paper. The signed document of an agreement stays downloadable from the agreement page.

### Requirement: Prefilled contract before applying

**Reason**: The application page shows the contract text itself, and the values in the contract are the ones the applicant has just entered.

**Migration**: None. The preview request on the application page no longer exists.
