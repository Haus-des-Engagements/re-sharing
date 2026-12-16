## Context

An agreement kind carries an intro text (`intro_text`, rich text) and optionally a contract template (`contract_template`, a fillable PDF). `documents.prefilled_contract(agreement, person)` fills the template's form fields by name. The result is offered for download on the application page (a `preview` request that saves nothing) and on the agreement page, and it is what an online signature is made on: `services._sign_contract` appends the signature page to it and stores the result in `Agreement.signed_document`.

The application form (`ApplicationForm`) takes a signed PDF with its date or, for kinds with a template, an online signature, or neither. The manager forms derive from it: `ManagerAgreementForm` keeps the upload and never offers signing, `ManagerAgreementEditForm` removes both. The agreement page offers one form (`SignedDocumentForm`) to members and managers alike, with signing for members while the agreement is submitted.

The rich text editor allows paragraphs, line breaks, bold, italics, bulleted and numbered lists and links, and nothing else.

`document-signing`, the change that introduced signing, is implemented for agreements and mandates but not archived, because its registration document part waits for another change. Its requirements are therefore not in the main specs.

## Goals / Non-Goals

**Goals:**

- One way to apply: read the contract on the page, fill the form, sign.
- A signed PDF that contains what was agreed: the data, the text and the signature.
- No contract template to build and maintain outside the system.
- Managers can still record paper applications and past agreements with an uploaded PDF.

**Non-Goals:**

- See the proposal. In particular the mandate forms stay as they are.

## Decisions

### D1: Contract text as a second rich text field

`AgreementKind.contract_text` is an `HTMLField` like `intro_text`, optional, edited in the admin. The help text of `intro_text` no longer mentions the template and says that the intro is not part of the contract.

The application page shows the intro text, then the contract text under a heading of its own in a bordered block, then the form. The text is shown in full, not in a scrolling box. The agreement page shows the contract text above the signature where a member signs there.

Alternatives: reusing `intro_text` as the contract (no place left for hints such as what happens after applying, and every hint would be signed); a plain `TextField` (no lists or emphasis, which contracts use).

### D2: The contract is generated

`documents.render_contract(agreement, person) -> bytes` replaces `prefilled_contract`. It works for an agreement that is not saved yet, as the function it replaces did. It renders, with reportlab's platypus so that long texts flow over several pages:

1. the kind's name as title,
2. a data block with label and value per row: organization, address, email and phone; represented by, function and the representative's email; amount with the billing interval, start, end and deposit; the answers of the kind's application fields under their labels. Rows without a value are left out.
3. the contract text (D3),
4. the page number at the foot of each page.

Labels are German, like the mandate and the signature page. Money and dates use the existing `format_money` and `format_date`.

`person` is the signing user, as today: on the application page the applicant, on the agreement page the member who signs.

The contract is rendered at signing and at no other time. There is no download of an unsigned contract: every application is signed when it is made, and what a manager uploads is a document that exists on paper already.

Alternatives: keeping the template next to the text (two sources of the contract, and the signed PDF would not contain what was read on the page); placeholders such as `{{ amount }}` in the text (a small template language with its own error cases, for a layout nobody asked for).

### D3: Rich text to PDF

A small converter in `documents.py` turns the contract text into platypus flowables using the standard library's `HTMLParser`. It knows exactly the elements the editor allows:

| Element | Rendered as |
|---|---|
| `p` | paragraph |
| `br` | line break |
| `strong`, `b` | bold |
| `em`, `i` | italics |
| `ul`, `ol`, `li` | bulleted or numbered list, nested lists nested |
| `a` | its text, followed by the address in brackets when it differs |

Any other tag is dropped and its text kept. Text is escaped before it reaches reportlab, so that `&` and `<` in a contract cannot break the rendering. There are no headings, because the editor has none; a bold paragraph serves as one.

Alternatives: WeasyPrint (system libraries in the image for six elements); xhtml2pdf (a dependency with its own HTML dialect); changing the editor to allow headings (the editor configuration is shared by all rich text fields; can be done later without touching this design, the converter then gets one more row).

### D4: Applying requires the signature

The signature mixin `SignatureFields` gets a required mode: created with `signature_required=True`, name and drawing are both required. The existing rule that they are given together stays for the optional mode.

The forms are separated by what they add to the agreement's data:

```
AgreementDataForm            dates, amount, deposit, function, the kind's fields
├─ ApplicationForm           + signature, required          (applicant)
├─ ManagerAgreementForm      + signed PDF and date, optional (manager, new)
└─ ManagerAgreementEditForm  nothing                         (manager, edit)
```

`ApplicationForm` no longer inherits the upload fields, so a posted file is ignored without a check of its own. The edit form no longer has to delete fields it inherited. `create_agreement` always signs: it renders the contract, appends the signature page and stores the result with today's date. `contract_can_be_signed_online` no longer depends on a template.

The `preview` branch of the application view, `_contract_preview` and the hint below the buttons are removed. After a successful application the message is the same for every kind.

A failed submit does not render the drawing again, as before. With a required signature this means drawing again after every validation error. Accepted: the signature is then made on the values that are finally submitted.

### D5: Agreement page: members sign, managers upload

The contract form on the agreement page is built from what the user may do:

