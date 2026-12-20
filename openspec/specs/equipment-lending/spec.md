# equipment-lending Specification

## Purpose
Borrowing items: who may borrow, the items offered, pickup and return dates, availability, price, creating, viewing, listing and cancelling loans, and pausing lending.
## Requirements
### Requirement: Only eligible organizations can borrow

An organization SHALL be able to borrow only if it belongs to at least one organization group that is marked as eligible for lending. A user SHALL be able to borrow for an organization only with a confirmed booking permission for it. A manager SHALL be able to create a loan for any organization. The list of items SHALL be visible without login; borrowing SHALL require login.

#### Scenario: Eligible organization

- **WHEN** a user with a confirmed booking permission for an organization in an eligible group requests a loan for it
- **THEN** the request is accepted

#### Scenario: Organization outside the eligible groups

- **WHEN** a user requests a loan for an organization that is in no eligible group
- **THEN** the request is refused with a message that the organization is not eligible and no loan is created

#### Scenario: No eligible group

- **WHEN** no organization group is marked as eligible and a user who is not a manager requests a loan
- **THEN** the request is refused

#### Scenario: Manager lends to any organization

- **WHEN** a manager requests a loan for an organization that is in no eligible group
- **THEN** the loan is created

#### Scenario: No booking permission

- **WHEN** a user requests a loan for an organization for which they have no confirmed booking permission
- **THEN** no loan is created

#### Scenario: Not logged in

- **WHEN** a visitor who is not logged in opens the borrow page
- **THEN** the items are listed with a notice that borrowing requires login
- **AND** a request to borrow is refused with a request to log in

### Requirement: Items offered for borrowing

The borrow page SHALL list the items with name, first image, daily price and stock, and SHALL show description and all images of an item on request. Items marked as managers only SHALL be listed for and borrowable by managers only.

#### Scenario: Item with details

- **WHEN** an item has a description and two images
- **THEN** its row shows the first image and its details show the description and both images

#### Scenario: Managers-only item hidden

- **WHEN** a user who is not a manager opens the borrow page
- **THEN** items marked as managers only are not listed

#### Scenario: Managers-only item requested anyway

- **WHEN** a user who is not a manager submits a request that contains a managers-only item
- **THEN** the request is refused and no loan is created

#### Scenario: Managers-only item for a manager

- **WHEN** a manager opens the borrow page
- **THEN** items marked as managers only are listed

### Requirement: Pickup and return dates

The pickup date SHALL be a weekday with an active pickup slot and the return date a weekday with an active return slot. The return date SHALL be after the pickup date. Neither date SHALL fall on a closure day. A closure day is a date within the date range of an active closure, an open end counting as unlimited, on one of the closure's weekdays. Days between pickup and return SHALL NOT be checked against closures.

#### Scenario: Valid dates

- **WHEN** pickup slots exist for Monday, return slots for Wednesday, and a user chooses a Monday and the following Wednesday
- **THEN** the dates are accepted

#### Scenario: No slot on the weekday

- **WHEN** a user chooses a pickup date on a weekday without an active pickup slot
- **THEN** the request is refused with a message that pickup is not available on this date

#### Scenario: Return not after pickup

- **WHEN** the return date is the pickup date or earlier
- **THEN** the request is refused

#### Scenario: Pickup on a closure day

- **WHEN** an active closure covers the chosen pickup date
- **THEN** the request is refused

#### Scenario: Inactive closure

- **WHEN** a closure that covers the chosen pickup date is not active
- **THEN** the date is accepted

#### Scenario: Closure between pickup and return

- **WHEN** a closure covers a day between the pickup and the return date and neither of the two dates
- **THEN** the dates are accepted

### Requirement: Availability

The period of a loan SHALL run from the start of the pickup slot on the pickup date to the end of the return slot on the return date. The available quantity of an item for a period SHALL be its stock minus the quantities of the active lines of confirmed loans whose period overlaps. A request for more than the available quantity SHALL be refused. Two requests at the same time SHALL NOT both receive the same unit.

#### Scenario: Part of the stock is lent

- **WHEN** an item has a stock of 5 and a confirmed loan with 2 of it overlaps the chosen period
- **THEN** 3 are available

#### Scenario: Cancelled line

- **WHEN** the only overlapping line of an item is cancelled
- **THEN** the full stock is available

#### Scenario: Pending or cancelled loan

- **WHEN** the only overlapping loan is pending or cancelled
- **THEN** the full stock is available

#### Scenario: Return and pickup on the same day

- **WHEN** a loan ends with the return slot from 11:30 to 12:00 on a day and another period starts with the pickup slot from 12:00 to 12:30 on that day
- **THEN** the two periods do not overlap

#### Scenario: More than available

- **WHEN** a user requests 4 of an item of which 3 are available
- **THEN** the request is refused with a message naming the item and the available quantity

#### Scenario: Two requests for the last unit

- **WHEN** two requests for the last available unit of an item are confirmed at the same time
- **THEN** one loan is created and the other request is refused

### Requirement: Price

The amount of a line SHALL be the daily price of the item times the quantity times the number of calendar days from the pickup date to the return date, both included. The preview SHALL show the amounts that are stored. The daily price SHALL be stored on the line, and a later change of the item's price SHALL NOT change existing loans. An item without a daily price SHALL cost nothing. The total of a loan SHALL be the sum of its active lines.

