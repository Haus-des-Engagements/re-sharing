## Why

Managers enter the mandates that organizations signed on paper before the app existed. Those mandates already have a reference, which the bank and the organization know. The form for paper mandates always assigns the next generated reference, so an existing mandate can only be entered with its own reference through the admin or the spreadsheet import, which managers do not use.

## What Changes

- The manager's form for a paper mandate gets an optional field **Mandate reference**, asked first. Left empty, the mandate gets the next generated reference as before.
- An entered reference is validated: at most 35 characters from the set a SEPA file accepts, and not the reference of another mandate, compared without regard to case.
- The prefilled mandate to download from that form prints the entered reference.
- An entered reference is never replaced: if another mandate takes it between validation and saving, saving is refused.

### Non-goals

- The reference of a saved mandate cannot be changed.
- Members cannot enter a reference; their form does not have the field.
- The format of generated references is unchanged. An entered reference in that format moves the numbering on, like an imported one.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `sepa-mandates`: a manager may enter the reference of a paper mandate; references are generated otherwise.

## Impact

- **Code:** `ManagerMandateForm` in `re_sharing/agreements/forms.py`, `manager_create_mandate` and `manager_mandate_from_form` in `re_sharing/agreements/services.py`.
- **Docs:** the manager guide.
- **Translations:** three new strings.
