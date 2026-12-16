## 1. Mandate form (red, then green)

- [x] 1.1 Add form tests: without upload the mandate form requires the signature and has no `signed_document` and `signed_on`; with upload and without signing it stays optional; with both a signature or an upload or neither is accepted, not both
- [x] 1.2 Add service tests for `create_mandate`: a member signs and the mandate is active with the generated mandate and the signature page; a member without signature is refused and nothing exists; a file from a member is refused; a manager saves with a scan, and without one; a manager cannot sign
- [x] 1.3 Add view tests for the mandate form: a member sees the wording above the bank data and the signature, no upload fields and no download; a post without signature shows the error and creates nothing; a manager sees upload and download and no pad; the preview answers to managers only
- [x] 1.4 Make `SignedDocumentFields` require the signature whenever it offers no upload, build the mandate form from what the user may do, add the service rules, provide the mandate's wording from `documents` and rewrite `create_mandate.html`

## 2. Mandate page (red, then green)

- [x] 2.1 Add service tests for `upload_signed_mandate`: a member signs a mandate without signed document; a file from a member is refused; a manager uploads; the rules for replacing stay
- [x] 2.2 Add view tests: a member sees the wording, the reference and the pad, no upload and no download of the unsigned mandate; a manager sees download and upload and no pad; the mandate document is denied to members
- [x] 2.3 Implement the service rule, limit `mandate_document_view` to managers and rewrite the signing section of `show_mandate.html`

## 3. Separate member and manager actions (red, then green)

- [x] 3.1 Rewrite the tests for forms and services: `SignDocumentForm` and `MandateForm` take a required signature and no upload, `UploadSignedDocumentForm` and `ManagerMandateForm` a scan and no signature; `sign_contract`, `sign_mandate` and `create_mandate` are the member's, `upload_signed_contract`, `upload_signed_mandate` and `manager_create_mandate` the manager's, each denied to the other role
- [x] 3.2 Rewrite the view tests: member routes `sign-contract`, `sign-mandate`, `create-mandate`; manager routes `manager-upload-contract`, `manager-create-mandate`, `manager-upload-mandate`, `manager-mandate-document`; a user who is both gets two forms; each route is denied to the other role
- [x] 3.3 Split forms, services, views and urls, move the manager's forms under the manager's actions of the agreement page and the mandate page, add `manager_create_mandate.html`

## 4. Place of signing (red, then green)

- [x] 4.1 Add tests: every form on which a member signs requires the place of signing and suggests the organization's city, the manager's forms and the countersignature do not ask for it; the signature page shows the place; the mandate signed online shows place, date and signer on its first page and no empty lines, the paper mandate keeps its lines; the place is stored with the agreement and the mandate, shown on their pages and cleared by an uploaded scan
- [x] 4.2 Add `MemberSigningFields` with the place, the fields `Agreement.signing_place` and `SepaMandate.signing_place` with their migration, pass the place through the signing services and render it in `append_signature_page` and `render_mandate`

## 5. Documentation

- [x] 5.1 Correct the delta specs of `document-signing` and `contract-text-signing` and update ADR 0031
- [x] 5.2 Update the manager guide for agreements
- [x] 5.3 German translations for all new and changed strings
- [ ] 5.4 Run the full test suite with coverage; run pre-commit on all changed files and fix all errors
