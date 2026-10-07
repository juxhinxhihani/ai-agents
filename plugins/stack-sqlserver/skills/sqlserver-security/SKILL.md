---
name: sqlserver-security
description: Use when configuring SQL Server access, logins, permissions, encryption, auditing or backups for an application. Not for application-level authorization logic.
---

# SQL Server security

- No `sa` and no sysadmin for applications. One login/contained user per application and environment; grant on schemas (`GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::sales TO app_sales`), deny `ALTER`/`CONTROL`. Migrations run with a separate deploy principal.
- Prefer Entra ID / managed identities; otherwise strong passwords from a secret store, rotated. Connection strings never in source.
- Encryption in transit: `Encrypt=True; TrustServerCertificate=False` with a valid certificate. At rest: TDE; Always Encrypted or column-level encryption for highly sensitive fields; dynamic data masking only as a convenience, not a control.
- Row-level security for multi-tenant data when the app cannot guarantee filtering.
- SQL Server Audit for logins, permission changes and access to sensitive tables; send to a central log store.
- Backups: full + differential + log per RPO, encrypted, copied off-site, restore tested on a schedule.
- Never build dynamic SQL with string concatenation; use `sp_executesql` with parameters and `QUOTENAME` for identifiers.
