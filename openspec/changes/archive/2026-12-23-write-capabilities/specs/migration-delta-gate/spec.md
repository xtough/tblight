# Spec Delta

## MODIFIED Requirements

### Requirement: Delta report classifies findings into four categories
The delta report SHALL classify all differences between candidate and accepted database
into exactly four named categories: new records, deleted records, modified records, and
date anomalies. Modified-record detection SHALL cover all user tables with identifiable
primary keys regardless of table row count.

#### Scenario: New records reported per table
- **WHEN** a table contains rows in the candidate that are absent from the accepted database
- **THEN** those rows SHALL appear under "New records" in the delta report, grouped by table

#### Scenario: Deleted records reported per table
- **WHEN** a table contains rows in the accepted database that are absent from the candidate
- **THEN** those rows SHALL appear under "Deleted records" in the delta report, grouped by table

#### Scenario: Modified records reported per table
- **WHEN** a row with the same primary key has different column values in candidate versus accepted
- **THEN** that row SHALL appear under "Modified records" in the delta report

#### Scenario: Modified records detected on large core tables
- **WHEN** a table exceeding 500 rows (such as `GIPFEL`, `WEGE`, `BEGEHUNGEN`, or `SEILSCHAFT`)
  contains a row with the same primary key whose column values differ between candidate and accepted
- **THEN** that row SHALL appear under "Modified records" in the delta report rather than being skipped

#### Scenario: Date anomalies reported for Begehungen
- **WHEN** a new Begehung in the candidate has a DATUM value earlier than the maximum
  DATUM of Begehungen already present in the accepted database
- **THEN** that Begehung SHALL appear under "Date anomalies" in the delta report

### Requirement: Promotion is gated on explicit user acknowledgment
When an accepted database exists, the system SHALL NOT promote the candidate without
first presenting the delta report and receiving an explicit confirmation or abort from
the user. When the delta contains any deleted (accepted-only) or modified records,
confirmation SHALL require the escalated Stop/Overwrite acknowledgment (`overwrite`)
instead of the standard `[y/N]` confirmation.

#### Scenario: User must respond before promotion proceeds
- **WHEN** the delta report has been displayed
- **THEN** the system SHALL pause and prompt the user to either confirm promotion or abort,
  and SHALL NOT proceed until a response is received

#### Scenario: User confirms promotion
- **WHEN** the delta contains no deleted or modified records and the user explicitly confirms
  after reviewing the delta report
- **THEN** `TB6.sqlite.candidate` replaces `TB6.sqlite` and the previous accepted file
  moves to `TB6.sqlite.previous`

#### Scenario: User confirms promotion despite deleted or modified records
- **WHEN** the delta contains deleted or modified records and the user explicitly enters
  `overwrite` after reviewing the conflict warning
- **THEN** `TB6.sqlite.candidate` replaces `TB6.sqlite` and the previous accepted file
  moves to `TB6.sqlite.previous`

#### Scenario: User aborts promotion
- **WHEN** the user explicitly aborts (or enters anything other than `overwrite` when
  deleted or modified records are present) after reviewing the delta report
- **THEN** `TB6.sqlite` SHALL remain unchanged and `TB6.sqlite.candidate` SHALL be
  retained at its current path for diagnosis or re-evaluation
