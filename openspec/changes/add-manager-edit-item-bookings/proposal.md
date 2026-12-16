## Why

Managers can confirm and cancel a loan, but only until its period starts, and they cannot change what was lent. Corrections after the fact are routine: an organization took one more item at pickup, a price was agreed by hand, something needs to be noted for the borrower. Today that means the Django admin.

This change was first written for booking groups. Lending has moved into its own app (`separate-lending-app`), so it is rewritten for `Loan` and `LoanLine`. Its changes to the free bookings quota are dropped: a loan is no booking and cannot use a free booking.

## What Changes

- Managers **add a line** to a loan: item, quantity and optionally an amount. The loan's period is used; stock, pickup and return days and closures are not checked.
- Managers **set the amount** of a line.
- Managers **cancel a loan or a line also after the period has started**. Borrowers keep the limit.
- Managers **write a comment** on a loan. The borrower sees it on the loan page; no email is sent.

### Non-goals

- Changing the period of a loan, or the item and quantity of a line.
- Comments by borrowers, and emails for comments.
- Invoices for loans.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `manager-lending-management`: managers cancel without the limit of the period; new requirements for adding a line, setting an amount and commenting.
- `equipment-lending`: the loan page shows the comments.

## Impact

- `re_sharing/lending`: model `LoanComment` with migration and admin; services, selectors, forms, manager views, routes; templates of the manager's and the borrower's loan page.
- Nothing outside `lending`.
- Depends on `separate-lending-app`, whose specs it modifies; that change is archived first.
