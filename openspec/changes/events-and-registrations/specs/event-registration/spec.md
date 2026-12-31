## ADDED Requirements

### Requirement: Registration with or without an account

Anybody SHALL be able to register, logged in or not, for a published or confirmed event with name and email address, before the registration deadline and while places are free. A course SHALL also require a postal address for the invoice.

#### Scenario: Register for a gathering

- **WHEN** a visitor without an account enters name and email address
- **THEN** a pending registration exists and an email with a confirmation link is sent

#### Scenario: Register with an account

- **WHEN** a logged-in user with a verified email address registers for an event
- **THEN** name and email address are prefilled, the registration is valid at once and belongs to the user, and the confirmation email is sent

#### Scenario: Account with an unverified address

- **WHEN** a logged-in user whose email address is not verified registers
- **THEN** the registration is pending until the link in the email is confirmed

#### Scenario: After the deadline

- **WHEN** the registration deadline has passed
- **THEN** the event page shows no form and says that registration is closed

### Requirement: Users see their registrations

The dashboard SHALL list the registrations a user made while logged in and SHALL link each to its page, which offers cancelling under the same rules as the personal link. A user SHALL not see registrations of others.

#### Scenario: Cancel from the dashboard

- **WHEN** a user opens a course registration from the dashboard and cancels it before the cancellation deadline
- **THEN** the registration is cancelled and the cancellation email is sent

#### Scenario: Earlier guest registration

- **WHEN** a person registered as a guest and later creates an account with the same address
- **THEN** the dashboard does not list that registration and its link keeps working

### Requirement: The email address of guests is confirmed

A guest's registration SHALL become valid when its link is opened and the button on that page is pressed. Opening the link alone SHALL change nothing. A pending registration SHALL hold its place for the configured number of hours.

#### Scenario: Mail scanner opens the link

- **WHEN** a program requests the confirmation or cancellation link with GET
- **THEN** the registration is unchanged

#### Scenario: Confirmed too late, places left

- **WHEN** a person confirms after the time has run out and a place is free
- **THEN** the registration is valid

#### Scenario: Confirmed too late, event full

- **WHEN** a person confirms after the time has run out and all places are taken
- **THEN** the person is on the waiting list and the page says so

### Requirement: Places are limited

Valid registrations and pending ones that still hold a place SHALL never exceed the maximum, also with simultaneous requests.

#### Scenario: Two people, one place

- **WHEN** two people register at the same moment for the last place
- **THEN** one registration is created and the other person is offered the waiting list

### Requirement: A full event has a waiting list

When no place is free, a visitor SHALL be able to join the waiting list with the same data as for a registration. The order SHALL be the time of confirmation. Waiting people SHALL be able to leave the list by themselves, SHALL receive no invoice, and SHALL be informed when the event is cancelled.

#### Scenario: Join the list

- **WHEN** a visitor registers for a full event and confirms the email address
- **THEN** the person is waiting, takes no place, and sees the position on the list

### Requirement: Waiting people move up

When a place becomes free in a gathering, or in a course more than the configured number of days before its cancellation deadline, the first waiting person SHALL be registered at once and informed. Later, a course SHALL register nobody without their consent, neither automatically nor by a manager: all waiting people SHALL be informed, and the first to accept SHALL get the place. The registration deadline SHALL end new entries on the list, not moving up.

#### Scenario: Cancellation in good time

- **WHEN** a participant cancels a full course three weeks before the cancellation deadline and two people are waiting
- **THEN** the first of them is registered and informed, and the second is now first on the list

#### Scenario: Cancellation close to the deadline

- **WHEN** a place in a course becomes free one day before the cancellation deadline and two people are waiting
- **THEN** both receive an email, nobody is registered automatically, and nobody owes the price without accepting

#### Scenario: Manager chooses a waiting person late

- **WHEN** a manager picks a waiting person for a free place after the cancellation deadline of a course
- **THEN** the person is offered the place and is registered only after accepting

#### Scenario: Place becomes free after the registration deadline

- **WHEN** a participant of a gathering cancels after the registration deadline and a person is waiting
- **THEN** that person is registered and informed

#### Scenario: Two people accept the same place

- **WHEN** both waiting people accept the one free place
- **THEN** the first is registered and the second stays on the list and is told so

#### Scenario: New visitor while people wait

- **WHEN** a place becomes free three weeks before the deadline and a new visitor submits the form at the same moment
- **THEN** the first waiting person gets the place and the visitor is offered the waiting list

