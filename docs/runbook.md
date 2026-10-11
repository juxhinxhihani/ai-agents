# Agent Hub runbook

Host: VPS with the existing nginx. Hub: `/opt/agent-hub` (deploy user `deploy`), compose project `agent-hub`, app on `127.0.0.1:${HUB_PORT}` (default 8100).

## First installation (once)
1. **Inventory (read only)** from your machine: `ssh <user>@<host> 'bash -s' < hub/deploy/vps-inventory.sh > vps-inventory.txt`. Check busy ports, nginx sites, Docker, firewall.
2. **Bootstrap** (review the script first): `scp hub/deploy/bootstrap-vps.sh <user>@<host>:/tmp/ && ssh -t <user>@<host> 'sudo bash /tmp/bootstrap-vps.sh'`. Optional flags: `HARDEN_SSH=1` (keep the session open and test a new login), `ENABLE_UFW=1` only if the inventory shows no other public ports.
3. **DNS**: A record `agents.ai` in the `codalhub.com` zone (Hostinger) to the VPS IPv4 (AAAA for IPv6 if the VPS has one). Verify: `dig +short agents.ai.codalhub.com`.
4. **Secrets**: `scp hub/deploy/init-env.sh deploy@<host>:/opt/agent-hub/deploy/ && ssh deploy@<host> /opt/agent-hub/deploy/init-env.sh` (use `HUB_PORT=<free port>` if 8100 is busy). Store the printed age private key offline. Then type the GitHub OAuth app values yourself: `ssh -t <user>@<host> 'sudoedit /opt/agent-hub/.env'`.
5. **nginx + TLS**: copy `hub/deploy/nginx/agent-hub.conf` to `/etc/nginx/sites-available/agents.ai.codalhub.com`, first comment out the 443 server block, `sudo nginx -t && sudo systemctl reload nginx`, then `sudo certbot certonly --webroot -w /var/www/certbot -d agents.ai.codalhub.com -m <email> --agree-tos -n`, re-enable the 443 block, `sudo nginx -t && sudo systemctl reload nginx`. Renewal: the certbot systemd timer; add `--deploy-hook "systemctl reload nginx"` once with `sudo certbot reconfigure`.
6. **Registry login** (images are private): create a classic PAT with `read:packages`, then `ssh -t deploy@<host> 'docker login ghcr.io -u juxhinxhihani'` and paste it at the prompt.
7. **First deploy**: tag `v1.0.0` (see Deploy) or run the `hub-release` workflow manually.

## Deploy
- Merge to main with green CI, then `git tag v1.2.0 && git push origin v1.2.0`. The `hub-release` workflow builds multi-arch images, copies `docker-compose.yml` and scripts to `/opt/agent-hub/deploy`, runs `deploy.sh v1.2.0`: pull, migrate (one-shot), start, check `/ready` and `https://<domain>/health` for 60 s, roll back to the previous tag on failure.
- Manual: `ssh deploy@<host> /opt/agent-hub/deploy/deploy.sh v1.2.0`.

### Deploy from the server (local build)
`hub/deploy/deploy-local.sh` as root in the checkout: builds both images, runs `scripts/security-scan.sh --image agent-hub:local` and stops on any blocking finding, runs migrations, restarts the stack, waits for `/ready` and appends a row to `docs/deployments.md` (commit that file with your next change). `SKIP_SCAN=1` skips the gate and the skip is recorded.

### Security scans
`scripts/security-scan.sh [--image <tag>] [--dast https://host]` needs only Docker. Blocking: gitleaks, semgrep, bandit, pip-audit, trivy HIGH/CRITICAL (fixed), hadolint, shellcheck. Advisory: osv-scanner, ZAP baseline. Reports go to `reports/security/<timestamp>/`. A false positive is suppressed in code with a `nosemgrep` or `nosec` comment that states why it is safe.

