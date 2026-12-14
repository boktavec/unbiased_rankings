# ADR 0004: Load normalized games from raw snapshots

- **Status:** Accepted; error handling in reference helpers and the per-game transaction follow-up are amended by [ADR 0005](0005-per-game-transactions-and-loader-structure.md)
- **Decision:** Load each immutable CFBD game snapshot into the normalized Postgres tables by resolving or creating reference rows before inserting each game. Process games independently: log failures with the source game ID, skip that game, and continue with the rest of the snapshot.

## Context

Raw CFBD snapshots are retained in object storage so clean relational data can be rebuilt. The database may start empty, so loading must be able to create reference records as it encounters them. A malformed row or database error for one game should not stop the rest of the season from loading, and skipped rows must be visible in logs.

## Decisions

- Read the most recently uploaded `games_*.json` object from S3, using the object's `LastModified` timestamp across paginated results. Require its JSON body to be an array of dictionaries; log retrieval or validation failures and return `None`, which aborts that snapshot load rather than skipping individual games.
- Resolve conferences by exact name, inserting them if missing; return the generated local `conference_id` and store it in each team's `conference_id`. A missing conference is valid for independent teams.
- Resolve teams by their CFBD ID, not by name. If no row exists, insert the CFBD ID, source team name, and local conference ID; return the generated local `team_id`. If it exists, update its conference membership and return its local `team_id` without changing its name.
- Resolve stadiums by their CFBD venue ID, not by name. Insert the CFBD ID and source stadium name, associating the home team's `team_id` only when `neutralSite` is `false`; neutral or missing flags do not infer an owner. If the venue already has an owner, a neutral game preserves it; a non-neutral game fills or updates it from the home team. Return the generated local `stadiums.stadium_id`.
- Use local IDs for relationships in the clean tables; keep CFBD IDs as source identifiers.
- Upsert games by CFBD game ID so rerunning a snapshot refreshes existing game facts instead of producing duplicate-key failures.
- Create or resolve other reference records before inserting a game that depends on them.
- Catch errors at the individual-game boundary, log the CFBD game ID and exception, skip that game, and continue processing the snapshot.
- A reference lookup helper may catch its own error, log it, and return `None`; the game loader must treat a missing required ID as a failed game and skip it.

## Consequences and follow-up

The loader can initialize an empty database and can be rerun without duplicating teams and stadiums identified by unique CFBD IDs. Valid games can load even when another row is malformed or fails validation. Logs provide the identifiers needed to investigate skipped data.

When implementing the per-game transaction, ensure a failure does not leave a partially inserted game. Decide whether reference rows created while processing a skipped game should also roll back; the current reference lookups obtain their own pooled connections. Conference membership is modeled as current-state only, so loading historical seasons can overwrite a team's current conference with its conference at game time; add season-based membership if historical accuracy becomes a requirement.
