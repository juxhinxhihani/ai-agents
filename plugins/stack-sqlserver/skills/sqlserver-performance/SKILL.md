---
name: sqlserver-performance
description: Use when a SQL Server query is slow or a new query path is added - indexes, execution plans, Query Store, parameter sniffing, statistics, blocking and deadlocks.
---

# SQL Server performance

## Method
1. Measure first: Query Store (top resource consumers, regressed queries), `sys.dm_exec_query_stats`, wait stats. Reproduce with actual execution plan and `SET STATISTICS IO, TIME ON`.
2. Read the plan: scans on large tables, key lookups, implicit conversions (`CONVERT_IMPLICIT`), spills (sort/hash warnings), bad cardinality estimates.
3. Fix the cause, then re-measure and record before/after in the change record.

## Indexing
- Index for the predicates and joins of real queries: equality columns first, then range, `INCLUDE` the selected columns to avoid lookups. Every FK indexed.
- Avoid duplicate/overlapping indexes (check `sys.dm_db_index_usage_stats`); filtered indexes for sparse predicates; columnstore for analytics.
- Match parameter types to column types (nvarchar vs varchar) to avoid implicit conversions.

## Parameter sniffing
- Symptoms: same query fast/slow by parameter. Options in order: better index, `OPTIMIZE FOR UNKNOWN` or `OPTION (RECOMPILE)` on that statement, Query Store plan forcing (temporary, documented), Parameter Sensitive Plan optimization (compat 160+).

## Statistics and maintenance
- Auto create/update statistics on; update statistics after big loads; index maintenance based on measured fragmentation and page density, not on a fixed schedule.

## Concurrency
- RCSI to remove reader/writer blocking; short transactions; consistent access order to avoid deadlocks; capture deadlock graphs via the `system_health` extended event.
