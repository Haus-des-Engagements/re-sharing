## MODIFIED Requirements

### Requirement: Agreement visibility

The system SHALL show an organization's agreements with kind, status, amount, start and end in the agreements section of the organization page, each linked to its agreement page, to the organization's confirmed users and to managers who can manage the organization; collections are shown on the agreement page. There SHALL be no separate page for an organization's agreements. Managers SHALL see a list of agreements filterable by kind, status and whether the agreement has an open mandate, within their scope, with a count of submitted agreements, and the organization list SHALL link to it. The list SHALL show for each agreement the reference of its open mandate, the one that is not revoked, linked to the mandate and marked while its signed document is missing. Other users SHALL NOT see an organization's agreements.

#### Scenario: Organization user sees own agreements

- **WHEN** a confirmed user of an organization opens the organization page
- **THEN** all agreements of that organization are listed in its agreements section, each linked to its page

#### Scenario: Organization without agreements

- **WHEN** a confirmed user opens the page of an organization that has no agreements
- **THEN** the agreements section says so and offers the kinds the organization can apply for

#### Scenario: Manager sees the organization's agreements

- **WHEN** a manager who can manage the organization opens the organization page
- **THEN** the organization's agreements are listed and the page offers no action to add an agreement

#### Scenario: Foreign user denied

- **WHEN** a user without a confirmed permission on the organization opens the organization page
- **THEN** the page shows no agreements section

#### Scenario: Manager list filtered by status

- **WHEN** a manager filters the agreement list by `Submitted`
- **THEN** only submitted agreements of kinds within the manager's scope are listed

#### Scenario: Manager list shows the mandate reference

- **WHEN** a manager opens the agreement list and an agreement has a mandate that is not revoked
- **THEN** the agreement's row shows the mandate's reference, linked to the mandate

#### Scenario: Mandate awaiting the signed document

- **WHEN** an agreement's open mandate has no signed document
- **THEN** the reference is shown with a note that the signed mandate is awaited

#### Scenario: Manager list filtered by mandate

- **WHEN** a manager filters the agreement list by `without SEPA mandate`
- **THEN** only agreements without a mandate or with revoked mandates only are listed
