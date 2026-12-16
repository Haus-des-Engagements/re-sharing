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

Managers SHALL see the page of any loan with the same content as the borrower. A manager SHALL be able to confirm a pending loan, to cancel a loan and to cancel a single line, each until the period of the loan starts. Confirming a loan SHALL NOT reactivate cancelled lines.

#### Scenario: Confirm a pending loan

- **WHEN** a manager confirms a pending loan with one active and one cancelled line
- **THEN** the loan is confirmed and the cancelled line stays cancelled

#### Scenario: Cancel a loan of another organization

- **WHEN** a manager cancels a loan of an organization they do not belong to
- **THEN** the loan and its lines are cancelled

#### Scenario: Cancel a line

- **WHEN** a manager cancels one line of a loan
- **THEN** the line is cancelled and the loan keeps its status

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
