## Context

Three types of event exist today:

| Type | Price | Places | What staff need |
|---|---|---|---|
| Course | paid, sometimes reduced | minimum and maximum | decide, invoice, cancel for all |
| Gathering | free | optional maximum | know who comes, remind, send updates |
| Helpdesk | free | one per time slot | recurring slots, decline a request |

The volume is small: about 30 events a year. Many visitors come once and have no account. Events are read on a separate website; only registration happens here.

What exists: `utils/buchhaltungsbutler.py` creates final e-invoices and reads receipts with a `payment_status` (ADR 25). `EmailTemplate` holds plain-text system emails, the custom organization email has an HTML pipeline (ADR 26), every email is logged (ADR 28). The organizations API is the model for a public endpoint (ADR 32). Lending shows how an app is switched off (ADR 30). Bookings always belong to an organization and a user, so they cannot carry registrations of guests.

## Goals / Non-Goals

**Goals:**

- Creating an event takes one short page.
- Registering takes one short form, with or without an account.
- No invoice is created twice, and none for a course that does not take place.
- Helpdesks can be added later without changing events.

**Non-Goals:**

- See the proposal.

## Decisions

### D1: A new `events` app that depends on no booking code

Models live in `re_sharing/events/`. The app uses `providers` (permission), `resources.Location` (where), `organizations` (email templates) and `utils`. It does not import `bookings`, `lending` or `agreements`, and no app imports `events`, except the dashboards app, which composes the user dashboard. A test enforces this, as for lending.

Alternative: a packaged app. Reviewed in December 2026: the small registration packages are unmaintained, the maintained ones are appointment calendars or complete ticket shops. A ticket shop would be a second system with its own invoices.

### D2: One `Event` model with a kind, sessions in their own table

`Event`: `kind` (course, gathering), `title`, `slug`, `summary` (max 300 characters, for lists), `description` (rich text, sanitised with `nh3`), `image` and `image_alt`, `location` (nullable), `online_url`, `max_participants` (nullable for gatherings), `registration_deadline`, `contact_email`, `status`, `history`.
Course only: `price`, `reduced_price` (nullable), `min_participants`, `decision_date`, `cancellation_deadline`.

`EventSession`: `event`, `start`, `end`. Courses often run over two or more dates. "The event starts" always means its first session.

`clean()` and database constraints:

- a course has price, minimum, maximum, decision date and cancellation deadline; a gathering has none of the course fields except a maximum;
- minimum ≤ maximum; reduced price < price;
- cancellation deadline and decision date are before the first session.

`online_url` is shown only to registered people, in emails and on their registration page. An image requires an alternative text.

Kinds are code, not configuration: each has its own workflow. Helpdesks get their own models because a slot taken by one person shares nothing with a list of participants except the name and email.

### D3: Event lifecycle

```
 draft ──publish──▶ published ──takes place──▶ confirmed
                        │                          │
                        └────────cancel────────────┴──▶ cancelled
```

Gatherings stay `published` or get cancelled; `confirmed` exists for courses only. A draft can be deleted, a published event only cancelled. "Copy event" creates a draft with the same texts, prices and settings, and without dates and registrations.

The decision is always made by a person. The page shows the number of registrations against the minimum. From the decision date on, the daily command emails the managers of events once per undecided course. An undecided course is never invoiced and never cancelled by itself.

Alternative: decide automatically by the minimum. Rejected for now: staff sometimes run a course with one participant fewer, and an automatic cancellation cannot be taken back.

### D4: Registration with or without an account

`Registration`: `event`, `user` (nullable, SET_NULL), `token` (random, unique), `status`, `for_waiting_list`, `name`, `email`, `organization_name` (free text, optional), `message` (optional), `confirmed_at`, `cancelled_at`, `cancelled_by_manager`, `reminded_at`, `anonymized_at`.
Course only: `street`, `zip_code`, `city`, `is_reduced`, `reduced_note`, `price`, and the invoice fields of D6.

```
 pending ──link in email──▶ registered ──▶ cancelled
    │   └──event is full──▶ waiting ──place is free──▶ registered
    └── not confirmed in time ──▶ expired
```

