# Sprint 1 - One ranking, end to end, on the cluster

Budget: ~14h. Draft; review before creating GitHub issues.

**Demo at end:** a bare page on the `dev` namespace showing one season of FBS teams ranked by a single documented formula, with each rank linking to its games.

**Skills touched:** data engineering, secure coding (basics), Kubernetes (deploy by hand).

| # | Issue | Est | Done when |
|---|---|---|---|
| 1 | Repo skeleton: `apps/api`, `apps/web`, `pipeline/`, `deploy/`, `docs/`; README with links; LICENSE kept | 1h | Structure committed, README links to docs |
| 2 | Pick data source: evaluate CFBD (key, rate limits, terms), record choice in `docs/adr/0001-data-source.md` | 1h | ADR merged, API key stored outside Git |
| 3 | Ingest script (Python): fetch one season of FBS games, save raw JSON to local/MinIO path with timestamp | 2h | Re-runnable; raw files immutable |
| 4 | Postgres in its own LXC/VM outside the cluster (`dev` database, app role, LAN-only access) + schema for teams, games; load raw into clean tables with validation | 3h | Pods can reach the DB; row counts match raw; bad rows reported, not silently dropped |
| 5 | Ranking v1: choose simplest formula (e.g. points per game), write `docs/rankings/points-per-game.md`, compute into a table with `version` column | 2h | Formula doc + reproducible output |
| 6 | API (TypeScript): `GET /rankings/:method/:version?season=` and `GET /teams/:id/games` with input validation | 2h | Returns ranked teams plus game links; invalid input rejected |
| 7 | Bare web page rendering the ranking with drill-down to games | 1h | Page works against dev API |
| 8 | Dockerfiles + manual manifests; deploy to `dev` ns; GitHub Actions CI for lint and tests only | 2h | `kubectl get pods` healthy, CI green on PR |

Total: 14h.

## Notes / risks

- Resource limits on pods from the start (4-core host).
- Postgres lives outside the cluster; give it modest CPU/RAM (host has 4 cores) and open access only to the node subnet.
- Don't over-invest in the page; it only has to prove the slice.
- If #3-#4 overrun, cut #7 to a JSON-only demo.
