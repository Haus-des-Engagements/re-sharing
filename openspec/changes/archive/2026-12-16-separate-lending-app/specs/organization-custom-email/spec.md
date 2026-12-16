## MODIFIED Requirements

### Requirement: Resource filter narrows counted bookings to rooms and parking lots

The manager SHALL be able to select multiple resources. All resources SHALL be offered, grouped by type. When resources are selected, only confirmed bookings on those resources count towards `booking_count` and `total_amount`. When no resource is selected, bookings on all resources count. Equipment loans SHALL never count. IDs that belong to no resource SHALL be ignored server-side.

#### Scenario: Resource options

- **WHEN** the manager opens the page and a room, a parking lot and a lending item exist
- **THEN** the resource select lists the room and the parking lot and does not list the item

#### Scenario: Selected resource narrows the count

- **WHEN** an organization has two confirmed bookings on room A and one on room B and the manager selects room A
- **THEN** `booking_count` is 2 and `total_amount` is the sum of the two room A bookings

#### Scenario: Multiple selected resources are combined

- **WHEN** the manager selects room A and parking lot P and the organization has confirmed bookings on A, P and room B
- **THEN** bookings on A and P count and the booking on B does not

#### Scenario: No selection counts all resources

- **WHEN** no resource is selected
- **THEN** bookings on every resource count

#### Scenario: Loans do not count

- **WHEN** an organization has a confirmed equipment loan and one confirmed room booking and no resource is selected
- **THEN** `booking_count` is 1 and `total_amount` is the amount of the room booking

#### Scenario: Unknown ID is ignored

- **WHEN** a request contains an ID that belongs to no resource in the resource filter and no other resource
- **THEN** the ID is dropped and no bookings count for any organization

#### Scenario: Resource filter combines with date range

- **WHEN** room A is selected and `from_date`/`to_date` are set
- **THEN** only confirmed bookings on room A starting within the range count
