---
name: dotnet-observability
description: Use when adding logging, tracing, metrics or health checks to .NET services - Serilog structured logs, OpenTelemetry traces/metrics/logs export, correlation ids, health checks. For Grafana/Loki setup also see observability-logging-grafana.
---

# .NET observability

## Logging (Serilog)
- `builder.Host.UseSerilog((ctx, cfg) => cfg.ReadFrom.Configuration(ctx.Configuration).Enrich.FromLogContext().WriteTo.Console(new RenderedCompactJsonFormatter()))`.
- Message templates with named properties (`"Order {OrderId} created"`), never string interpolation. Levels: Information for business events, Warning for handled anomalies, Error with the exception.
- `app.UseSerilogRequestLogging()` with enrichment (user id hash, tenant, trace id). Never log secrets, tokens, passwords, full card numbers or personal data; mask or hash.

## OpenTelemetry
- `AddOpenTelemetry().WithTracing(t => t.AddAspNetCoreInstrumentation().AddHttpClientInstrumentation().AddEntityFrameworkCoreInstrumentation().AddOtlpExporter()).WithMetrics(m => m.AddAspNetCoreInstrumentation().AddRuntimeInstrumentation().AddOtlpExporter())`.
- Configure with standard env vars: `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_RESOURCE_ATTRIBUTES=deployment.environment=prod`.
- Custom spans with `ActivitySource` for important use cases; custom metrics with `Meter` (counters for business events, histograms for durations).

## Health checks
- `/health/live` (process up) and `/health/ready` (database, dependencies) via `AddHealthChecks().AddDbContextCheck<T>()`; ready excludes slow optional dependencies.

## Correlation
- Propagate W3C `traceparent`; return `traceId` in ProblemDetails; include it in logs so a support ticket can be traced end to end.