#### Scenario: Higher maximum

- **WHEN** a manager raises the maximum of a gathering by 2 and 3 people are waiting
- **THEN** the first 2 are registered and informed

### Requirement: One registration per person and event

An email address SHALL have at most one active registration per event, ignoring upper and lower case. The form SHALL not reveal whether an address is registered.

#### Scenario: Second attempt

- **WHEN** a registered person submits the form again
- **THEN** the same page as for a new registration appears, no second registration exists, and the existing link is sent again

### Requirement: The price is fixed at registration

A course registration SHALL store the price valid at that moment, reduced when the person declares to be entitled. The form SHALL ask for neither a reason nor a proof. A manager SHALL be able to correct the price category until an invoice exists, and the participant SHALL be informed.

#### Scenario: Price change

- **WHEN** a course costs 40 €, a person registers, and the price is raised to 50 €
- **THEN** that registration keeps 40 €

#### Scenario: Correction after the invoice

- **WHEN** a manager tries to change the price category of a registration with an invoice
- **THEN** the change is refused

### Requirement: Participants cancel by themselves

A participant SHALL be able to cancel by the personal link or, with an account, on the dashboard: a gathering until it starts, a course until its cancellation deadline, and longer while it is undecided or its sessions were changed. Afterwards only a manager SHALL cancel a course registration.

#### Scenario: Cancel in time

- **WHEN** a participant cancels a course before the deadline
- **THEN** a cancellation email is sent, no invoice is created, and the place goes to the waiting list or is free again

#### Scenario: Undecided after the deadline

- **WHEN** a participant opens the link of a course that is not decided although its cancellation deadline has passed
- **THEN** cancelling is free

#### Scenario: Cancel too late

- **WHEN** a participant opens the link of a confirmed course after its deadline
- **THEN** the page says that the price is due and shows how to reach the team

#### Scenario: Registering after the deadline

- **WHEN** a person opens the form of a course whose cancellation deadline has passed
- **THEN** the form says before submitting that cancelling is no longer free

### Requirement: Registering for a course is recognisable as an order

Directly before submitting, the form of a course SHALL show title, dates, price and the end of free cancellation, and link the terms. The button SHALL say that the registration costs money. The same SHALL hold for joining the waiting list, where the form SHALL say that a place can become binding automatically, and for accepting an offered place.

#### Scenario: Paid course

- **WHEN** a visitor opens the form of a course
- **THEN** the button says that the registration costs money and price and dates are shown directly above it

#### Scenario: Terms missing

- **WHEN** no address of the terms is configured and a manager publishes a course
- **THEN** the course stays a draft and the reason is shown

### Requirement: Participants are reminded

Every registered participant SHALL receive one reminder two days before the first session, unless the registration was made after that moment or the event is cancelled.

#### Scenario: Reminder

- **WHEN** the daily command runs two days before an event and runs again the next day
- **THEN** each registered participant has received exactly one reminder

### Requirement: The form is protected against abuse

The form SHALL contain a hidden trap field and SHALL limit attempts per IP address and per email address. The limits SHALL hold across all server processes. It SHALL not use a captcha.

#### Scenario: Trap field filled

- **WHEN** a request fills the hidden field
- **THEN** no registration is stored, no email is sent, and the usual page appears

### Requirement: Registrations can be imported

A command SHALL import registrations for an event from a CSV file as confirmed registrations without sending emails, and SHALL support a dry run.

#### Scenario: Import twice

- **WHEN** the same file is imported a second time
- **THEN** no registration is added and every row is reported as already present

### Requirement: Personal data is removed

The daily command SHALL empty the personal data of registrations when the configured number of days since the last session has passed, except where an invoice is not yet settled. The email log SHALL keep no content of emails about registrations, SHALL show them to managers of events only, and SHALL drop them after the same number of days. The audit log SHALL hold no personal data of participants. Registrations that were never confirmed SHALL be deleted seven days after they expired.

#### Scenario: Open invoice

- **WHEN** the time has passed and one of ten registrations has an unpaid invoice
- **THEN** nine registrations are anonymised and the tenth is unchanged

#### Scenario: Manager without permission reads the email log

- **WHEN** a manager without the permission for events opens the email log
- **THEN** no email about a registration is listed

#### Scenario: Never confirmed

- **WHEN** the command runs eight days after a registration expired without confirmation
- **THEN** the registration no longer exists
