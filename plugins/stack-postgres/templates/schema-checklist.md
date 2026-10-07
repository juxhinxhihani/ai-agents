# PostgreSQL schema review checklist
- [ ] snake_case names, plural tables, named constraints (pk_, fk_, ix_, uq_, ck_)
- [ ] timestamptz for times, numeric for money, UUIDv7 or identity keys
- [ ] NOT NULL unless justified; defaults for audit columns
- [ ] FK for every relationship and an index on every FK column
- [ ] CHECK / UNIQUE / exclusion constraints for domain rules
- [ ] Migration lock-safe (CONCURRENTLY, NOT VALID + VALIDATE, lock_timeout)
- [ ] EXPLAIN (ANALYZE, BUFFERS) reviewed for new query paths
- [ ] Grants to the runtime role only; RLS for tenant data
