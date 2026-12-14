# ADR 0005: Per-game transactions and loader structure

- **Status:** Accepted
- **Decision:** Load each game in a single database transaction. Lookup helpers receive that transaction's connection and raise on failure; `load_games()` catches the error at the game boundary, rolls the game back, logs it, and moves on. Split the loader into small single-purpose helpers.
- **Amends:** [ADR 0004](0004-load-games-from-raw-snapshots.md) (error handling in reference helpers; the per-game transaction follow-up).

## Context

ADR 0004 had every helper check out its own pooled connection and swallow its own errors. Each upsert committed independently, so one game cost up to six commits and a game that failed late left its reference rows behind. `load_games()` had also grown to mix validation, date parsing, reference resolution and a long SQL statement, and the home and away team handling was copy-pasted.

## Decisions

- **One transaction per game.** `load_games()` opens one `db.pool.connection()` per game and passes it to the helpers. Leaving the `with` block commits; an exception rolls back. A failed game leaves no rows behind, including reference rows created while loading it.
- **Helpers raise instead of returning `None`.** `_get_conference_id`, `_get_team_id` and `_get_stadium_id` no longer catch errors. A failed SQL statement aborts the Postgres transaction, so continuing after a swallowed error would only produce "current transaction is aborted" failures on the next statement. Input validation still runs before any SQL.
- **One catch, one log line per failed game.** The existing `except Exception` in `load_games()` logs the CFBD game ID and traceback and skips the game. The per-helper "could not resolve X" warnings were removed; the traceback names the cause.
- **`_resolve_team(connection, game, side)`** replaces the duplicated home/away conference and team handling. The side is passed as `"home"` or `"away"` and used to build the CFBD keys. Order is unchanged: home team, away team, then stadium, which needs the home team ID.
- **`_parse_kickoff(start_date)`** holds the date rules (absent allowed, string required, timezone required) and has direct unit tests.
- **`_insert_game(connection, game, ...)`** holds the games SQL. Despite the name, the statement is still `ON CONFLICT (cfbd_id) DO UPDATE`, as ADR 0004 requires, so reruns refresh scores and kickoff times.
- Kickoff parsing runs before the connection is opened, so a bad date never checks out a connection.

## Considered and decided against

- **Return `None` from `_resolve_team` and keep the `continue` checks.** This was the smallest change and was done first, but it does not survive per-game transactions: the checks only make sense when helpers swallow errors, which they can no longer do.
- **Raise from the helpers but keep the individual warnings.** Replaced by the single traceback log; it would otherwise log every failure twice.
- **Share one connection but keep autocommit per statement.** Saves pool checkouts but keeps partial writes, so skipped games would still leave reference rows behind.
- **Build CFBD keys explicitly instead of from `side`.** More greppable, but repeats the home/away duplication this change removes.
- **Multithreading the load.** About 888 games, and most games upsert the same few teams, conferences and stadiums in different orders, so concurrent transactions would block or deadlock and force retries that skip good games. Measure a run over the real network first.
- **Skip-if-exists for teams, stadiums and games.** `ON CONFLICT DO NOTHING` returns no row, so it needs a fallback `SELECT`. It would also stop `teams.conference_id` and `stadiums.team_id` from being corrected, and games need updates to receive scores after they are played.
- **Caching conferences in memory.** Reasonable, since only a few dozen exist and they are looked up on every game, but deferred until a measured run shows it is needed. If added, resolve conferences on their own committed connection so a rolled-back game cannot leave a cached ID pointing at a missing row.
- **Moving the log file handler out of module import.** Deferred until the loader has a real entry point to configure logging from.

## Consequences and follow-up

- A failed game is fully rolled back and skipped; successful games commit once each.
- Failures remain non-fatal to the run, so a database outage or unreadable snapshot can still finish with exit code 0 after logging many errors. Add an end-of-run summary that counts raw, loaded and skipped games, checks the loaded IDs against the database, and exits non-zero on a mismatch or when nothing loaded.
- Pooled connection checkout has a default timeout, so an unreachable database could make each game wait before failing; confirm this during the network verification.
- The unit tests mock the connection, so rollback behavior is not yet verified against a real database.
