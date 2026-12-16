## MODIFIED Requirements

### Requirement: Manager records the board decision

The system SHALL allow a manager within scope to approve or reject a submitted agreement, recording a decision date. Approval SHALL require a complete signed document. Approval SHALL NOT require a SEPA mandate: an agreement without a mandate, or with a mandate that has no signed document, is approved like any other, its collections wait for a signed mandate before they enter a collection run, and the approval form SHALL tell the manager that no signed mandate exists. Deciding on an agreement that is not submitted SHALL be refused. Non-managers SHALL be denied. Agreement decisions SHALL NOT change the organization status.

#### Scenario: Approve a submitted agreement

- **WHEN** a manager approves a submitted agreement that has a complete signed document and an active mandate, entering a decision date
- **THEN** the agreement status becomes `Active` with decision date and deciding manager stored
- **AND** the organization receives a decision email
- **AND** the organization status is unchanged

#### Scenario: Approval without signed document

- **WHEN** a manager approves a submitted agreement that has no signed document
- **THEN** the approval is refused with a message naming the missing document

#### Scenario: Approval without mandate

- **WHEN** a manager approves a submitted agreement that has a complete signed document and no mandate
- **THEN** the agreement status becomes `Active` with all effects of approval
- **AND** its collections carry no mandate and are in no collection run until a mandate is signed

#### Scenario: Approval with mandate awaiting its signed PDF

- **WHEN** a manager approves a submitted agreement whose mandate was saved without a signed PDF
- **THEN** the agreement status becomes `Active` and its collections wait for the signed mandate

#### Scenario: Hint in the approval form

- **WHEN** a manager opens a submitted agreement without an active mandate
- **THEN** the approval form says that no signed mandate exists and that fees are not collected until one is signed

#### Scenario: Reject a submitted agreement

- **WHEN** a manager rejects a submitted agreement entering a decision date
- **THEN** the agreement status becomes `Rejected`
- **AND** the organization receives a decision email
- **AND** no group or code is granted

#### Scenario: Decision on an active agreement

- **WHEN** a manager tries to approve or reject an active agreement
- **THEN** the action is refused

#### Scenario: Manager outside scope

- **WHEN** a manager scoped to groups that do not include the kind's group opens the agreement
- **THEN** the action is denied
