## Why

Since `contract-text-signing`, an organization applies by signing online and uploads nothing. The SEPA mandate that follows still offers the old way: a signed PDF with its date, a download of the prefilled mandate, and the signature as one option among them. The mandate should work like the application.

## What Changes

- **Mandate form for members.** It shows what the mandate says (creditor, creditor identifier, the authorization and the refund notice), then the bank data and the signature. The fields "Signed PDF" and "Signed on" and the button "Download prefilled mandate" are gone.
- **BREAKING: members save a mandate by signing it.** The online signature is required. Members can no longer save bank data without signing or upload a mandate signed by hand.
- **Mandate page.** A mandate without signed document is signed online by a member of the organization. The upload and the download of the unsigned mandate are a manager's.
- **Managers keep the paper way.** A manager adding a mandate still uploads a signed PDF with its date, or saves the bank data first, downloads the mandate with its reference, and uploads the scan later. This is how past and paper mandates are recorded.
- The download of the generated, unsigned mandate is limited to managers.
- **Place of signing.** A SEPA mandate names the place and date of signing. Wherever a member signs online, a mandate or a contract, the form asks for the place, suggested from the organization's city. It is stored with the mandate or the agreement, shown on their pages and on the signature page. The signed mandate also shows place and date and names the signer where the paper version has its empty lines for place, date and signature.
- **Member and manager actions are separate.** Signing and the paper way no longer share a form that follows the user's role. Members sign on their own forms and addresses; managers enter a paper mandate, download the unsigned mandate and upload scans, of mandates and of contracts, under the manager's actions with addresses of their own. This also splits the contract form on the agreement page that `contract-text-signing` introduced.

### Non-goals

- The generated mandate, its reference and its signature page stay as they are.
- Who may replace a stored signed mandate stays as it is: members while the agreement is submitted, managers always.
- Revoking, the import of paper mandates and the admin are not touched.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `sepa-mandates`: a member adds a mandate by signing it online; the upload and saving without a signed document are a manager's.
- `agreement-documents`: the generated mandate and the prefilled mandate before saving are offered to managers only, on the manager's forms; the mandate's wording is shown where a member signs.

The requirements of `document-signing` on mandates change as well and are corrected in that open change, as in `contract-text-signing`.

## Impact

- **Code:** `re_sharing/agreements/` forms, services, selectors, views, urls, documents; templates `create_mandate.html`, `show_mandate.html`, `show_agreement.html` and the new `manager_create_mandate.html`.
- **Routes:** `upload-signed-document`, `upload-signed-mandate` and `mandate-document` are replaced by `sign-contract` and `sign-mandate` for members and `manager-upload-contract`, `manager-create-mandate`, `manager-upload-mandate` and `manager-mandate-document` for managers.
- **Docs:** ADR 0031, the manager guide, the `document-signing` delta.
- **Translations:** new and changed strings in German.
- **Data:** none. Mandates saved without a signed document stay as they are and are signed or uploaded from the mandate page.
