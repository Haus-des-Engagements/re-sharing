# 35. No events in re-sharing

Date: 2026-12-28

## Status

Accepted

## Context

Courses and gatherings are managed in a website plugin that is cumbersome to edit and cannot create invoices in our accounting system. There are about 30 events a year, about 20 of them courses with 10 to 20 participants each, so 200 to 400 invoices.

The change `events-and-registrations` in `openspec/changes/` describes an events app for re-sharing: registration with and without an account, a waiting list, reduced prices, the decision whether a course takes place, and invoices after the free cancellation deadline.

## Decision

We reject the change and do not build event management into re-sharing.

- **It shares almost nothing with the platform.** Events belong to no organization, book no room and use no booking code. Many participants come once and need no account. Only the accounting client, the emails and the login of managers would be reused.
- **It is mostly a solved problem.** Registration, waiting lists, reminders and cancellations are what event tools do. Only invoices in our accounting system after the cancellation deadline are particular to us.
- **Effort and upkeep do not fit 30 events a year.** The change has more than 50 tasks. Afterwards we would have to maintain a public form with protection against spam, the personal data of guests, simultaneous registrations and the rules for contracts with consumers.

Instead:

1. We try an existing event tool with one gathering and one course. The specs of the rejected change are the list of requirements. The tool must be able to leave invoices to the accounting system.
2. 200 to 400 invoices a year are too many to create by hand. If the trial succeeds, re-sharing gets a small import that turns the list of participants of a course into invoices. That is a change of its own; it takes over the protection against duplicate invoices from design D6.

## Consequences

- Events stay in a second system, as today, with its own login and its own copy of participants' data. Its operator and data processing have to be checked.
- Participants do not see their registrations on the dashboard of re-sharing.
- Until a tool is chosen, the website plugin stays in use.
- The rejected change stays readable, corrected after its review, but must not be implemented.

We would reconsider if

- the trial fails on something we cannot do without, or
- events are to be connected with room bookings or organizations.
