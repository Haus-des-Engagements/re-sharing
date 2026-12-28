## Why

Room prices rise on 2027-01-01. Pending and confirmed bookings must keep the price they were made at. Today they do only until somebody edits them: every edit, even of the title, recalculates the total from the current rate. The admin can also overwrite the amounts of all bookings of an older series, and nothing records who changed a rate and when.

## What Changes

- A booking stores its **agreed hourly rate**. Existing paid bookings get theirs from their stored total.
- Editing keeps the agreed rate while room, compensation and organization stay the same. A longer or shorter booking costs its new duration at the agreed rate. Changing any of the three applies the current rate.
- The edit form shows the agreed rate for the booking's own compensation, and still offers that compensation after it was deactivated.
- Dates added later to a series cost the current rate. This is already so for newer series and becomes so for those created before the free bookings limit. Dates that already exist keep their price.
- Changing the compensation or amount of an older series in the admin affects only dates added later.
- Changes to compensations are recorded in the audit log.

### Non-goals

- Scheduling a price change: a manager edits the rates on the day.
- Notifying customers about new prices.
- Changing the price of series dates that already exist.
- Fixing the homepage's "free bookings value": it stays an estimate at today's rates.
- Rates with cents.

## Capabilities

### New Capabilities

- `agreed-booking-prices`: which price a booking keeps when rates change, and the record of rate changes.

### Modified Capabilities

- `booking-free-bookings-pricing`: edits use the agreed rate; series created before the limit use the current rate for new dates.

## Impact

- **Code:** `bookings` (model, `services_pricing.py`, `services.py`, `services_booking_series.py`, admin) and `resources` (compensation selector, audit log registration).
- **Data:** one new field on `Booking` and a data migration. No stored total changes.
- **Unaffected:** reports and invoices, which read the stored total.
- **Rollout:** deploy before the rates are changed; otherwise edits made in between use the new price.
