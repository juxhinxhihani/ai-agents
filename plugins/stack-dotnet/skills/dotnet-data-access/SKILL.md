---
name: dotnet-data-access
description: Use when writing EF Core code, queries, migrations or transactions in .NET - DbContext design, AsNoTracking, N+1 avoidance, projections, concurrency, migration safety. Not for raw ADO.NET-only projects.
---

# EF Core data access

## DbContext
- One DbContext per bounded context, registered with `AddDbContextPool`. Configuration via `IEntityTypeConfiguration<T>` classes, not attributes in Domain.
- Explicit column types, lengths, precision for decimals, required/optional matching the domain, indexes declared in configuration.
- Optimistic concurrency with a row version (SQL Server `rowversion`) or `xmin` (PostgreSQL) on aggregates edited concurrently.

## Queries
- Reads: `AsNoTracking()` and project to DTOs with `Select` (fetch only needed columns). Avoid `Include` chains for read models.
- N+1: never query inside loops; load in batches (`Where(x => ids.Contains(x.Id))`) or use split queries (`AsSplitQuery`) for wide graphs. Turn on `ConfigureWarnings(w => w.Throw(RelationalEventId.MultipleCollectionIncludeWarning))` in development.
- Always order before paging; use keyset pagination for large tables.
- No lazy loading proxies. No `ToList()` before filtering. Use `AnyAsync` instead of `Count() > 0`.
- Raw SQL only through `FromSql`/`SqlQuery` with interpolated parameters (never string concatenation).

## Writes and transactions
- One `SaveChangesAsync` per use case; wrap multi-aggregate operations in `BeginTransactionAsync` or an outbox. Use execution strategies (`EnableRetryOnFailure`) with transactions correctly (`CreateExecutionStrategy().ExecuteAsync`).
- Bulk updates with `ExecuteUpdateAsync` / `ExecuteDeleteAsync`.

## Migrations
- Generated with `dotnet ef migrations add <Name>`, reviewed by a human, committed with the code. Check the generated SQL (`dotnet ef migrations script --idempotent`).
- Expand / migrate / contract for breaking changes: add nullable column, backfill, switch code, then drop in a later release. Never rename/drop in the same release that changes code.
- Production: apply with an idempotent script or a migration bundle in the deploy pipeline, not `Database.Migrate()` at app start in multi-instance deployments.

## Testing
Integration tests against the real engine with Testcontainers (`Testcontainers.MsSql` / `Testcontainers.PostgreSql`), migrations applied once per test run, data reset per test (Respawn).
