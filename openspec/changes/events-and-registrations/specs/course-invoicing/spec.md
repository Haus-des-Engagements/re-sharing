## ADDED Requirements

### Requirement: Invoices follow the free cancellation deadline

The daily command SHALL create one final invoice for every registered participant of a confirmed course who can no longer cancel free of charge, with the price stored in the registration. It SHALL create none for undecided or cancelled courses, for cancelled registrations, or for a price of zero.

#### Scenario: Confirmed course

- **WHEN** the deadline of a confirmed course with 8 registered and 1 cancelled participants has passed and the command runs
- **THEN** 8 invoices are requested, addressed to the participants
- **AND** running the command again requests none

#### Scenario: Confirmed but still cancellable

- **WHEN** a course is confirmed ten days before its cancellation deadline
- **THEN** no invoice is created before the deadline has passed

#### Scenario: Undecided course

- **WHEN** the deadline has passed and the course is not decided
- **THEN** no invoice is created

#### Scenario: Confirmed after the deadline

- **WHEN** a course is confirmed two days after its cancellation deadline
- **THEN** the next run requests the invoices

#### Scenario: Cancelled while invoices are created

- **WHEN** a manager cancels a course while the command runs
- **THEN** no further invoice is requested and the page lists those already requested

#### Scenario: Participant stays away

- **WHEN** a registered participant did not cancel in time and does not attend
- **THEN** the participant is invoiced like everybody else

#### Scenario: Waiting person

- **WHEN** invoices are created for a course and 3 people are still waiting
- **THEN** no invoice is created for them

### Requirement: Course invoices carry their tax note

Every course invoice SHALL be exempt from VAT with a rate of 0 % and SHALL show the configured tax note. While no note is configured, no invoice SHALL be requested and managers SHALL be informed.

#### Scenario: Note on the invoice

- **WHEN** an invoice for a course is requested
- **THEN** the request holds a tax rate of 0 % and the configured note

#### Scenario: Note missing

- **WHEN** the note is not configured and invoices are due
- **THEN** none is requested and managers receive an email

### Requirement: No invoice is created twice

The request SHALL be recorded before the accounting system is called. When its answer is missing or cannot be read, the invoice SHALL be marked unclear, managers SHALL be informed, and it SHALL not be requested again until a manager releases it.

#### Scenario: Timeout

- **WHEN** the accounting system does not answer in time
- **THEN** the invoice is unclear and the next run does not request it

#### Scenario: Manager finds the invoice

- **WHEN** a manager enters the invoice number for an unclear invoice
- **THEN** the invoice counts as created

#### Scenario: Manager finds no invoice

- **WHEN** a manager releases an unclear invoice
- **THEN** the next run requests it

### Requirement: Refused invoices can be corrected

When the accounting system refuses an invoice, its message SHALL be shown to managers, who SHALL be able to correct the data and request it again. One refusal SHALL not stop the other invoices. When the accounting system refuses the connection itself, the run SHALL stop, managers SHALL be informed once, and the invoices SHALL be requested by the next run.

#### Scenario: Wrong postal code

- **WHEN** one of 8 invoices is refused because of the postal code
- **THEN** 7 invoices are created and the eighth shows the message and can be requested again

#### Scenario: Wrong credentials

- **WHEN** the accounting system answers the first of 8 requests with status 401
- **THEN** the run stops, no invoice is failed or unclear, and the next run requests all 8

### Requirement: Payment status is visible

The daily command SHALL mark an invoice paid when the accounting system reports it as paid. The participant list SHALL show the invoice number and status.

#### Scenario: Payment arrives

- **WHEN** the accounting system reports an invoice as paid
- **THEN** the participant list shows it as paid after the next run
