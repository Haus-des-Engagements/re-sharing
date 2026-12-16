# lending-separation Specification

## Purpose
The boundary between lending and the rest of the platform: the switch that turns lending off, and the rule that resources, bookings and everything counting them contain no lending.
## Requirements
### Requirement: Lending can be switched off

A setting SHALL switch lending on or off for a deployment and SHALL be on by default. When it is off, the navigation and the dashboard SHALL show no lending entry, every lending page including the redirects of old lending links SHALL answer "not found", and all other pages SHALL work unchanged.

#### Scenario: Switched on

- **WHEN** lending is on
- **THEN** the navigation offers the borrow page to everyone and the loans and items pages to managers

#### Scenario: Navigation when switched off

- **WHEN** lending is off and a manager opens any page
- **THEN** the navigation contains no link to a lending page

#### Scenario: Pages when switched off

- **WHEN** lending is off and any lending page or an old lending link is requested
- **THEN** the answer is "not found"

#### Scenario: Rooms when switched off

- **WHEN** lending is off
- **THEN** rooms can be listed and booked, and the dashboard, the manager pages and the reports open without error

### Requirement: Resources are rooms and parking lots

A resource SHALL be a room or a parking lot. Resources SHALL have no stock and compensations no daily rate. The manager's resource pages SHALL not offer lendable items.

#### Scenario: Resource form

- **WHEN** a manager opens the form to create a resource
- **THEN** the types offered are room and parking lot and the form has no stock field

#### Scenario: Compensation form

- **WHEN** a manager edits a compensation
- **THEN** the form has no daily rate

#### Scenario: Resource list

- **WHEN** items exist and a manager opens the resource list
- **THEN** no item is listed and the list has no stock column

### Requirement: Bookings contain no lending

A loan SHALL NOT create a booking. Loans SHALL NOT appear in a user's bookings list, in the manager's bookings list, on a booking page or among the dashboard's upcoming bookings. No two confirmed bookings of a resource SHALL overlap, without exception.

#### Scenario: Loan created

- **WHEN** a user creates a loan
- **THEN** the number of bookings is unchanged

#### Scenario: Bookings list

- **WHEN** a user's organization has a loan and a room booking
- **THEN** the bookings list shows the room booking only

#### Scenario: Overlapping bookings

- **WHEN** a second confirmed booking is saved for a resource and a time that a confirmed booking already takes
- **THEN** it is rejected

### Requirement: Counts and scheduled jobs cover bookings only

Home statistics, the booking report, the custom email counts, the invoice list, bundled invoices, booking reminders, the monthly bookings overview and the free bookings of an organization SHALL be computed from bookings of rooms and parking lots. A loan SHALL NOT change any of them.

#### Scenario: Home statistics

- **WHEN** a confirmed loan is added
- **THEN** the number of bookings on the home page stays the same

#### Scenario: Booking report

- **WHEN** staff open the booking report
- **THEN** the resource types offered are room and parking lot

#### Scenario: Invoices

- **WHEN** an organization has a past loan with an amount and no room booking
- **THEN** it is not listed among the bookings to invoice and has nothing to bundle

#### Scenario: Reminders

- **WHEN** a loan is picked up within the reminder period
- **THEN** the booking reminder command sends nothing for it

#### Scenario: Free bookings

- **WHEN** an organization with a limited number of free bookings borrows an item without a price
- **THEN** its used free bookings stay the same

### Requirement: Dependency between lending and the rest

Lending code SHALL NOT import from the bookings or resources apps. No other app SHALL import from lending, except the dashboards app and the project configuration. Migrations are exempt.

#### Scenario: Import from lending in a room app

- **WHEN** a module of bookings, resources, organizations, users, providers, agreements or emails imports from lending
- **THEN** the test suite fails

#### Scenario: Import from bookings in lending

- **WHEN** a module of lending outside its migrations imports from bookings or resources
- **THEN** the test suite fails
