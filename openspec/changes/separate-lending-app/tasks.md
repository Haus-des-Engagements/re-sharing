Every implementation task is done test first: write the failing tests, then the code. Groups 1 to 8 are the first deployment, group 9 the second.

## 1. Report before the conversion

- [ ] 1.1 Tests for the command `report_lending_data` in `bookings`: the three counts; one test per case that needs a decision (several daily rates, message, invoice number, invoice address, flag without lendable resource and the reverse, series on a lendable resource, group with differing timespans or organizations); nothing is changed
- [ ] 1.2 Implement the command
- [ ] 1.3 Ship it, run it on production, note the result in this change and resolve what it lists; decide the open question about messages

## 2. App and switch

- [ ] 2.1 Create `re_sharing/lending`, add it to the installed apps, include its URLs under `/lending/`, add `LENDING_ENABLED` (environment, default on) to the settings and the app to the list in `CLAUDE.md`
- [ ] 2.2 Tests: the decorator answers "not found" when lending is off and passes when it is on; the context processor gives templates `lending_enabled`
- [ ] 2.3 Implement the decorator and the context processor
- [ ] 2.4 Test that scans imports: nothing in `lending` outside migrations imports from `bookings` or `resources`; no app but `dashboards` and `config` imports from `lending`

## 3. Models

- [ ] 3.1 Tests for `Item` and `ItemImage`: slug from the name, stock default, text representation
- [ ] 3.2 Add `Item`, `ItemImage` and their factories
- [ ] 3.3 Tests for `Loan` and `LoanLine`: status values 1 to 3, pickup and return date from the period, total without cancelled lines, summary of items, cancelable until the period starts
- [ ] 3.4 Add `Loan`, `LoanLine`, their factories and the audit log registration
- [ ] 3.5 Tests and models for `LendingTimeSlot` (one per kind and weekday) and `LendingClosure` (applies to a date: range, open end, weekdays, active), with factories
- [ ] 3.6 Migration `0001`; admin for all models (loan with its lines, item with its images) with tests
- [ ] 3.7 `OrganizationGroup.can_borrow_equipment` (off by default) with migration in `organizations`; shown and filterable in the list of organization groups in the admin; tests

## 4. Selectors and services

- [ ] 4.1 Eligibility: organization in a group marked as eligible, no group marked, manager, booking permission
- [ ] 4.2 Dates: active slots per weekday, closures, return after pickup, period from the slots
- [ ] 4.3 Availability: stock minus active lines of confirmed overlapping loans; pending and cancelled loans; return and pickup on the same day
- [ ] 4.4 Number of days and line amount as one function each; item without price
- [ ] 4.5 Tests for `create_loan`: two items, no item, more than available, managers-only item, not eligible, no permission, manager for any organization, stored daily rate, two requests for the last unit
- [ ] 4.6 Implement `create_loan` with a lock on the selected items
- [ ] 4.7 `cancel_loan` and `cancel_loan_line`: before and after the start of the period, already cancelled, access
- [ ] 4.8 `manager_confirm_loan` (cancelled lines stay cancelled), `manager_cancel_loan`, `manager_cancel_loan_line`

## 5. Pages for users

- [ ] 5.1 View tests for the borrow page: visitor sees items and the login notice, managers-only items hidden, availability for chosen dates, partial for htmx
- [ ] 5.2 Move the borrow page (view and templates) to `lending`
- [ ] 5.3 View tests for preview and confirmation: each refusal as a message, preview without data, amounts of the preview equal those of the loan
- [ ] 5.4 Implement preview and confirmation
- [ ] 5.5 Loan page with access rules, cancelling the loan and a line: tests, views, template
- [ ] 5.6 List of loans: tests, selector, view, template

## 6. Pages for managers

