---
name: postgres-migrations
description: Use when writing or reviewing PostgreSQL migrations (Alembic, EF Core with Npgsql, Flyway, raw SQL) - lock-safe DDL, CREATE INDEX CONCURRENTLY, constraint validation, backfills and expand/migrate/contract.
---

# PostgreSQL lock-safe migrations

## Always
- `SET lock_timeout = '5s'; SET statement_timeout = '15min';` at the start so a blocked DDL fails fast instead of queueing every query behind it. Retry on failure.
- One concern per migration; reviewed SQL (for ORMs, read the generated SQL).

## Safe patterns
| Change | Safe way |
|---|---|
| Add index | `CREATE INDEX CONCURRENTLY` (outside a transaction; Alembic: `with op.get_context().autocommit_block()`) |
| Add FK | `ADD CONSTRAINT ... NOT VALID;` then `VALIDATE CONSTRAINT` in a later step |
| Add CHECK / NOT NULL | `ADD CONSTRAINT ck CHECK (col IS NOT NULL) NOT VALID; VALIDATE CONSTRAINT ck;` then `SET NOT NULL` (uses the validated check) |
| Add column with default | fine on PG 11+ for constant defaults (metadata only); volatile defaults rewrite the table |
| Change column type | add new column, backfill in batches, switch reads/writes, drop old (expand/contract) |
| Rename column/table | expand/contract with a view or dual writes; never in the same release as code |
| Drop column | stop using it in code first, drop in a later release |
| Backfill | batches by primary key range with `UPDATE ... WHERE id > $last AND id <= $next`, commit per batch, monitor replication lag |

## Never
`CREATE INDEX` without CONCURRENTLY on large live tables, `ALTER TABLE ... SET NOT NULL` without a validated check on large tables, long transactions holding `ACCESS EXCLUSIVE`, `VACUUM FULL` in business hours.

## Deployment
Run migrations as a one-shot job before the new app version starts; keep the previous version compatible with the new schema (expand first). Record duration and locks in the change record.
