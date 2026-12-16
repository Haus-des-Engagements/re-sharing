## Context

The public legal page lists eleven documents: values, privacy policy, platform terms, room terms, internet terms, lending terms, and house rules and fire safety for each location. Today `Organization` stores `values_approval` (boolean), `usage_agreement` (FileField, private storage) and `usage_agreement_date`. One form, `OrganizationForm`, creates and updates organizations: it requires all three, and an admin of the organization can replace the upload when editing. A manager uses the same form; an organization a manager creates is confirmed at once. The show page and the manager list display the upload. Nothing records versions or who accepted what.

Room bookings go through a session-backed form: `create_booking_data_form_view` stores the booking data and redirects to `preview_and_save_booking_view` or `preview_and_save_booking_series_view`. Loans live in the `lending` app (ADR 0030) and work the same way: `preview_loan_view` keeps the request in the session, shows the preview and creates the loan on confirmation. These three previews are the natural gate, because the user's input survives a detour.

Agreements set the pattern for signed documents (ADR 0029 and 0031): the page shows the text, the member fills in the form and signs at the end, the signed PDF is generated from data and text, the place of signing is stored, and uploads are a manager's on routes of their own. The pieces exist in `agreements`: `MemberSigningFields` (place, typed name, drawing, all required), `SignedUploadFields` (scan and date), the rendering of rich text into a PDF behind `render_contract`, and `append_signature_page` in `utils.signing`.

The stakeholder wants one signed document at registration as a deliberate barrier and click acceptance everywhere else. Internet terms count as global terms and belong to registration.

Constraints: HackSoft style, coverage above 95 percent, minimal relations between apps (ADR 9; the `terms` app points at `Organization`, `User` and `Location`), private storage for uploads (ADR 20), lending builds on neither bookings nor resources and only dashboards builds on lending (ADR 30).

## Goals / Non-Goals

**Goals:**

- Know which version of which document each organization accepted, when and by whom.
- Ask at the moment a document matters, never earlier, and never twice for the same version.
- Let staff publish a new version and decide whether it needs re-acceptance, without a deploy.
- Keep registration to one signature plus one click, both online.
- Let managers record what was signed on paper, and nobody else.

**Non-Goals:**

- See the proposal. Additionally: per-user acceptance (acceptance belongs to the organization), and gating manager actions.

## Decisions

### D1: The registration document is renamed, not replaced

`usage_agreement` becomes `registration_document` and `usage_agreement_date` becomes `registration_document_date` through `RenameField`; files stay where they are, new files are named `_registration_document`. `registration_signing_place` is added, a short text that holds the place of an online signature and is empty for a scan, as on agreements and mandates. `values_approval` is removed from the model in the same migration; nothing depends on it except the form, the admin, two templates and tests. Existing organizations therefore hold their old room agreement as registration document, which the stakeholder accepts.

Alternative: a new `signed_document` field with a data copy. Rejected, a rename says the same thing with no data movement.

### D2: Three models in a new `terms` app

`TermsDocument`: `name`, `slug`, `description`, `location` (nullable FK), `for_registration`, `for_room_booking`, `for_item_lending`, `requires_signature`, `is_active`, `order`. The three scope booleans replace a scope table; a document may carry several. `requires_signature` marks the document that is signed at registration instead of clicked; `clean()` allows it only together with `for_registration` and at most one active document may carry it.

`TermsVersion`: `document`, `label`, `file` (public media, PDF validated) or `url`, `text`, `published_on`, `change_summary`, `requires_reacceptance`. `text` is rich text in the editor the contract text of an agreement kind uses (paragraphs, bold, italics, lists, links). A version of the document with `requires_signature` must have a text: it is shown on the registration page and written into the signed PDF. Versions of clicked documents have a file or a link and no text. The current version of a document is its latest version with `published_on` not after today. Versions are never edited after publication; a correction is a new version.

`TermsAcceptance`: `organization`, `version`, `user`, `accepted_at`. Unique on (`organization`, `version`). Signing the registration document online counts as acceptance of the version that was signed and is recorded the same way. A manager's upload records none: which version was signed on paper stands on the scan.

Alternative for the signed document: keeping it a PDF file and appending the signature page, as `document-signing` planned. Rejected for the reasons that replaced the contract template of agreement kinds: the signer agrees to the content of the document, so the page shows it, and a generated PDF names the organization in the document itself.

Alternative: a scope table with rows per scope. Rejected, three booleans say the same with one model less and no validation of scope rows.

### D3: The missing-terms selector

`missing_terms_versions(organization, scope, *, location=None)` returns the current versions the organization must accept: for every active document that carries the given scope or `for_registration`, and a location of none or the given one, the current version is missing when the organization accepted no version of the document at all, or when a version with `requires_reacceptance` was published after the latest version the organization accepted. A version without the flag never makes anything missing. Documents without a current version and documents with `requires_signature` are skipped: the signed document is never re-asked.

Registration documents are included at every gate, so a new privacy policy with the re-acceptance flag is asked at the next booking, and only that document.

### D4: One gate, three call sites

`require_terms(request, organization, scope, *, location=None)` returns `None` or a redirect to the interstitial with the scope, location and `next` in the query string. The interstitial view loads the missing versions, shows each with its link and a checkbox, and on submit stores one acceptance per version and redirects to `next`.

Call sites: the two room previews with scope room booking and the booking's location, and `preview_loan_view` in `lending` with scope item lending and no location, where it shows the preview and where it creates the loan. The gate runs before any save, so the session-held booking or loan request survives the detour. `next` is validated with `url_has_allowed_host_and_scheme`.

`lending` calls `terms`; `terms` imports neither `lending` nor `bookings`, so the test of ADR 30 holds.

### D5: A member registers by signing

