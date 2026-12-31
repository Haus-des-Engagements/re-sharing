**Rejected on 2026-12-28, see [ADR 35](../../../docs/ADR/0035-No-Events-In-re-sharing.md). Do not implement.**

Every task is test-driven: write the failing test, then the code. Part A is usable alone. If this is ever taken up, make each part its own change.

# Part A: gatherings

## 1. App skeleton

- [ ] 1.1 Create the `events` app, register it, add `EVENTS_ENABLED` (default false) with 404 for all its pages when off
- [ ] 1.2 Add a test that `events` imports nothing from `bookings`, `lending` or `agreements` and that no other app except `dashboards` imports `events`
- [ ] 1.3 Add `Manager.can_manage_events` with migration, admin field and the view decorator
- [ ] 1.4 Add the daily command as a frame whose steps fail independently

## 2. Events

- [ ] 2.1 Add `EventCategory`, `Event` and `EventSession` with constraints, `clean()`, audit log, factories and migration
- [ ] 2.2 Add services to create, update, publish and copy an event
- [ ] 2.3 Add selectors for free places, registration state, upcoming and past events
- [ ] 2.4 Add the manager form with sessions as rows (htmx)
- [ ] 2.5 Add the manager list and the event page for managers
- [ ] 2.6 Add the page to maintain categories
- [ ] 2.7 Add the public event page with sanitised description and image with alternative text; states for past and cancelled events
- [ ] 2.8 Add the public list of upcoming events, link previews and structured data; fix the slug at publication

## 3. Emails

- [ ] 3.1 Let email types be logged without content, for managers with a permission only, and with their own retention
- [ ] 3.2 Add the email types and the mails to confirm, confirmed with ICS file, cancelled
- [ ] 3.3 Move the HTML email helpers from `organizations` to a shared module; existing tests pass unchanged

## 4. Registration

- [ ] 4.1 Add `Registration` with optional user, token, status, partial unique constraint, audit log without personal data, factory and migration
- [ ] 4.2 Add the service to register: capacity under lock, pending places that expire, second attempt with the same address
- [ ] 4.3 Test two simultaneous registrations for the last place against Postgres
- [ ] 4.4 Add a database cache for limits per IP address and email address, with the visitor's address from the trusted proxy
- [ ] 4.5 Add the public form with trap field and limits
- [ ] 4.6 Add the pages to confirm and to cancel by token; data changes on POST only
- [ ] 4.7 Add registering while logged in: prefilled data, valid at once with a verified address, login link that returns to the event
- [ ] 4.8 Add the section with the user's registrations to the dashboard
- [ ] 4.9 Add the participant list with adding, editing and cancelling by a manager, and CSV export

## 5. Waiting list

- [ ] 5.1 Add joining the list: form for a full event, status `waiting`, position on the registration page, leaving
- [ ] 5.2 Add `fill_free_places` with automatic moving up and its email; call it after a cancellation and a higher maximum, and in the daily command
- [ ] 5.3 Test cancelling, registering and moving up at the same time against Postgres
- [ ] 5.4 Show the waiting list to managers, who can choose who moves up

## 6. Informing participants

- [ ] 6.1 Add cancelling an event with an optional text to everybody
- [ ] 6.2 Inform everybody when sessions or the place change
- [ ] 6.3 Add updates to participants with preview, one email per person
- [ ] 6.4 Add reminders to the daily command

## 7. Personal data and import

- [ ] 7.1 Add the removal of personal data, unconfirmed registrations and email log entries to the daily command
- [ ] 7.2 Add `import_event_registrations` with dry run

## 8. Public API

- [ ] 8.1 Add `GET /api/v1/events/` with `period`, `kind` and `category`, the list of categories, and the headers of ADR 32
- [ ] 8.2 Test that drafts, online links and participant data never appear

## 9. Finish part A

- [ ] 9.1 Write the ADR for the events app, replacing ADR 35; update README (settings, command, templates) and CLAUDE.md (app list)
- [ ] 9.2 Complete the German translations
- [ ] 9.3 Check all public pages with keyboard, screen reader and at phone width
- [ ] 9.4 Run the full test suite and pre-commit, fix all errors

# Part B: courses and invoices

## 10. Before coding

- [ ] 10.1 After the tax setting of the accounting system has changed (2027-01-01), create one test invoice through the API: tax note visible, no small-business note, invoice sent to the participant; note the field used in design D6. Send one invalid invoice and note status and answer
- [ ] 10.2 Get legal advice on the button, the right of withdrawal and the terms

## 11. Courses

- [ ] 11.1 Add the course fields, their constraints (decision date not after the cancellation deadline) and form fields; undecided courses first in the list
- [ ] 11.2 Add address fields, declaration for the reduced price, frozen price, correction by a manager with email
- [ ] 11.3 Add the summary, the wording of the buttons and the link to the terms
- [ ] 11.4 Add the decision "takes place" with the comparison to the minimum, and its email
- [ ] 11.5 Add the reminder to managers about undecided courses to the daily command
- [ ] 11.6 Add the end of free cancellation: deadline, undecided course, changed sessions; notice for late registrations
- [ ] 11.7 Add the waiting list's rule for courses close to the deadline: email to all waiting, accepting a place, offer by a manager

## 12. Invoices

- [ ] 12.1 Add HTTP status and answer to `BuchhaltungsButlerError`
- [ ] 12.2 Add the invoice fields and the payload for a course with `EVENTS_INVOICE_TAX_NOTE`; request nothing while it is empty
- [ ] 12.3 Add the service that requests an invoice with the states of design D6; test answer, refusal, 401, timeout and a crash between saving and calling
- [ ] 12.4 Add invoicing to the daily command; test cancelling the course at the same time against Postgres
- [ ] 12.5 Add the manager's actions: try again as a task after the commit, enter a number, release; list invoices when an event is cancelled
- [ ] 12.6 Move the check for paid invoices to `utils`, use it in agreements and events

## 13. Finish part B

- [ ] 13.1 Update ADR, README and translations; check the course pages for accessibility
- [ ] 13.2 Run the full test suite and pre-commit, fix all errors
