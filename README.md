# unbiased_rankings

An Unbiased CFB Ranking System that is transparent in how the rankings are calculated.

## Repository structure

- `apps/api/` — API service
- `apps/web/` — web application
- `pipeline/` — data ingestion and ranking pipeline
- `deploy/` — deployment configuration
- `docs/` — architecture, sprint plans, and project documentation

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- Sprints: [1](docs/sprints/sprint-01.md), [2](docs/sprints/sprint-02.md)
- [Pull request template](docs/PULL_REQUEST_TEMPLATE.md)

## Local PostgreSQL access

Use TablePlus's SSH connection settings for interactive database access. To reach the remote dev PostgreSQL from pipeline commands, start the SSH tunnel with `task db:tunnel` and stop it with Ctrl-C; set `DATABASE_URL` in `.env` to the tunnel address (`127.0.0.1:5433`). The temporary local Docker database uses port `5432`. Run `task db:clear` to truncate project tables and reset identity sequences. Run `task db:reset` to drop and recreate the local schema, then apply every migration in order. Both tasks refuse non-local database URLs and require typing a confirmation word. The game loader appends warnings and errors to `pipeline/load_games.log` and still writes them to the terminal; the log file is ignored by Git.
