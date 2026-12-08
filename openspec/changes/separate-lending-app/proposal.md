## Why

Material lending is built into the room booking models: an item is a `Resource`, a borrowed item is a `Booking` with placeholder room fields, the loan is a `BookingGroup`. Room code excludes items in eight places, and where it does not (bookings list, home statistics, custom email counts) loans count as room bookings. Invoices and manager editing for lending come next and would deepen this. Separating first gives lending its own model and lets the platform run without it.

## What Changes

- **New app `lending`** with its own models: items with stock and one daily price, loans with a line per item, pickup and return slots, closure days.
- **Same behaviour** for borrowing, the loan page, cancelling and the manager pages, now under `/lending/`. Old links redirect.
- **Eligibility is a setting of the organization group**, like its rooms, not hardcoded. Without an eligible group only managers can lend.
- **Managers manage items in lending**, no longer in resource management.
- **Switch:** `LENDING_ENABLED` hides lending and makes its pages unreachable.
- **BREAKING for room code:** `Booking` loses `booking_group`, `quantity` and `is_item_booking`. `BookingGroup`, the resource type `lendable_item`, `Resource.quantity_available` and `Compensation.daily_rate` are removed. Existing data is converted.
- **Everything that counts bookings counts rooms and parking lots only:** bookings list, home statistics, report, custom email counts, invoices, reminders, quota. Lending gets its own report and list of loans.
- **Dashboard:** the loans section is shown to everyone who can borrow, not only managers, because loans leave the bookings list.
- **Fixes:** preview and stored price use the same day count; cancelled lines no longer count in a loan's total; two simultaneous requests cannot both take the last unit.
- ADR 0030 replaces ADR 0022.

### Non-goals

- Invoices for loans: a later change, one invoice per loan, never bundled with room bookings. `Loan.invoice_number` exists already so nothing is lost.
- Manager editing of loans. `add-manager-edit-item-bookings` is rewritten on top of this change.
- Emails for loans, pickup and return tracking, prices per group, eligibility per item.
- Uninstalling the app; it is only hidden.
- New wording in the user interface.

## Capabilities

### New Capabilities

- `equipment-lending`: borrowing: eligibility, items, dates, availability, price, creating, viewing, listing and cancelling loans.
- `manager-lending-management`: items, loans and the lending report for managers; slots and closure days in the admin, eligibility on the organization group.
- `lending-separation`: the switch; bookings, resources and everything counting them contain no lending.
- `lending-data-migration`: one-off conversion of existing lending data; redirects of old links.

### Modified Capabilities

- `user-dashboard`: the loans section depends on the switch and on who can borrow; it links to the loan page and to all loans.
- `organization-custom-email`: the resource filter no longer leaves out lendable items; loans never count.

## Impact

- New `re_sharing/lending/`; `config/settings/base.py`, `config/urls.py`.
- `bookings`: item code, fields and `BookingGroup` removed; overlap constraint without item condition.
- `resources`: item type and fields removed. `providers`: `LendingTimeSlot` moves to `lending`.
- `organizations`: `OrganizationGroup` gets the lending flag. `dashboards`, `organizations`, `users`: item excludes removed; the dashboard reads loans from `lending`.
- Navigation, translations, `CLAUDE.md`.
- Two deployments with data migrations, a database backup before each.
