---
name: "observability-logging-grafana"
description: "Use when adding logging, metrics, tracing or alerts, or when debugging runtime and production issues: structured logs, OpenTelemetry, Grafana LGTM (Loki/Prometheus/Tempo) and Sentry via MCP."
---

# Observability: Logging, Metrics, Tracing, Grafana

## Part 1: Instrumenting code (any new feature or critical path)

### Structured logging
- Logs are JSON, one event per line, with these fields: `timestamp`, `level`, `service`, `env`, `version`, `trace_id`, `span_id`, `message`, plus context fields such as `user_id_hash` and `order_id`.
- Libraries:
  - Node: **pino**
  - Python: **structlog** (or the stdlib JSON formatter)
  - .NET: **Serilog** (or `ILogger` with a JSON console formatter)
  - Go: **slog** / **zap**
  - Java: Logback + logstash-encoder
- Levels: `error` (needs action), `warn` (unexpected but handled), `info` (business events), `debug` (off in production).
- **Never log** secrets, tokens, passwords, full card or ID numbers, or raw PII. Mask or hash them. Never log whole request bodies.
- Log at boundaries: incoming request (method, route template, status, duration), outgoing calls, background jobs, and business events (order placed, payment failed).
- Errors are logged once, at the boundary, with the stack trace and context. Don't log and rethrow at every layer.

### Metrics and traces: OpenTelemetry
- Use the OpenTelemetry SDK with auto-instrumentation for HTTP, DB and queues. Export OTLP to an OTel Collector or Grafana Alloy, which forwards to Prometheus/Mimir (metrics), Tempo (traces) and Loki (logs).
- Propagate W3C `traceparent` across services. Inject `trace_id` into every log line.
- Use **RED** metrics per endpoint (Rate, Errors, Duration histogram) and **USE** for resources (Utilization, Saturation, Errors).
- Business KPIs as counters, e.g. `orders_created_total`.
- Label cardinality: use route templates (`/orders/{id}`), never raw IDs or URLs.
- Define an **SLO** for each critical journey (e.g. 99.5% of checkout requests under 800 ms over 30 days) and add burn-rate alerts.

### Dashboards and alerts
- Each service has a Grafana dashboard with the golden signals (latency p50/p95/p99, traffic, errors, saturation), plus logs and a trace-exemplar panel.
- Alerts must be actionable. Link each one to a runbook section in `docs/technical/runbook.md` with the meaning, a first query, and the fix.
- Errors and crashes go to **Sentry** too (release and environment tagged, source maps uploaded for the frontend).
- Record the new logs, metrics, dashboards and alerts in the change record section 5 (Observability).

## Part 2: Debugging runtime issues (evidence before guessing)
Work through this order and quote the evidence in the change record or incident notes.
1. **Sentry MCP**: find the issue, first and last seen, release, affected users, stack trace, breadcrumbs.
2. **Grafana MCP → Loki**: search the logs around that time, e.g.
   - `{service="api", env="prod"} | json | level="error"`
   - `{service="api"} |= "<trace_id>"`
   - `sum by (route) (count_over_time({service="api"} | json | status>=500 [5m]))`
3. **Grafana MCP → Prometheus**: check whether it's a spike or a trend, and whether it correlates with a deploy, e.g.
   - `sum(rate(http_server_request_duration_seconds_count{status=~"5.."}[5m])) by (route)`
   - `histogram_quantile(0.95, sum by (le, route) (rate(http_server_request_duration_seconds_bucket[5m])))`
4. **Grafana MCP → Tempo**: open the slow or failing trace and find the span that's slow or errors (DB, external API, lock).
5. Check recent deploys and config changes (GitHub MCP: last merged PRs and Actions runs).
6. Reproduce locally or in staging, write a failing test, fix it, and verify the metric recovers in Grafana.
7. For an incident, write a blameless postmortem: timeline, impact, root cause, what went well and badly, action items.

## Setup when missing
- Grafana MCP: `docker run --rm -i -e GRAFANA_URL -e GRAFANA_SERVICE_ACCOUNT_TOKEN mcp/grafana -t stdio`. Use a service-account token with the Viewer role (Editor only if the agent needs to create dashboards).
- Sentry MCP: `https://mcp.sentry.dev/mcp` (OAuth).
- Self-hosted stack: you can run Grafana, Loki, Prometheus/Mimir and Tempo, plus Alloy as the collector, on the same VPS as the k6 perf hub (see the **k6-perf-hub** skill). Use a separate Grafana folder per project and label everything with `service` and `env`.