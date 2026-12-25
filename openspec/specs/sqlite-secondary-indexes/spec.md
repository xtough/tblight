# sqlite-secondary-indexes Specification

## Purpose

Ensures that Firebird-to-SQLite migration emits SQLite secondary indexes on foreign-key and hot query paths together with query-planner statistics so core read endpoints and foreign-key checks execute via index seeks without breaking validation or delta gates.

## Requirements

### Requirement: Migrated foreign-key columns are indexed
Every migrated table with a declared SQLite `FOREIGN KEY` constraint SHALL have a secondary index whose leading column matches each referencing foreign-key column, unless that column is already the sole column of the table's primary key.

#### Scenario: Core hierarchy and ascent foreign keys are indexed
- **WHEN** a candidate SQLite database is migrated from Firebird
- **THEN** referencing foreign-key columns including `REGIONEN(LAND_ID)`, `GEBIETE(REGION_ID)`, `GIPFELGRUPPEN(GEBIET_ID)`, `GIPFEL(GEBIET_ID)`, `GIPFEL(GRUPPE_ID)`, `WEGE(GIPFEL_ID)`, `WEGE(VAR_ZU)`, `BEGEHUNGEN(WEG_ID)`, and `SEILSCHAFT(BEGEHUNG_ID)` SHALL each be the leading column of a secondary index

#### Scenario: No redundant single-column index when covered by composite index
- **WHEN** a foreign-key column is already the leading column of a declared composite or covering index on the same table (such as `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)` or `VC(WEG_ID, C)`)
- **THEN** the migration SHALL NOT create an additional redundant single-column index on that same column

### Requirement: Hot query paths have targeted and covering indexes
When the corresponding tables and columns exist in the migrated SQLite database, the migration SHALL create secondary indexes on `WEGE(GRDX)` and `BEGEHUNGEN(DATUM)`, a covering index on `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)`, and covering indexes on `VC(WEG_ID, C)`, `VS(WEG_ID, S)`, `VA(WEG_ID, A)`, and `VN(WEG_ID, N)`.

#### Scenario: Grade and date filter columns are indexed
- **WHEN** a candidate SQLite database containing `WEGE` and `BEGEHUNGEN` is produced
- **THEN** secondary indexes SHALL exist on `WEGE(GRDX)` and `BEGEHUNGEN(DATUM)`

#### Scenario: Owner ascent filter uses covering index on SEILSCHAFT
- **WHEN** SQLite plans an owner ascent lookup filtering `SEILSCHAFT` by `PERSON_ID` and `VERSUCH` to select `BEGEHUNG_ID`
- **THEN** `EXPLAIN QUERY PLAN` SHALL use a covering index search on `SEILSCHAFT` rather than a full table scan

#### Scenario: Tag join subqueries use covering indexes
- **WHEN** SQLite plans a tag lookup on `VC`, `VS`, `VA`, or `VN` filtered by `WEG_ID`
- **THEN** `EXPLAIN QUERY PLAN` SHALL use a covering index search on the tag join table rather than a full table scan

#### Scenario: Missing optional table or column is skipped cleanly
- **WHEN** migration runs against a subset schema that omits one of the targeted tables or columns
- **THEN** the migration SHALL skip the inapplicable targeted index without failing

### Requirement: Query planner statistics are collected after migration
After loading all migrated tables and creating secondary indexes, the migration SHALL execute SQLite `ANALYZE` so query-planner statistics are stored in `sqlite_stat1` inside the candidate database.

#### Scenario: Candidate database contains populated planner statistics
- **WHEN** migration finishes writing a non-empty candidate SQLite database
- **THEN** `sqlite_stat1` SHALL exist in the candidate database and contain statistics entries for the migrated indexed tables

### Requirement: Secondary indexes preserve fidelity validation and delta-gate compatibility
Emitting secondary indexes and planner statistics SHALL NOT introduce extra user tables, views, triggers, or new uniqueness constraints beyond Firebird primary keys, and SHALL remain fully compatible with migration fidelity validation and SQLite delta comparison.

#### Scenario: Only migrated user tables and SQLite internal tables exist
- **WHEN** a candidate SQLite database with secondary indexes and `ANALYZE` statistics is inspected via `sqlite_master`
- **THEN** user tables (`name NOT LIKE 'sqlite_%'`) SHALL equal the migrated Firebird tables and zero triggers SHALL be present

#### Scenario: Delta comparison ignores secondary indexes and planner statistics
- **WHEN** an indexed candidate database with identical row data is compared against an unindexed accepted database
- **THEN** the delta report SHALL report zero new, deleted, or modified user records
