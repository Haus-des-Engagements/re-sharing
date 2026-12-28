Each group starts with failing tests.

## 1. Agreed rate on the booking

- [x] 1.1 Test and add `Booking.hourly_rate`; set it with the total in `price_booking` and in the generation of older series
- [x] 1.2 Test and add the data migration: current rate where it gives the total, otherwise total by hours; no total changes

## 2. Editing

- [x] 2.1 Test and implement in `generate_booking`: agreed rate kept for title, date, duration and year; current rate for room, compensation and organization; unchanged duration keeps the stored total; free bookings rules unchanged
- [x] 2.2 Test and implement in the compensation selector: agreed rate shown, own deactivated compensation offered for the same room and organization only

## 3. Series

- [x] 3.1 Test and implement the current rate for new dates of older series, in the nightly extension and the admin action
- [x] 3.2 Test and stop the series admin from copying compensation and amount to existing bookings; replace the tests of the old behaviour

## 4. Audit log

- [x] 4.1 Test and register `Compensation` with auditlog, including rooms and organization groups

## 5. Wrap-up

- [x] 5.1 Add an ADR on agreed prices; update the German and French translations
- [x] 5.2 Run the full test suite with coverage; run pre-commit on all changed files and fix all errors

## 6. Rollout

- [ ] 6.1 Before deploying, list in production: older open-ended paid series, their amounts and whether their compensation is inactive; series whose fallback is inactive
- [ ] 6.2 Deploy and migrate before 2027-01-01
- [ ] 6.3 On 2027-01-01 a manager edits the rates of the existing compensations, instead of adding new ones, and gives series on deactivated compensations a current one
