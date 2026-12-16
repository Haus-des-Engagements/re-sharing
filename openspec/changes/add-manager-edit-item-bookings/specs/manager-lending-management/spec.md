## MODIFIED Requirements

### Requirement: Managers confirm and cancel loans

Managers SHALL see the page of any loan with the same content as the borrower. A manager SHALL be able to confirm a pending loan until the period of the loan starts. A manager SHALL be able to cancel a loan and to cancel a single line at any time, also after the period has started or ended, unless it is already cancelled. Confirming a loan SHALL NOT reactivate cancelled lines. A cancelled line SHALL stay visible on the loan.

#### Scenario: Confirm a pending loan

- **WHEN** a manager confirms a pending loan with one active and one cancelled line
- **THEN** the loan is confirmed and the cancelled line stays cancelled

#### Scenario: Cancel a loan of another organization

- **WHEN** a manager cancels a loan of an organization they do not belong to
- **THEN** the loan and its lines are cancelled

#### Scenario: Cancel a line

- **WHEN** a manager cancels one line of a loan
- **THEN** the line is cancelled, stays listed on the loan and the loan keeps its status

#### Scenario: Cancel a past loan

- **WHEN** a manager cancels a confirmed loan whose period has ended
- **THEN** the loan and its lines are cancelled

#### Scenario: Actions on a past loan

- **WHEN** a manager opens the page of a confirmed loan whose period has ended
- **THEN** the page offers to cancel the loan and each active line

#### Scenario: Already cancelled

- **WHEN** a manager tries to cancel a cancelled loan or a cancelled line
- **THEN** the request is refused

#### Scenario: Not a manager

- **WHEN** a user who is not a manager calls a manager action for a loan
- **THEN** access is denied and the loan is unchanged

## ADDED Requirements

### Requirement: Managers add a line to a loan

A manager SHALL be able to add a line to a loan that is not cancelled, with an item, a quantity of at least one and optionally an amount. The line SHALL apply to the period of the loan. Availability, pickup and return days, closures and a lending pause SHALL NOT be checked. Without an amount the line SHALL amount to the item's daily price times the quantity times the days of the period. Managers-only items SHALL be offered.

#### Scenario: Line with an amount

- **WHEN** a manager adds 2 units of an item to a loan with an amount of 12 €
- **THEN** the loan has a further active line of 2 units for 12 € and its total rises by 12 €

#### Scenario: Line without an amount

- **WHEN** a manager adds 1 unit of an item with a daily price of 5 € to a loan from Monday to Wednesday without an amount
- **THEN** the line amounts to 15 €

#### Scenario: Past loan and nothing in stock

- **WHEN** a manager adds an item to a loan whose period has ended and of which nothing was available in that period
- **THEN** the line is added

#### Scenario: Cancelled loan

- **WHEN** a manager adds a line to a cancelled loan
- **THEN** the request is refused and no line is created

#### Scenario: Not a manager

- **WHEN** a user who is not a manager tries to add a line
- **THEN** access is denied and no line is created

### Requirement: Managers set the amount of a line

A manager SHALL be able to set the amount of an active line to any amount of zero or more. The total of the loan SHALL follow. The amount of a cancelled line SHALL NOT be changeable.

#### Scenario: New amount

- **WHEN** a manager sets the amount of a line of 30 € to 20 €
- **THEN** the line amounts to 20 € and the total of the loan is 10 € lower

#### Scenario: Negative amount

- **WHEN** a manager submits a negative amount
- **THEN** the request is refused and the line is unchanged

#### Scenario: Cancelled line

- **WHEN** a manager submits an amount for a cancelled line
- **THEN** the request is refused

### Requirement: Managers comment on a loan

A manager SHALL be able to write a comment on any loan. A comment SHALL be stored with its author and time. Writing a comment SHALL NOT send an email. The manager's loan page SHALL list the comments of the loan, oldest first, and SHALL say that the borrower can read them.

#### Scenario: Comment written

- **WHEN** a manager writes a comment on a loan
- **THEN** the manager's loan page shows it with the manager's name and the time
- **AND** no email is sent

#### Scenario: Empty comment

- **WHEN** a manager submits a comment without text
- **THEN** no comment is created

#### Scenario: Not a manager

- **WHEN** a user who is not a manager tries to write a comment
- **THEN** access is denied and no comment is created
