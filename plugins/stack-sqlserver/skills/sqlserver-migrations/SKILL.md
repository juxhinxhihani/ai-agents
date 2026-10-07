---
name: sqlserver-migrations
description: Use when writing, reviewing or deploying SQL Server schema migrations with EF Core migrations or DbUp scripts - idempotency, reversibility, expand/migrate/contract, online index operations and deployment safety.
---

# SQL Server migrations

## Tooling
- EF Core projects: `dotnet ef migrations add <Name>`, review the generated code and SQL (`dotnet ef migrations script --idempotent -o migrate.sql`), deploy the script or a migration bundle from the pipeline.
- Script-first projects: DbUp with numbered scripts (`0001_create_order.sql`) embedded in the deploy tool; scripts never edited after release.

## Rules
- Idempotent: guard with `IF NOT EXISTS (...)` / `IF COL_LENGTH(...) IS NULL`; reruns are safe.
- Reversible: every migration has a tested down path or a documented forward fix.
- Expand / migrate / contract for breaking changes:
  1. Expand: add new nullable column/table, write both old and new from the app.
  2. Migrate: backfill in batches (`TOP (5000)` loops with `WAITFOR DELAY` if needed), switch reads.
  3. Contract: drop old column in a later release after verification.
- Large tables: `CREATE INDEX ... WITH (ONLINE = ON, RESUMABLE = ON)` where the edition supports it; avoid long schema locks; add columns as nullable or with defaults that are metadata-only.
- Data fixes are separate, reviewed scripts with a row-count check and a transaction.
- Never `DROP`/rename a column used by the running release. Never run `Database.Migrate()` at startup of multi-instance apps.

## Deployment checklist
Backup or point-in-time restore verified, migration run on a production-sized copy, duration and lock impact measured, rollback plan written in the change record.
