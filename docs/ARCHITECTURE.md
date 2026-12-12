# Architecture

Status: draft from planning session, 2026-12-09. Decisions here are starting points; change them via a short ADR in `docs/adr/` when reality disagrees.

## Goal

Transparent, reproducible FBS college football rankings. Fans browse many rankings (overall, offense, defense, scoring, ...). Every rank shows its formula and links to the games that produced it.

Secondary goal: the project is a vehicle for learning/demonstrating Kubernetes, secure coding, distributed systems, security engineering, observability, data engineering and AI agent building.

## Product principles

- **A. Show the math** - each ranking has a published formula; each rank links to its input games.
- **B. Versioned algorithms** - a formula change creates a new version; versions can be compared.
- **D. Open data** - public API and downloadable datasets so anyone can reproduce results.
- C (user-tunable weights) is deferred.

## Data

- Phase 1: game results and box scores (~134 teams, ~800 games/season).
- Later: play-by-play, betting lines, recruiting, portal, player stats. Model must allow adding these without rewrites.
- Source: CollegeFootballData.com (CFBD) API, to be confirmed in sprint 1. Others (e.g. ESPN) optional.

### Pipeline layers

| Layer | Store | Notes |
|---|---|---|
| Raw | S3-compatible object storage (SeaweedFS locally) | Immutable API responses, timestamped. Enables full reproducibility. |
| Clean | Postgres | Typed, validated tables. |
| Marts | Postgres via dbt | Ranking tables per algorithm version; dbt tests + lineage docs. |
| Orchestration | Dagster | Schedule, retry, backfill. |

A stream (Kafka/Redpanda/NATS) is added later when compute workers are split out.

## Application

- **Languages:** Python (data, ranking math, agents), TypeScript (API, frontend). Go is an optional later learning sprint (e.g. a small k8s operator/CLI).
- **Shape:** modular monolith first, then deliberate service extraction. Each extraction gets a short written "why this boundary" note (failure isolation, independent scaling, different runtime profile).
- Candidate boundaries: ingest, compute workers, read API, agent service.

## Platform

- Proxmox host `btl`: 4-core i5-7500T, 31 GB RAM. **CPU is the constraint**; set requests/limits deliberately. RAM can be raised.
- Kubernetes: 3 VMs (1 control plane, 2 workers). Namespaces `dev` and `prod`.
- Postgres: runs **outside the cluster** in its own LXC/VM on the Proxmox host (data on `nvme-guests`), like the other stateful services. Separate `dev` and `prod` databases with least-privilege roles per app; reachable from pods over the LAN only (host firewall + `pg_hba.conf` restricted to the node subnet). Credentials reach pods as Kubernetes secrets (see secrets sprint). Rationale: keeps stateful data independent of cluster rebuilds and frees cluster CPU/RAM.
- Backups: nightly encrypted dumps (`pg_dump`/pgBackRest from the Postgres host) to S3-compatible storage (MinIO) on the second machine over Tailscale, scoped credentials, periodic restore drills.
- Observability stack runs for this app: OpenTelemetry, Prometheus, Loki, Tempo, Grafana, with SLOs and alerts. Existing Prometheus in the `monitoring` LXC stays separate.

## Delivery

- GitHub Actions CI: build, test, scan, push image, update manifest.
- Argo CD (GitOps) pulls into the cluster. No CI credentials into the cluster.
- Environments: `dev` and `prod` namespaces.

## Exposure

- Cloudflare Tunnel + edge caching for public read paths (rankings pages/API).
- Admin, pipeline and agent endpoints private (Tailscale only).
- Target: 100,000s requests/day (~1-5 req/s average, spiky on game days). Validate with k6 load tests.

## Security (priority order)

1. CI scanning: SAST (Semgrep), dependency, secret, image scanning (Trivy), SBOM.
2. Secrets and identity: no secrets in Git (SOPS / External Secrets, maybe Vault), least-privilege service accounts.
3. Cluster hardening: NetworkPolicies, Pod Security Standards, Kyverno policies.
4. Threat model, DAST, rate limiting / abuse protection on the public API.
5. Supply chain: cosign signing, pinned base images, provenance.
6. AI security: prompt-injection testing, guardrails for agents.
7. Runtime detection (Falco).

## AI agents

- **Explain-this-rank agent:** answers "why is team X ranked Y" grounded in lineage data, with citations to games and formulas.
- **MCP server** over the rankings API (rankings, team comparison, lineage as tools).
- LLM access through a thin provider interface: local llama.cpp (OpenAI-compatible, on the GPU machine, reachable from the cluster) and a hosted fallback. Models TBD in the agent sprint; compare on tool-calling quality with evals.
- Later: ingest/data-quality agent; methodology research agent.

## Cadence

Two-week sprints, ~14 hours each (~1 hr/day), taken one at a time. Work is layered so each sprint ends with something demoable. Not everything needs to finish.

## Open questions

- Ranking formulas (start with 1-2 well-known methods; document in `docs/rankings/`).
- Frontend framework and design.
- Local model selection.
- GitHub Project fields/labels conventions.
