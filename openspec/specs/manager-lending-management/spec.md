# manager-lending-management Specification

## Purpose
What managers and staff do in lending: items and their images, the list of loans, confirming and cancelling loans, the lending report, and the configuration kept in the admin.
## Requirements
### Requirement: Managers manage items

Managers SHALL be able to list, create and edit items with name, description, stock, daily price and the managers-only mark, and to add and delete images of an item. The pages SHALL be restricted to managers.

#### Scenario: List of items

- **WHEN** a manager opens the item list
- **THEN** every item is shown with name, stock, daily price and the managers-only mark, and the page offers to create an item

#### Scenario: Create an item

- **WHEN** a manager submits the item form with valid data
- **THEN** the item exists with a slug made from its name and its page is shown

#### Scenario: Invalid item

- **WHEN** a manager submits the item form without a name
- **THEN** no item is created and the form shows the error

#### Scenario: Change the stock

- **WHEN** a manager changes the stock of an item from 5 to 3
- **THEN** the borrow page shows at most 3 as available

#### Scenario: Add and delete an image

- **WHEN** a manager adds an image to an item and later deletes it
- **THEN** the borrow page shows the image after adding and no longer after deleting

#### Scenario: Not a manager

- **WHEN** a user who is not a manager opens an item management page
- **THEN** access is denied

### Requirement: Manager list of loans

Managers SHALL be able to list the loans of all organizations with creation time, organization, borrower, items, period, total and status. The list SHALL be filterable by status, with confirmed as the default, by organization name, and by a date that matches the pickup date, the return date or either. Loans whose period has ended SHALL be hidden unless requested.

#### Scenario: Default list

- **WHEN** a manager opens the list and a confirmed upcoming, a cancelled upcoming and a confirmed past loan exist
- **THEN** only the confirmed upcoming loan is shown

#### Scenario: Past loans requested

- **WHEN** the manager asks for past loans as well
- **THEN** the confirmed past loan is shown too

#### Scenario: Pickups of a day

- **WHEN** the manager filters by a date and "only pickups"
- **THEN** only loans with that pickup date are shown

#### Scenario: Returns of a day

- **WHEN** the manager filters by a date and "only returns"
- **THEN** only loans with that return date are shown

#### Scenario: Organization search

- **WHEN** the manager searches for a part of an organization's name
- **THEN** only loans of matching organizations are shown

#### Scenario: Not a manager

- **WHEN** a user who is not a manager opens the list
- **THEN** access is denied

### Requirement: Managers confirm and cancel loans

Managers SHALL see the page of any loan with the same content as the borrower. A manager SHALL be able to confirm a pending loan until the period of the loan starts. On the page of a loan, a manager SHALL be able to cancel the loan and to cancel a single line at any time, also after the period has started or ended, unless it is already cancelled. In the list of loans, cancelling SHALL be offered only until the period starts. Confirming a loan SHALL NOT reactivate cancelled lines. A cancelled line SHALL stay listed on the loan.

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

#### Scenario: Cancel a line of a running loan

- **WHEN** a manager cancels one of two lines of a loan whose period has started
- **THEN** the line is cancelled and the total of the loan is that of the other line

#### Scenario: Actions on the page of a past loan

- **WHEN** a manager opens the page of a confirmed loan whose period has ended
- **THEN** the page offers to cancel the loan and each active line

#### Scenario: Past loan in the list

- **WHEN** a manager lists past loans
- **THEN** the row of a loan whose period has started offers no cancelling

#### Scenario: Already cancelled

- **WHEN** a manager tries to cancel a cancelled loan or a cancelled line
- **THEN** the request is refused

#### Scenario: Not a manager

- **WHEN** a user who is not a manager calls a manager action for a loan
- **THEN** access is denied and the loan is unchanged

### Requirement: Lending report

Staff SHALL be able to open a lending report for a year. For every item and month it SHALL show the number of active lines of confirmed loans picked up in that month, their amount and the amount of loans without an invoice number. It SHALL show the totals per month and for the year, the totals of the loans already picked up, and the number and amount not yet invoiced. The reports page SHALL link to it.

#### Scenario: Lines of a month

- **WHEN** two confirmed loans picked up in March contain an item with amounts of 30 € and 20 € and one of the loans has an invoice number
- **THEN** March shows 2 lines and 50 € for the item, and the not invoiced amount is that of the loan without invoice number

#### Scenario: Cancelled lines and loans

- **WHEN** a line is cancelled or its loan is pending or cancelled
- **THEN** the report does not count it

#### Scenario: Year selection

- **WHEN** staff select another year
- **THEN** the report shows the loans picked up in that year

#### Scenario: Not staff

- **WHEN** a user who is not staff opens the lending report
- **THEN** access is denied

### Requirement: Configuration in the admin

Staff SHALL be able to maintain in the admin: the pickup and return slots, one per kind and weekday, each with start time, end time and an active mark; the closures; items with their images; loans with their lines, including the invoice number of a loan. Whether the organizations of an organization group may borrow SHALL be a setting of the organization group itself, off by default, and the list of organization groups SHALL show it.

