#!/usr/bin/env bash
# Idempotent VPS preparation for Agent Hub on a host that already runs nginx and other apps.
# Never resets the firewall or touches existing nginx sites. Review it, then run:
#   scp hub/deploy/bootstrap-vps.sh <user>@<host>:/tmp/ && ssh -t <user>@<host> 'sudo bash /tmp/bootstrap-vps.sh'
# Flags (env): HARDEN_SSH=1 (key-only SSH, no root login), ENABLE_UFW=1 (only if ufw is inactive and you reviewed
# the inventory: it allows 22, 80, 443 and denies everything else), DEPLOY_USER=deploy.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "run with sudo" >&2; exit 1; }
DEPLOY_USER="${DEPLOY_USER:-deploy}"
INVOKER="${SUDO_USER:-root}"
log() { printf '\n==> %s\n' "$*"; }
export DEBIAN_FRONTEND=noninteractive

log "packages (security updates, fail2ban, unattended-upgrades, chrony)"
apt-get update -q
apt-get -y -q upgrade
apt-get install -y -q ca-certificates curl gnupg fail2ban unattended-upgrades chrony age certbot
dpkg-reconfigure -f noninteractive unattended-upgrades
systemctl enable --now fail2ban chrony

log "docker engine + compose plugin (official repository) when missing"
if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  . /etc/os-release
  curl -fsSL "https://download.docker.com/linux/${ID}/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/${ID} ${VERSION_CODENAME} stable" > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
if [ ! -f /etc/docker/daemon.json ]; then
  printf '{\n  "log-driver": "json-file",\n  "log-opts": {"max-size": "10m", "max-file": "5"}\n}\n' > /etc/docker/daemon.json
  systemctl restart docker
else
  echo "/etc/docker/daemon.json exists; left unchanged (add json-file log rotation if missing)"
fi

log "swap (2 GB) when RAM <= 4 GB and no swap"
if [ "$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)" -le 4096 ] && [ -z "$(swapon --show)" ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

log "deploy user ($DEPLOY_USER) with the invoking user's SSH keys"
id "$DEPLOY_USER" >/dev/null 2>&1 || useradd -m -s /bin/bash "$DEPLOY_USER"
passwd -l "$DEPLOY_USER" >/dev/null
usermod -aG docker "$DEPLOY_USER"
SRC_KEYS="$(getent passwd "$INVOKER" | cut -d: -f6)/.ssh/authorized_keys"
install -d -m 700 -o "$DEPLOY_USER" -g "$DEPLOY_USER" "/home/$DEPLOY_USER/.ssh"
if [ -f "$SRC_KEYS" ]; then
  install -m 600 -o "$DEPLOY_USER" -g "$DEPLOY_USER" "$SRC_KEYS" "/home/$DEPLOY_USER/.ssh/authorized_keys"
fi

log "directories"
install -d -m 750 -o "$DEPLOY_USER" -g "$DEPLOY_USER" /opt/agent-hub /opt/agent-hub/deploy /opt/agent-hub/data /opt/agent-hub/data/backups
install -d -m 700 -o 999 -g 999 /opt/agent-hub/data/postgres      # postgres image uid
install -d -m 750 -o 10001 -g 10001 /opt/agent-hub/data/storage   # hub container uid
install -d -m 755 /var/www/certbot
touch /opt/agent-hub/rclone.conf && chown "$DEPLOY_USER":"$DEPLOY_USER" /opt/agent-hub/rclone.conf && chmod 600 /opt/agent-hub/rclone.conf

if [ "${HARDEN_SSH:-0}" = "1" ]; then
  log "ssh hardening (key-only, no root login) - keep this session open until a new login works"
  printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/60-agent-hub.conf
  sshd -t && systemctl reload ssh 2>/dev/null || systemctl reload sshd
  echo "Test now from another terminal: ssh $DEPLOY_USER@<host> true"
fi

if [ "${ENABLE_UFW:-0}" = "1" ]; then
  if ufw status | grep -q "Status: active"; then
    log "ufw already active: adding allow rules only"
  else
    log "enabling ufw: default deny incoming, allow 22/tcp 80/tcp 443/tcp 443/udp"
    ufw default deny incoming && ufw default allow outgoing
  fi
  ufw allow 22/tcp && ufw allow 80/tcp && ufw allow 443/tcp && ufw allow 443/udp
  ufw --force enable
fi

log "done. Next: hub/deploy/init-env.sh (as $DEPLOY_USER), nginx site, certbot, first deploy."
