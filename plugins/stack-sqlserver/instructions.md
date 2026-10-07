# SQL Server standards (stack-sqlserver)
- Schema per bounded context, PascalCase singular tables, explicit types and lengths, every table has a primary key, foreign keys indexed, constraints in the database.
- Migrations are idempotent, reviewed, reversible, and follow expand/migrate/contract. Never drop or rename in the same release as the code change.
- RCSI on, Query Store on; every new query path has a supporting index; review actual plans for anything on large tables.
- Least privilege: app logins own no schema, no sa, contained users, secrets outside source; TDE/Always Encrypted for sensitive data; auditing enabled.
