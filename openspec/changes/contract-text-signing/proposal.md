## Why

Applying for an agreement offers two ways to sign and a download in between: upload a signed PDF with its date, or sign online after downloading the prefilled contract to read it. The upload is no longer wanted for applicants, and without it the download only exists so that the contract can be read. The contract itself is a fillable PDF that has to be built outside the system with exactly named form fields.

Writing the contract as text on the agreement kind removes all three: the applicant reads the contract on the page they sign on, the system builds the signed PDF from that text and the application data, and no template has to be produced.

## What Changes

- **Contract text per kind.** An agreement kind gets a contract text, written in the admin with the same editor as the intro text. The intro text stays for hints that are not part of the contract.
- **Application page.** It shows the intro text, then the contract text, then the form with the signature at its end. The fields "Signed PDF" and "Signed on" and the button "Download prefilled contract" are gone.
- **BREAKING: applying means signing.** The online signature is required on every application, for every kind. Applying without a signed document is no longer possible.
- **Generated contract.** The signed document is built by the system: the kind's name, the agreement's data, the contract text as it stands at signing, followed by the signature page as today. A kind without contract text yields a contract with the data only.
- **Agreement page.** Members of the organization sign there and no longer upload: to add a contract that is missing or to sign again, while the agreement is submitted. The upload stays for managers. The download of the prefilled contract is removed.
- **Manager forms unchanged.** A manager entering an agreement still uploads a signed PDF with its signing date, so that paper applications and past agreements can be recorded.
- **Description above the signature pad.** The hint and the confirmation sentence of the signature field are shown above the pad instead of below it, on every pad.
- **BREAKING: contract template removed.** The fillable PDF template of a kind, the list of its form fields in the admin, the prefilled contract and its two downloads are removed.
- ADR on the contract as text and on signing as the only way to apply, amending ADR 0029 where it says that the upload stays.

### Non-goals

- SEPA mandates keep their upload, their online signature and the download of the prefilled mandate.
- No placeholders in the contract text. The agreement's data stands in a block above the text.
- No letterhead, logo or free layout for the generated contract.
- No versioning of the contract text. Every signed PDF holds the text it was signed with.
- No blank contract to print. Forms for paper applications are kept outside the system.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agreement-documents`: the contract template, the prefilled contract and the prefilled contract before applying are removed; the contract text per kind and the generated contract are added.
- `organization-agreements`: kinds carry a contract text; an application requires the online signature; the signed document comes from the applicant's signature or a manager's upload.

The requirements of `document-signing` on agreement contracts change as well. That capability is not in the main specs yet: its change is still open. Its delta is corrected there as a task of this change, see design D8.

## Impact

- **Model:** `AgreementKind.contract_text` added, `AgreementKind.contract_template` removed; two migrations.
- **Code:** `re_sharing/agreements/` forms, services, selectors, views, urls, documents, admin; `re_sharing/utils/signing.py` and the signature pad template; templates `apply.html` and `show_agreement.html`.
- **Routes:** `agreements:contract-document` and the `preview` request on the application page are removed.
- **Docs:** new ADR, manager guide for agreements, the `document-signing` delta.
- **Translations:** new and changed strings in German.
- **Dependencies:** none added. The contract is rendered with `reportlab`, which the mandate already uses.
- **Operations:** two releases. The first adds the contract text and switches to signing; applications are closed around its deploy until the contract texts are written. The second drops the template. See the migration plan in the design.
