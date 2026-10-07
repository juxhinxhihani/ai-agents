---
name: "k6-perf-hub"
description: "Use to set up or use the shared self-hosted k6 performance hub (k6 → Prometheus → Grafana on a VPS), connect a project, write k6 smoke/load tests, run them and compare results."
---

# k6 Performance Hub (one VPS for all projects)

```
laptop / agent / CI ──k6 run──► https://PERF_DOMAIN/api/v1/write (basic auth, Caddy TLS)
                                      ▼
                                Prometheus (90d) ◄── Grafana https://GRAFANA_DOMAIN
                                                      └─ "k6 — All Projects" (filter project / testid)
```
k6 generates the load wherever it runs. The VPS only stores and shows results, so 2 vCPU / 4 GB is enough.

## A. Set up the hub (once, on an Ubuntu VPS)
1. Point DNS for `perf.<domain>` and `grafana.<domain>` at the VPS. Install Docker with `curl -fsSL https://get.docker.com | sh`. Firewall: `ufw allow OpenSSH && ufw allow 80,443/tcp && ufw enable`.
2. Create `infra/perf-hub/` with these files.

`docker-compose.yml`
```yaml
services:
  caddy:
    image: caddy:2
    restart: unless-stopped
    ports: ["80:80", "443:443"]
    environment: [PERF_DOMAIN=${PERF_DOMAIN}, GRAFANA_DOMAIN=${GRAFANA_DOMAIN}, K6_WRITE_USER=${K6_WRITE_USER}, K6_WRITE_HASH=${K6_WRITE_HASH}]
    volumes: [./Caddyfile:/etc/caddy/Caddyfile:ro, caddy_data:/data]
  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    command: [--config.file=/etc/prometheus/prometheus.yml, --storage.tsdb.path=/prometheus, "--storage.tsdb.retention.time=${RETENTION:-90d}", --web.enable-remote-write-receiver]
    volumes: [./prometheus.yml:/etc/prometheus/prometheus.yml:ro, prom_data:/prometheus]
  grafana:
    image: grafana/grafana:12.1.0
    restart: unless-stopped
    environment: [GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_ADMIN_PASSWORD}, GF_SERVER_ROOT_URL=https://${GRAFANA_DOMAIN}, GF_USERS_ALLOW_SIGN_UP=false]
    volumes: [./grafana/provisioning:/etc/grafana/provisioning:ro, ./grafana/dashboards:/var/lib/grafana/dashboards:ro, grafana_data:/var/lib/grafana]
volumes: { caddy_data: {}, prom_data: {}, grafana_data: {} }
```
`Caddyfile`
```
{$GRAFANA_DOMAIN} {
	reverse_proxy grafana:3000
}
{$PERF_DOMAIN} {
	@write path /api/v1/write
	handle @write {
		basic_auth {
			{$K6_WRITE_USER} {$K6_WRITE_HASH}
		}
		reverse_proxy prometheus:9090
	}
	handle {
		respond "not found" 404
	}
}
```
`prometheus.yml`: `global: {scrape_interval: 15s}` and `scrape_configs: [{job_name: prometheus, static_configs: [{targets: ["localhost:9090"]}]}]`

`grafana/provisioning/datasources/prometheus.yml`: a Prometheus datasource with `uid: prometheus`, `url: http://prometheus:9090` and `isDefault: true`.

`grafana/provisioning/dashboards/k6.yml`: a file provider, folder `Performance`, path `/var/lib/grafana/dashboards`.

