---
name: postgres-performance
description: Use when a PostgreSQL query is slow or a new query path is added - EXPLAIN ANALYZE, pg_stat_statements, index types (btree, partial, GIN, BRIN), statistics, vacuum and connection pooling.
---

# PostgreSQL performance

## Method
1. Find the cost: `pg_stat_statements` (total and mean time, calls, rows), slow query log (`log_min_duration_statement`).
2. `EXPLAIN (ANALYZE, BUFFERS, SETTINGS)` on production-like data. Look for sequential scans on big tables, misestimates (rows estimated vs actual off by 10x+), nested loops over many rows, sorts spilling to disk, heap fetches.
3. Fix, re-run EXPLAIN, record before/after.

## Indexes
- B-tree for equality/range, composite in the order equality then range; `INCLUDE` for index-only scans.
- Partial indexes for hot subsets (`WHERE status = 'open'`), expression indexes for computed predicates (`lower(email)`).
- GIN for `jsonb`, arrays and full-text (`tsvector`); BRIN for huge append-only time-series.
- Every FK indexed; drop unused indexes (`pg_stat_user_indexes.idx_scan = 0` over a long window).

## Statistics and vacuum
- `ANALYZE` after bulk loads; raise `default_statistics_target` or per-column statistics for skewed columns; extended statistics for correlated columns.
- Autovacuum tuned per hot table (`autovacuum_vacuum_scale_factor`), monitor dead tuples and transaction ID age.

## Application side
- Connection pooling (PgBouncer in transaction mode or the driver pool) sized to the server; no N+1 queries; keyset pagination; batch inserts with `COPY` or multi-row `INSERT`; avoid `SELECT *`.
