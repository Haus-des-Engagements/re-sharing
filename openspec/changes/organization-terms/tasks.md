## 1. Shared signing and document code in `utils`

- [ ] 1.1 Move the rendering of rich text into a PDF (parser, title, data block, page numbers) from `agreements/documents.py` to a module in `utils` and its tests to the `utils` tests; `render_contract` calls it; the agreement tests stay unchanged and green
- [ ] 1.2 Move `MemberSigningFields`, `SignedUploadFields`, `UploadSignedDocumentForm`, the length of a place of signing and the PDF validator to `utils`, keeping the validator importable from `organizations.models`; the agreement tests stay unchanged and green
- [ ] 1.3 Remove `upload_field` and the rule against a drawing together with an upload from `SignatureFields`, with their tests

## 2. Registration document fields (red, then green)

- [ ] 2.1 Add a migration renaming `usage_agreement` to `registration_document` and `usage_agreement_date` to `registration_document_date` on `Organization`, adding `registration_signing_place` and removing `values_approval`; adjust the upload-to function's suffix; update factories, admin, show page, manager list and existing tests; a migration test asserts file and date survive
- [ ] 2.2 Add form and view tests, then remove the upload, its date and the values checkbox from the form that edits an organization: it holds the organization's data only and ignores a posted file

## 3. Terms models

- [ ] 3.1 Create the `terms` app (apps.py, admin, models, selectors, services, forms, views, urls, tests package, factories) and register it
- [ ] 3.2 Add `TermsDocument`, `TermsVersion`, `TermsAcceptance` as in design D2 with constraints, the PDF validator and the rich text field; add migration
- [ ] 3.3 Add factories and model tests: current version property with future dates, unique constraints, `clean()` allowing `requires_signature` only with `for_registration` and on one active document, text required on versions of the signed document, `__str__`
- [ ] 3.4 Register the models in the admin: versions inline on the document, acceptances read-only with filters

## 4. Selector and acceptance service (red, then green)

- [ ] 4.1 Add tests for `missing_terms_versions(organization, scope, *, location=None)`: never accepted, accepted older without flag, accepted older with flag, accepted current, inactive document, no current version, location match and mismatch, registration documents included at every scope, signed document never included
- [ ] 4.2 Implement the selector with one query per call
- [ ] 4.3 Add tests and implementation for `accept_terms(user, organization, versions)`: acceptance rows with user and time, idempotent on repeat, foreign users denied

## 5. Gate and interstitial (red, then green)

- [ ] 5.1 Add tests for `require_terms(request, organization, scope, *, location=None)`: `None` when nothing is missing, redirect with scope, location and next otherwise
- [ ] 5.2 Add view tests for the interstitial: lists missing documents with links, checkbox per document, submit stores acceptances and redirects to next, unsafe next falls back to the organization page, nothing missing redirects immediately
- [ ] 5.3 Implement the gate helper, the interstitial view, template and url
- [ ] 5.4 Wire the gate into `preview_and_save_booking_view` and `preview_and_save_booking_series_view` (room booking scope, booking location); view tests assert the detour keeps the session booking data and that no interstitial appears when nothing is missing
- [ ] 5.5 Wire the gate into `preview_loan_view` in `lending` (item lending scope, no location), for showing the preview and for confirming; view tests assert the kept loan request survives the detour; the architecture test of ADR 30 stays green

## 6. A member registers by signing (red, then green)

- [ ] 6.1 Add tests for `render_registration_document`: document name with the version's label and date, the organization's data, signer and function, the version's text, page numbers; data alone without a signed document
- [ ] 6.2 Add form tests for the member's creation form: function, place, name and drawing required and last in the form; one required checkbox naming the clicked registration documents with links, none when no document has the registration scope; no upload, date or values checkbox; a posted file is ignored
- [ ] 6.3 Add service tests for `create_organization`: the stored document is the generated one followed by the signature page with the place, date is today, the place is stored, one acceptance per registration document with the creating user, the signed one included; nothing is stored when the form is invalid; status and admin permission as before
- [ ] 6.4 Implement the form, the document and the service; rewrite the registration template in the order text, data, checkbox, signature; view tests for the order and for a submit without signature
- [ ] 6.5 Add tests and implementation for `sign_registration_document` and its route: an admin signs again while pending and signs when no document is stored, is refused for a confirmed organization with a document, bookers, foreign users and managers who are no admins are denied; the organization page shows text and form only to those who may sign, with the city suggested as place
- [ ] 6.6 Check the registration page and the organization page in a browser at phone width: order, the description above the pad, drawing and clearing

## 7. Managers record paper registrations (red, then green)

- [ ] 7.1 Add tests and implementation for the manager's creation form and route: data with an optional scan and date, given together or not at all, no signature and no checkbox, confirmed at once as today; non-managers are denied; the manager list of organizations links to it
- [ ] 7.2 Add tests and implementation for `upload_registration_document` and its route: a manager who can manage the organization uploads at any status, replaces a document signed online, the place is cleared, no acceptance is recorded; members and managers out of scope are denied
- [ ] 7.3 Add the manager's actions with the upload form to the organization page; view tests: a manager sees the upload and no pad, an admin who is also a manager sees two forms, a member sees no upload

## 8. Announcements and visibility

- [ ] 8.1 Add the admin action "Announce to organization admins" with a `mails.py` task and template; tests for recipients, content and that creating a version sends nothing
- [ ] 8.2 Show the place of signing next to the registration document's date and add the acceptances list to the organization page; view tests
- [ ] 8.3 Translations for all new and changed strings in German, added by hand to the message file

## 9. Documentation and rollout

- [ ] 9.1 Add an ADR with the next free number, `Terms-Acceptance`, covering D1 to D7; add a note to ADR 0029 and ADR 0031 that the registration document is signed online and uploaded by managers only
- [ ] 9.2 Document the rollout from the design's migration plan in the README: documents, scopes, first versions and the text of the signed document to create right after the deploy
- [ ] 9.3 Run the full test suite with coverage and confirm it stays above 95 percent; run pre-commit on all changed files and fix all errors
