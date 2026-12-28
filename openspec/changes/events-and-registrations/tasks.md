Every task is test-driven: write the failing test, then the code. Groups 1 to 5 give a usable system for gatherings; courses follow in 6 and 7.

## 0. Before coding

Needed before group 7 only.

- [ ] 0.1 After the tax setting of the accounting system has changed (2027-01-01), create one test invoice through the API: tax note visible, no small-business note, invoice sent to the participant; note the field used in design D6

## 1. App skeleton

- [ ] 1.1 Create the `events` app, register it, add `EVENTS_ENABLED` (default false) with 404 for all its pages when off
- [ ] 1.2 Add a test that `events` imports nothing from `bookings`, `lending` or `agreements` and that no other app except `dashboards` imports `events`
- [ ] 1.3 Add `Manager.can_manage_events` with migration, admin field and the view decorator

## 2. Events

- [ ] 2.1 Add `Event` and `EventSession` with constraints, `clean()`, audit log, factories and migration
- [ ] 2.2 Add services to create, update, publish and copy an event
- [ ] 2.3 Add selectors for free places, registration state, upcoming and past events
- [ ] 2.4 Add the manager form with sessions as rows (htmx); course fields appear for courses only
- [ ] 2.5 Add the manager list (undecided courses first) and the event page for managers
- [ ] 2.6 Add the public event page with sanitised description and image with alternative text

## 3. Registration

- [ ] 3.1 Add `Registration` with optional user, token, status, partial unique constraint, factory and migration
- [ ] 3.2 Add the service to register: capacity under lock, pending places that expire, second attempt with the same address
- [ ] 3.3 Test two simultaneous registrations for the last place against Postgres
- [ ] 3.4 Add the public form with trap field and limits per IP address and email address
- [ ] 3.5 Add the pages to confirm and to cancel by token; data changes on POST only
- [ ] 3.6 Add registering while logged in: prefilled data, valid at once with a verified address, login link that returns to the event
- [ ] 3.7 Add the user's registrations with cancelling to the dashboard
- [ ] 3.8 Add the participant list with adding, editing and cancelling by a manager, and CSV export

## 3a. Waiting list

- [ ] 3a.1 Add joining the list: form for a full event, status `waiting`, position on the registration page, leaving by link and dashboard
- [ ] 3a.2 Add `fill_free_places` with automatic moving up; call it after a cancellation and a higher maximum, and in the daily command
- [ ] 3a.3 Test cancelling, registering and moving up at the same time against Postgres
- [ ] 3a.4 Show the waiting list to managers, who can move a person up by hand

## 4. Emails

- [ ] 4.1 Add the email types and the mails to confirm, confirmed with ICS file, cancelled, joined the waiting list, moved up
- [ ] 4.2 Move the HTML email helpers from `organizations` to a shared module; existing tests pass unchanged
- [ ] 4.3 Add cancelling an event with an optional text to all participants
- [ ] 4.4 Add updates to participants with preview, one email per person
- [ ] 4.5 Add the daily command with reminders

## 5. Public API

- [ ] 5.1 Add `GET /api/v1/events/` with `period=past` and the headers of ADR 32
- [ ] 5.2 Test that drafts, online links and participant data never appear

## 6. Courses

- [ ] 6.1 Add prices to the registration: address fields, declaration for the reduced price, frozen price, correction by a manager with email
- [ ] 6.2 Add the decision "takes place" with the comparison to the minimum, and its email
- [ ] 6.3 Add the reminder to managers about undecided courses to the daily command
- [ ] 6.4 Enforce the cancellation deadline on the participant's page, and the notice for late registrations
- [ ] 6.5 Add the waiting list's rule for courses close to the deadline: email to all waiting, accepting a place

## 7. Invoices

- [ ] 7.1 Add the invoice fields and the payload for a course with `EVENTS_INVOICE_TAX_NOTE`; request nothing while it is empty
- [ ] 7.2 Add the service that requests an invoice with the states of design D6; test answer, refusal, timeout and a crash between saving and calling
- [ ] 7.3 Add invoicing to the daily command
- [ ] 7.4 Add the manager's actions: try again, enter a number, release; list invoices when an event is cancelled
- [ ] 7.5 Move the check for paid invoices to `utils`, use it in agreements and events

## 8. Data

- [ ] 8.1 Add `import_event_registrations` with dry run
- [ ] 8.2 Add the removal of personal data to the daily command

## 9. Finish

- [ ] 9.1 Write the ADR for the events app; update README (settings, command, templates) and CLAUDE.md (app list)
- [ ] 9.2 Complete the German translations
- [ ] 9.3 Check all public pages with keyboard, screen reader and at phone width
- [ ] 9.4 Run the full test suite and pre-commit, fix all errors
