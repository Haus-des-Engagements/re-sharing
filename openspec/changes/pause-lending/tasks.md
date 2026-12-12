Every task is done test first: write the failing tests, then the code.

## 1. Pause

- [x] 1.1 Tests for `LendingPause`: active by default, text representation; factory
- [x] 1.2 Add `LendingPause` with migration `0003`
- [x] 1.3 Test and admin: pauses are listed with message and state and can be filtered by state
- [x] 1.4 Tests and selector `get_active_pauses`: active pauses only, none without a pause

## 2. No new loans while paused

- [x] 2.1 Tests for `build_loan_request` and `create_loan`: refused with the code `paused` and the message of the pause, for a borrower, a manager and a visitor; accepted with a pause that is not active; cancelling a loan still works
- [x] 2.2 Check the pause first in `build_loan_request`

## 3. Borrow page

- [x] 3.1 View tests: the notice with the message above the items, items and stock listed, quantities and button disabled, also in the item list loaded for chosen dates; no notice and nothing disabled without an active pause
- [x] 3.2 View tests: request, preview and confirmation are refused with the message; the refusal is titled "Lending is paused"
- [x] 3.3 Pass the active pauses to the borrow page and show the notice; disable quantities and button; title for the code `paused`

## 4. Records and checks

- [x] 4.1 `README.md`: pauses in the list of what lending needs
- [x] 4.2 Translations: extract, translate German and French, compile
- [x] 4.3 Full test suite and pre-commit; fix all errors
