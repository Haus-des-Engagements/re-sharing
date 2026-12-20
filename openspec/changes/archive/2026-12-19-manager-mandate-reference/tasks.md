## 1. Entered mandate reference (red, then green)

- [x] 1.1 Add tests: the manager's form asks for the reference first and accepts none; an entered reference is trimmed and kept; a reference of another mandate, in any case, one with characters a SEPA file refuses and one over 35 characters are rejected; the saved mandate and the prefilled mandate carry the entered reference; numbering continues after an entered reference in the generated format; a reference taken between validation and saving refuses the mandate; a member cannot choose the reference
- [x] 1.2 Add the field to `ManagerMandateForm` and keep the entered reference in `manager_mandate_from_form` and `manager_create_mandate`

## 2. Wrap-up

- [x] 2.1 Update the manager guide and the German translations
- [x] 2.2 Run the full test suite with coverage; run pre-commit on all changed files and fix all errors
