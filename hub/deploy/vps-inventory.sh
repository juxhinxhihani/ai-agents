#!/usr/bin/env bash
# Read-only inventory of a VPS before installing Agent Hub. Changes nothing.
# Usage (from your machine): ssh <user>@<host> 'bash -s' < hub/deploy/vps-inventory.sh > vps-inventory.txt
set -uo pipefail
section() { printf '\n===== %s =====\n' "$1"; }
run() { "$@" 2>&1 || true; }
SUDO=""; if [ "$(id -u)" -ne 0 ] && sudo -n true 2>/dev/null; then SUDO="sudo -n"; fi

section "system"
run cat /etc/os-release | grep -E '^(PRETTY_NAME|VERSION_ID)='
run uname -srm
echo "cpus: $(nproc)"; run free -h; run df -hT -x tmpfs -x devtmpfs
run uptime
section "listening ports (tcp/udp)"
run $SUDO ss -tulpnH | awk '{print $1, $5, $7}' | sort -u
section "candidate hub ports (127.0.0.1)"
for p in 8100 8101 8110 8200 18100; do
  if ss -tlnH "sport = :$p" | grep -q .; then echo "$p busy"; else echo "$p free"; fi
done
section "nginx"
run nginx -v
run $SUDO nginx -T 2>/dev/null | grep -E '^\s*(server_name|listen|proxy_pass|root|ssl_certificate )' | sed 's/^\s*//' | sort | uniq -c | sort -rn | head -60
run ls -1 /etc/nginx/sites-enabled /etc/nginx/conf.d
section "tls certificates"
run $SUDO certbot certificates
run ls -1 /etc/letsencrypt/live
section "docker"
run docker --version; run docker compose version
run $SUDO docker ps --format '{{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}'
run $SUDO docker network ls --format '{{.Name}}\t{{.Driver}}'
section "systemd services (running)"
run systemctl list-units --type=service --state=running --no-pager --no-legend | awk '{print $1}'
section "firewall and ssh"
run $SUDO ufw status verbose
run $SUDO sshd -T 2>/dev/null | grep -E '^(port|passwordauthentication|permitrootlogin|kbdinteractiveauthentication|pubkeyauthentication) '
run systemctl is-active fail2ban unattended-upgrades
section "users and paths"
echo "me: $(id)"; run getent group docker; run ls -ld /opt/agent-hub /opt
section "dns for agents.ai.codalhub.com"
run getent hosts agents.ai.codalhub.com
echo "public IPv4: $(curl -s -4 --max-time 5 https://ifconfig.co 2>/dev/null || echo unknown)"
echo "public IPv6: $(curl -s -6 --max-time 5 https://ifconfig.co 2>/dev/null || echo none)"
