> **Status: rejected on 2026-12-28. Do not implement.** Events share almost nothing with bookings, existing tools cover most of this, and the effort and upkeep are too high for about 30 events a year. Instead: an existing event tool, and a small import that creates the course invoices. See [ADR 35](../../../docs/ADR/0035-No-Events-In-re-sharing.md).

## Why

Courses and gatherings are booked in a website plugin that is cumbersome to edit, does more than needed and cannot invoice through BuchhaltungsButler. re-sharing already has the accounting client, email templates and a public API.

## What Changes

- A new `events` app. A **course** costs money, has a minimum and maximum number of participants and is invoiced. A **gathering** is free. Both have sessions and an optional category.
- People register **with or without an account**. Guests confirm by a link in an email and cancel through a personal link; users find their registrations on the dashboard.
- A full event has a **waiting list**. The next person moves up automatically; close to a course's cancellation deadline and after it, waiting people are asked instead.
- Courses have an optional reduced price, by declaration without proof.
- A manager decides whether a course takes place and is reminded of it.
- Cancelling is free until the course's deadline, and as long as it is undecided. Then every participant gets an invoice from the accounting system, attending or not.
- Participants get reminders and updates. Changed dates allow free cancellation.
- Every event has one public page here. A read-only `GET /api/v1/events/` feeds lists on other websites.
- A CSV import takes over existing registrations.
- Personal data is removed a set time after the event.
- A setting switches the app off; a permission controls who manages events.

### Non-goals

- Helpdesks; they follow as their own change.
- Online payment, coupons, ticket types.
- Registering several people at once, or invoicing an organization.
- Credit notes and refunds; the accounting system does them.
- Booking rooms for events.
- The display on other websites, and importing past events.

## Capabilities

### New Capabilities
- `event-management`: events, sessions, categories, decision on a course, updates, permissions, the switch.
- `event-registration`: registration with or without an account, email confirmation, capacity, waiting list, prices, cancellation, reminders, import, removal of personal data.
- `course-invoicing`: when invoices are created, failures, payment status.
- `public-events-api`: the JSON endpoint.

### Modified Capabilities

- `user-dashboard`: a section with the user's registrations.

## Impact

- New app `events` with models, services, selectors, forms, views, mails, a daily and an import command.
- `providers`: `Manager.can_manage_events`.
- `dashboards`: the user's registrations.
- `organizations`: new email types; email helpers move to a shared place.
- `utils`: shared check for paid invoices; errors of the accounting client carry the HTTP status.
- `emails`: types without stored content and with restricted access.
- New settings: `EVENTS_ENABLED`, `EVENTS_REDUCED_PRICE_URL`, `EVENTS_PRIVACY_URL`, `EVENTS_RETENTION_DAYS`, `EVENTS_INVOICE_TAX_NOTE`, `EVENTS_MOVE_UP_DAYS`, `EVENTS_CONFIRMATION_HOURS`, `EVENTS_CHANGE_DAYS`, `EVENTS_TERMS_URL`.
- First public form without a login: with rate limits and a spam trap.
