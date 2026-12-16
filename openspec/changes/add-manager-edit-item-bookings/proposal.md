## Why

Managers can confirm and cancel a loan, but only until its period starts, and they cannot change what was lent. Corrections after the fact are routine: an organization took one more item at pickup, a price was agreed by hand, something needs to be noted for the borrower. Today that means the Django admin.

This change was first written for booking groups. Lending has moved into its own app (`separate-lending-app`), so it is rewritten for `Loan` and `LoanLine`. Its changes to the free bookings quota are dropped: a loan is no booking and cannot use a free booking.

## What Changes

- Managers **add a line** to a loan: item, quantity and optionally an amount. The loan's period is used; stock, pickup and return days, closures and a lending pause are not checked.
- Managers **set the amount** of a line. A line whose amount no longer follows from its daily price shows no daily price.
- Managers **cancel a loan or a line also after the period has started**, on the page of the loan. Borrowers keep the limit, and so does the list of loans.
- Managers **write a comment** on a loan. The borrower sees it on the loan page; no email is sent.

### Non-goals

- Changing the period of a loan, or the item and quantity of a line.
- Reactivating a cancelled loan or line. A line cancelled by mistake is added again.
- Comments by borrowers, emails for comments, editing or deleting a comment.
- Invoices for loans, and locking a loan that has an invoice number.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `manager-lending-management`: managers cancel without the limit of the period; new requirements for adding a line, setting an amount and commenting.
- `equipment-lending`: the loan page shows the comments.

## Impact

- `re_sharing/lending`: model `LoanComment` with migration `0005` and admin; services, selectors, forms, manager views, three routes; templates of the manager's and the borrower's loan page.
- Nothing outside `lending`, apart from translations.
- The lending report and the availability of items follow the changed lines without a change of their own.
- The change keeps its name from the time of booking groups; the archived lending change refers to it by that name.
