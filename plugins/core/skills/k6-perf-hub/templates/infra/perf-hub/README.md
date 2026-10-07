# Perf Hub — one k6 + Grafana server for all projects

```
 laptop / agent / CI ──k6 run──► https://PERF_DOMAIN/api/v1/write (basic auth)
                                        │  Caddy (TLS)
                                        ▼
                                  Prometheus (90d) ◄── Grafana (https://GRAFANA_DOMAIN)
                                                          └─ "k6 — All Projects" dashboard
                                                             filter by project / testid
```

k6 does the load generation wherever you run it. The VPS only stores and shows the results,
so a small VPS (2 vCPU / 4 GB, around €5–10/month) is enough.

## Install (Ubuntu VPS)
```bash
# 1. DNS: perf.example.com and grafana.example.com → VPS IP
# 2. Docker
curl -fsSL https://get.docker.com | sh
# 3. Firewall: only SSH + HTTP(S)
ufw allow OpenSSH && ufw allow 80,443/tcp && ufw enable
# 4. Deploy
git clone <this repo> && cd infra/perf-hub
cp .env.example .env && nano .env              # domains, Grafana password, k6 password hash
docker compose up -d
```
Open `https://grafana.example.com` → **Performance → k6 — All Projects**.

## Connect a project
In each project repo, `./scripts/init-repo.sh` asks for `PROJECT_NAME`, `K6_HUB_URL`, `GRAFANA_PERF_URL`.
Put the password in your shell or CI secrets only:
```bash
export K6_HUB_USER=k6 K6_HUB_PASSWORD='your-k6-password'
./scripts/k6-run.sh smoke          # quick check
./scripts/k6-run.sh load https://staging.example.com
```
Every run is labelled `project=<PROJECT_NAME>` and `testid=<project>-<script>-<branch>-<timestamp>`,
so all projects share one dashboard without mixing up their results.

## Let the AI read results
Point the **Grafana MCP** (`GRAFANA_URL=https://grafana.example.com`, service-account token with Viewer role)
at this Grafana. The agent can then query, for example, `k6_http_req_duration_p95{project="shop-api"}` and compare runs.

## Optional add-ons
- **Loki** for centralised application logs from all projects (add the `grafana/loki` service and a Loki datasource).
- **Grafana alerting**: alert when nightly p95 regresses more than 20% compared with the previous week.
- **Backups**: snapshot the `prom_data` and `grafana_data` volumes.
- **Distributed load** (very high RPS): run k6 on several VPS runners or use the k6 Operator on Kubernetes.
  All of them push to the same hub.
