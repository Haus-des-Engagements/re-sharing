## 1. Agreements on the organization page (red, then green)

- [x] 1.1 Add view tests for the organization page: a confirmed member and a manager who can manage the organization see its agreements with kind, status and amount, linked to the agreement pages; an organization without agreements; the hint for an organization that is not confirmed; other users and anonymous visitors see no agreements section; the page offers no link to a separate agreements page and no action to add an agreement as manager
- [x] 1.2 Show the agreements in the agreements section of `show_organization.html` and pass them from `show_organization_view`

## 2. Remove the separate page (red, then green)

- [x] 2.1 Add tests: the old address answers not found; the breadcrumbs of the application page and the agreement page and the redirect after deleting an agreement lead to the agreements section of the organization page; creating an agreement no longer takes a preselected organization
- [x] 2.2 Remove `organization_agreements_view`, its route and template, the button on the organization page and the preselection in the manager's create views; move or delete the tests of the removed page

## 3. Wrap-up

- [x] 3.1 German translations for new and changed strings
- [x] 3.2 Run the full test suite with coverage; run pre-commit on all changed files and fix all errors