- **Guests** confirm by email. The link proves the address, so nobody can register someone else and invoices reach a real mailbox. A pending registration holds its place for `EVENTS_CONFIRMATION_HOURS` (default 24); expiry is evaluated when places are counted, so no command has to run on time.
- Confirming and cancelling open a page with a button and change data on POST only. Mail scanners open links and must not cancel a registration.
- Capacity is checked under `select_for_update` on the event, when registering and again when confirming an expired registration. If the event is full by then, the person joins the waiting list.
- One active registration per event and email address, compared without case, by a partial unique constraint. A second attempt shows the same neutral page as the first and sends the existing link again, so the form does not reveal who is registered.
- A manager can add, edit and cancel registrations by hand; these need no confirmation by email.
- **Logged-in users** get name and email prefilled; the email is the account's address and cannot be changed in the form. When that address is verified, the registration is valid at once and the confirmation email follows; otherwise it is confirmed like a guest's. The registration stores the `user`, and the dashboard lists upcoming and past registrations with the same rules for cancelling as the link. The link in the email works without logging in, also for them.
- The event page offers both ways side by side: "Log in" (and back to the event) and the form for guests. An account is never required or created.
- A guest registration is not attached to an account that uses the same address. If a user who already registered as a guest registers again, the rule for a second attempt applies.
- The postal address is typed per registration, not stored in the account: accounts have none today.

Spam: a hidden trap field, and limits per IP address and per email address with Django's cache. No captcha, because they shut out people with disabilities.

### D4a: Waiting list

When no place is free, the form offers the waiting list. It asks for the same data, so nothing is missing when a place becomes free. Guests confirm by email as usual; a pending entry for the waiting list holds no place. The order is the time of confirmation. The registration page shows the position.

A place becomes free by a cancellation, an expired pending registration or a higher maximum. `fill_free_places(event)` runs after each of these and in the daily command, under the same lock as registering:

- **Gatherings, and courses until `EVENTS_MOVE_UP_DAYS` (default 3) before the cancellation deadline:** the first person moves up at once and is told by email, with the link to cancel for free.
- **Courses after that:** nobody moves up automatically, because a person who misses the email would owe the price. Everybody waiting gets one email per freed place and can take it on their registration page, first come, first served. The page says whether cancelling is still free. The place is open to everybody again through the form as well, so it does not stay empty.

While people move up automatically, a new visitor can only join the end of the list and never overtakes.

Waiting people get no reminder, no update and no invoice, but they are told when the event is cancelled. They can leave the list by link. When the event begins, entries still waiting are closed without an email. The price is the one valid when joining the list.

Alternative: offer the place to one person at a time with a time limit. Rejected: fair, but close to the event the place would pass slowly from one unread email to the next.

### D5: Reduced price by declaration

The form offers "I am entitled to the reduced price", links the rules (`EVENTS_REDUCED_PRICE_URL`) and has an optional note. It does **not** ask for the reason. Some reasons, such as a disability, are health data under Art. 9 GDPR; the note's help text says that no such detail is needed.

`price` is copied when registering. Changing the event's price later affects new registrations only. A manager can switch a registration between normal and reduced until its invoice exists; the participant is informed by email.

### D6: Invoices after the free cancellation deadline

The daily command creates an invoice for every registration that is `registered`, belongs to a `confirmed` course whose `cancellation_deadline` has passed, has a price above zero and has no invoice. If the course is confirmed after the deadline, the next run invoices. People who register after the deadline are told before submitting that cancelling is no longer free, and are invoiced by the next run.

This separates two moments: participants learn early that the course takes place, and pay once cancelling for free is over. Invoicing at the decision would make every permitted cancellation a credit note.

Fields: `invoice_status` (none, requested, created, unclear, failed, paid), `invoice_number`, `invoiced_at`.

`create_einvoice` creates a final invoice, and the API offers no key against duplicates. So:

1. `requested` is saved and committed **before** the call. Only `none` and `failed` can become `requested`.
2. An answer with a number gives `created`.
3. A refusal by the API (`api_message` set) gives `failed` with the message; the manager corrects the data and tries again.
4. A timeout, connection error or HTTP error gives `unclear`: the invoice may exist. It is never retried automatically. The manager looks it up in the accounting system and either enters the number or releases it.
5. A registration still `requested` at the next run becomes `unclear`.

