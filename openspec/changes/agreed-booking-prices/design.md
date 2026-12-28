## Context

`Booking.total_amount` is stored when a booking is made, and reports, invoices and the customer's pages read it. `Compensation.hourly_rate` is live. `generate_booking` recalculates the total from the live rate on every edit. Confirming does not recalculate.

Series dates are generated up to 730 days ahead, and a nightly job adds one day at a time.

## Decisions

### D1: Store the rate on the booking

`Booking.hourly_rate`, decimal with four places, empty for bookings without a rate. `price_booking` and the generation of older series set it together with the total.

Alternatives:
- *Derive it from total and duration on each edit.* No field, but totals are rounded to cents, so the error grows when a short booking is extended.
- *A new compensation per price, deactivating the old one.* Works without a field, but drops series dates that use the old one as fallback, and leaves older series on the old price.

### D2: When the agreed rate is kept

| Edit | Rate |
|---|---|
| Title, attendees, description, invoice address | agreed |
| Date, time, duration, also into another year | agreed |
| Room, compensation or organization | current |

If the duration does not change either, the stored total is kept as it is, including one corrected by hand. The free bookings rules are checked first and are unchanged.

### D3: Backfill

For each booking with a total: the compensation's current rate if it gives the stored total, otherwise total divided by hours. Bookings without a total or with no duration stay empty. An edit of a paid booking without an agreed rate uses the current rate.

### D4: Older series

New dates of series with `is_quota_priced` false cost duration times the current rate of the series' compensation, not `total_amount_per_booking`. A compensation without a rate still gives no amount. An amount agreed by hand on such a series no longer applies to new dates; check for these before deploying.

A series on a deactivated compensation keeps that compensation's rate until a manager gives it another one. The admin therefore must not copy compensation and amount to existing bookings any more.

### D5: Audit log

`Compensation` is registered with auditlog, including its rooms and organization groups. History starts with the deployment.

## Risks

- **A new booking previewed before and saved after the change costs the new price.** Accepted; it exists today and is a matter of minutes.
- **Existing series dates keep the old price.** They reach up to 730 days ahead, so an open-ended series pays the new price only from about the end of 2028. Decided on 2026-12-28 to accept this for now; re-pricing them would be a separate, announced change.
