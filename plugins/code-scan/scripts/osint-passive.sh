#!/usr/bin/env bash
# Passive OSINT for the hosts a repository refers to (OSINT Framework: Domain Name, IP Address, Code Search, Archives).
# PASSIVE ONLY: it queries public sources (DNS resolver, crt.sh, GitHub API, Wayback CDX, Shodan InternetDB).
# It never sends a request to the target hosts themselves. Active checks need written authorisation.
# Usage: osint-passive.sh <repo> <out_dir> [extra host ...]
#   OSINT_HOSTS_ONLY=1  only list hosts.txt and apex.txt for review (no network)
#   OSINT_DOMAINS="a.com b.io"  domains for certificate transparency (default: derived, provider suffixes skipped)
set -u
REPO="${1:?repo}"; OUT="${2:?out_dir}"; shift 2
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
cd "$REPO" || exit 1
RESOLVER="${OSINT_RESOLVER:-1.1.1.1}"
have() { command -v "$1" >/dev/null 2>&1; }

# 1. Host names the system uses: URLs, connection-string hosts, FQDN values in config, Azure resource names.
# Namespaces such as System.IO are not hosts, so bare words in code are not collected.
# Real top-level domains only, so member access such as request.Endpoint is not taken for a host.
TLDS='com|net|org|io|co|uk|de|al|eu|app|dev|cloud|ms|info|biz|us|fr|it|nl|be|ch|at|se|no|dk|fi|pl|es|pt|ie|gr|ro|cz|hu|tr|in|au|ca|jp|ai|tech|online|site|xyz'
DOC_HOSTS='(^|\.)(w3\.org|xmlsoap\.org|openxmlformats\.org|schemastore\.org|json-schema\.org|ietf\.org|unece\.org|nlog-project\.org|github\.com|githubusercontent\.com|nuget\.org|npmjs\.(com|org)|example\.(com|org|net)|aka\.ms|swagger\.io|mozilla\.org|apache\.org|microsoft\.com|learn\.microsoft\.com|schemas\.microsoft\.com|localhost)$'
{
  git grep -IhoE '[a-zA-Z][a-zA-Z0-9+.-]*://[a-zA-Z0-9.-]+' 2>/dev/null | sed -E 's#^[^:]+://##'
  git grep -IhoiE '(server|data source|host|endpoint|address)[[:space:]]*=[[:space:]]*(tcp:)?[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}' 2>/dev/null | sed -E 's#.*=[[:space:]]*(tcp:)?##I'
  git grep -IhoE '"([a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(:[0-9]+)?"' -- '*.json' '*.yml' '*.yaml' '*.config' '*.env.example' '*.tf' '*.bicep' 2>/dev/null | tr -d '"' | sed -E 's/:[0-9]+$//'
  git grep -IhoE '[a-zA-Z0-9-]+\.(database|blob\.core|vault\.azure|servicebus)\.windows\.net' 2>/dev/null
  printf '%s\n' "$@"
} | tr 'A-Z' 'a-z' | grep -E "^([a-z0-9-]+\\.)+($TLDS)\$" | grep -vE "$DOC_HOSTS" | sort -u | head -n "${OSINT_MAX_HOSTS:-60}" > "$OUT/hosts.txt"

# Apex domains for certificate transparency: the system's own domains only. Provider-owned suffixes
# (cloud, SaaS, ERP) are skipped; set OSINT_DOMAINS="a.com b.io" to override after reviewing hosts.txt.
PROVIDER='^(windows\.net|azure\.com|azurewebsites\.net|azurefd\.net|azureedge\.net|cloudapp\.net|dynamics\.com|powerapps\.com|microsoftonline\.com|office\.com|sharepoint\.com|amazonaws\.com|cloudfront\.net|herokuapp\.com|vercel\.app|netlify\.app|googleapis\.com|gmail\.com|outlook\.com|apteancloud\.com|sap\.com)$'
if [ -n "${OSINT_DOMAINS:-}" ]; then printf '%s\n' $OSINT_DOMAINS > "$OUT/apex.txt"
else awk -F. 'NF>=2{print $(NF-1)"."$NF}' "$OUT/hosts.txt" | grep -vE "$PROVIDER" | sort -u > "$OUT/apex.txt"; fi

# OSINT_HOSTS_ONLY=1: list hosts and domains for review, query nothing.
if [ "${OSINT_HOSTS_ONLY:-0}" = 1 ]; then echo "hosts: $OUT/hosts.txt  apex: $OUT/apex.txt (review, then run without OSINT_HOSTS_ONLY)"; exit 0; fi

