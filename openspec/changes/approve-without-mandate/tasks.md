## 1. Approval without mandate (red, then green)

- [x] 1.1 Add tests: an agreement without a mandate and one whose mandate has no signed document are approved with all effects; their collections carry no mandate and enter a run only once a mandate is signed; a missing contract still refuses the approval; a countersigned kind is approved without mandate and still needs the signature; the approval form shows the hint to managers only while no mandate is signed
- [x] 1.2 Remove the mandate check from `approve_agreement` and show the hint in the approval form

## 2. Wrap-up

- [x] 2.1 Update the manager guide and the German translations
- [ ] 2.2 Run the full test suite with coverage; run pre-commit on all changed files and fix all errors
