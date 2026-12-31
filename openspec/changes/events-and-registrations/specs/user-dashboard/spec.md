## MODIFIED Requirements

### Requirement: Section order

The dashboard SHALL show the sections in this order: the user's organizations, the upcoming bookings and requests, the user's upcoming event registrations, and the equipment loans. The registrations section SHALL only be shown when events are switched on and the user has an upcoming registration. The equipment loans section SHALL only be shown when lending is switched on and the user is a manager or one of the user's organizations may borrow.

#### Scenario: User who cannot borrow

- **WHEN** a user who is not a manager and whose organizations are in no group eligible for lending opens the dashboard
- **THEN** the organizations section comes before the upcoming bookings section and no equipment loans section is shown

#### Scenario: User of an eligible organization

- **WHEN** a user who is not a manager and has a confirmed booking permission for an organization that may borrow opens the dashboard
- **THEN** the equipment loans section is shown after the upcoming bookings section

#### Scenario: Manager

- **WHEN** a manager opens the dashboard
- **THEN** the equipment loans section is shown after the upcoming bookings section

#### Scenario: Lending switched off

- **WHEN** lending is switched off and a manager opens the dashboard
- **THEN** no equipment loans section is shown

#### Scenario: Upcoming registration

- **WHEN** events are switched on and a user with an upcoming registration opens the dashboard
- **THEN** the registrations section is shown after the upcoming bookings section, with one row that links to the registration

#### Scenario: No registration

- **WHEN** a user without an upcoming registration opens the dashboard
- **THEN** no registrations section is shown