# 2. Repository visibility (unauthenticated view = what the public sees).
REMOTE="$(git remote get-url origin 2>/dev/null | sed -E 's#(git@|https://)github.com[:/]##; s#\.git$##' | tr 'A-Z' 'a-z')"
if [ -n "$REMOTE" ]; then
  printf 'repo %s -> HTTP %s (404 = private or absent for the public)\n' "$REMOTE" "$(curl -s -o /dev/null -w '%{http_code}' "https://api.github.com/repos/$REMOTE")" > "$OUT/github.txt"
fi

# 3. Certificate transparency.
: > "$OUT/crtsh.txt"
while read -r apex; do
  [ -n "$apex" ] || continue
  for _ in 1 2; do  # crt.sh throttles bursts: pace requests and retry once
    curl -s --max-time 90 "https://crt.sh/?q=%25.$apex&output=json" > "$OUT/crtsh-$apex.json"
    python3 -c "import json,sys;json.load(open(sys.argv[1]))" "$OUT/crtsh-$apex.json" 2>/dev/null && break
    sleep 15
  done
  sleep 3
  python3 - "$OUT/crtsh-$apex.json" "$apex" >> "$OUT/crtsh.txt" <<'PY'
import json, sys, urllib.request
apex = sys.argv[2]
try:
    d = json.load(open(sys.argv[1]))
    names = sorted({n.strip().lower() for x in d for n in x['name_value'].split('\n')})
    print(f"{apex}: crt.sh {len(d)} certificates, {len(names)} names: {', '.join(names)}")
except Exception:
    # crt.sh is often overloaded; Cert Spotter (SSLMate) serves the same CT logs, unauthenticated with a small quota.
    try:
        url = f"https://api.certspotter.com/v1/issuances?domain={apex}&include_subdomains=true&expand=dns_names"
        d = json.load(urllib.request.urlopen(url, timeout=60))
        names = sorted({n.lower() for x in d for n in x.get('dns_names', [])})
        print(f"{apex}: Cert Spotter {len(d)} current issuances, {len(names)} names: {', '.join(names)}")
    except Exception as e:
        print(f"{apex}: certificate transparency unavailable (crt.sh and Cert Spotter): {e}")
PY
done < "$OUT/apex.txt"

# 4. DNS (resolver only) and 5. Shodan InternetDB for resolved addresses (Shodan's own data, no scan).
: > "$OUT/dns.txt"; : > "$OUT/ips.txt"
while read -r h; do
  [ -n "$h" ] || continue
  if have dig; then
    c=$(dig +short CNAME "$h" @"$RESOLVER" | head -1); a=$(dig +short A "$h" @"$RESOLVER" | grep -E '^[0-9.]+$' | head -2 | tr '\n' ' ')
  else c=""; a=$(python3 -c "import socket,sys;print(socket.gethostbyname(sys.argv[1]))" "$h" 2>/dev/null); fi
  echo "$h | CNAME=${c:--} | A=${a:-none}" >> "$OUT/dns.txt"
  for ip in $a; do echo "$ip" >> "$OUT/ips.txt"; done
done < "$OUT/hosts.txt"
sort -u -o "$OUT/ips.txt" "$OUT/ips.txt"
: > "$OUT/internetdb.txt"
while read -r ip; do [ -n "$ip" ] && echo "$ip $(curl -s --max-time 30 "https://internetdb.shodan.io/$ip")" >> "$OUT/internetdb.txt"; done < "$OUT/ips.txt"

# 6. Web archive.
: > "$OUT/wayback.txt"
while read -r h; do
  [ -n "$h" ] || continue
  n=$(curl -s --max-time 30 "https://web.archive.org/cdx/search/cdx?url=$h/*&output=txt&fl=original&collapse=urlkey&limit=500" | wc -l | tr -d ' ')
  echo "$h archived_urls=$n" >> "$OUT/wayback.txt"
done < "$OUT/hosts.txt"

# 7. Public code search for distinctive names (needs gh login; searches public code).
if have gh && gh auth status >/dev/null 2>&1; then
  : > "$OUT/code-search.txt"
  for term in $(head -8 "$OUT/hosts.txt"); do
    n=$(gh search code "\"$term\"" --limit 30 --json repository 2>/dev/null | python3 -c "import json,sys;d=json.load(sys.stdin);print(len([x for x in d if x['repository']['nameWithOwner'].lower()!='$REMOTE']))" 2>/dev/null || echo "?")
    echo "$term public_hits_outside_repo=$n" >> "$OUT/code-search.txt"; sleep 7
  done
fi

echo "hosts: $(wc -l < "$OUT/hosts.txt" | tr -d ' ')  apex: $(wc -l < "$OUT/apex.txt" | tr -d ' ')  ips: $(wc -l < "$OUT/ips.txt" | tr -d ' ')  -> $OUT"
echo "Review hosts.txt: drop hosts that are not the system's own before writing conclusions."