`.env`:
- `PERF_DOMAIN`, `GRAFANA_DOMAIN`, `GRAFANA_ADMIN_PASSWORD`, `K6_WRITE_USER=k6`, `RETENTION=90d`
- `K6_WRITE_HASH`: generate with `docker run --rm caddy:2 caddy hash-password --plaintext '<pw>'`, and escape every `$` as `$$`.
3. Dashboard `grafana/dashboards/k6-all-projects.json` (uid `k6-all-projects`):
   - Variables: `project` = `label_values(k6_http_reqs_total, project)` and `testid` = `label_values(k6_http_reqs_total{project=~"$project"}, testid)`, both multi-select with "All".
   - Panels, all filtered by `{project=~"$project", testid=~"$testid"}`: p95/p99 latency `k6_http_req_duration_p95` / `_p99` (unit s), RPS `sum by (project,testid)(rate(k6_http_reqs_total[1m]))`, error rate `k6_http_req_failed_rate` (percentunit), VUs `sum by (project,testid)(k6_vus)`, checks `k6_checks_rate`.
4. Run `docker compose up -d`, open Grafana, then go to Performance → k6 — All Projects.
5. Optional:
   - Loki for central logs.
   - A Grafana alert when nightly p95 is more than 20% above last week.
   - Backups of the `prom_data` and `grafana_data` volumes.

## B. Connect a project
- Add `PROJECT_NAME`, `K6_HUB_URL` (https://perf.<domain>), `GRAFANA_PERF_URL` and `PERF_BASE_URL` to `.qualitykit.env`.
- Secrets `K6_HUB_USER` and `K6_HUB_PASSWORD` go only in the shell or CI secrets, never in the repo.
- Point the **Grafana MCP** (`GRAFANA_URL` + a Viewer service-account token) at the hub so the agent can read results.

## C. Write tests (`perf/k6/`)
- `lib/config.js` exports `BASE_URL` (from `__ENV.BASE_URL`) and thresholds `{ http_req_failed: ['rate<0.01'], http_req_duration: ['p(95)<500','p(99)<1500'], checks: ['rate>0.99'] }`.
- `smoke.js`: `vus: 2, duration: '15s'`. Hit each critical endpoint with `check()` and a `name` tag. This runs before commits when backend or API code changed.
- `load.js`: a `ramping-vus` scenario (2m→50, 5m hold, 2m→150, 1m→0) with think time. Run it nightly or before releases against **staging only, never production**.
- Every new endpoint goes into `smoke.js`. Hot paths also go into `load.js`.

## D. Run
Use `./scripts/k6-run.sh <smoke|load> [url]` if the repo has it. Otherwise:
```bash
TESTID="$PROJECT_NAME-smoke-$(git branch --show-current | tr / -)-$(date +%Y%m%d-%H%M%S)"
K6_NO_USAGE_REPORT=true \
K6_PROMETHEUS_RW_SERVER_URL="$K6_HUB_URL/api/v1/write" K6_PROMETHEUS_RW_USERNAME="$K6_HUB_USER" \
K6_PROMETHEUS_RW_PASSWORD="$K6_HUB_PASSWORD" K6_PROMETHEUS_RW_TREND_STATS="p(95),p(99),avg,max" \
k6 run -o experimental-prometheus-rw --tag project="$PROJECT_NAME" --tag testid="$TESTID" \
  --summary-export reports/latest/k6-smoke.json -e BASE_URL="$PERF_BASE_URL" perf/k6/smoke.js
```
- Always pass `--tag project` and `--tag testid` on the CLI. Global tags set in script `options` don't reach all metrics.
- If k6 is missing: `brew install k6` / `winget install k6`, or `docker run --rm -i --network host -v $PWD:/work -w /work grafana/k6 run ...`.
- CI: a nightly GitHub Actions job using `grafana/setup-k6-action@v1` that runs the load test, with `K6_HUB_*` from secrets, and uploads `reports/latest/` as an artifact.

## E. Compare and report
- Use the Grafana MCP to compare p95/p99, RPS and error rate with the previous run of the same script, e.g. `k6_http_req_duration_p95{project="X"}`.
- A p95 regression of more than 20%, or any breached threshold, is a 🔴 blocker unless it's justified in the change record.
- Record the results and the dashboard link in the change record: `$GRAFANA_PERF_URL/d/k6-all-projects?var-project=<p>&var-testid=<id>`.