---
name: postgres-security
description: Use when configuring PostgreSQL roles, privileges, row-level security, TLS, secrets, auditing, backups or point-in-time recovery for an application.
---

# PostgreSQL security

- Roles: an owner role for migrations (`app_owner`), a runtime role with only `SELECT, INSERT, UPDATE, DELETE` on the app schema (`app_rw`) and a read-only role for reporting. `REVOKE ALL ON SCHEMA public FROM PUBLIC`. Applications never connect as superuser or the owner.
- `ALTER DEFAULT PRIVILEGES` so new tables get the right grants automatically.
- Row-level security for multi-tenant tables: `ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY`, policies on `current_setting('app.tenant_id')` set per transaction; test cross-tenant access explicitly.
- TLS required (`hostssl` in `pg_hba.conf`, `sslmode=verify-full` in clients); `scram-sha-256` password encryption; secrets from a secret manager, rotated.
- Auditing: `log_connections`, `log_disconnections`, DDL logging (`log_statement = 'ddl'`), pgaudit for regulated data.
- Backups: physical base backups + WAL archiving (pgBackRest / WAL-G or managed PITR), encrypted and off-site; logical `pg_dump -Fc` for portability; restore tested regularly into a scratch instance with a documented RTO/RPO.
- Never interpolate SQL strings; parameterized queries only; `quote_ident`/`format('%I')` for dynamic identifiers in functions.
