## MODIFIED Requirements

### Requirement: Managers create agreements

A manager SHALL be able to create an agreement in the frontend for a confirmed organization and an active kind within the manager's scope, whether or not the kind accepts applications. Creating SHALL start from the manager's list of agreements; an organization's page SHALL NOT offer it. The manager SHALL first choose the kind, then fill the organization, the status `Submitted` or `Active`, the common agreement data, the kind's fields and optionally the signed document and notes. The system SHALL refuse kinds outside the manager's scope, inactive kinds, organizations that are not confirmed and an organization that already has a submitted or active agreement of the kind. Creating SHALL NOT send emails. The kind's minimum amount SHALL NOT bind managers, so that existing agreements with lower amounts can be entered; it is shown as a hint.

#### Scenario: Submitted agreement from a paper application

- **WHEN** a manager creates a submitted coworking agreement for a confirmed organization
- **THEN** the agreement has status `Submitted`, no email is sent, and it follows the normal mandate and decision flow

#### Scenario: Existing member entered as active

- **WHEN** a manager creates an active membership agreement with a decision date for a confirmed organization that is not yet in the member group
- **THEN** the agreement has status `Active` with that decision date and the manager as decider
- **AND** the organization is added to the member group
- **AND** no entrance code, deposit collection or first-period collection is created

#### Scenario: Billing of an agreement entered as active

- **WHEN** an active agreement is entered by a manager
- **THEN** the daily job creates collections only for periods due after the agreement was created

#### Scenario: Amount below the minimum entered by a manager

- **WHEN** a manager creates or edits an agreement with an amount below the kind's minimum amount
- **THEN** the agreement is saved with that amount

#### Scenario: Kind outside scope

- **WHEN** a manager opens the create form for a kind whose group is outside their scope
- **THEN** access is denied

#### Scenario: Duplicate agreement

- **WHEN** a manager creates an agreement of a kind the organization already holds as submitted or active
- **THEN** the form is rejected with a message naming the existing agreement

#### Scenario: Organization page

- **WHEN** a manager opens an organization's page
- **THEN** it offers no action to add an agreement

#### Scenario: Non-manager

- **WHEN** a user who is not a manager opens the create form
- **THEN** access is denied