#### Scenario: Monday to Wednesday

- **WHEN** a user borrows 2 units of an item with a daily price of 5 € from Monday to Wednesday
- **THEN** the line amounts to 30 €

#### Scenario: Preview equals the loan

- **WHEN** a user confirms the preview
- **THEN** the amounts and the total of the loan are those the preview showed

#### Scenario: Price changed later

- **WHEN** the daily price of an item is changed after a loan was created
- **THEN** the loan's line keeps its daily price and its amount

#### Scenario: Item without price

- **WHEN** an item has no daily price
- **THEN** its line amounts to 0 €

#### Scenario: Cancelled line in the total

- **WHEN** a loan has a line of 30 € and a cancelled line of 20 €
- **THEN** its total is 30 €

### Requirement: Creating a loan

A user SHALL choose the dates, the organization and a quantity for one or more items, see a preview and confirm it. Confirming SHALL create one confirmed loan with one line for each item with a quantity above zero and SHALL show the loan's page.

#### Scenario: Two items

- **WHEN** a user confirms a preview with 2 units of one item and 1 unit of another
- **THEN** one confirmed loan with two lines exists and its page is shown

#### Scenario: No item selected

- **WHEN** a user submits the borrow page without a quantity for any item
- **THEN** the request is refused with a request to select at least one item

#### Scenario: Preview without data

- **WHEN** the preview is opened without a request made before
- **THEN** the borrow page is shown

### Requirement: Loan page

The page of a loan SHALL show the organization, the borrower, the creation time, the status, the pickup and return dates with their times, the lines with item, quantity, state and amount, the total, and the comments managers wrote on the loan, oldest first, each with author and time. It SHALL be accessible to the borrower, to users with a confirmed booking permission for the loan's organization and to staff. It SHALL NOT offer to write a comment.

#### Scenario: Member of the organization

- **WHEN** a user with a confirmed booking permission for the loan's organization opens the loan
- **THEN** the page is shown

#### Scenario: Other user

- **WHEN** a user without a booking permission for the loan's organization who is neither the borrower nor staff opens the loan
- **THEN** access is denied

#### Scenario: Comment of a manager

- **WHEN** a manager wrote a comment on a loan and the borrower opens the loan
- **THEN** the comment is shown with its author and time

#### Scenario: No comments

- **WHEN** a loan has no comments
- **THEN** the page shows no comments section

### Requirement: List of loans

A user SHALL be able to list all loans of the organizations for which they have a confirmed booking permission, newest first, including past and cancelled loans. Each entry SHALL show the period, the items with quantities, the organization, the status and the total, and SHALL link to the loan's page.

#### Scenario: Loans of the user's organizations

- **WHEN** a user's organization has a past, a cancelled and an upcoming loan and another organization has a loan
- **THEN** the list shows the three loans of the user's organization and not the other one

### Requirement: Cancelling

Until the period of a loan starts, a user with access to the loan SHALL be able to cancel the whole loan or a single line. Cancelling the loan SHALL cancel the loan and all its lines. Cancelling a line SHALL leave the status of the loan unchanged.

#### Scenario: Cancel the loan

- **WHEN** a user cancels a confirmed loan before its period starts
- **THEN** the loan and all its lines are cancelled and the quantities are available again

#### Scenario: Cancel a line

- **WHEN** a user cancels one of two lines before the period starts
- **THEN** the line is cancelled, the loan stays confirmed and its total is that of the other line

#### Scenario: Period has started

- **WHEN** a user tries to cancel a loan or a line after the period has started
- **THEN** the request is refused

#### Scenario: Already cancelled

- **WHEN** a user tries to cancel a cancelled loan
- **THEN** the request is refused

### Requirement: Pausing lending

Lending SHALL be paused while at least one pause is active. A pause SHALL consist of a message and a switch that says whether it is active, both maintained in the admin. While lending is paused, the borrow page SHALL show the message of every active pause above the items, SHALL still list the items with their stock, and SHALL offer no way to continue to the preview. A request to borrow, the preview and the confirmation SHALL be refused with the message of the pause, for managers too, and no loan SHALL be created. Existing loans SHALL stay unchanged and SHALL still be shown, cancelled and confirmed.

#### Scenario: Borrow page while paused

- **WHEN** a pause with the message "Back in January" is active and a visitor opens the borrow page
- **THEN** the message is shown above the items
- **AND** the items are listed with their stock
- **AND** the quantities and the button to continue are disabled

#### Scenario: Request while paused

- **WHEN** a user submits a request to borrow while a pause is active
- **THEN** the request is refused with the message of the pause and no loan is created

#### Scenario: Pause starts during the preview

- **WHEN** a pause becomes active after a user opened the preview and the user confirms it
- **THEN** the confirmation is refused with the message of the pause and no loan is created

#### Scenario: Manager while paused

- **WHEN** a manager requests a loan while a pause is active
- **THEN** the request is refused

#### Scenario: Pause that is not active

- **WHEN** the only pause is not active
- **THEN** the borrow page shows no message and requests are accepted

#### Scenario: Existing loan while paused

- **WHEN** a user cancels a confirmed loan before its period starts while a pause is active
- **THEN** the loan is cancelled
