# migration-write-conflict-detection Specification

## Purpose

Ensures that migrated SQLite databases enforce Firebird's relational integrity constraints
and that repeat migrations detect potential local-write loss in `TB6.sqlite` via pure
state comparison, requiring an explicit Stop or Overwrite decision before promotion.

## Requirements

### Requirement: Migrated SQLite database enforces relational integrity constraints
During Firebird-to-SQLite migration, the system SHALL emit SQLite `PRIMARY KEY`
constraints (using `INTEGER PRIMARY KEY` for single-column integer `ID` primary keys),
`FOREIGN KEY` constraints with `ON DELETE RESTRICT` semantics, and `NOT NULL` constraints
derived from Firebird schema metadata, and SHALL verify zero foreign key violations after
loading all tables.

#### Scenario: Primary key and foreign key constraints are present in migrated candidate
- **WHEN** a candidate SQLite database is produced from the Firebird source
- **THEN** core tables (`GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`, and lookup tables)
  SHALL declare their Firebird `PRIMARY KEY` and `FOREIGN KEY` constraints in SQLite DDL
  with no silent `ON DELETE CASCADE` rules

#### Scenario: Post-load foreign key integrity check passes
- **WHEN** all tables have been loaded into `TB6.sqlite.candidate`
- **THEN** the migration SHALL execute a SQLite foreign key check across the entire
  database and SHALL fail before promotion if any constraint violation is found

#### Scenario: No migration-specific tracking tables or triggers are added
- **WHEN** a candidate SQLite database is produced
- **THEN** the database SHALL contain only migrated Firebird user tables without extra
  local-write tracking tables or triggers, keeping the backend decoupled from migration

### Requirement: Potential local-write conflicts are detected from accepted-only or modified rows
When an accepted `TB6.sqlite` exists at promotion time, the system SHALL classify the
migration as having a potential local-write conflict whenever the delta between
`TB6.sqlite.candidate` and `TB6.sqlite` contains one or more accepted-only (`deleted`)
rows or one or more `modified` rows in any user table, including large core tables
(`GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`).

#### Scenario: Local insert absent from incoming Firebird candidate triggers conflict
- **WHEN** `TB6.sqlite` contains a row (such as a locally logged `BEGEHUNG`) whose primary
  key does not exist in `TB6.sqlite.candidate`
- **THEN** the delta report SHALL list it under deleted (accepted-only) records and the
  promotion gate SHALL classify the run as a potential local-write conflict

#### Scenario: Local edit or concurrent Firebird-SQLite ID collision triggers conflict
- **WHEN** `TB6.sqlite` and `TB6.sqlite.candidate` contain a row with the same primary key
  in a large core table (such as `BEGEHUNGEN` or `WEGE`) with differing column values
- **THEN** the delta report SHALL list it under modified records and the promotion gate
  SHALL classify the run as a potential local-write conflict

### Requirement: Conflict promotion requires explicit Stop or Overwrite choice
When a potential local-write conflict is detected, the system SHALL display a prominent
warning summarizing the at-risk records and SHALL present an explicit Stop/Overwrite
choice where only typing `overwrite` proceeds with promotion and any other input (including
empty input or `y`) aborts promotion.

#### Scenario: User stops or enters non-overwrite response on conflict
- **WHEN** a potential local-write conflict is detected and the user enters empty input,
  `stop`, `n`, or `y`
- **THEN** promotion SHALL abort, `TB6.sqlite` SHALL remain completely unchanged with all
  local writes intact, and `TB6.sqlite.candidate` SHALL be retained for inspection

#### Scenario: User explicitly chooses overwrite on conflict
- **WHEN** a potential local-write conflict is detected and the user explicitly types
  `overwrite` (case-insensitive)
- **THEN** `TB6.sqlite` SHALL be moved to `TB6.sqlite.previous` and `TB6.sqlite.candidate`
  SHALL be promoted to `TB6.sqlite`

### Requirement: Additive-only repeat migrations do not trigger conflict escalation
When a repeat migration produces neither accepted-only (`deleted`) rows nor `modified`
rows (only new records and/or date anomalies), the system SHALL NOT trigger the
local-write conflict warning and SHALL use the standard delta-gate acknowledgment prompt.

#### Scenario: Purely additive Firebird backup uses standard confirmation
- **WHEN** `TB6.sqlite.candidate` contains only new records relative to `TB6.sqlite` with
  zero deleted and zero modified rows
- **THEN** the system SHALL prompt with the standard `[y/N]` confirmation rather than the
  Stop/Overwrite conflict prompt
