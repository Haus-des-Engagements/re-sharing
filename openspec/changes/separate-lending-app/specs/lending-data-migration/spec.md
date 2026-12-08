## ADDED Requirements

### Requirement: Report before the conversion

A read-only command SHALL report the existing lending data before it is converted: the number of booking groups, item bookings and lendable resources, and every case the conversion cannot map without a decision: lendable resources with several different daily rates, item bookings with messages, with an invoice number or with an invoice address, bookings marked as item booking on a resource that is not lendable and the reverse, booking series on lendable resources, and booking groups whose bookings differ in timespan or organization. It SHALL change nothing.

#### Scenario: Clean data

- **WHEN** the command runs on data without such cases
- **THEN** it prints the three counts and that nothing needs a decision

#### Scenario: Message on an item booking

- **WHEN** an item booking has a message
- **THEN** the command prints the booking, the author, the time and the text of the message

#### Scenario: Nothing changed

- **WHEN** the command has run
- **THEN** no row of the database has changed

### Requirement: Lendable resources become items

Every resource of type lendable item SHALL become an item with the same uuid, name, slug and description, its stock (0 if empty) and the managers-only mark if it was private. Its images SHALL become item images pointing to the same files. The daily price SHALL be the daily rate of the resource's compensation that has a daily rate and no organization groups, the first by name if there are several; otherwise that of the first compensation with a daily rate; otherwise empty.

#### Scenario: Item with stock, image and price

- **WHEN** a lendable resource with a stock of 5, one image and a compensation of 4 € per day is converted
- **THEN** an item with the same name and slug, a stock of 5, the image and a daily price of 4 € exists

#### Scenario: Several daily rates

- **WHEN** a lendable resource has a compensation of 3 € per day for one organization group and one of 5 € per day for everyone
- **THEN** the item's daily price is 5 €

#### Scenario: Private resource

- **WHEN** a private lendable resource is converted
- **THEN** the item is marked as managers only

### Requirement: Booking groups become loans

Every booking group SHALL become a loan with the same uuid, slug, organization, user, status, creation and update time, and a period from the earliest start to the latest end of its bookings. Every item booking SHALL become a line with the item, quantity, amount (0 if empty), the daily rate of its compensation, and its creation and update time; a cancelled or unavailable booking SHALL become a cancelled line. The invoice numbers of the bookings of a group SHALL be kept on the loan. An item booking without a group SHALL become a loan of its own. An item booking SHALL be recognised by its mark or by the type of its resource.

#### Scenario: Group with two bookings

- **WHEN** a confirmed booking group with a booking of 2 projectors for 30 € and a cancelled booking of 1 screen for 10 € is converted
- **THEN** a confirmed loan with the group's slug exists with an active line of 2 projectors for 30 € and a cancelled line of 1 screen
- **AND** the loan's total is 30 €

#### Scenario: Period

- **WHEN** the bookings of a group run from Monday 10:00 to Wednesday 16:00
- **THEN** the loan is picked up from Monday 10:00 and returned until Wednesday 16:00

#### Scenario: Invoice number

- **WHEN** an item booking of a group has an invoice number
- **THEN** the loan has that invoice number

#### Scenario: Booking without group

- **WHEN** an item booking belongs to no group
- **THEN** a loan with one line exists for it

#### Scenario: Unmarked booking on a lendable resource

- **WHEN** a booking on a lendable resource is not marked as item booking
- **THEN** it is converted like an item booking

### Requirement: Lending configuration is converted

Every lending time slot SHALL be copied. Every restriction attached to at least one lendable resource SHALL become a closure with its date range, weekdays, message and active mark. The organization groups that the code named as eligible, where they exist, SHALL be marked as eligible for lending; all other groups SHALL stay unmarked.

#### Scenario: Time slots

- **WHEN** a pickup slot for Monday from 10:00 to 12:00 exists
- **THEN** the same slot exists in lending

#### Scenario: Restriction for items and rooms

- **WHEN** a restriction is attached to a lendable resource and to a room
- **THEN** a closure exists with its dates, weekdays and message
- **AND** the restriction still applies to the room

#### Scenario: Eligible groups

- **WHEN** the organization groups with the ids named in the code exist
- **THEN** organizations of these groups can borrow after the conversion and organizations of other groups cannot

### Requirement: The conversion is verified and repeatable

After converting, the number of lines SHALL equal the number of item bookings and the sum of the line amounts the sum of the item bookings' amounts; otherwise the conversion SHALL fail and change nothing. Running the conversion again SHALL create no duplicates and SHALL convert what was added since.

#### Scenario: Second run

- **WHEN** the conversion runs a second time on unchanged data
- **THEN** the number of items, loans, lines, slots, closures and eligible groups is unchanged

#### Scenario: Booking group added after the first run

- **WHEN** a booking group is created after the first run and the conversion runs again
- **THEN** a loan exists for it and the earlier loans are unchanged

#### Scenario: Sums differ

- **WHEN** the sum of the line amounts differs from the sum of the item bookings' amounts
- **THEN** the conversion fails and no converted row is kept

### Requirement: Old lending data is removed only when converted

The cleanup SHALL first convert what is not converted yet and SHALL stop without deleting anything if an item booking has no line. It SHALL then delete the item bookings, the booking groups, the lendable resources with their images, and the old time slots; detach lendable resources from restrictions and delete restrictions left without a resource; and delete compensations that have a daily rate, no hourly rate and are used by no booking, series or resource any more. Bookings of rooms and parking lots, their resources and all other compensations and restrictions SHALL be unchanged.

#### Scenario: Unconverted item booking

- **WHEN** an item booking without a line exists and cannot be converted
- **THEN** the cleanup stops and deletes nothing

#### Scenario: Room data untouched

- **WHEN** the cleanup has run
- **THEN** every booking of a room or parking lot exists with its fields unchanged

#### Scenario: Item-only compensation

- **WHEN** a compensation with only a daily rate was linked to lendable resources only
- **THEN** it is deleted

#### Scenario: Compensation still in use

- **WHEN** a compensation with a daily rate is used by a room booking
- **THEN** it is kept

#### Scenario: Restriction of items only

- **WHEN** a restriction was attached to lendable resources only
- **THEN** it is deleted and its closure remains

### Requirement: Old lending links redirect

The old addresses of the borrow page, the preview, a booking group's page, the manager's list and the manager's page of a booking group SHALL redirect permanently to the corresponding lending page. A loan SHALL be reachable under the slug of its booking group.

#### Scenario: Link to a booking group

- **WHEN** a user opens the old address of a booking group
- **THEN** they are redirected to the page of the loan with the same slug

#### Scenario: Old borrow page

- **WHEN** a user opens the old address of the borrow page
- **THEN** they are redirected to the borrow page of lending
