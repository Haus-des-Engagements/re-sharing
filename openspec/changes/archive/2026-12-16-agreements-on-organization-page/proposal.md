## Why

An organization's agreements live on a page of their own that holds one table and repeats the links to apply. The organization page only links to it. Members reach their agreements with an extra click, and the same actions are offered in two places.

The organization page also offers managers a button to add an agreement. Since `mandate-signing`, what members do and what managers do is separated; a manager creates agreements from the manager's list.

## What Changes

- **Agreements on the organization page.** The agreements section of the organization page lists the organization's agreements with kind, status, amount, start and end, each linked to its page, followed by the kinds the organization can apply for.
- **BREAKING: the organization's agreements page is removed**, with its address. Breadcrumbs and the redirect after deleting an agreement lead to the agreements section of the organization page.
- **The button "Add agreement as manager" is removed from the organization page.** Managers create agreements from the manager's list of agreements. The preselection of the organization that only this button used is removed with it.

### Non-goals

- Who may see an organization's agreements stays as it is: its confirmed members and the managers who can manage it.
- The manager's list of agreements and the form for entering agreements are not changed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `organization-agreements`: an organization's agreements are shown on the organization page instead of a page of their own.
- `manager-agreement-management`: creating an agreement no longer starts from an organization's page with the organization preselected.

## Impact

- **Code:** `re_sharing/organizations/views.py` and `show_organization.html`; `re_sharing/agreements/` views, urls and the templates `apply.html`, `show_agreement.html`, `manager_new_agreement.html`; `organization_agreements.html` is deleted.
- **Routes:** `agreements:organization-agreements` is removed.
- **Translations:** a few strings in German.
