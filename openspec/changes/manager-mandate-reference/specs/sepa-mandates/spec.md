## MODIFIED Requirements

### Requirement: Mandate reference is generated

The system SHALL generate the mandate reference from a configured prefix and a running number across all mandates, padded to three digits, continuing after the highest number of the references in the database that consist of the prefix, a hyphen and digits. The reference SHALL be unique. A manager adding a paper mandate SHALL be able to enter its reference instead; left empty, the reference SHALL be generated. An entered reference SHALL have at most 35 characters out of letters without accents, digits, spaces and `+ ? / - : ( ) . , '`, SHALL be stored without surrounding spaces, SHALL be rejected when another mandate has it, compared without regard to case, and SHALL be printed on the prefilled mandate document. An entered reference SHALL never be replaced by a generated one: when it is taken before the mandate is saved, saving SHALL be refused. Members SHALL NOT be able to enter a reference. References entered through the admin for existing paper mandates SHALL be accepted when unique, and the generator SHALL never produce a reference that already exists.

#### Scenario: Numbering continues after existing mandates

- **WHEN** mandates `HDE-VM-007` and `HDE-VM-008` exist and a new mandate is created with prefix `HDE-VM`
- **THEN** its reference is `HDE-VM-009`

#### Scenario: First mandate reference

- **WHEN** no reference with prefix `HDE-VM` exists and a mandate is created
- **THEN** its reference is `HDE-VM-001`

#### Scenario: Other formats ignored

- **WHEN** only the reference `HDE-000042-1` exists and a mandate is created with prefix `HDE-VM`
- **THEN** its reference is `HDE-VM-001`

#### Scenario: Duplicate reference entered in the admin

- **WHEN** staff enter a reference that already exists on another mandate
- **THEN** the form is rejected

#### Scenario: Manager enters the reference of an existing mandate

- **WHEN** a manager within scope adds a paper mandate with the reference `OLD-0042`
- **THEN** the mandate is saved with the reference `OLD-0042`
- **AND** the prefilled mandate downloaded from the form shows `OLD-0042`

#### Scenario: Manager leaves the reference empty

- **WHEN** a manager within scope adds a paper mandate without a reference
- **THEN** its reference is generated

#### Scenario: Entered reference already exists

- **WHEN** a manager enters `old-0042` and a mandate `OLD-0042` exists
- **THEN** the form is rejected with a message at the reference and no mandate is saved

#### Scenario: Entered reference a SEPA file refuses

- **WHEN** a manager enters a reference with an underscore, an umlaut or more than 35 characters
- **THEN** the form is rejected with a message at the reference

#### Scenario: Numbering after an entered reference

- **WHEN** a manager enters the reference `HDE-VM-050` and a mandate is created afterwards without an entered reference
- **THEN** its reference is `HDE-VM-051`

#### Scenario: Member posts a reference

- **WHEN** a member adds a mandate and posts a reference with the bank data
- **THEN** the mandate gets a generated reference
