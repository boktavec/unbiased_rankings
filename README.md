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

Use TablePlus's SSH connection settings for interactive database access. For local pipeline commands, start the SSH tunnel with `task db:tunnel` and stop it with Ctrl-C. Set `DATABASE_URL` in `.env` to the local tunnel address (`127.0.0.1:5433`).
