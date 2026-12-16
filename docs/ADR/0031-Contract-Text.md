# 31. Contract text

Date: 2026-12-15

## Status

Accepted

Amends [29. Electronic signatures](0029-Electronic-Signatures.md)

## Context

An agreement kind carried its contract as a fillable PDF. The platform filled the form fields by name with the agreement's data and offered the result for download, on the application page and on the agreement page. An applicant had three ways through the application: upload a contract signed by hand with its date, sign online after downloading the prefilled contract to read it, or apply without a signed contract and hand it in later.

The upload for applicants is no longer wanted. Without it the download only existed so that the contract could be read before signing. The template itself had to be built outside the platform with exactly named form fields, and changing a sentence of a contract meant producing a new PDF.

ADR 0029 decided that the upload stays wherever a document is signed online, and that signature lines printed in a template stay empty.

## Decision

- **The contract is text on the kind.** An agreement kind has a contract text, written in the admin with the editor of the intro text. The intro text stays for hints that are not part of the contract. The application page shows the intro text, the contract text and then the form.
- **The signed PDF is generated.** At signing the platform renders the kind's name, the agreement's data in a block of labels and values, and the contract text as it stands at that moment, and appends the signature page of ADR 0029. A kind without contract text yields a contract with the data only. There are no placeholders in the text and no layout beyond paragraphs, emphasis and lists.
- **Applying means signing.** The online signature is required on every application. Applicants upload nothing, and there is no download of an unsigned contract.
- **Members sign, managers upload.** While an agreement is submitted, members of its organization can sign again on the agreement page. A manager can upload a PDF that was signed by hand, when entering an agreement and on the agreement page, so that paper applications and past agreements can be recorded.
- **Member and manager actions are separate.** Signing has its own forms and addresses, open to members of the organization; uploading a scan, entering a paper mandate and downloading the unsigned mandate have their own under the manager's actions, open to managers in scope. No form offers a signature and an upload together, also not to a user who is both.
- **Nothing is versioned.** Each signed PDF holds the text it was signed with. Changing the contract text changes what later applicants sign and nothing that is stored.

- **Mandates follow the contract.** A member adds a SEPA mandate by signing it online: the form shows the mandate's wording, takes the bank data and requires the signature. Saving bank data without signing, the upload of a scan and the download of the unsigned mandate with its reference are a manager's, for mandates that are signed on paper. A mandate names the place and date of signing: the signed mandate shows place, date and signer where the paper version has its empty lines.
- **The place of signing is asked and kept.** Wherever a member signs online, contract or mandate, the form asks for the place, suggested from the organization's city. It stands on the signature page and is stored with the agreement or mandate, the one piece of a signature that is kept outside the PDF. An uploaded scan clears it.

The registration document is not affected: it keeps the upload next to the online signature, as decided in ADR 0029.

## Consequences

- An applicant reads the contract on the page on which they sign it. What is stored is that text with the values they entered.
- A contract can be changed in the admin without producing a PDF.
- The generated contract is plain: no letterhead, no logo, no values inside sentences. The text refers to the data above it.
- The contract text can only use what the editor offers: paragraphs, bold, italics, lists and links.
- Paper applicants need a form that the platform no longer produces. It is kept outside the platform and recorded by a manager with the scan.
- Once an agreement is decided, a member can no longer provide its contract, also when none is stored. A manager uploads it.
- A member can no longer save bank data first and sign the mandate later. A mandate that awaits its signed document, for example an imported one, can still be signed by a member from its page.
- The legal checks listed in ADR 0029 apply unchanged: the signature is still a simple electronic signature, now on a text shown in the browser.
