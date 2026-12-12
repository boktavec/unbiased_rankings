# ADR 0003: Clean teams and games schema

- **Status:** Accepted
- **Decision:** Use normalized base tables with database-owned IDs and retain nullable, unique CFBD IDs separately. Store game kickoff as a UTC timestamp. Keep current team conference membership directly on the team for now. Teams may have no home stadium; a stadium may be associated with at most one team.

## Context

The pipeline needs validated Postgres tables for FBS teams and games, loaded from the immutable raw CFBD season snapshots. This ADR will record the table design before the schema is created.

## Proposed starting model

Start with normalized base tables and add fields or entities as the product needs them. Rankings, records, and other derived results will be calculated and exposed through database views rather than stored as source facts in these tables.

- **teams:** database-owned `id`, `cfbd_id`, `name`, `conference_id`, `division_id`, `stadium_id`
- **games:** database-owned `id`, `cfbd_id`, `home_team_id`, `away_team_id`, `home_team_score`, `away_team_score`, `stadium_id`, `kickoff_at`, `season`
- **stadiums:** database-owned `id`, `name`, nullable `team_id`
- **conferences:** database-owned `id`, `name`
- **divisions:** database-owned `id`, `name`

CFBD IDs are retained separately from database primary keys. The current conference is stored directly on the team; historical conference membership is out of scope for now. Divisions are independent named entities, not tied to conferences. `season` is the competition season year, independent of the calendar date. `teams.stadium_id` identifies the team's home stadium and may be null. `stadiums.team_id` identifies a school associated with/owning that stadium; it is nullable and unique so neutral or unowned venues are supported and a team is associated with at most one stadium. CFBD IDs are nullable for unmatched records and unique when present. `kickoff_at` is one timestamp stored in UTC (PostgreSQL `timestamptz`); presentation layers can convert it to local time.

## Decision and consequences

The schema separates internal database identity from source-system identity, so internal keys remain stable if source identifiers change while CFBD records can still be matched. Nullable unique CFBD IDs support unmatched records while preventing duplicate source records. Independent divisions avoid assuming a conference hierarchy. The competition season year remains consistent for games played across calendar years. UTC timestamps provide a consistent instant for comparison and calculation; clients can render local time as needed. Storing current conference membership directly on teams is simpler but does not preserve historical conference affiliation. Nullable and unique stadium relationships allow teams without home venues and neutral or unowned venues. Rankings and records remain derived through views; the base schema can grow as requirements become clear.