### Certificate renewal
Certbot renews through its systemd timer. `/etc/letsencrypt/renewal-hooks/deploy/reload-docker-nginx.sh` tests the config and reloads the nginx container after a renewal. Check: `certbot renew --dry-run --no-random-sleep-on-renew`.

## Roll back
`ssh deploy@<host> /opt/agent-hub/deploy/deploy.sh v1.1.0`. Migrations are expand/contract, so the previous version runs on the newer schema.

## Rotate secrets
| Secret | How |
|---|---|
| GitHub OAuth client secret | GitHub: OAuth app, generate new secret; `sudoedit /opt/agent-hub/.env`; `deploy.sh <current tag>`; delete the old secret in GitHub |
| SECRET_KEY | New value in `.env` and redeploy: signs CSRF and login cookies; everyone signs in again |
| FERNET_KEY | Stored GitHub tokens are encrypted with it. New key in `.env`, redeploy; users re-sign-in to store new tokens (user sync skips undecryptable tokens) |
| POSTGRES_PASSWORD | `docker compose exec postgres psql -U agent_hub -c "ALTER ROLE agent_hub PASSWORD '<new>'"`, update `.env`, redeploy |
| Publish tokens | Hub UI: Tokens, create new (`catalog:publish`, one catalog), `gh secret set AGENT_HUB_PUBLISH_TOKEN --repo <repo>`, revoke old |
| Deploy SSH key | New key pair, add public key to `/home/deploy/.ssh/authorized_keys`, update `DEPLOY_SSH_KEY` secret, remove the old key |
| Backup age key | `age-keygen`, new public key in `.env`; keep the old private key until old backups expire |

## Revoke everything for a user
Hub UI, Users and access, Remove (deactivates and revokes sessions, OAuth tokens and PATs immediately). Or the user's own "Sign out everywhere".

## Add a client
`AGENT_HUB_URL=https://agents.ai.codalhub.com AGENT_HUB_ADMIN_TOKEN=<admin PAT> scripts/new-client.sh <slug> "<Name>"`, then grant the catalog to the client's group in the UI and set the repo's publish token.

## Backups
Nightly at 02:30 (container TZ) in the `backup` service: encrypted `db-*.dump.age` and `storage-*.tar.gz.age` in `/opt/agent-hub/data/backups/{daily,weekly}` (14 daily, 8 weekly), copied with rclone to `BACKUP_TARGET` (configure `/opt/agent-hub/rclone.conf`). Status: `/opt/agent-hub/data/backups/status.json`; failures show as `degraded` in `/ready`.
Run now: `docker compose --env-file /opt/agent-hub/.env exec backup backup.sh now`.

## Restore
1. Copy the age private key to the server temporarily (e.g. `/root/age.key`, mode 600).
2. Test first: `/opt/agent-hub/deploy/restore-test.sh /root/age.key` (restores the newest dump into a throwaway container and prints row counts).
3. Real restore: stop the app (`docker compose stop hub scheduler`), run `docker compose run --rm -v /root/age.key:/key:ro backup restore.sh /key /backups/daily/<db-file> /backups/daily/<storage-file>`, copy `/restore/storage` back into `/opt/agent-hub/data/storage` (uid 10001), start (`docker compose up -d hub scheduler`), delete the key file.

## Monitoring
- `/health` (liveness) and `/ready` (DB + storage; `degraded` lists failing checks: backup older than 26 h, disk > 80 %, certificate < 14 days).
- External uptime monitor (UptimeRobot or Better Stack free tier): keyword monitor on `https://agents.ai.codalhub.com/ready` expecting `"status":"ok"`.
- Logs: `docker compose logs -f hub` (JSON, with request ids). Ship to Loki if the Grafana stack exists (observability-logging-grafana skill).

## TLS
Certificates by certbot on the host nginx. Debug: `sudo certbot certificates`, `sudo nginx -t`, `curl -vI https://agents.ai.codalhub.com`, `journalctl -u certbot`.
