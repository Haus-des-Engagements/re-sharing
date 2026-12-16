## Why

Eleven published documents govern what organizations may do, from values and privacy policy to room terms, lending terms and house rules per location. Registration asks for a values checkbox and an uploaded, hand-signed room usage agreement; nothing records which version an organization accepted or asks for re-acceptance after a change. The signature at registration is a deliberate barrier; everything after it should be a click.

Since `contract-text-signing` and `mandate-signing`, organizations sign contracts and mandates online and upload nothing. Registration should work the same way.

## What Changes

- **Registration is signed online.** The registration page shows the text of the one signed document, the values sheet, then the organization's data and, at the end, the signature: the signer's function, the place of signing, the typed name and the drawn signature, all required. The fields for a signed PDF and its date leave the form, and so does the `values_approval` checkbox; the signature is the approval. Manager confirmation is unchanged.
- **BREAKING: members no longer upload a registration document**, neither when registering nor when editing their organization.
- **The signed document is generated:** the document's name and version, the organization's data, the text as it stands at signing and the signature page. It is stored in the two renamed fields that held the room usage agreement; the place of signing is stored next to them.
- **One checkbox accepts the other registration documents** (privacy acknowledgement, platform terms, internet terms) and is recorded as one acceptance per document.
- **Member and manager actions are separate**, as for agreements. A member registers and signs on the member's form. A manager enters an organization that registered on paper on a form of their own, with the scan and its date, at once or later, and uploads or replaces a scan from the manager's actions on the organization page. No form offers a signature and an upload together.
- **Signing again.** An admin of the organization signs again while it is pending, and signs for an organization that has no registration document. Once a confirmed organization has one, only a manager replaces it.
- Terms documents, versions and acceptances become data in a new `terms` app. A document has scopes: registration, room booking, item lending; optionally a location; and a flag whether it is signed instead of clicked. A version has a label, file or link, for the signed document its text, publication date, change summary and a re-acceptance flag.
- An acceptance records organization, version, user and time.
- The room booking previews and the loan preview show an interstitial with the missing documents and store the acceptance before continuing. Registration documents are checked at every gate, so a changed privacy policy with the re-acceptance flag reappears at the next booking.
- A version with the re-acceptance flag makes the interstitial reappear at the next relevant action; without the flag nothing changes. An admin action announces a version by email.
- The admin shows acceptances per organization; the organization page lists them.
- Existing organizations keep their uploaded room usage agreement as registration document and accept the current room terms at their next booking. No data migration beyond the rename.

### Non-goals

- Signatures on other terms. The one signature is at registration; acceptance elsewhere is a click.
- Asking existing organizations that hold a registration document to sign again.
- Blocking already confirmed bookings when terms change.
- Editing the content of clicked documents in re-sharing: they stay files or links. Only the signed document has its text in re-sharing, because it is shown where it is signed and written into the signed PDF.
- Terms tied to agreement kinds. Contracts are signed when applying, on the kind's contract text (`organization-agreements`).
- A countersignature on the registration document.

## Capabilities

### New Capabilities
- `organization-terms`: terms documents with versions and scopes, acceptance records, the missing-terms selector, registration by signing the registration document online, the manager's paper registration and upload, the registration checkbox, interstitial gating at booking and lending, re-acceptance on new versions, visibility.

### Modified Capabilities

None. Registration requirements in `organization-lifecycle` are unchanged; the form's fields are an implementation detail.

The open change `document-signing` planned to offer signing the registration document next to the upload. That part moves here and is removed from `document-signing`, whose delta is corrected in place.

## Impact

- New app `terms`: three models, selector, services, the registration document's PDF, admin, interstitial view and template.
- `organizations`: the member's and the manager's creation form with their templates, two new routes for signing again and for the manager's upload, field rename, the stored place of signing, removal of `values_approval`, organization page.
- `utils`: the member's signing fields, the manager's upload fields and the rendering of rich text into a PDF move here from `agreements`, so that `organizations` and `terms` use them without building on `agreements`. The combination of upload and signature in one form is removed; nothing uses it any more.
- `bookings` and `lending`: the two room booking previews and the loan preview call the gate; one shared partial.
- Docs: a new ADR on terms acceptance; ADR 0029 and 0031 get a note that the registration document follows contracts and mandates.
- Independent of `organization-agreements`. Builds on the signing module of `document-signing`, which is deployed.
