# Sprint 2 - Platform foundations (GitOps, CI security, observability baseline)

Budget: ~14h. Draft; adjust after sprint 1 retro.

**Demo at end:** merging a PR builds, scans and publishes an image; Argo CD deploys it to `dev`; a Grafana dashboard shows API request rate/latency from OpenTelemetry metrics.

**Skills touched:** Kubernetes, GitOps/Argo CD, security engineering (CI scanning), observability.

| # | Issue | Est | Done when |
|---|---|---|---|
| 1 | Install Argo CD in cluster (private, Tailscale only); app-of-apps layout in `deploy/` | 3h | Argo CD UI reachable privately, syncs a sample app |
| 2 | Move `dev` manifests to Helm or Kustomize; Argo CD manages them from Git | 2h | Changing a manifest in Git rolls out without `kubectl` |
| 3 | CI: build image, push to registry (GHCR), update image tag in deploy manifest | 2h | PR merge produces a deployed new version |
| 4 | CI security: Semgrep, dependency + secret scanning, Trivy image scan, SBOM artifact | 2h | Failing severity threshold blocks merge |
| 5 | Secrets: SOPS (or External Secrets) for API key and DB creds; nothing secret in Git | 2h | Secrets decrypt in-cluster; repo scan clean |
| 6 | Observability baseline: OTel instrumentation in API, Prometheus + Grafana in `monitoring` ns, one RED dashboard | 3h | Dashboard shows rate/errors/duration for the API |

Total: 14h.

## Notes / risks

- Watch CPU: observability stack is hungry; set requests/limits and consider raising VM RAM.
- Loki/Tempo, SLOs and alerts are deferred to sprint 3.
- Write one-paragraph retro in `docs/sprints/retro-02.md` (what I learned, what I could explain in an interview).
