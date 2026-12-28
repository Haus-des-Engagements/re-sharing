## Why

Courses and gatherings are booked in a website plugin that is cumbersome to edit, does more than needed and cannot invoice through BuchhaltungsButler. re-sharing already has the accounting client, email templates and a public API.

## What Changes

- A new `events` app with two kinds of event. A **course** costs money, has a minimum and maximum number of participants and is invoiced. A **gathering** is free and only collects who will come. Both have one or more sessions.
- People register **with or without an account**. Guests confirm by a link in an email and cancel through a personal link. Logged-in users have their data prefilled, need no confirmation, and see and cancel their registrations on the dashboard.
- A full event has a **waiting list**. The next person moves up automatically; shortly before a course's cancellation deadline and after it, waiting people are asked instead, because the place then costs money.
- Courses have a normal and an optional reduced price. The participant declares to be entitled without proof; a manager can correct it until the invoice exists.
- A manager decides whether a course takes place. An email reminds managers of undecided courses. "Takes place" informs the participants; "Cancelled" informs them and nothing is invoiced.
- Cancelling is free until the course's deadline. Then every participant gets an invoice, attending or not, with the tax note for courses. The accounting system sends it; the payment status is synced.
- Managers send updates to all participants of an event. Reminders are automatic.
- A read-only `GET /api/v1/events/` feeds other websites, which link to the registration page.
- A CSV import takes over registrations for future events elsewhere.
- Personal data is removed a set time after the event.
- A setting switches the app off; a permission controls who manages events.

### Non-goals

- Helpdesks; they follow as their own change.
- Online payment, coupons, ticket types.
- Registering several people at once, or invoicing an organization.
- Credit notes and refunds; the accounting system does them.
- Booking a room for an event automatically.
- The display on other websites, and importing past events.

## Capabilities

### New Capabilities
- `event-management`: events, sessions, decision on a course, updates, permissions, the switch.
- `event-registration`: registration with or without an account, email confirmation, capacity, waiting list, prices, cancellation, reminders, import, removal of personal data.
- `course-invoicing`: when invoices are created, failures, payment status.
- `public-events-api`: the JSON endpoint.

### Modified Capabilities

None.

## Impact

- New app `events` with models, services, selectors, forms, views, mails, a daily and an import command.
- `providers`: `Manager.can_manage_events`.
- `dashboards`: the user's registrations.
- `organizations`: new email types; email helpers move to a shared place.
- `utils`: shared check for paid invoices.
- New settings: `EVENTS_ENABLED`, `EVENTS_REDUCED_PRICE_URL`, `EVENTS_PRIVACY_URL`, `EVENTS_RETENTION_DAYS`, `EVENTS_INVOICE_TAX_NOTE`, `EVENTS_MOVE_UP_DAYS`, `EVENTS_CONFIRMATION_HOURS`.
- First public form that sends email without a login: rate limits and a spam trap are included.
- ADR for the events app.
