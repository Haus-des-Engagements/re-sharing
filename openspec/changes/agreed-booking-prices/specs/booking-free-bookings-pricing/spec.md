## MODIFIED Requirements

### Requirement: Editing a booking re-checks it only when relevant

When an existing booking is edited and the organization, the compensation or the calendar year of the start date changes, the system SHALL re-price it with the pricing rules, excluding the booking itself from the used free bookings, against the year of the new start date. When none of these change, the system SHALL keep the booking's `uses_free_booking` value, SHALL NOT apply the quota rule in the bookability check, and SHALL NOT re-price it against the allowance. Whether a paid booking keeps its agreed hourly rate or gets the current one is defined in `agreed-booking-prices`, also when only the year changes.

#### Scenario: Edit within the same year stays free

- **WHEN** a free booking of an organization with 0 other remaining free bookings is edited from 2 to 4 hours and moved to another room within the same year
- **THEN** the booking stays free with `uses_free_booking` true

#### Scenario: Editing a booking created before the quota

- **WHEN** a 2027 booking with the consuming compensation and `uses_free_booking` false, created before the allowance was configured, gets a new title and the organization has 0 remaining free bookings in 2027
- **THEN** the edit is accepted, the booking stays free and `uses_free_booking` stays false

#### Scenario: Edit into an exhausted year

- **WHEN** a free 2027 booking is moved to a date in 2028 for which the organization has 0 remaining free bookings
- **THEN** the edit is rejected

#### Scenario: Paid booking switched to the consuming compensation

- **WHEN** a paid booking is edited to use the consuming compensation and the organization has 1 remaining free booking in that year
- **THEN** the booking becomes free with `uses_free_booking` true and the organization has 0 remaining free bookings

### Requirement: Series created before the quota keep today's pricing

A booking series SHALL have a boolean `is_quota_priced`, default false. Series created through the booking series creation flow after this change SHALL set it to true. Every path that generates occurrences (series creation, the nightly extension and the "Generate bookings" admin action) SHALL price occurrences with the pricing rules only for series with `is_quota_priced` true; for other series it SHALL use the series compensation at its current hourly rate for the duration of the occurrence, or no amount if the compensation has no rate, with `uses_free_booking` false. Occurrences that already exist SHALL keep their amounts.

#### Scenario: Existing series is not cut off by the quota

- **WHEN** a series created before this change uses the consuming compensation, has no fallback, and the organization has 0 remaining free bookings in the year of the next occurrence
- **THEN** the extension creates the occurrence with the series compensation and `uses_free_booking` false

#### Scenario: Admin action on an existing series

- **WHEN** the "Generate bookings" admin action runs for a series with `is_quota_priced` false that uses the consuming compensation, and the organization has 0 remaining free bookings
- **THEN** the occurrences are created with the series compensation, no amount and `uses_free_booking` false

#### Scenario: Admin action on a quota-priced series

- **WHEN** the "Generate bookings" admin action runs for a series with `is_quota_priced` true and the organization has 0 remaining free bookings in the year of a new occurrence
- **THEN** that occurrence is priced with the series fallback compensation

#### Scenario: New series is marked as quota-priced

- **WHEN** a series is created through the series creation flow
- **THEN** its `is_quota_priced` is true

#### Scenario: New date of an older paid series after a raise

- **WHEN** a series with `is_quota_priced` false was created at 20 €/h and the rate is 25 €/h when the nightly extension creates a 2 hour occurrence
- **THEN** that occurrence costs 50 € and earlier occurrences keep 40 €
