# 34. Agreed booking prices

Date: 2026-12-28

## Status

Accepted

## Context

A booking stores its total amount, and reports and invoices read that. The rate lives on the compensation and changes over time. Every edit of a booking, even of its title, recalculated the total from the current rate, so a price change reached bookings that were already requested or confirmed. Saving an older series in the admin overwrote the prices of all its bookings, including past ones. Changes to rates were not recorded.

## Decision

**A booking stores the hourly rate it was made at**, in `Booking.hourly_rate`. An edit keeps it while organization, resource and compensation stay the same; a new duration is charged at that rate. Changing one of the three applies the current rate. The rules are in `bookings/services_pricing.py`.

**Dates added to a series cost the current rate**, whether or not the series is priced against the free bookings ([ADR 23](0023-Free-Bookings-Quota.md)). Dates that exist keep their price, also when the compensation of the series is changed in the admin.

**Compensations are in the audit log**, with their resources and organization groups.

We decided against a new compensation for every price. A deactivated compensation is no longer used as the fallback of a series, so dates beyond the free bookings would be dropped, and series on the old compensation would keep the old price.

## Consequences

- To change a price, edit the rate of the existing compensation. There is no schedule; it applies to everything booked from then on.
- Series are generated two years ahead, so an open-ended series reaches the new price only after about two years.
- A series on a deactivated compensation keeps that rate until it gets another compensation.
- `BookingSeries.total_amount_per_booking` no longer sets the price of new dates.
- The value of free bookings on the home page is still an estimate at current rates.
