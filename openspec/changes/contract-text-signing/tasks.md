## 1. Contract text on the kind

- [x] 1.1 Add tests: a kind stores a contract text, the kind admin offers the field, the factories accept it
- [x] 1.2 Add `AgreementKind.contract_text` with its migration, show it in the admin below the intro text, reword the help text of `intro_text`

## 2. Generated contract (red, then green)

- [x] 2.1 Add tests for the rich text conversion: paragraphs, line breaks, bold, italics, bulleted and numbered lists, a nested list, a link with its address, an unknown tag dropped with its text kept, `&` and `<` in the text
- [x] 2.2 Add tests for `render_contract`: kind name, organization name, address, email and phone, representative name, function and email, amount `80,00` with the interval, start date, end date and deposit only when set, labels and answers of the kind's fields, the contract text in order; a kind without text; a long text gives several pages with page numbers; an unsaved agreement
- [x] 2.3 Implement the conversion and `render_contract` in `documents.py` with platypus

## 3. Signature fields (red, then green)

- [x] 3.1 Add tests in `utils`: with `signature_required` a missing name or a missing drawing makes the form invalid; the optional mode behaves as before; the pad renders its description before the canvas and the field renders no help text below
- [x] 3.2 Implement the required mode in `SignatureFields`, pass the description to `SignaturePadWidget` and render it in `utils/signature_pad.html`; check the five pads in the browser at phone width

## 4. Application (red, then green)

- [x] 4.1 Add form tests: `ApplicationForm` has no `signed_document` and `signed_on` and requires the signature for kinds with and without contract text; `ManagerAgreementForm` keeps the upload with its date and offers no signature; `ManagerAgreementEditForm` has neither
- [x] 4.2 Add service tests for `create_agreement`: the signed document is the generated contract with the entered values and the contract text followed by the signature page, `signed_on` is today in Europe/Berlin; a kind without contract text; a booker applies
- [x] 4.3 Add view tests for the application page: intro text, then contract text, then form; no upload fields, no preview button; a post without signature or without name shows the error and creates nothing; a posted `preview` or file changes nothing; one success message for every kind
- [x] 4.4 Split the forms into `AgreementDataForm` and its three subclasses, make `create_agreement` and `_sign_contract` use `render_contract`, drop the template condition from `contract_can_be_signed_online`, remove the preview branch and rewrite `apply.html`

## 5. Agreement page (red, then green)

- [x] 5.1 Add service tests for `upload_signed_document`: a member signs a submitted agreement without contract; signing again replaces the stored contract; a file posted by a member is refused and nothing changes; a member's signature on an active agreement is refused; a manager uploads to a submitted and to an active agreement; a user who is member and manager may do either, not both
- [x] 5.2 Add view tests for the agreement page: a member of a submitted agreement sees the contract text above the pad and no upload fields; a manager sees the upload and no pad; a member of an active agreement sees no contract form; a stored contract keeps the form behind "Replace the contract"; no "Download prefilled contract" link
- [x] 5.3 Implement the upload switch in `SignedDocumentFields`, `_contract_form`, the service rule and the changes in `show_agreement.html`

## 6. Remove the contract template (release 2)

- [ ] 6.1 Remove `prefilled_contract` and the template helpers from `documents.py`, the template field list from the admin, `contract_document_view` with its route, `contract_document_available` and the fillable PDF test helper; delete or rewrite the tests that used them; keep `kind_template_upload_to` for migration `0006`
- [ ] 6.2 Remove `AgreementKind.contract_template` with its migration; test that the kind admin and the application page work without it

## 7. Documentation and rollout of release 1

- [x] 7.1 Add the ADR `Contract-Text` with the next free number, covering D1, D2 and D4, and mark in ADR 0029 that it is amended
- [x] 7.2 Correct the delta spec of `document-signing` as listed in design D8
- [x] 7.3 Update the manager guide for agreements: contract text instead of template, applying means signing, members sign and managers upload
- [x] 7.4 Translations for all new and changed strings (`makemessages`, German translations)
- [x] 7.5 Run the full test suite with coverage and confirm it stays above 95 percent; run pre-commit on all changed files and fix all errors
- [ ] 7.6 Operator: unset "Accepting applications" on every kind, deploy groups 1 to 5 and 7, write the contract text of each kind from its current template, then set "Accepting applications" again