Payload as in `build_einvoice_payload` with the person's name as recipient, one line with the course title and dates, and the dates as time of supply. Tax type `E` with 0 %, and the text of `EVENTS_INVOICE_TAX_NOTE`, for example "Umsatzsteuerfrei gem. § 4 Nr. 22 a UStG.". The text is a setting because it depends on who runs the platform. Without it no invoice is requested and the managers are told, so none goes out without the note. The accounting system sends the invoice, so the platform sends no email with it.

The daily command reads receipts and marks invoices paid. The lookup used by return invoices of agreements moves to `utils`. No dunning.

### D7: Cancellation

- Before the deadline: by the participant's link, free, no invoice exists. The waiting list fills the place.
- After the deadline: the page says that the price is due and offers to tell the team by email; only a manager can cancel.
- A manager cancels a registration or the whole event at any time. Where an invoice exists, the page lists those registrations with their invoice numbers, because credit notes are made in the accounting system.

Cancelling an event emails everyone who is pending, waiting or registered. The manager can add a personal text.

### D8: Emails

New `EmailTemplate` types: registration to confirm, registration confirmed (with ICS file), registration cancelled, joined the waiting list, moved up, place available, event takes place, event cancelled, reminder, price changed, manager: course undecided, manager: invoice problem. One type per message; templates can test the kind.

Reminders go out once, two days before the first session, not for registrations made after that moment. Updates are written by a manager in the rich-text editor and use the pipeline of ADR 26, whose helpers move from `organizations` to a shared module. An update to an event is service information for registered people and never goes to anybody else.

### D9: Permission and switch

`Manager.can_manage_events`, default false. Events belong to no organization, so organization groups cannot scope them; every manager with the flag manages all events. Views use a decorator built on `manager_required`. `EVENTS_ENABLED`, default false, hides the app and answers 404, as for lending.

### D10: Public API

`GET /api/v1/events/`, plain Django as in ADR 32, open to every origin. Returns published, confirmed and cancelled events whose last session is in the future; `?period=past` returns past ones that were not cancelled. Per event: `id`, `slug`, `kind`, `title`, `summary`, `description`, `image`, `image_alt`, `sessions`, `location`, `is_online`, `price`, `reduced_price`, `registration_state` (open, waiting_list, closed, cancelled), `registration_deadline`, `url`, `updated_at`. No number of participants, no online link.

### D11: Personal data

The daily command empties name, email, address, message, note and the relation to the user `EVENTS_RETENTION_DAYS` (default 180) after the last session. The row, price and invoice number stay for statistics. Registrations with an invoice that is not paid are kept until it is. Invoices themselves are kept by the accounting system. Emails in the email log follow the log's own retention.

### D12: Import

`import_event_registrations <event-slug> <file.csv>` with `--dry-run` creates confirmed registrations, sends no email and reports rows it skipped. Events themselves are entered by hand; there are few.

## Risks / Trade-offs

- **An invoice is created twice.** → D6: committed state before the call, no automatic retry after an unclear answer.
- **The command does not run.** → Invoices and reminders come late, nothing is lost; each step only looks at stored state.
- **Someone claims the reduced price wrongly.** → Accepted; managers see it and can correct it.
- **Spam through the public form.** → Trap field, limits, and only one short email to an unconfirmed address.
- **Staff forget the decision.** → Email from the decision date on, and undecided courses are first in the list.

## Migration Plan

1. Deploy with `EVENTS_ENABLED=false`, create and activate the email templates, set the permission.
2. Switch on, run one gathering from start to end.
3. Run one course with a real invoice.
4. Enter the future events, import their registrations, then point the website at the API and close registration in the old system. Close first, import second, so no registration is lost.

Rollback: switch the setting off. No existing table is changed except one new column on `Manager`.

## Settled with the stakeholders (2026-12-28)

- The accounting system sends the invoice to the participant.
- Course fees are exempt from VAT and need their own note on the invoice (D6).
- Invoices follow the free cancellation deadline; people who stay away without cancelling in time pay as well.
- A declaration is enough for the reduced price. No proof is asked for.
- The waiting list is part of the first version.

## Open Questions

1. Which field of the API puts the tax note on the invoice, and does an invoice created through the API still show the small-business note once the accounting system is set to "liable for VAT"? To check with a test invoice after that setting has changed on 2027-01-01.
2. Room invoices use the same setting. Once it changes, they no longer get the small-business note automatically. Whether they need a tax note of their own is a question for the accountant and a separate change.