| User | Agreement | Form offers |
|---|---|---|
| confirmed member | submitted | signature |
| confirmed member | active | nothing |
| manager in scope | submitted or active | upload with date |
| both | submitted | both, exactly one accepted |

`SignedDocumentFields` gets a switch for the upload fields next to `signing_for`. The page shows the form when it offers anything; a stored contract keeps it collapsed behind "Replace the contract".

`upload_signed_document` enforces the same in the service: a signature goes through `_sign_contract`, which requires a confirmed member and a submitted agreement; an uploaded file requires a manager in scope. A file posted by a member is refused there, whatever the form looked like.

A member of an active agreement without a stored contract can no longer add one. This only happens for agreements a manager entered as active without a document, and that manager uploads it. `user_can_provide_signed_document` stays for mandates, where nothing changes.

Alternative: letting members sign active agreements too. A signature after approval would follow the countersignature in the stored PDF and be made on data a manager may have edited since the decision.

### D6: Description above the pad

The hint and the confirmation sentence are the help text of `signature_image` today, which the form renderer places below the widget. The text moves into the widget: `SignaturePadWidget` receives it and `utils/signature_pad.html` renders it above the canvas. The field's `help_text` stays empty, so nothing is rendered below. This applies to every pad: application, agreement page, both mandate forms and the countersignature.

Alternative: a paragraph in each template that renders a pad (five places, and the sentence would be separated from the field it belongs to).

### D7: The contract template is removed

Removed: `AgreementKind.contract_template`, the admin's list of template fields, `prefilled_contract` with its helpers for field names and checkbox states, `contract_document_view` and its route, `contract_document_available`, the links "Download prefilled contract", and the test helper that builds fillable PDFs.

`kind_template_upload_to` stays in `models.py`, because migration `0006` refers to it.

The migration drops the column. The template files stay in private storage; they are the only copy of the contracts as PDF and can be removed by hand once the texts are in place.

### D8: The `document-signing` delta is corrected in place

A delta in this change cannot modify requirements that are not in the main specs, and syncing `document-signing` now would put its unbuilt registration document part there. Its delta spec is therefore edited directly, as a task of this change and together with the code:

- **Signing input:** the sentence stands above the drawing area. A form can require the signature.
- **Agreement contract signed online:** the application form requires the signature for every kind; the document signed is the generated contract; members sign again while the agreement is submitted; manager forms offer no signing. The scenarios "Applied without signing", "Kind without template" and the upload on an active agreement go.
- **Signing by hand stays possible:** applies to mandates and the registration document. For contracts the upload is a manager's.
- **Signed documents of decided agreements:** members no longer add a missing contract after the decision; the rules for mandates stay.

What this change requires of agreements is stated in its own deltas for `organization-agreements` and `agreement-documents`, so those can be tested and archived without `document-signing`.

### D9: ADR

A new ADR with the next free number, `Contract-Text`, records D1, D2 and D4: the contract is text on the kind, the signed PDF is generated, and applicants sign online only. It amends ADR 0029, which says that the upload stays and that signature lines of a template stay empty.

## Risks / Trade-offs

- [The generated contract is plain: no letterhead, no values inside sentences] → Accepted. The data block names every value, and the text can refer to it ("the amount stated above").
- [Applicants sign a contract without text when a kind's text is empty] → Field and signing ship together, so every kind's text is empty at the deploy. Applications are closed until the texts are written, see the migration plan. A kind without text is allowed on purpose: some agreements consist of their data.
- [Characters outside the Western European character set, for example in an organization's name, are not rendered by the PDF's standard fonts] → Same as on the mandate and the signature page today. An embedded font would solve it for all three and is a change of its own.
- [The text is edited while someone is applying] → The signed PDF holds the text as it stands when the application is submitted. Accepted for a text that changes a few times a year.
- [Members can no longer hand in a paper contract] → Intended. A manager uploads it.
- [A member of an active agreement cannot add a missing contract] → The manager who entered the agreement uploads it (D5).
- [Paper applicants need a form that the system no longer produces] → Kept outside the system; the manager records the application with the scan.
- [The signer agrees to "the content of the document" without seeing the PDF] → The page shows the full text and the values are the ones just entered; the PDF adds nothing else. The legal checks listed in ADR 0029 apply unchanged.

## Migration Plan

1. **Release 1:** task groups 1 to 5 and 7. The contract text exists and applications are signed on the generated contract from the moment of the deploy; the template is no longer read. Around the deploy the operator:
   1. unsets "Accepting applications" on every kind before deploying,
   2. deploys,
   3. writes the contract text of each kind from its current template,
   4. sets "Accepting applications" again.
2. **Release 2:** task group 6, the migration that drops `contract_template`. Shipping it separately keeps release 1 revertible without re-uploading templates.

Existing data: stored signed documents are not touched. A submitted agreement without a signed document is signed by its organization on the agreement page, on the generated contract, or gets an upload from a manager. Such an agreement can be signed from the deploy on, also before its kind's text is written; closing applications does not prevent that.

Rollback: release 1 is reverted by reverting its commits; the added field can stay. After release 2 the templates would have to be uploaded again from the files left in storage.

## Open Questions

- Should the admin warn about a kind that accepts applications without contract text? Not planned; such kinds are allowed.
- Should headings be allowed in the contract text? Needs a change to the shared editor configuration and one more row in D3.
