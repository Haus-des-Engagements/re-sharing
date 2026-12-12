## ADDED Requirements

### Requirement: Pausing lending

Lending SHALL be paused while at least one pause is active. A pause SHALL consist of a message and a switch that says whether it is active, both maintained in the admin. While lending is paused, the borrow page SHALL show the message of every active pause above the items, SHALL still list the items with their stock, and SHALL offer no way to continue to the preview. A request to borrow, the preview and the confirmation SHALL be refused with the message of the pause, for managers too, and no loan SHALL be created. Existing loans SHALL stay unchanged and SHALL still be shown, cancelled and confirmed.

#### Scenario: Borrow page while paused

- **WHEN** a pause with the message "Back in January" is active and a visitor opens the borrow page
- **THEN** the message is shown above the items
- **AND** the items are listed with their stock
- **AND** the quantities and the button to continue are disabled

#### Scenario: Request while paused

- **WHEN** a user submits a request to borrow while a pause is active
- **THEN** the request is refused with the message of the pause and no loan is created

#### Scenario: Pause starts during the preview

- **WHEN** a pause becomes active after a user opened the preview and the user confirms it
- **THEN** the confirmation is refused with the message of the pause and no loan is created

#### Scenario: Manager while paused

- **WHEN** a manager requests a loan while a pause is active
- **THEN** the request is refused

#### Scenario: Pause that is not active

- **WHEN** the only pause is not active
- **THEN** the borrow page shows no message and requests are accepted

#### Scenario: Existing loan while paused

- **WHEN** a user cancels a confirmed loan before its period starts while a pause is active
- **THEN** the loan is cancelled