- [ ] 6.1 List of loans with the filters for status, organization, date with pickups or returns, and past loans: tests, selector, view, template
- [ ] 6.2 Manager page of a loan with confirm, cancel and cancel line: tests, views, template without the pickup and return badges
- [ ] 6.3 Items: list, create, edit with tests, forms, views, templates
- [ ] 6.4 Item images: add and delete with tests
- [ ] 6.5 Lending report: tests for the figures per item and month, totals, not invoiced, staff only; selector, view, template; link on the reports page

## 7. Conversion

- [ ] 7.1 Migration tests with the migration executor, state before and after: lendable resources to items (stock, images, private, the rule for the daily price)
- [ ] 7.2 Migration tests: groups to loans and bookings to lines (period, cancelled, invoice number, booking without group, unmarked booking on a lendable resource); time slots, closures from restrictions, eligible groups
- [ ] 7.3 Implement the conversion as one function against historical models
- [ ] 7.4 Tests and code: comparison of counts and sums that fails the migration; a second run creates no duplicates and converts what was added
- [ ] 7.5 Migration `0002` that runs the conversion, depending on the latest migrations of `bookings`, `resources`, `providers` and `organizations`

## 8. Switch over

- [ ] 8.1 Dashboard: loans from the lending selector, section for managers and users who can borrow, hidden when lending is off, row links to the loan page, link to all loans; tests, service, templates
- [ ] 8.2 Navigation: links to the borrow page, the manager list of loans and the items, only when lending is on; tests for on and off
- [ ] 8.3 Redirects of the old GET routes in `config/urls.py` with tests; remove the item routes, views, services and templates from `bookings` and move or delete their tests
- [ ] 8.4 Hide item bookings from the user's bookings list until the cleanup, with a test
- [ ] 8.5 Test that walks every lending route and expects "not found" with lending off
- [ ] 8.6 Translations: extract, translate German and French, compile
- [ ] 8.7 Full test suite with coverage of at least 95 % and pre-commit; fix all errors
- [ ] 8.8 Backup, deploy, run the report command on production and compare loans, lines and totals with the old data

## 9. Cleanup

- [ ] 9.1 Migration tests for the cleanup: converts what is missing, stops on an item booking without a line, deletes item bookings, groups, lendable resources with images and old slots, detaches and deletes restrictions, deletes unused daily-rate compensations; room bookings, rooms and other compensations unchanged
- [ ] 9.2 Data migrations for the cleanup in `lending`, `bookings` and `resources`, separate from the schema migrations
- [ ] 9.3 `bookings`: remove `booking_group`, `quantity`, `is_item_booking`, the index, `BookingGroup` with its admin and the booking inline; overlap constraint for every confirmed booking with a test; schema migration
- [ ] 9.4 `resources`: remove the type choice, `quantity_available` and `daily_rate` from models, forms, admin and the manager templates; rewrite the check constraint of the free bookings flag; schema migration; tests
- [ ] 9.5 `providers`: remove `LendingTimeSlot` and its admin; migration
- [ ] 9.6 Remove the item excludes and adapt their tests: invoice list and bundles (`bookings/services.py`, `views.py`, `tasks.py`), reminder and monthly overview commands, resources of a user, dashboard bookings, the bookings list exclude of 8.4, `CUSTOM_EMAIL_RESOURCE_TYPES`
- [ ] 9.7 Home statistics count bookings of rooms; booking report offers rooms and parking lots; tests that a loan changes neither, nor the invoice list, the reminders and the free bookings
- [ ] 9.8 Remove the report command and its tests
- [ ] 9.9 Translations; full test suite with coverage of at least 95 % and pre-commit; fix all errors
- [ ] 9.10 Backup, deploy

## 10. Records

- [x] 10.1 ADR 0030 written, ADR 0022 marked as superseded
- [ ] 10.2 `README.md`: `LENDING_ENABLED`; release note on the new addresses, the lending setting of organization groups and the lower number of bookings on the home page
- [ ] 10.3 Rewrite `add-manager-edit-item-bookings` against `Loan` and drop its changes to the quota
