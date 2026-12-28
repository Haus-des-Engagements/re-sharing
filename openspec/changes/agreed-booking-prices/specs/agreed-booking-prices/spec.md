## ADDED Requirements

### Requirement: A booking stores its agreed hourly rate

When a booking is priced with a compensation that has an hourly rate, the system SHALL store that rate on the booking together with its total amount. A later change of the compensation's rate SHALL NOT change the stored rate or total of any existing booking. Confirming a pending booking SHALL NOT change them either.

#### Scenario: Rate raised after booking

- **WHEN** a 2 hour booking was made at 20 €/h and the compensation's rate is raised to 25 €/h
- **THEN** the booking keeps a total of 40 €

#### Scenario: Pending booking confirmed after the raise

- **WHEN** a pending 2 hour booking made at 20 €/h is confirmed after the raise to 25 €/h
- **THEN** its total is 40 €

#### Scenario: New booking after the raise

- **WHEN** a 2 hour booking is made after the raise to 25 €/h
- **THEN** its total is 50 €

### Requirement: Editing keeps the agreed rate

When a paid booking is edited and its resource, compensation and organization stay the same, the system SHALL keep its agreed rate and compute the total from that rate and the new duration. If the duration is also unchanged, the stored total SHALL be kept. When the resource, the compensation or the organization changes, the system SHALL use the current rate of the selected compensation.

#### Scenario: Title edited

- **WHEN** a 2 hour booking made at 20 €/h gets a new title after the raise to 25 €/h
- **THEN** its total stays 40 €

#### Scenario: Booking extended

- **WHEN** the same booking is extended to 3 hours
- **THEN** its total is 60 €

#### Scenario: Booking moved to another year

- **WHEN** the same booking is moved to a date in the next year with the same duration
- **THEN** its total stays 40 €

#### Scenario: Room changed

- **WHEN** the same booking is moved to another room with the same compensation
- **THEN** its total is 50 €

### Requirement: The edit form shows the agreed rate

When a booking is edited with its resource and organization unchanged, the compensation selector SHALL show the agreed rate for the booking's own compensation and SHALL offer that compensation even if it is inactive. For another resource or organization it SHALL show current rates and active compensations only.

#### Scenario: Agreed rate shown

- **WHEN** the selector is requested for the edit of a booking made at 20 €/h after the raise to 25 €/h
- **THEN** the booking's compensation is selected and shown with 20 €/h

#### Scenario: Deactivated compensation

- **WHEN** the booking's compensation was deactivated and the selector is requested for the same room and organization
- **THEN** that compensation is offered and selected

#### Scenario: Deactivated compensation in another room

- **WHEN** the selector is requested for the same booking with another room
- **THEN** the deactivated compensation is not offered

### Requirement: Existing paid bookings receive an agreed rate

The migration SHALL give every existing booking with a total amount and a duration an agreed rate that reproduces its total, and SHALL NOT change any total.

#### Scenario: Booking made at an earlier rate

- **WHEN** a 2 hour booking has a total of 30 € and its compensation's rate is 20 €/h
- **THEN** its agreed rate is 15 €/h and its total stays 30 €

### Requirement: Admin changes to a series leave existing prices alone

When the compensation or the amount per booking of a series is changed in the admin, the system SHALL NOT change the compensation, agreed rate or total of its existing bookings.

#### Scenario: Older series moved to another compensation

- **WHEN** an admin gives a series with `is_quota_priced` false a compensation of 15 €/h instead of 12 €/h
- **THEN** its existing bookings keep their compensation and total
- **AND** dates added later are priced at 15 €/h

### Requirement: Changes to compensations are recorded

The system SHALL record the creation, change and deletion of a compensation in the audit log, with the old and new values, the time and the acting user.

#### Scenario: Rate changed by a manager

- **WHEN** a manager raises a rate from 20 to 25 €/h
- **THEN** the audit log has an entry with the manager, the time and the change from 20 to 25
