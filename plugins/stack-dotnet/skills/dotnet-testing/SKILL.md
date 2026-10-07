---
name: dotnet-testing
description: Use when writing or reviewing .NET tests - xUnit structure, naming, WebApplicationFactory integration tests, Testcontainers databases, mocking policy and coverage on changed code. Not for UI end-to-end tests (use Playwright skills).
---

# .NET testing

## Pyramid
- Domain: fast unit tests, no mocks needed. Application: use cases with fakes for ports. Api: integration tests with `WebApplicationFactory<Program>` and a real database in a container. A few end-to-end smoke tests.

## Conventions
- xUnit (v3 when available in the repo), one test class per unit, name `Method_State_ExpectedResult` (`Create_WithEmptyName_ReturnsValidationError`).
- Arrange / Act / Assert blocks; one behavior per test; assertions with clear messages (FluentAssertions/Shouldly or xUnit `Assert`).
- Deterministic: inject `TimeProvider`, no `Thread.Sleep`, no real network. Fixed random seeds.
- Mock only what you own (ports); do not mock EF Core `DbContext` or `HttpClient` internals; use Testcontainers and `HttpMessageHandler` fakes instead.

## Integration tests
```csharp
public sealed class ApiFactory : WebApplicationFactory<Program>, IAsyncLifetime
{
    private readonly MsSqlContainer _db = new MsSqlBuilder().Build();
    public async ValueTask InitializeAsync() => await _db.StartAsync();
    public new async ValueTask DisposeAsync() => await _db.DisposeAsync();
    protected override void ConfigureWebHost(IWebHostBuilder builder) =>
        builder.UseSetting("ConnectionStrings:Default", _db.GetConnectionString());
}
```
Apply migrations once, reset data between tests (Respawn), test auth by issuing test tokens rather than disabling authorization.

## Coverage and gate
- `dotnet test --collect:"XPlat Code Coverage"`; aim for 80% line coverage on changed files; never lower coverage on touched code.
- Every bug fix starts with a failing test. Every endpoint has at least one happy-path and one failure-path integration test.