#### Scenario: Group marked as eligible

- **WHEN** staff mark an organization group as eligible for lending
- **THEN** organizations of that group can borrow

#### Scenario: Mark removed

- **WHEN** staff remove the mark from the only eligible group of an organization
- **THEN** the organization can no longer borrow and its existing loans are unchanged

#### Scenario: New group

- **WHEN** staff create an organization group without setting the mark
- **THEN** its organizations cannot borrow

#### Scenario: Slot deactivated

- **WHEN** staff deactivate the pickup slot of a weekday
- **THEN** that weekday is no longer accepted as pickup date

#### Scenario: Second slot for the same weekday

- **WHEN** staff add a second pickup slot for a weekday that already has one
- **THEN** it is rejected

### Requirement: Managers add a line to a loan

On the page of a loan that is not cancelled, a manager SHALL be able to add a line with an item, a quantity of at least one and optionally an amount of zero or more. All items SHALL be offered, also those marked as managers only. The line SHALL apply to the period of the loan. Availability, pickup and return days, closures and a lending pause SHALL NOT be checked. Without an amount the line SHALL amount to the item's daily price times the quantity times the days of the period. An item that is already on the loan SHALL get a line of its own. A line added to a confirmed loan SHALL count for the availability of its item.

#### Scenario: Line with an amount

- **WHEN** a manager adds 2 units of an item to a loan with an amount of 12 €
- **THEN** the loan has a further active line of 2 units for 12 € and its total rises by 12 €

#### Scenario: Line without an amount

- **WHEN** a manager adds 1 unit of an item with a daily price of 5 € to a loan from Monday to Wednesday without an amount
- **THEN** the line amounts to 15 € and shows the daily price of 5 €

#### Scenario: Item already on the loan

- **WHEN** a manager adds 1 unit of an item of which the loan already has a line of 2 units
- **THEN** the loan has two lines of that item, of 2 units and of 1 unit

#### Scenario: Past loan and nothing in stock

- **WHEN** a manager adds an item to a loan whose period has ended and of which nothing was available in that period
- **THEN** the line is added

#### Scenario: While lending is paused

- **WHEN** a manager adds a line to a loan while a pause is active
- **THEN** the line is added

#### Scenario: Availability afterwards

- **WHEN** a manager adds 2 units of an item with a stock of 5 to a confirmed upcoming loan
- **THEN** 3 units are available to others for a period that overlaps

#### Scenario: Quantity of zero

- **WHEN** a manager submits a line with a quantity of zero
- **THEN** the request is refused and no line is created

#### Scenario: Cancelled loan

- **WHEN** a manager adds a line to a cancelled loan
- **THEN** the request is refused and no line is created

#### Scenario: Not a manager

- **WHEN** a user who is not a manager tries to add a line
- **THEN** access is denied and no line is created

### Requirement: Managers set the amount of a line

A manager SHALL be able to set the amount of an active line to any amount of zero or more. The total of the loan SHALL follow. A line SHALL show its daily price only while that price times the quantity times the days of the period gives its amount. The amount of a cancelled line SHALL NOT be changeable.

#### Scenario: New amount

- **WHEN** a manager sets the amount of a line of 30 € to 20 €
- **THEN** the line amounts to 20 € and the total of the loan is 10 € lower

#### Scenario: Daily price no longer applies

- **WHEN** a manager sets the amount of a line of 2 units at 5 € per day over 3 days from 30 € to 20 €
- **THEN** the line shows no daily price

#### Scenario: Free of charge

- **WHEN** a manager sets the amount of a line to 0 €
- **THEN** the line amounts to 0 €

#### Scenario: Negative amount

- **WHEN** a manager submits a negative amount
- **THEN** the request is refused and the line is unchanged

#### Scenario: Cancelled line

- **WHEN** a manager submits an amount for a cancelled line
- **THEN** the request is refused

#### Scenario: Not a manager

- **WHEN** a user who is not a manager tries to set an amount
- **THEN** access is denied and the line is unchanged

### Requirement: Managers comment on a loan

A manager SHALL be able to write a comment on any loan, also a cancelled one. A comment SHALL be stored with its author and time. Writing a comment SHALL NOT send an email. The manager's loan page SHALL list the comments of the loan, oldest first, each with author and time, and SHALL say that the borrower can read them.

#### Scenario: Comment written

- **WHEN** a manager writes a comment on a loan
- **THEN** the manager's loan page shows it with the manager's name and the time
- **AND** no email is sent

#### Scenario: Two comments

- **WHEN** a loan has two comments
- **THEN** the earlier one is listed first

#### Scenario: Empty comment

- **WHEN** a manager submits a comment without text
- **THEN** no comment is created

#### Scenario: Not a manager

- **WHEN** a user who is not a manager tries to write a comment
- **THEN** access is denied and no comment is created
