# .NET standards (stack-dotnet)
- Target the current LTS (.NET 10). Nullable enabled, analyzers `latest-recommended`, warnings as errors for new projects; existing repos gate only changed files and new warnings.
- Layers: Api -> Application -> Domain; Infrastructure -> Application/Domain. Domain references nothing. Tests per layer.
- APIs: validate every input, return RFC 9457 ProblemDetails, paginate lists, version from day one, authorize with policies, document with OpenAPI.
- EF Core: AsNoTracking for reads, no lazy loading, projections over Include chains, migrations reviewed and reversible, one transaction per use case.
- Tests: xUnit, Testcontainers for real databases, naming `Method_State_Expected`, coverage on changed code.
- Logs: Serilog structured JSON + OpenTelemetry traces/metrics; never log secrets or PII.
