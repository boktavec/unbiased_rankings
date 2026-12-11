# ADR 0001: College Football Data source

- **Status:** Accepted
- **Decision:** Use CollegeFootballData (CFBD) for the initial data source.

## Context

The first release needs FBS game data for a single season. The initial evaluation noted that CFBD's free tier provides historical data and core endpoints, with a limit of 1,000 calls per month. Live data and higher-volume or GraphQL access require a higher tier; those capabilities are not needed for the initial build.

## Options considered

- **CFBD:** API and Python client library available; free tier covers the initial historical-data use case.
- **CFB Stats:** Has historical data, but no API was identified during evaluation.
- **SportsDataIO:** The site did not make a free tier clear during evaluation, and the setup looked less straightforward for this project.

## Decision and consequences

Use CFBD's REST API for the initial pipeline. An API key has been obtained. Supply it locally as `CFBD_API_KEY`; keep the actual value out of Git and use `.env.example` only as a placeholder. The free-tier call limit means pipeline runs should avoid unnecessary requests. Revisit the plan if live data, higher request volume, or GraphQL becomes necessary.

- API: <https://api.collegefootballdata.com>
- Getting started: <https://api.collegefootballdata.com/getting-started>
- Python client: <https://api.collegefootballdata.com/libraries/python>
