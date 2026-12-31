## ADDED Requirements

### Requirement: Managers with permission manage events

Only a manager with the permission to manage events SHALL create, edit, copy, publish and cancel events and see registrations. All other users SHALL be refused.

#### Scenario: Manager without permission

- **WHEN** a manager without the permission opens the list of events to manage
- **THEN** access is denied

### Requirement: An event is a course or a gathering

An event SHALL have at least one session before it is published. A course SHALL have a price, a minimum and maximum number of participants, a decision date and a cancellation deadline before its first session, the decision date not after the cancellation deadline. A gathering SHALL have no price and no minimum; its maximum is optional.

#### Scenario: Course without a minimum

- **WHEN** a manager saves a course without a minimum number of participants
- **THEN** the form shows an error and nothing is saved

#### Scenario: Decision after the cancellation deadline

- **WHEN** a manager saves a course whose decision date is after its cancellation deadline
- **THEN** the form shows an error and nothing is saved

#### Scenario: Course on two dates

- **WHEN** a manager adds sessions on 5 March and 12 March
- **THEN** the event page shows both and deadlines are compared with 5 March

#### Scenario: Publishing without a session

- **WHEN** a manager publishes an event that has no session
- **THEN** the event stays a draft and the reason is shown

### Requirement: Events can have a category

Managers of events SHALL maintain a list of categories and SHALL be able to give an event one of them. A category that is in use SHALL not be deleted. Renaming a category SHALL not change its slug.

#### Scenario: Category in use

- **WHEN** a manager deletes a category that belongs to an event
- **THEN** the deletion is refused and the page says why

#### Scenario: Rename

- **WHEN** a manager renames a category
- **THEN** its events keep it and lists on other websites that filter by its slug still work

### Requirement: Every event has one public page

A published event SHALL have a public page that is readable without an account, shows its texts, sessions, place and prices, and holds the registration form while registration is possible. Its address SHALL not change after publication. Drafts SHALL be visible to managers of events only. A page SHALL list the upcoming events.

#### Scenario: Title changed after publication

- **WHEN** a manager changes the title of a published event
- **THEN** the page shows the new title at the same address

#### Scenario: Past event

- **WHEN** a visitor opens the page of an event that is over
- **THEN** the page is shown without a form

#### Scenario: Cancelled event

- **WHEN** a visitor opens the page of a cancelled event
- **THEN** the page says at the top that the event is cancelled and shows no form

#### Scenario: Draft

- **WHEN** a visitor opens the address of a draft
- **THEN** the answer is 404

### Requirement: Events can be copied

Copying an event SHALL create a draft with its texts, category, prices and settings, without sessions, dates, deadlines and registrations.

#### Scenario: Copy a past course

- **WHEN** a manager copies a past course with ten registrations
- **THEN** a draft with the same title and price exists that has no session and no registration

### Requirement: A manager decides whether a course takes place

A course SHALL change to confirmed or cancelled only through a manager. Confirming SHALL inform all registered participants. From the decision date on, the managers of events SHALL be reminded once by email of an undecided course.

#### Scenario: Confirm below the minimum

- **WHEN** a manager confirms a course with 5 registrations and a minimum of 6
- **THEN** the page asks for confirmation, names both numbers, and the course is confirmed after it

#### Scenario: Undecided course

- **WHEN** the daily command runs on or after the decision date of a published course that is not decided
- **THEN** the managers of events receive one email
- **AND** the next run sends no second one

### Requirement: Changes to a published event respect registrations

When sessions or the place of a published event change, everybody registered or waiting SHALL be informed. When the sessions of a course change, registered participants without an invoice SHALL be able to cancel free of charge for the configured number of days, at most until the first session. With registrations, the cancellation deadline SHALL only move to a later date. A maximum below the number of registered people SHALL cancel nobody.

#### Scenario: Course moved after the deadline

- **WHEN** a manager moves a session of a confirmed course after the cancellation deadline and before invoices exist
- **THEN** all participants are informed, can cancel free of charge for 7 days, and are not invoiced in that time

#### Scenario: Earlier cancellation deadline

- **WHEN** a manager sets an earlier cancellation deadline for a course with registrations
- **THEN** the form shows an error and nothing is saved

#### Scenario: Lower maximum

- **WHEN** a manager sets the maximum of an event with 12 registered people to 10
- **THEN** all 12 stay registered, the event is full, and nobody moves up until fewer than 10 are registered

### Requirement: Cancelling an event informs everyone

Cancelling an event SHALL email everyone who is registered, pending or on the waiting list, with the manager's optional text, and SHALL prevent new registrations and invoices.

#### Scenario: Too few participants

- **WHEN** a manager cancels a course with 3 registered participants
- **THEN** all 3 receive the cancellation email and no invoice is ever created for them

#### Scenario: Invoices already exist

- **WHEN** a manager cancels a course for which 2 invoices were created
- **THEN** the page lists the 2 registrations with their invoice numbers and says that credit notes are made in the accounting system

### Requirement: Managers send updates

A manager SHALL be able to send a formatted message to all registered participants of an event. Each participant SHALL receive their own email.

#### Scenario: Update to participants

- **WHEN** a manager sends an update for an event with 12 registered, 2 cancelled, 3 waiting and 1 pending registrations
- **THEN** 12 emails are sent and no recipient sees another address

### Requirement: Events can be switched off

While the setting is off, all event pages and the API SHALL answer with 404 and no page SHALL link to them.

#### Scenario: Switched off

- **WHEN** the setting is off and somebody opens an event page
- **THEN** the answer is 404
