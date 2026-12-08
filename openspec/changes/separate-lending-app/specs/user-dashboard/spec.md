## MODIFIED Requirements

### Requirement: Section order

The dashboard SHALL show the sections in this order: the user's organizations, the upcoming bookings and requests, and the equipment loans. The equipment loans section SHALL only be shown when lending is switched on and the user is a manager or one of the user's organizations may borrow.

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

### Requirement: Rows link to their detail page

Each organization, booking and equipment loan on the dashboard SHALL be shown as one row that as a whole links to its detail page; there SHALL be no separate details button.

#### Scenario: Organization row

- **WHEN** the user has a booking permission for an organization
- **THEN** the organization's row shows its name and status and links to the organization's detail page

#### Scenario: Booking row

- **WHEN** the user's organization has an upcoming pending or confirmed booking
- **THEN** the booking's row shows the short date (weekday abbreviation, day and month), start and end time, title, resource, organization and status, and links to the booking's detail page

#### Scenario: Equipment loan row

- **WHEN** one of the user's organizations has a pending or confirmed equipment loan
- **THEN** the loan's row shows the period, the borrowed items with quantities, the organization and the status, and links to the loan's page

### Requirement: Create actions in section headers

Each section header SHALL offer its create action: "New Organization" for organizations, "New Booking Request" for bookings and "Borrow Equipment" for equipment loans. On narrow screens the action MAY show only its icon but SHALL keep an accessible label.

#### Scenario: Create actions present

- **WHEN** a manager opens the dashboard and lending is switched on
- **THEN** the page links to the organization creation, booking creation and borrow pages, each with an accessible label

## ADDED Requirements

### Requirement: Link to all loans

The equipment loans section SHALL link to the list of all loans.

#### Scenario: Footer link

- **WHEN** the equipment loans section is shown
- **THEN** it links to the list of loans
