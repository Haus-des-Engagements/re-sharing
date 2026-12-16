## Why

An agreement can only be approved once its SEPA mandate is signed. The board decides on the agreement, not on how it is paid: an organization that is accepted should become a member also when its mandate is still missing, and some agreements are paid by transfer.

## What Changes

- **Approval no longer requires a SEPA mandate.** A manager approves a submitted agreement that has a signed contract, with or without a mandate, signed or not.
- Collections of an agreement without an active mandate are created as before and wait: they enter no collection run until a mandate is signed, and they are listed for the manager as needing attention. This is how agreements entered by a manager without a mandate already behave.
- The approval form tells the manager when the agreement has no signed mandate.

### Non-goals

- The signed contract stays required for approval.
- How collections without a mandate are settled by hand is not changed.
- No reminder to the organization about the missing mandate.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organization-agreements`: approving an agreement requires a complete signed document and no longer an active mandate.

## Impact

- **Code:** `approve_agreement` in `re_sharing/agreements/services.py`, the agreement page view and `show_agreement.html`.
- **Docs:** the manager guide.
- **Translations:** one new string, two removed.