The member's registration page shows, in this order: the text of the signed document's current version, the organization's data, one required checkbox naming every active registration document that is clicked, each with a link to its current version, and the signing fields: the signer's function, the place of signing, the typed name and the drawn signature. All four are required. The description of the signature stands above the pad and names the organization as entered.

`create_organization` saves the organization, generates the registration document and stores it with today's date and the place, and records an acceptance for each registration document's current version with the creating user, the signed one included. Function and typed name are written into the PDF and not stored, as for agreements.

`render_registration_document(organization, version, person, function)` in `terms` renders the document's name with the version's label and publication date, a data block (organization, legal form, address, email, phone, represented by, function), the text and page numbers; `append_signature_page` adds the signature page with the place.

The signature is required also when no signed document is configured or it has no current version: the PDF then holds the organization's data alone and no acceptance of a signed document is recorded. This keeps the form the same in every state and the rollout order free, as for agreement kinds without contract text. Without clicked registration documents the form shows no checkbox.

One checkbox for several documents is the usual pattern and still records one acceptance per document, so a later change to one document re-asks only that one.

Alternative: asking for the place only in the PDF. Rejected, agreements and mandates store it and show it next to the signing date.

### D6: Members and managers get forms and routes of their own

One form serves members, managers and editing today. It is split by action, as for agreements; the route decides the role.

| Action | Member | Manager |
|---|---|---|
| Register an organization | `create-organization`: text, data, checkbox, signature | `manager-create-organization`: data, scan with date (optional) |
| Provide the document later | `sign-registration-document` on the organization page | `manager-upload-registration-document` under the manager's actions of the organization page |
| Edit the organization | `update-organization`: data only | same form |

- **The member's creation form** is the organization's data with the checkbox and the signing fields. It has no upload.
- **The manager's creation form** is the organization's data with a scan and its date, given together or not at all. It has no signature and no checkbox: the organization accepts the clicked registration documents at its first booking, where the gate asks for them (D3). A manager enters an organization there that registered on paper, with the scan or before it exists.
- **The update form** is the organization's data. The registration document is no longer part of it.
- **Signing later.** `sign_registration_document(user, organization, signature, place, function)` is for a user with a confirmed admin permission on the organization (`user_has_admin_permission` also counts managers and staff and is not the check): while the organization is pending, also again, and whenever no registration document is stored. Once a confirmed organization has one, it is refused with a message naming the manager. This is the rule mandates follow. The form on the organization page shows the text above the signing fields and suggests the organization's city as place.
- **Uploading.** `upload_registration_document(user, organization, form)` is for a manager who can manage the organization, at any status. It replaces a stored document, also one signed online, and clears the stored place.

What happens to an organization at creation stays as it is on both routes: the creating user becomes its admin, and an organization created by a manager is confirmed at once.

A manager who is also an admin of the organization sees both, as two forms in two parts of the page.

### D7: Shared code moves to `utils`

`organizations` and `terms` must not build on `agreements` (ADR 9). What they share with it moves to `utils`, and `agreements` imports it from there:

- `MemberSigningFields` and the length of a place of signing, to `utils.signing`.
- `SignedUploadFields` and `UploadSignedDocumentForm`, to `utils.signing`, with the PDF validator, which stays importable from `organizations.models` for the migrations that name it.
- The rendering of rich text into a PDF with a title, a data block and page numbers, to a module of its own in `utils`; `render_contract` and `render_registration_document` call it with their rows.

`SignatureFields` loses its `upload_field` and the rule that refuses a drawing together with an upload. It was kept for the registration form, which no longer offers both.

### D8: Publishing and announcing

Versions are created in the admin. An admin action "Announce to organization admins" enqueues one email per confirmed organization naming the document, the change summary and whether re-acceptance is needed. No automatic email on publication.

### D9: Visibility

The organization show page shows the registration document with its date and, when signed online, the place, and lists the organization's acceptances. The admin registers all three models, acceptances filterable by organization and document, read-only. No manager list column for acceptances: the interstitial is one click and the admin answers audit questions.

## Risks / Trade-offs

- [Existing organizations hit an interstitial at their next booking] → One page, one click per document, with the booking data preserved. Expected and accepted.
- [Several documents at once at a location's first booking] → Room terms, house rules and fire safety appear together; each gets its own checkbox and link.
- [Old registration documents are a different document than new ones] → The date tells them apart, and new ones carry a place of signing.
- [Privacy policy is not a contract] → It is listed as acknowledgement, with its own label, in the same mechanism.
- [Someone who cannot or will not sign online cannot register alone] → A manager enters the organization with the scan. Intended, as for agreements.
- [The values sheet exists as a designed PDF, the signed version is plain text] → The editor allows paragraphs, bold, italics, lists and links. The designed PDF can stay published on the legal page; what is signed is the text.
- [Registrations between deploy and writing the text sign a document without text] → Write the text right after the deploy (migration plan). An organization that registered in between signs again while it is pending.
- [An admin can no longer replace the registration document after confirmation] → A manager uploads. Before, an admin could swap the document of a confirmed organization for any PDF.
- [Refactoring `agreements` while moving shared code] → The move comes first and alone, with the agreement tests unchanged and green.

## Migration Plan

1. Deploy the migration (rename, place of signing, removal of `values_approval`) and the new models.
2. Right after the deploy, create the documents and first versions in the admin: the values sheet with the registration scope, `requires_signature` and its text; privacy, platform and internet terms with the registration scope; room terms with room booking; lending terms with item lending; house rules and fire safety per location with room booking.
3. Rollback: deactivate the documents; with no active documents the gates and the checkbox disappear and registration signs the organization's data alone. The rename stays.

## Open Questions

- Should the signer's function be stored on the organization? The design writes it into the PDF only, like the typed name.
