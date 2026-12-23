# logbook-owner Specification

## Purpose

Identifies the person whose climbing logbook the database represents, so ascent-based views can
tell the owner's own ascents apart from historical or third-party records.

## Requirements

### Requirement: Logbook owner is resolved from the database user record
The system SHALL treat the person linked to the database user record (`NUTZER`) as the logbook
owner. If more than one user record exists, it SHALL use the record with the lowest id. An
ascent SHALL count as the owner's ascent exactly when the owner is a member of its rope team.

#### Scenario: Single user record
- **WHEN** the database contains one user record linked to person "Christoph Pohl"
- **THEN** "Christoph Pohl" is the logbook owner

#### Scenario: Several user records
- **WHEN** the database contains user records with ids 1 and 2 linked to different persons
- **THEN** the person linked to user record 1 is the logbook owner

#### Scenario: Ascent without the owner in the rope team
- **WHEN** an ascent's rope team contains only other persons, or no persons at all
- **THEN** the ascent does not count as the owner's ascent

### Requirement: Owner attempts are not successful ascents
An owner ascent SHALL count as an attempt when the owner's own rope-team entry is marked as an
attempt (Versuch). Every other owner ascent SHALL count as a successful ascent. The attempt
marks of other rope-team members SHALL NOT affect this.

#### Scenario: Owner attempt
- **WHEN** the owner's rope-team entry of an ascent is marked as an attempt
- **THEN** the ascent is an owner attempt, not a successful owner ascent

#### Scenario: Partner attempt on a successful owner ascent
- **WHEN** the owner's entry is not marked as an attempt but a partner's entry is
- **THEN** the ascent is a successful owner ascent

### Requirement: Missing owner falls back to unscoped behavior
If the system cannot resolve a logbook owner, it SHALL treat every ascent as in scope. This
happens when the user record table is missing or empty, or when its person does not exist.

#### Scenario: Database without user record
- **WHEN** the database has no user record
- **THEN** statistics and ascent views include all ascents, including attempts, as they would without owner scoping

### Requirement: Owner is exposed through the API
The backend SHALL provide an endpoint that returns the logbook owner's person id and display name
(first name, last name, nickname). When no owner can be resolved, it SHALL return an empty owner
instead of an error.

#### Scenario: Owner endpoint with an owner
- **WHEN** a client requests the owner endpoint and the owner is person 83 "Christoph Pohl"
- **THEN** the response contains person id 83 and the name fields of that person

#### Scenario: Owner endpoint without an owner
- **WHEN** a client requests the owner endpoint and no owner can be resolved
- **THEN** the response has HTTP status 200 and an empty owner
