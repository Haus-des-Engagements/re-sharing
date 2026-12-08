# 30. Lending app

Date: 2026-12-08

## Status

Accepted

Supersedes [22. Lendable Items Feature](0022-Lendable-Items.md)

## Context

ADR 0022 added material lending by extending the room models: an item is a resource of its own type, a borrowed item is a booking with a quantity, and a booking group ties the bookings of one loan together. The aim was to reuse permissions, restrictions, compensations, confirmation and emails.

In use, little of that was shared:

- A booking for an item fills the room fields with placeholders: a title copied from the item, one attendee, a fixed activity, an access code nobody sees, a compensation chosen by the code.
- What users and managers work with is the group, not the booking. Status, period, total, and soon invoice and comments belong to the group.
- Restrictions are read differently for items (dates only, for all items at once), prices come from a second rate on the compensation that rooms never use, and the organization groups that may borrow are ids in the code.
- Room code has to leave items out wherever it lists or counts bookings. It does so in eight places with two different markers, and misses others: the bookings list, the home statistics and the counts for custom emails treat borrowed items as room bookings.
- The planned parts of ADR 0022 that needed fields on the booking (pickup and return tracking, an invoice per group) were never built.

The next work on lending is invoices and editing of loans by managers. Both differ from their room counterparts: a loan gets one invoice of its own, and editing means adding and removing items and changing amounts, not moving a time slot or pricing against a quota. Other deployments of the platform should be able to run without lending.

## Decision

We will move lending into an app of its own, `lending`, with its own models, and remove it from the booking and resource models.

- **Own models.** An item has a stock and one daily price. A loan belongs to an organization and a user, has a status and a period, and has one line per borrowed item with quantity, the daily price as booked and the amount. Pickup and return slots and closure days are lending models too.
- **One direction of dependency.** Lending uses users, organizations, managers and shared utilities. It does not use bookings or resources, and no app uses lending, except the dashboards app, which composes the user dashboard. A test enforces this.
- **Shared plumbing, separate workflows.** Listing, confirming and cancelling exist once for bookings and once for loans. Permissions, organization groups, the audit log and later the accounting client are shared.
- **A switch, not an optional install.** A setting hides lending and makes its pages unreachable. The app stays installed; its migrations are part of the project.
- **Eligibility is data.** Whether its organizations may borrow is a setting of the organization group, next to the rooms the group may book. Without an eligible group, only managers can lend. This is the one lending field outside the app; it needs no import from lending.
- **One price for everyone.** The daily price is a field of the item. Compensations are for rooms and parking lots.
- **Invoices per loan.** A loan will be invoiced on its own and never bundled with room bookings. Invoicing is a later change; the loan carries an invoice number from the start.
- **Conversion in two steps.** Existing lending data is converted into the new models in one deployment and the old rows and fields are removed in a second one, after the result has been checked on production.

## Consequences

- Bookings and resources describe rooms and parking lots only. The overlap constraint, the invoice queries, the reminder commands and the statistics lose their special cases, and a new query on bookings cannot forget to leave items out.
- Loans disappear from places where they appeared by accident. The number of bookings on the home page drops, and users find their loans in a list of loans instead of the bookings list.
- Lending can grow its own lifecycle (invoice, edits, comments, pickup and return) without touching the central booking model.
- Some code exists twice: lists with filters, confirm and cancel actions, later invoice creation. We accept this; the two workflows already differ and are expected to diverge.
- A view over bookings and loans together, for example one statement per organization, now needs to read two models.
- A booking of a room cannot contain equipment. Linking a loan to a booking would let lending depend on bookings and is a new decision.
- The conversion is a one-time risk for existing data. It is preceded by a report on the data and checked by comparing counts and sums.
- Lending cannot be uninstalled, only switched off. Its tables exist in every deployment.
- Managers maintain items in lending and no longer in resource management.
