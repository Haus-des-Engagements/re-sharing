## Context

A loan (`lending.Loan`) has a period and lines (`LoanLine`) with item, quantity, the daily rate as booked, a stored amount and `cancelled_at`. The total of a loan is the sum of its active lines. Managers confirm and cancel through `manager_confirm_loan`, `manager_cancel_loan` and `manager_cancel_loan_line`; all three refuse once the period has started, like the borrower's actions, because they share `Loan.is_cancelable()`. Loans have no messages or comments.

## Goals / Non-Goals

**Goals:**

- Managers correct a loan after the fact without the admin.
- The borrower sees what a manager noted.

**Non-Goals:**

- See the proposal.

## Decisions

### 1. Adding a line is an override

`manager_add_loan_line(user, slug, item_id, quantity, total_amount=None)` adds a line for the loan's period. It checks neither stock nor pickup and return days nor closures nor a lending pause: the manager records what happened. It refuses a cancelled loan and a quantity below one.

Without an amount the line is priced like any other: the item's daily rate, the quantity and `count_days` of the loan's period through `calculate_line_total`, and the rate is stored on the line. With an amount, the rate is stored only if it gives that amount.

An item may appear on several lines of a loan. Merging into an existing line would hide that something was added later.

### 2. The amount of a line is edited directly

`manager_set_loan_line_amount(user, slug, line_id, total_amount)` writes `total_amount`. The stored daily rate is kept only if rate × quantity × days still gives the amount and is emptied otherwise, the rule the conversion used: a rate on a line always explains its amount. Cancelled lines cannot be changed; they do not count in the total.

*Alternative:* a custom daily rate per line. The manager knows the amount, not the rate, and agreed prices are rarely per day.

### 3. Managers cancel without the limit

The manager services stop using `is_cancelable()` and refuse only what is already cancelled. The borrower's services keep the limit. The manager's loan page offers the actions accordingly. Cancelling stays a mark (`cancelled_at`, status), nothing is deleted; both models are in the audit log.

### 4. Comments are a model of their own

```
LoanComment
  loan (cascade), user (protect), text (max. 2048), created
```

`manager_add_loan_comment(user, slug, text)` creates one. No email is sent, so there is no task to bypass. The borrower's and the manager's loan page list the comments oldest first with author and time; the manager's page has the form and says that the borrower can read it.

Only managers write. A comment cannot be edited or deleted outside the admin.

*Alternative:* reusing `BookingMessage` would make lending depend on bookings again.

### 5. Requests

Like the existing manager actions of a loan: POST only, manager only, a message on success or refusal and a redirect to the manager's loan page.

## Risks / Trade-offs

- [A line is added although nothing is in stock] → intended; availability of other loans in that period drops accordingly, it is never negative.
- [An amount is typed wrongly] → the audit log holds the old value; the borrower sees the amount on the loan page.
- [Amounts change after a loan was invoiced] → loans have no invoices yet. The change that adds them decides whether an invoice number locks a loan.
- [A comment is the first text a borrower can receive from a manager without an email] → the form says so; emails are a non-goal.

## Migration Plan

One schema migration for `LoanComment`. No data migration: the three messages on old item bookings were not carried over (`separate-lending-app`, "Messages on item bookings").
