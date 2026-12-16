Every implementation task is done test first: write the failing tests, then the code. `separate-lending-app` is archived before this change is started.

## 1. Cancelling without the limit

- [ ] 1.1 Service tests: a manager cancels a loan and a line after the period has started and after it has ended; an already cancelled loan or line is refused; the borrower's services still refuse after the start
- [ ] 1.2 Manager services refuse only what is cancelled
- [ ] 1.3 View tests and template: the manager's page of a past loan offers to cancel the loan and each active line

## 2. Adding a line

- [ ] 2.1 Service tests for `manager_add_loan_line`: with an amount, without an amount (priced by rate, quantity and days), stored daily rate only when it gives the amount, past loan, nothing in stock, lending paused, managers-only item, cancelled loan, quantity below one, unknown item, not a manager
- [ ] 2.2 Implement the service
- [ ] 2.3 Form, view and route `manager-add-loan-line` with tests; form on the manager's loan page with all items

## 3. Amount of a line

- [ ] 3.1 Service tests for `manager_set_loan_line_amount`: new amount and total, daily rate kept or emptied, negative amount, cancelled line, line of another loan, not a manager
- [ ] 3.2 Implement the service
- [ ] 3.3 Form, view and route `manager-set-loan-line-amount` with tests; amount field per active line on the manager's loan page

## 4. Comments

- [ ] 4.1 Model tests and model `LoanComment` with factory, migration, admin (inline of the loan) and audit log
- [ ] 4.2 Service tests for `manager_add_loan_comment` (created with author, empty text, not a manager, no email sent) and selector for the comments of a loan, oldest first
- [ ] 4.3 Implement service and selector
- [ ] 4.4 Form, view and route `manager-add-loan-comment` with tests; comments and form on the manager's loan page with the notice that the borrower can read them
- [ ] 4.5 Borrower's loan page lists the comments and offers no form; no section without comments; tests

## 5. Finish

- [ ] 5.1 The test that walks every lending route with lending off covers the new routes
- [ ] 5.2 Translations: extract, translate German and French, compile
- [ ] 5.3 Full test suite with coverage of at least 95 % and pre-commit; fix all errors
