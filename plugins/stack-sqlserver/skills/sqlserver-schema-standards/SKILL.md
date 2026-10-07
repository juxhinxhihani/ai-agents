---
name: sqlserver-schema-standards
description: Use when designing or reviewing SQL Server tables, keys, types, constraints, naming, temporal tables or isolation settings. Not for PostgreSQL (stack-postgres) or query tuning (sqlserver-performance).
---

# SQL Server schema standards

## Naming
- Schemas per bounded context (`sales`, `billing`), never business tables in `dbo` for new work.
- Tables PascalCase singular (`sales.Order`), columns PascalCase (`CreatedAtUtc`), keys `PK_Order`, `FK_OrderLine_Order`, `IX_Order_CustomerId_CreatedAtUtc`, `UQ_Customer_Email`, `CK_Order_Total_NonNegative`, defaults `DF_Order_Status`.

## Keys and types
- Primary key on every table. Clustered key narrow, unique, ever-increasing: `bigint IDENTITY` or sequential GUIDs (`NEWSEQUENTIALID()` / UUIDv7 from the app); never random `NEWID()` as clustered key.
- Types: `nvarchar(n)` with real limits (avoid `max` unless needed), `datetime2(3)` in UTC (`...Utc` suffix) or `datetimeoffset`, `decimal(19,4)` for money, `bit` for flags, `date` for dates. Never `float` for money, never `text/ntext/image`.
- `NOT NULL` by default; nullable only with a reason. Defaults for audit columns (`CreatedAtUtc DEFAULT SYSUTCDATETIME()`).

## Constraints
- Foreign keys for every relationship, each FK column indexed. CHECK constraints for domain rules (status sets, positive amounts). UNIQUE constraints for natural keys.
- Optimistic concurrency with `rowversion` on tables edited concurrently.

## History and soft delete
- System-versioned temporal tables for audit-relevant data (`PERIOD FOR SYSTEM_TIME`, history table in the same schema with `History` suffix and a retention policy).
- Prefer temporal history over soft-delete flags; if soft delete is required, use filtered indexes `WHERE IsDeleted = 0`.

## Database settings
- `READ_COMMITTED_SNAPSHOT ON` (RCSI) to avoid reader/writer blocking; `ALLOW_SNAPSHOT_ISOLATION ON` when needed.
- Compatibility level matching the server version, Query Store ON (READ_WRITE), `AUTO_UPDATE_STATISTICS_ASYNC` considered for large tables.

Lint T-SQL with sqlfluff using `${CLAUDE_PLUGIN_ROOT}/templates/.sqlfluff` and review against `templates/schema-checklist.md`.
