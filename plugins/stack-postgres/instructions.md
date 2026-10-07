# PostgreSQL standards (stack-postgres)
- snake_case plural tables, `timestamptz` everywhere, UUIDv7 or identity keys, constraints in the database, every FK indexed.
- Migrations are lock-safe: `CREATE INDEX CONCURRENTLY`, `NOT VALID` then `VALIDATE` for constraints, `lock_timeout` set, expand/migrate/contract.
- Tune with `EXPLAIN (ANALYZE, BUFFERS)` and `pg_stat_statements`; index for real queries; watch autovacuum.
- Least-privilege roles, RLS for tenant isolation, TLS required, PITR backups with tested restores.
