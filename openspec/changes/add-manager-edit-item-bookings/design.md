## Context

A loan (`lending.Loan`) has a period and lines (`LoanLine`) with item, quantity, the daily rate as booked, a stored amount and `cancelled_at`. The total of a loan is the sum of its active lines.

- Managers cancel through `manager_cancel_loan` and `manager_cancel_loan_line`. Both call `_cancel_loan` and `_cancel_line`, which the borrower's services use too and which refuse once the period has started (`Loan.is_cancelable()`, `LoanLine.is_cancelable()`).
- The same two methods decide in the templates whether a cancel button is shown: in the header of the manager's loan page, in each row of the manager's list, and in `_loan_lines.html`, which the borrower's and the manager's loan page share.
- Lines can only be added or changed in the admin (`LoanLineInline`).
- Loans have no messages or comments, and lending sends no emails.

## Goals / Non-Goals

**Goals:**

- Managers correct a loan after the fact without the admin.
- The borrower sees what a manager noted.

**Non-Goals:**

- See the proposal.

## Decisions

### 1. Managers cancel without the limit, on the page of the loan

`Loan.is_cancelable()` and `LoanLine.is_cancelable()` stay the borrower's rule. Managers get a rule of their own: a loan can be cancelled unless it is cancelled, a line unless it is cancelled. `_cancel_loan` and `_cancel_line` take the rule to apply, so the borrower's and the manager's services keep sharing the writing.

The manager's loan page uses the manager's rule for its header button and, through a parameter of `_loan_lines.html`, for the lines. The borrower's page is unchanged.

The manager's list of loans keeps the borrower's rule for its row buttons. Cancelling a loan that has started or ended is a correction, made with the whole loan in view, not one click in a list.

Cancelling stays a mark (`cancelled_at`, status); nothing is deleted, and both models are in the audit log. There is no way back outside the admin.

### 2. Adding a line is an override

`manager_add_loan_line(user, slug, item_id, quantity, total_amount=None)` adds a line for the loan's period. It checks neither stock nor pickup and return days nor closures nor a lending pause: the manager records what happened. It refuses a cancelled loan and a quantity below one.

Without an amount the line is priced like any other: `calculate_line_total` with the item's daily rate, the quantity and `count_days` of the loan's pickup and return date, and the rate is stored on the line. With an amount, the rate is stored only if it gives that amount.

An item may appear on several lines of a loan. Merging into an existing line would hide that something was added later. All items are offered, managers-only items too.

A line added to a confirmed loan counts for the availability of its item from then on, like every active line of a confirmed loan.

### 3. The amount of a line is edited directly

`manager_set_loan_line_amount(user, slug, line_id, total_amount)` writes `total_amount`, zero or more. The stored daily rate is kept only if rate × quantity × days still gives the amount and is emptied otherwise. That is the rule the conversion of the old data used: a rate on a line always explains its amount, and the pages show no rate that contradicts the amount next to it. Cancelled lines cannot be changed; they do not count in the total.

*Alternative:* a custom daily rate per line. The manager knows the amount, not the rate, and agreed prices are rarely per day.

### 4. Comments are a model of their own

```
LoanComment (TimeStampedModel)
  loan (cascade), user (protect), text (max. 2048)
```

`manager_add_loan_comment(user, slug, text)` creates one, on any loan, cancelled ones included. Lending sends no emails, so there is nothing to bypass. A selector returns the comments of a loan, oldest first. The borrower's and the manager's loan page list them with the author's name and the time; the manager's page has the form and says that the borrower can read it.

Only managers write. A comment is not registered with the audit log: it is never changed, and it can only be deleted in the admin, where it is an inline of the loan.

*Alternative:* reusing `BookingMessage` would make lending depend on bookings again.

### 5. Requests

Three routes under `/lending/manager/loans/<slug>/`, registered with `lending_path` like all lending routes, so they answer "not found" when lending is off and the test that walks all routes covers them:

| Route | Name |
|---|---|
| `lines/add/` | `manager-add-loan-line` |
| `lines/<id>/amount/` | `manager-set-loan-line-amount` |
| `comments/add/` | `manager-add-loan-comment` |

Each is POST only and for managers only, validates with a form, and redirects to the manager's loan page with a message: success, the first form error, or the refusal of the service. They are plain forms; nothing on the page is swapped in place.

## Risks / Trade-offs

- [A line is added although nothing is in stock] → intended; what others can borrow in that period drops accordingly and is never negative.
- [An amount is typed wrongly] → the audit log holds the old value; the borrower sees the amount on the loan page.
- [A past loan or line is cancelled by mistake] → the button asks for confirmation as today; a line is added again, a loan is set back in the admin.
- [Amounts change after a loan was invoiced] → no loan has an invoice number, and invoices for loans are a later change. That change decides whether an invoice number locks a loan.
- [A comment reaches the borrower only when they open the loan] → accepted; the form says so. Emails are a non-goal.

## Migration Plan

One schema migration, `lending 0005`, for `LoanComment`. No data migration: the three messages on old item bookings were not carried over (archived `separate-lending-app`, "Messages on item bookings").
