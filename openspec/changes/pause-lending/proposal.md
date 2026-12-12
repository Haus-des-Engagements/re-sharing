## Why

Sometimes nothing can be lent for a while, for example during an inventory or while nobody is there to hand items out. A closure does not cover this: it blocks single pickup and return days, its message is not shown, and requests for later dates stay possible. Switching lending off with `LENDING_ENABLED` hides the pages altogether, so nobody sees what can be borrowed or why it is not possible now.

## What Changes

- A new model `LendingPause` with a message and an active switch, maintained in the admin like time slots and closures.
- Lending is paused while at least one pause is active.
- While paused, the borrow page shows the message of every active pause at its top. The items stay listed with their stock and the dates can still be chosen to see what is available, but the quantities and the button to continue are disabled.
- While paused, a request to borrow, the preview and the confirmation are refused with the message of the pause, for managers too. This is checked in `build_loan_request`, which all three go through, so a preview that was open when the pause started cannot be confirmed either.
- Existing loans are not touched: they are still shown, cancelled and confirmed.

## Non-goals

- A pause that starts or ends by itself on a date. It is switched on and off by hand.
- An exception for managers. Whoever needs to lend during a pause switches it off.
- A manager page for pauses. They are maintained in the admin, like time slots and closures.
- A message per language. The message is one text, like the message of a closure.
- Showing the pause on the dashboard, in the navigation or on the pages of existing loans.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `equipment-lending`: lending can be paused with a message; while paused the borrow page shows the message and the items, and no loan can be requested or created.

## Impact

- `re_sharing/lending/models.py`: `LendingPause`, with migration `0003`.
- `re_sharing/lending/admin.py`: admin for pauses.
- `re_sharing/lending/selectors.py`: `get_active_pauses`.
- `re_sharing/lending/services.py`: `build_loan_request` refuses with the code `paused`.
- `re_sharing/lending/views.py`: the pauses in the context of the borrow page, a title for the refusal.
- `re_sharing/templates/lending/create-loan.html`: the notice, disabled quantities and button.
- `README.md`: pauses in the list of what lending needs.
- Translations for German and French.
- No data migration and no dependency changes: without a pause nothing changes.
