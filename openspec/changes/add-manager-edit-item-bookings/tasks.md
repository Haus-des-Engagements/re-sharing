Every implementation task is done test first: write the failing tests, then the code.

## 1. Cancelling without the limit

- [ ] 1.1 Service tests: a manager cancels a loan and a line after the period has started and after it has ended; an already cancelled loan or line is refused; the borrower's services still refuse after the start
- [ ] 1.2 Manager's rule for loan and line next to the borrower's; `_cancel_loan` and `_cancel_line` take the rule; manager services use the manager's rule
- [ ] 1.3 View tests: the manager's page of a past loan offers to cancel the loan and each active line and nothing for cancelled ones; the borrower's page of the same loan offers nothing; a row of a past loan in the manager's list offers nothing
- [ ] 1.4 Manager's loan page and `_loan_lines.html` (parameter for the rule) accordingly

## 2. Adding a line

- [ ] 2.1 Service tests for `manager_add_loan_line`: with an amount, without an amount (priced by rate, quantity and days), item without a price, stored daily rate only when it gives the amount, past loan, pending loan, nothing in stock, lending paused, managers-only item, cancelled loan, quantity below one, unknown item, not a manager; the availability of the item drops for a confirmed loan
- [ ] 2.2 Implement the service
- [ ] 2.3 Form (item, quantity, optional amount), view and route `manager-add-loan-line` with tests: line added, each refusal as a message, only by POST, not a manager
- [ ] 2.4 Form on the manager's loan page with all items; not shown for a cancelled loan

## 3. Amount of a line

- [ ] 3.1 Service tests for `manager_set_loan_line_amount`: new amount and total, zero, daily rate kept when it still gives the amount and emptied otherwise, negative amount, cancelled line, line of another loan, not a manager
- [ ] 3.2 Implement the service
- [ ] 3.3 Form, view and route `manager-set-loan-line-amount` with tests: amount set, each refusal as a message, only by POST, not a manager
- [ ] 3.4 Amount field per active line on the manager's loan page; the borrower's page shows the new amount and no daily price that contradicts it

## 4. Comments

- [ ] 4.1 Model tests and model `LoanComment` with factory, migration `0005` and admin (inline of the loan)
- [ ] 4.2 Service tests for `manager_add_loan_comment` (created with author, on a cancelled loan, empty text, not a manager) and selector for the comments of a loan, oldest first
- [ ] 4.3 Implement service and selector
- [ ] 4.4 Form, view and route `manager-add-loan-comment` with tests; a test that writing a comment sends no email
- [ ] 4.5 Manager's loan page: comments with author and time, the form, and the notice that the borrower can read them
- [ ] 4.6 Borrower's loan page lists the comments and offers no form; no section without comments; tests

## 5. Finish

- [ ] 5.1 Translations for German and French
- [ ] 5.2 Full test suite and pre-commit pass; `lending` stays covered completely and the total coverage does not drop
