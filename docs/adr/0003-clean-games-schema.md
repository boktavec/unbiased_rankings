# ADR 0003: Clean teams and games schema

- **Status:** Accepted
- **Decision:** Use normalized base tables with database-owned primary keys, retain nullable, unique CFBD IDs separately, and give teams, conferences, games, and stadiums random six-character lowercase hexadecimal public IDs for external references. Store game kickoff as a UTC timestamp. Keep current team conference membership directly on the team for now. Teams may have no home stadium; a stadium may be associated with at most one team.

## Context

The pipeline needs validated Postgres tables for FBS teams and games, loaded from the immutable raw CFBD season snapshots. This ADR will record the table design before the schema is created.

## Proposed starting model

Start with normalized base tables and add fields or entities as the product needs them. Rankings, records, and other derived results will be calculated and exposed through database views rather than stored as source facts in these tables.

- **teams:** database-owned primary key `id`; generated unique six-character reference `team_id`; nullable `cfbd_id`; `name`, `conference_id`, `division_id`
- **games:** database-owned primary key `id`; generated unique six-character reference `game_id`; nullable `cfbd_id`; `home_team_id` and `away_team_id` referencing `teams.team_id`, scores, `stadium_id` referencing `stadiums.stadium_id`, `kickoff_at`, `season`
- **stadiums:** database-owned primary key `id`; generated unique six-character reference `stadium_id`; nullable `cfbd_id`; `name`; nullable unique `team_id` referencing `teams.team_id`
- **conferences:** database-owned primary key `id`; generated unique six-character reference `conference_id`; unique `name`
- **divisions:** database-owned `id`, `name`

CFBD IDs are retained separately from database primary keys. Team references in games and stadiums use `teams.team_id`; stadium references use `stadiums.stadium_id`; team conference references use `conferences.conference_id`. The internal `id` columns remain primary keys. Team, conference, game, and stadium IDs are generated as random six-character lowercase hexadecimal values (for example, `9e820d`) and protected by unique and format constraints. The current conference is stored directly on the team; historical conference membership is out of scope for now. Divisions are independent named entities, not tied to conferences. `season` is the competition season year, independent of the calendar date. `stadiums.team_id` is the canonical optional link to the associated home team; it is nullable and unique so neutral or unowned venues are supported and a team is associated with at most one stadium. A team's stadium can be found by querying this link. Stadium CFBD IDs are stored separately from their database IDs for reliable matching during reloads. CFBD IDs are nullable for unmatched records and unique when present. `kickoff_at` is one timestamp stored in UTC (PostgreSQL `timestamptz`); presentation layers can convert it to local time.

## Decision and consequences

The schema separates internal database identity, the project's six-character team, conference, game, and stadium references, and source-system identity, so CFBD records can still be matched if source identifiers change. The short references are stable after creation and are used by game and stadium relationships. Nullable unique CFBD IDs support unmatched records while preventing duplicate source records. Independent divisions avoid assuming a conference hierarchy. The competition season year remains consistent for games played across calendar years. UTC timestamps provide a consistent instant for comparison and calculation; clients can render local time as needed. Storing current conference membership directly on teams is simpler but does not preserve historical conference affiliation. Nullable and unique stadium relationships allow teams without home venues and neutral or unowned venues. Rankings and records remain derived through views; the base schema can grow as requirements become clear.
