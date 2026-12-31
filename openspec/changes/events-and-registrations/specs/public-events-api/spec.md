## ADDED Requirements

### Requirement: Public events are available as JSON

`GET /api/v1/events/` SHALL return, without authentication and for every origin, all published, confirmed and cancelled events whose last session has not ended. With `period=past` it SHALL return past events that were not cancelled. Drafts SHALL never be returned.

#### Scenario: Upcoming events

- **WHEN** a draft, a published, a cancelled and a past event exist
- **THEN** the answer holds the published and the cancelled event, ordered by first session

#### Scenario: Past events

- **WHEN** the endpoint is called with `period=past`
- **THEN** the answer holds the past event only

### Requirement: The list can be narrowed by kind and category

The endpoint SHALL accept a kind and a category slug, alone, together and with `period`. Every event SHALL carry its category or none, and the answer SHALL list all categories with slug and name.

#### Scenario: Upcoming events of one category

- **WHEN** the endpoint is called with the slug of a category that has one upcoming and one past event
- **THEN** the answer holds the upcoming event only

#### Scenario: Unknown category

- **WHEN** the endpoint is called with a category that does not exist
- **THEN** the answer is an empty list with status 200

### Requirement: The API shows whether registration is possible

Every event SHALL carry a registration state (open, waiting list, closed or cancelled) and the address of its registration page.

#### Scenario: Full event

- **WHEN** all places of an event are taken
- **THEN** its state is waiting list

### Requirement: The API holds no personal or internal data

The answer SHALL contain no participant data, no number of registrations, and no link to an online meeting; it SHALL only say that an event is online.

#### Scenario: Online event

- **WHEN** an event has a link to an online meeting
- **THEN** the answer marks it as online and does not contain the link
