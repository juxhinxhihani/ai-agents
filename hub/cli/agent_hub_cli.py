#!/usr/bin/env python3
"""agent-hub: sign in to Agent Hub and wire Claude Code, Codex and repositories to it.

Single file, Python 3.9+ standard library only. Served by the hub at /cli/agent-hub.
Installed as ~/.local/bin/agent-hub with a symlink ~/.local/bin/agent-hub-token
(Claude Code headersHelper: prints {"Authorization": "Bearer ..."}).
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess  # nosec B404
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

DEFAULT_URL = "__AGENT_HUB_URL__"  # replaced when served by the hub
CLIENT_ID = "agent-hub-cli"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
KEYCHAIN_SERVICE = "agent-hub"
SECURITY_BIN = "/usr/bin/security"  # macOS Keychain CLI
REFRESH_MARGIN = 300  # refresh when less than 5 minutes are left
MANAGED_MARKER = ".agent-hub"
BLOCK_START = "<!-- agent-hub:start (managed by `agent-hub init-repo`; edit outside this block) -->"
BLOCK_END = "<!-- agent-hub:end -->"
USER_AGENT = "agent-hub-cli/1 (python %s)" % platform.python_version()


class CliError(Exception):
    pass


# --------------------------------------------------------------------------- paths and config


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "agent-hub"


def load_config() -> dict[str, Any]:
    path = config_dir() / "config.json"
    if path.exists():
        try:
            data = json.loads(path.read_text())
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}
    return {}


def save_config(cfg: dict[str, Any]) -> None:
    config_dir().mkdir(parents=True, exist_ok=True)
    write_private(config_dir() / "config.json", json.dumps(cfg, indent=2))


def hub_url(explicit: str | None = None) -> str:
    url = explicit or os.environ.get("AGENT_HUB_URL") or load_config().get("url") or DEFAULT_URL
    if not url or url.startswith("__"):
        raise CliError("hub URL unknown: pass --url https://agents.example.com or set AGENT_HUB_URL")
    return url.rstrip("/")


def write_private(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(content)
    os.chmod(str(path), 0o600)


# --------------------------------------------------------------------------- credential store


def _host(url: str) -> str:
    return urllib.parse.urlsplit(url).netloc


def use_keychain() -> bool:
    return sys.platform == "darwin" and Path(SECURITY_BIN).exists() and not os.environ.get("AGENT_HUB_NO_KEYCHAIN")


def creds_file() -> Path:
    return config_dir() / "credentials.json"


def load_creds(url: str) -> dict[str, Any] | None:
    if use_keychain():
        proc = subprocess.run(  # nosec B603
            [SECURITY_BIN, "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", _host(url), "-w"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return None
        try:
            data = json.loads(proc.stdout.strip())
        except ValueError:
            return None
        return data if isinstance(data, dict) else None
    path = creds_file()
    if not path.exists():
        return None
    try:
        store = json.loads(path.read_text())
    except ValueError:
        return None
    entry = store.get(_host(url)) if isinstance(store, dict) else None
    return entry if isinstance(entry, dict) else None


def save_creds(url: str, creds: dict[str, Any] | None) -> None:
    if use_keychain():
        if creds is None:
            subprocess.run(  # nosec B603
                [SECURITY_BIN, "delete-generic-password", "-s", KEYCHAIN_SERVICE, "-a", _host(url)],
                capture_output=True,
                check=False,
            )
            return
        subprocess.run(  # nosec B603
            [
                SECURITY_BIN,
                "add-generic-password",
                "-U",
                "-s",
                KEYCHAIN_SERVICE,
                "-a",
                _host(url),
                "-w",
                json.dumps(creds),
            ],
            capture_output=True,
            check=True,
        )
        return
    path = creds_file()
    store: dict[str, Any] = {}
    if path.exists():
        with contextlib.suppress(ValueError):
            loaded = json.loads(path.read_text())
            store = loaded if isinstance(loaded, dict) else {}
    if creds is None:
        store.pop(_host(url), None)
    else:
        store[_host(url)] = creds
    write_private(path, json.dumps(store, indent=2))


@contextlib.contextmanager
def refresh_lock() -> Iterator[None]:
    """Serialize refreshes across processes so rotation never trips reuse detection."""
    config_dir().mkdir(parents=True, exist_ok=True)
    lock_path = config_dir() / ".lock"
    fd = os.open(str(lock_path), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            import fcntl  # noqa: PLC0415 - POSIX only

            fcntl.flock(fd, fcntl.LOCK_EX)
        except ImportError:  # pragma: no cover - Windows
            pass
        yield
    finally:
        os.close(fd)


# --------------------------------------------------------------------------- HTTP


def http(
    method: str,
    url: str,
    *,
    data: dict[str, str] | None = None,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 20.0,
) -> tuple[int, bytes, dict[str, str]]:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    hdrs.update(headers or {})
    payload = body
    if data is not None:
        payload = urllib.parse.urlencode(data).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    if urllib.parse.urlsplit(url).scheme not in ("https", "http"):
        raise CliError("refusing non-HTTP URL: %s" % url)
    req = urllib.request.Request(url, data=payload, method=method, headers=hdrs)  # noqa: S310
    try:
        # scheme is limited to http(s) above, so file:// and other schemes cannot reach urlopen
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310  # nosec B310  # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
            return resp.status, resp.read(), {k.lower(): v for k, v in resp.headers.items()}
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), {k.lower(): v for k, v in exc.headers.items()}
    except urllib.error.URLError as exc:
        raise CliError("cannot reach %s: %s" % (url, exc.reason)) from exc


def http_json(method: str, url: str, **kw: Any) -> tuple[int, Any]:
    status, raw, _ = http(method, url, **kw)
    try:
        return status, json.loads(raw.decode() or "null")
    except ValueError:
        return status, None


# --------------------------------------------------------------------------- tokens


def _store_tokens(url: str, payload: dict[str, Any], kind: str = "oauth") -> dict[str, Any]:
    creds = {
        "kind": kind,
        "access_token": payload["access_token"],
        "refresh_token": payload.get("refresh_token"),
        "expires_at": int(time.time()) + int(payload.get("expires_in", 3600)),
        "scope": payload.get("scope", ""),
    }
    save_creds(url, creds)
    return creds


def refresh(url: str, creds: dict[str, Any]) -> dict[str, Any]:
    status, payload = http_json(
        "POST",
        url + "/oauth/token",
        data={
            "grant_type": "refresh_token",
            "client_id": CLIENT_ID,
            "refresh_token": creds.get("refresh_token") or "",
        },
    )
    if status != 200 or not isinstance(payload, dict) or "access_token" not in payload:
        raise CliError("session expired; run: agent-hub login")
    return _store_tokens(url, payload)


def access_token(url: str) -> str:
    """A valid bearer token: AGENT_HUB_TOKEN, a stored PAT, or a (refreshed) OAuth access token."""
    env = os.environ.get("AGENT_HUB_TOKEN")
    if env:
        return env
    creds = load_creds(url)
    if creds is None:
        raise CliError("not signed in; run: agent-hub login")
    if creds.get("kind") == "pat":
        return str(creds["access_token"])
    if int(creds.get("expires_at", 0)) - time.time() > REFRESH_MARGIN:
        return str(creds["access_token"])
    with refresh_lock():
        creds = load_creds(url) or creds  # another process may have refreshed meanwhile
        if int(creds.get("expires_at", 0)) - time.time() > REFRESH_MARGIN:
            return str(creds["access_token"])
        return str(refresh(url, creds)["access_token"])


def auth_headers(url: str) -> dict[str, str]:
    return {"Authorization": "Bearer " + access_token(url)}


def api(url: str, path: str) -> Any:
    status, payload = http_json("GET", url + path, headers=auth_headers(url))
    if status == 401:
        raise CliError("not authorized; run: agent-hub login")
    if status != 200:
        raise CliError("%s returned HTTP %s" % (path, status))
    return payload


# --------------------------------------------------------------------------- commands: auth


def cmd_login(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    cfg = load_config()
    cfg["url"] = url
    save_config(cfg)
    if args.with_token:
        token = sys.stdin.readline().strip()
        if not token.startswith("ah_pat_"):
            raise CliError("expected a personal access token (ah_pat_...) on stdin")
        save_creds(url, {"kind": "pat", "access_token": token, "expires_at": 0, "scope": ""})
        print("Stored personal access token for %s." % _host(url))
        return 0
    status, start = http_json(
        "POST",
        url + "/oauth/device_authorization",
        data={
            "client_id": CLIENT_ID,
            "scope": "catalog:read skills:read mcp skills:draft",
            "resource": url,
        },
    )
    if status != 200 or not isinstance(start, dict):
        raise CliError("device authorization failed (HTTP %s)" % status)
    print(
        "To sign in, open:\n\n    %s\n\nand confirm the code:  %s\n" % (start["verification_uri"], start["user_code"])
    )
    if not args.no_browser:
        with contextlib.suppress(Exception):
            webbrowser.open(start["verification_uri_complete"])
    interval = int(start.get("interval", 5))
    deadline = time.time() + int(start.get("expires_in", 600))
    while time.time() < deadline:
        time.sleep(interval)
        status, payload = http_json(
            "POST",
            url + "/oauth/token",
            data={
                "grant_type": DEVICE_GRANT,
                "client_id": CLIENT_ID,
                "device_code": start["device_code"],
            },
        )
        if status == 200 and isinstance(payload, dict):
            _store_tokens(url, payload)
            me = api(url, "/api/me")
            print(
                "Signed in to %s as %s. Catalogs: %s" % (_host(url), me["login"], ", ".join(me["catalogs"]) or "none")
            )
            return 0
        error = payload.get("error") if isinstance(payload, dict) else None
        if error == "slow_down":
            interval += 5
        elif error != "authorization_pending":
            raise CliError("sign-in failed: %s" % (error or "HTTP %s" % status))
    raise CliError("sign-in timed out; run agent-hub login again")


def cmd_token(args: argparse.Namespace) -> int:
    url = hub_url(getattr(args, "url", None))
    try:
        token = access_token(url)
    except CliError as exc:
        print("agent-hub-token: %s" % exc, file=sys.stderr)
        return 1
    sys.stdout.write(json.dumps({"Authorization": "Bearer " + token}))
    return 0


def cmd_logout(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    creds = load_creds(url)
    if creds and creds.get("kind") == "oauth" and creds.get("refresh_token"):
        with contextlib.suppress(CliError):
            http("POST", url + "/oauth/revoke", data={"client_id": CLIENT_ID, "token": creds["refresh_token"]})
    save_creds(url, None)
    print("Signed out of %s." % _host(url))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    me = api(url, "/api/me")
    creds = load_creds(url) or {}
    print("Hub:       %s" % url)
    print("User:      %s%s" % (me["login"], " (admin)" if me.get("is_admin") else ""))
    print("Auth:      %s" % ("AGENT_HUB_TOKEN" if os.environ.get("AGENT_HUB_TOKEN") else creds.get("kind", "?")))
    print("Scopes:    %s" % " ".join(me.get("scopes", [])))
    print("Catalogs:  %s" % (", ".join(me.get("catalogs", [])) or "none"))
    if creds.get("kind") == "oauth":
        print(
            "Refreshes: automatically (access token valid %d more minutes)"
            % max(0, (int(creds["expires_at"]) - time.time()) // 60)
        )
    return 0


# --------------------------------------------------------------------------- setup-claude


def helper_command() -> str:
    candidate = Path.home() / ".local" / "bin" / "agent-hub-token"
    return str(candidate) if candidate.exists() else "agent-hub-token"


def marketplace_entries(url: str, catalogs: list[str], helper: str) -> dict[str, Any]:
    return {
        "agent-hub-%s" % slug: {
            "source": {"source": "url", "url": "%s/m/%s/marketplace.json" % (url, slug), "headersHelper": helper},
            "autoUpdate": True,
        }
        for slug in catalogs
    }


def merge_claude_settings(
    settings: dict[str, Any], url: str, catalogs: list[str], helper: str, enable: list[str]
) -> dict[str, Any]:
    """Add our marketplaces and enable plugins without removing or overriding the user's own keys."""
    merged = json.loads(json.dumps(settings))
    markets = merged.setdefault("extraKnownMarketplaces", {})
    markets.update(marketplace_entries(url, catalogs, helper))
    plugins = merged.setdefault("enabledPlugins", {})
    for plugin_id in enable:
        plugins.setdefault(plugin_id, True)
    return merged


def show_diff(path: Path, old: str, new: str) -> bool:
    diff = list(difflib.unified_diff(old.splitlines(True), new.splitlines(True), str(path), str(path) + " (new)"))
    if diff:
        sys.stdout.writelines(diff)
        if not diff[-1].endswith("\n"):
            print()
    return bool(diff)


def confirm(args: argparse.Namespace, question: str) -> bool:
    if getattr(args, "yes", False):
        return True
    if not sys.stdin.isatty():
        print("Not a terminal; re-run with --yes to apply.")
        return False
    return input(question + " [y/N] ").strip().lower() in ("y", "yes")


def write_with_backup(path: Path, content: str) -> None:
    if path.exists():
        backup = path.with_name(path.name + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(str(path), str(backup))
        print("Backup: %s" % backup)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def cmd_setup_claude(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    catalogs = [c["slug"] for c in api(url, "/api/catalogs")]
    path = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"
    old = path.read_text() if path.exists() else "{}\n"
    try:
        current = json.loads(old) if old.strip() else {}
    except ValueError as exc:
        raise CliError("%s is not valid JSON; fix it first" % path) from exc
    merged = merge_claude_settings(current, url, catalogs, helper_command(), ["core@agent-hub-standards"])
    new = json.dumps(merged, indent=2) + "\n"
    if not show_diff(path, old, new):
        print("Claude Code is already configured for %s." % _host(url))
        return 0
    if args.dry_run or not confirm(args, "Apply these changes to %s?" % path):
        return 0
    write_with_backup(path, new)
    print("Done. Start a new `claude` session: marketplaces register and `core` installs on startup.")
    print("Enable more plugins with: claude plugin install <plugin>@agent-hub-<catalog>")
    return 0


# --------------------------------------------------------------------------- reload


def claude_json(args: list[str]) -> Any:
    """Run `claude <args> --json` without a terminal and return the parsed output (None when it is not JSON)."""
    exe = shutil.which("claude")
    if not exe:
        raise CliError("Claude Code CLI `claude` not found on PATH")
    proc = subprocess.run(  # nosec B603
        [exe, *args, "--json"], capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False, timeout=600
    )
    return parse_claude_json(proc.stdout)


def parse_claude_json(out: str) -> Any:
    """Lists print indented JSON; `plugin update --json` prints one result line, possibly after progress lines."""
    out = out.strip()
    if not out:
        return None
    for candidate in (out, out.splitlines()[-1]):
        try:
            return json.loads(candidate)
        except ValueError:
            continue
    return None


def claude_run(args: list[str]) -> tuple[bool, str]:
    exe = shutil.which("claude")
    if not exe:
        raise CliError("Claude Code CLI `claude` not found on PATH")
    proc = subprocess.run(  # nosec B603
        [exe, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False, timeout=600
    )
    lines = [ln.strip() for ln in (proc.stdout + proc.stderr).splitlines() if ln.strip()]
    return proc.returncode == 0, lines[-1] if lines else ""


def hub_marketplaces(url: str, listed: Any) -> list[str]:
    """Names of the Claude Code marketplaces this hub serves (their URL is <hub>/m/<catalog>/marketplace.json)."""
    prefix = url.rstrip("/") + "/m/"
    return sorted(m["name"] for m in listed or [] if isinstance(m, dict) and str(m.get("url", "")).startswith(prefix))


def hub_plugins(markets: list[str], installed: Any) -> dict[str, str]:
    """Installed plugin id -> version, for plugins that come from one of `markets`."""
    return {
        str(p["id"]): str(p.get("version", "?"))
        for p in installed or []
        if isinstance(p, dict) and str(p.get("id", "")).rpartition("@")[2] in markets
    }


def update_plugin(plugin_id: str) -> dict[str, Any]:
    result = claude_json(["plugin", "update", plugin_id])
    shown = result.get("shownCommand") if isinstance(result, dict) else None
    # Claude Code asks to confirm the marketplace's headersHelper when it changes. Accept it only when it is
    # exactly our own token helper; anything else is left for the user to confirm interactively.
    if isinstance(shown, dict) and shown.get("sha256") and "agent-hub-token" in str(shown.get("command", "")):
        result = claude_json(["plugin", "update", plugin_id, "--accept-command", str(shown["sha256"])])
    if isinstance(result, dict):
        return dict(result)
    return {"outcome": "error", "message": "no result from claude"}


def ensure_signed_in(url: str, allow_login: bool) -> None:
    try:
        access_token(url)
    except CliError as exc:
        if not allow_login:
            raise
        print("%s: signing in first." % str(exc).split(";")[0])
        cmd_login(argparse.Namespace(url=url, with_token=False, no_browser=False))


def cmd_reload(args: argparse.Namespace) -> int:
    """Sign in if needed, refresh the hub marketplaces and update every installed hub plugin in one go."""
    url = hub_url(args.url)
    ensure_signed_in(url, not args.no_login)
    markets = hub_marketplaces(url, claude_json(["plugin", "marketplace", "list"]))
    if not markets:
        raise CliError("no Agent Hub marketplace is configured in Claude Code; run: agent-hub setup-claude")
    failures = 0
    for name in markets:
        ok, last = claude_run(["plugin", "marketplace", "update", name])
        failures += not ok
        print("%-8s marketplace %s%s" % ("ok" if ok else "FAILED", name, "" if ok else ": " + last))
    installed = hub_plugins(markets, claude_json(["plugin", "list"]))
    changed = 0
    for plugin_id in sorted(installed):
        result = update_plugin(plugin_id)
        old, new = result.get("oldVersion", installed[plugin_id]), result.get("newVersion")
        if result.get("outcome") != "ok":
            failures += 1
            print("FAILED   %s: %s" % (plugin_id, result.get("message") or result.get("error") or "update failed"))
        elif new and new != old:
            changed += 1
            print("updated  %s %s -> %s" % (plugin_id, old, new))
        else:
            print("current  %s %s" % (plugin_id, old))
    if args.codex:
        cmd_setup_codex(argparse.Namespace(url=url, skills_dir=None, write_mcp=False))
    if changed:
        print("\n%d plugin(s) updated. Restart Claude Code, or run /reload-plugins in an open session." % changed)
    else:
        print("\nEverything is up to date.")
    return 1 if failures else 0


# --------------------------------------------------------------------------- setup-codex


def download_bundle(url: str, catalog: str) -> bytes:
    status, raw, _ = http("GET", "%s/skills/%s/bundle.zip" % (url, catalog), headers=auth_headers(url), timeout=60)
    if status != 200:
        raise CliError("bundle for %s returned HTTP %s (does your sign-in include skills:read?)" % (catalog, status))
    return raw


def sync_skill_dirs(target: Path, bundles: dict[str, bytes]) -> tuple[list[str], list[str]]:
    """Extract bundles into target; only folders carrying our marker are ever replaced or removed."""
    target.mkdir(parents=True, exist_ok=True)
    wanted: dict[str, tuple[str, dict[str, bytes]]] = {}
    for catalog, data in bundles.items():
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                parts = Path(info.filename).parts
                if len(parts) < 2 or ".." in parts or info.filename.startswith("/"):
                    continue
                name = parts[0]
                if name in wanted and wanted[name][0] != catalog:
                    name = "%s-%s" % (catalog, name)
                wanted.setdefault(name, (catalog, {}))[1]["/".join(parts[1:])] = zf.read(info)
    written, skipped = [], []
    for name, (catalog, files) in sorted(wanted.items()):
        folder = target / name
        if folder.exists() and not (folder / MANAGED_MARKER).exists():
            skipped.append(name)  # user-owned folder: never touch
            continue
        if folder.exists():
            shutil.rmtree(str(folder))
        for rel, data in files.items():
            dest = folder / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        (folder / MANAGED_MARKER).write_text(json.dumps({"catalog": catalog, "synced_at": int(time.time())}) + "\n")
        written.append(name)
    for folder in target.iterdir():
        if folder.is_dir() and (folder / MANAGED_MARKER).exists() and folder.name not in wanted:
            shutil.rmtree(str(folder))
    return written, skipped


CODEX_BLOCK = """
# agent-hub (added by `agent-hub setup-codex`)
[mcp_servers.agent-hub]
url = "{url}/mcp"
"""


def cmd_setup_codex(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    catalogs = [c["slug"] for c in api(url, "/api/catalogs")]
    bundles = {c: download_bundle(url, c) for c in catalogs}
    target = Path(args.skills_dir).expanduser() if args.skills_dir else Path.home() / ".agents" / "skills"
    written, skipped = sync_skill_dirs(target, bundles)
    print("Synced %d skills into %s" % (len(written), target))
    if skipped:
        print("Left untouched (not managed by agent-hub): %s" % ", ".join(skipped))
    config = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
    block = CODEX_BLOCK.format(url=url)
    existing = config.read_text() if config.exists() else ""
    if "[mcp_servers.agent-hub]" in existing:
        print("Codex MCP server already configured in %s" % config)
    elif args.write_mcp:
        write_with_backup(config, existing.rstrip("\n") + "\n" + block)
        print("Added the Agent Hub MCP server to %s. Sign in with: codex mcp login agent-hub" % config)
    else:
        print("Optional MCP server for Codex (add to %s, then run `codex mcp login agent-hub`):%s" % (config, block))
    return 0


# --------------------------------------------------------------------------- init-repo


def detect_stacks(root: Path) -> list[str]:
    stacks: list[str] = []
    skip = {"node_modules", ".git", "bin", "obj", ".venv", "dist", "build"}

    def files(pattern: str) -> list[Path]:
        return [p for p in root.rglob(pattern) if not skip.intersection(p.relative_to(root).parts)][:200]

    csproj = files("*.csproj")
    if csproj:
        stacks.append("stack-dotnet")
    for pkg in files("package.json"):
        with contextlib.suppress(ValueError, OSError):
            data = json.loads(pkg.read_text())
            deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
            if "react" in deps:
                stacks.append("stack-react")
                break
    text = ""
    for p in csproj + files("appsettings*.json"):
        with contextlib.suppress(OSError, UnicodeDecodeError):
            text += p.read_text()
    if "SqlServer" in text or ("Server=" in text and "Initial Catalog" in text):
        stacks.append("stack-sqlserver")
    if "Npgsql" in text or ("Host=" in text and "Username=" in text):
        stacks.append("stack-postgres")
    return sorted(set(stacks))


def managed_block(existing: str, block: str) -> str:
    wrapped = "%s\n%s\n%s" % (BLOCK_START, block.strip(), BLOCK_END)
    if BLOCK_START in existing and BLOCK_END in existing:
        head, rest = existing.split(BLOCK_START, 1)
        _, tail = rest.split(BLOCK_END, 1)
        return head + wrapped + tail
    return (existing.rstrip() + "\n\n" if existing.strip() else "") + wrapped + "\n"


def core_template(url: str, name: str) -> str:
    """Read templates/<name> from the current core plugin archive."""
    doc = api(url, "/m/standards/marketplace.json")
    core = next((p for p in doc.get("plugins", []) if p.get("name") == "core"), None)
    if core is None:
        raise CliError("core plugin is not published yet")
    status, raw, _ = http("GET", core["source"]["url"], headers=auth_headers(url), timeout=60)
    if status != 200:
        raise CliError("could not download core plugin (HTTP %s)" % status)
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        for candidate in zf.namelist():
            if candidate.endswith("templates/" + name):
                return zf.read(candidate).decode()
    raise CliError("templates/%s not found in core plugin" % name)


def cmd_init_repo(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    root = Path(args.path).resolve()
    if not root.is_dir():
        raise CliError("%s is not a directory" % root)
    stacks = detect_stacks(root)
    readable = [c["slug"] for c in api(url, "/api/catalogs")]
    client = args.client
    if client and not client.startswith("client-"):
        client = "client-" + client
    if client and client not in readable:
        raise CliError("catalog %s not found or not readable" % client)
    catalogs = ["standards"] + ([client] if client else [])
    enable = ["core@agent-hub-standards"] + ["%s@agent-hub-standards" % s for s in stacks]
    if client:
        enable.append("%s@agent-hub-%s" % (client, client))
    print("Detected stacks: %s" % (", ".join(stacks) or "none"))
    print("Plugins to enable: %s" % ", ".join(enable))

    changes: list[tuple[Path, str, str]] = []
    settings_path = root / ".claude" / "settings.json"
    old = settings_path.read_text() if settings_path.exists() else ""
    current = json.loads(old) if old.strip() else {}
    merged = merge_claude_settings(current, url, catalogs, "agent-hub-token", enable)
    if args.cloud_sync:
        script, content = add_cloud_sync(merged, root, url, catalogs)
        changes.append((script, script.read_text() if script.exists() else "", content))
    changes.append((settings_path, old, json.dumps(merged, indent=2) + "\n"))
    block = (
        core_template(url, "CLAUDE.md")
        .replace("{{STACKS}}", ", ".join(stacks) or "none")
        .replace("{{CLIENT}}", client or "none")
    )
    for name in ("CLAUDE.md", "AGENTS.md"):
        path = root / name
        before = path.read_text() if path.exists() else ""
        changes.append((path, before, managed_block(before, block)))

    pending = [(p, o, n) for p, o, n in changes if o != n]
    for path, before, after in pending:
        show_diff(path, before, after)
    if not pending:
        print("Repository already up to date.")
        return 0
    if args.dry_run or not confirm(args, "Write %d file(s)?" % len(pending)):
        return 0
    for path, _, after in pending:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(after)
        if path.suffix == ".sh":
            path.chmod(0o755)
        print("Wrote %s" % path.relative_to(root))
    print("Review with `git diff`, then commit. Teammates get the plugins after trusting the folder in Claude Code.")
    return 0


CLOUD_SYNC = """#!/bin/sh
# Agent Hub cloud sync (written by `agent-hub init-repo --cloud-sync`).
# Runs only in claude.ai/code cloud sessions: downloads the hub skill bundles into .claude/skills/
# and asks Claude Code to reload skills. Locally, plugins from the hub marketplace already provide them.
# Needs: network access to the hub host, and either an API credential for that host (Pro/Max cloud
# environments attach it automatically) or AGENT_HUB_TOKEN in the environment.
[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0
HUB="${AGENT_HUB_URL:-%(url)s}"
CATALOGS="%(catalogs)s"
DEST="${CLAUDE_PROJECT_DIR:-.}/.claude/skills"
TMP="$(mktemp -d)"
mkdir -p "$DEST"
for c in $CATALOGS; do
  if [ -n "$AGENT_HUB_TOKEN" ]; then
    curl -fsS -H "Authorization: Bearer $AGENT_HUB_TOKEN" "$HUB/skills/$c/bundle.zip" -o "$TMP/$c.zip" || continue
  else
    curl -fsS "$HUB/skills/$c/bundle.zip" -o "$TMP/$c.zip" || continue
  fi
  mkdir -p "$TMP/$c" && python3 -m zipfile -e "$TMP/$c.zip" "$TMP/$c" 2>/dev/null || continue
  for dir in "$TMP/$c"/*/; do
    name="$(basename "$dir")"
    target="$DEST/$name"
    if [ -e "$target" ] && [ ! -f "$target/.agent-hub" ]; then continue; fi
    rm -rf "$target" && cp -R "$dir" "$target" && echo "$c" > "$target/.agent-hub"
    grep -qx ".claude/skills/$name/" "${CLAUDE_PROJECT_DIR:-.}/.git/info/exclude" 2>/dev/null \\
      || echo ".claude/skills/$name/" >> "${CLAUDE_PROJECT_DIR:-.}/.git/info/exclude" 2>/dev/null || true
  done
done
rm -rf "$TMP"
printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","reloadSkills":true}}\\n'
exit 0
"""


def add_cloud_sync(settings: dict[str, Any], root: Path, url: str, catalogs: list[str]) -> tuple[Path, str]:
    script = root / ".claude" / "hooks" / "agent-hub-cloud-sync.sh"
    content = CLOUD_SYNC % {"url": url, "catalogs": " ".join(catalogs)}
    command = '"$CLAUDE_PROJECT_DIR"/.claude/hooks/agent-hub-cloud-sync.sh'
    hooks = settings.setdefault("hooks", {}).setdefault("SessionStart", [])
    if not any(h.get("command") == command for m in hooks for h in m.get("hooks", [])):
        hooks.append(
            {
                "matcher": "startup|resume|clear|compact",
                "hooks": [{"type": "command", "command": command, "timeout": 120}],
            }
        )
    return script, content


# --------------------------------------------------------------------------- push-claude-skills


def _multipart(files: list[tuple[str, bytes]]) -> tuple[bytes, str]:
    boundary = "agenthub" + uuid.uuid4().hex
    out = io.BytesIO()
    for name, data in files:
        out.write(
            (
                '--%s\r\nContent-Disposition: form-data; name="files[]"; filename="%s"\r\n'
                "Content-Type: application/octet-stream\r\n\r\n" % (boundary, name)
            ).encode()
        )
        out.write(data)
        out.write(b"\r\n")
    out.write(("--%s--\r\n" % boundary).encode())
    return out.getvalue(), "multipart/form-data; boundary=" + boundary


def cmd_push_claude_skills(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise CliError("set ANTHROPIC_API_KEY (your own key; the hub never stores it)")
    api_base = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    status, listing = http_json("GET", api_base + "/v1/skills?source=custom&limit=100", headers=headers)
    if status != 200 or not isinstance(listing, dict):
        raise CliError("listing Claude skills failed (HTTP %s)" % status)
    existing = {s.get("display_name"): s.get("id") for s in listing.get("data", [])}
    with zipfile.ZipFile(io.BytesIO(download_bundle(url, args.catalog))) as zf:
        skills: dict[str, list[tuple[str, bytes]]] = {}
        for info in zf.infolist():
            if not info.is_dir():
                skills.setdefault(info.filename.split("/", 1)[0], []).append((info.filename, zf.read(info)))
    for name, files in sorted(skills.items()):
        body, ctype = _multipart(files)
        skill_id = existing.get(name)
        path = "/v1/skills/%s/versions" % skill_id if skill_id else "/v1/skills"
        if args.dry_run:
            print("%s %s (%d files)" % ("update" if skill_id else "create", name, len(files)))
            continue
        status, raw, _ = http(
            "POST", api_base + path, body=body, headers=dict(headers, **{"Content-Type": ctype}), timeout=120
        )
        print("%s %s: HTTP %s" % ("updated" if skill_id else "created", name, status))
        if status >= 300:
            print(raw.decode(errors="replace")[:300], file=sys.stderr)
    return 0


# --------------------------------------------------------------------------- inbox: save, import, export-plugin

SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SKIP_NAMES = {".git", ".svn", "__pycache__", "node_modules", ".DS_Store", MANAGED_MARKER, ".venv"}
MAX_SKILL_BYTES = 5 * 1024 * 1024


def content_digest(files: dict[str, bytes]) -> str:
    """Same value the hub stores for drafts: paths plus contents, independent of zip layout."""
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.encode() + b"\0" + hashlib.sha256(files[path]).digest())
    return digest.hexdigest()


def frontmatter_field(text: str, key: str) -> str | None:
    """Read one top-level scalar from SKILL.md frontmatter (stdlib only; the hub does the full YAML parse)."""
    if not text.startswith("---"):
        return None
    block = text[3:].split("\n---", 1)[0]
    match = re.search(r"^%s:[ \t]*(.*?)[ \t]*$" % re.escape(key), block, re.MULTILINE)
    if not match:
        return None
    value = match.group(1)
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        value = value[1:-1]
    return value or None


def read_skill_dir(folder: Path) -> tuple[dict[str, bytes], list[str]]:
    """Files of a skill folder (relative POSIX paths). Symlinked files inside it are skipped and reported."""
    files: dict[str, bytes] = {}
    skipped: list[str] = []
    total = 0
    for dirpath, dirnames, filenames in os.walk(str(folder)):
        base = Path(dirpath)
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_NAMES and not (base / d).is_symlink())
        for name in sorted(filenames):
            path = base / name
            rel = path.relative_to(folder).as_posix()
            if name in SKIP_NAMES:
                continue
            if path.is_symlink():
                skipped.append(rel)
                continue
            files[rel] = path.read_bytes()
            total += len(files[rel])
            if total > MAX_SKILL_BYTES:  # stop reading; LocalSkill.problem() reports the size
                return files, skipped
    return files, skipped


def skill_zip(name: str, files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in sorted(files):
            zf.writestr(zipfile.ZipInfo("%s/%s" % (name, rel), (1980, 1, 1, 0, 0, 0)), files[rel])
    return out.getvalue()


def files_from_zip(data: bytes) -> dict[str, bytes]:
    """Files of a .skill zip with the single top folder (if any) removed."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = [
            i.filename
            for i in zf.infolist()
            if not i.is_dir() and not i.filename.startswith("__MACOSX/") and not i.filename.endswith(".DS_Store")
        ]
        tops = {n.split("/", 1)[0] for n in names}
        prefix = "" if "SKILL.md" in names or len(tops) != 1 else next(iter(tops)) + "/"
        return {n[len(prefix) :]: zf.read(n) for n in names if n.startswith(prefix)}


class LocalSkill:
    def __init__(self, source: str, files: dict[str, bytes], skipped: list[str] | None = None) -> None:
        self.source = source
        self.files = files
        self.skipped = skipped or []
        text = files.get("SKILL.md", b"").decode("utf-8", errors="replace")
        self.name = frontmatter_field(text, "name") or ""
        self.description = frontmatter_field(text, "description") or ""
        self.digest = content_digest(files)

    def problem(self) -> str | None:
        if "SKILL.md" not in self.files:
            return "no SKILL.md"
        if not SKILL_NAME_RE.match(self.name):
            return "frontmatter name missing or not lowercase kebab-case"
        if len(self.description) < 10 and not re.search(r"^description:[ \t]*[>|]", self._front(), re.MULTILINE):
            return "frontmatter description missing (say when to use the skill)"
        if sum(len(v) for v in self.files.values()) > MAX_SKILL_BYTES:
            return "larger than 5 MB"
        return None

    def _front(self) -> str:
        text = self.files.get("SKILL.md", b"").decode("utf-8", errors="replace")
        return text[3:].split("\n---", 1)[0] if text.startswith("---") else ""

    def archive(self) -> bytes:
        return skill_zip(self.name, self.files)


def load_local_skill(path: Path) -> LocalSkill:
    if path.is_file():
        return LocalSkill(str(path), files_from_zip(path.read_bytes()))
    files, skipped = read_skill_dir(path)
    return LocalSkill(str(path), files, skipped)


def default_skill_dirs() -> list[Path]:
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    return [claude / "skills", codex / "skills", Path.home() / ".agents" / "skills"]


def find_skills(paths: list[Path]) -> tuple[list[Path], list[Path]]:
    """Skill folders and .skill files under `paths`. Second list: folders synced from the hub (never imported)."""
    found: list[Path] = []
    managed: list[Path] = []
    seen: set[str] = set()

    def add(candidate: Path) -> None:
        key = str(candidate.resolve())
        if key in seen:
            return
        seen.add(key)
        if candidate.is_dir() and (candidate / MANAGED_MARKER).exists():
            managed.append(candidate)
        else:
            found.append(candidate)

    for path in paths:
        if (path.is_file() and path.suffix in (".skill", ".zip")) or (path / "SKILL.md").is_file():
            add(path)
        elif path.is_dir():
            for child in sorted(path.iterdir()):
                if (child / "SKILL.md").is_file() or (child.is_file() and child.suffix == ".skill"):
                    add(child)
    return found, managed


def hub_skill_digests(url: str) -> dict[str, set[str]]:
    """name -> content digests of every skill the hub serves to you."""
    out: dict[str, set[str]] = {}
    for catalog in [c["slug"] for c in api(url, "/api/catalogs")]:
        with zipfile.ZipFile(io.BytesIO(download_bundle(url, catalog))) as zf:
            folders: dict[str, dict[str, bytes]] = {}
            for info in zf.infolist():
                if not info.is_dir() and "/" in info.filename:
                    top, rel = info.filename.split("/", 1)
                    folders.setdefault(top, {})[rel] = zf.read(info)
        for files in folders.values():
            text = files.get("SKILL.md", b"").decode("utf-8", errors="replace")
            name = frontmatter_field(text, "name")
            if name:
                out.setdefault(name, set()).add(content_digest(files))
    return out


def inbox_digests(url: str) -> dict[str, str]:
    status, payload = http_json("GET", url + "/api/drafts", headers=auth_headers(url))
    if status == 403:
        raise CliError(DRAFT_SCOPE_HELP)
    if status != 200 or not isinstance(payload, list):
        raise CliError("/api/drafts returned HTTP %s" % status)
    return {d["name"]: d["sha256"] for d in payload}


DRAFT_SCOPE_HELP = (
    "your sign-in cannot save drafts (scope skills:draft): run `agent-hub login` again, "
    "or use a token that includes skills:draft"
)


def upload_draft(url: str, skill: LocalSkill, note: str) -> dict[str, Any]:
    boundary = "agenthub" + uuid.uuid4().hex
    body = io.BytesIO()
    body.write(('--%s\r\nContent-Disposition: form-data; name="note"\r\n\r\n' % boundary).encode())
    body.write(note[:500].encode() + b"\r\n")
    body.write(
        (
            '--%s\r\nContent-Disposition: form-data; name="file"; filename="%s.skill"\r\n'
            "Content-Type: application/zip\r\n\r\n" % (boundary, skill.name)
        ).encode()
    )
    body.write(skill.archive() + b"\r\n")
    body.write(("--%s--\r\n" % boundary).encode())
    headers = dict(auth_headers(url), **{"Content-Type": "multipart/form-data; boundary=" + boundary})
    status, raw, _ = http("POST", url + "/api/drafts", body=body.getvalue(), headers=headers, timeout=60)
    if status == 403:
        raise CliError(DRAFT_SCOPE_HELP)
    try:
        payload = json.loads(raw.decode() or "null")
    except ValueError:
        payload = None
    if status != 200 or not isinstance(payload, dict):
        detail = payload.get("detail") if isinstance(payload, dict) else None
        raise CliError("%s: %s" % (skill.name or skill.source, detail or "HTTP %s" % status))
    return payload


def cmd_save(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    path = Path(args.path).expanduser()
    if not path.exists():
        raise CliError("%s does not exist" % path)
    if path.is_dir() and not (path / "SKILL.md").is_file():
        raise CliError("%s has no SKILL.md; pass a skill folder or a .skill file" % path)
    skill = load_local_skill(path)
    problem = skill.problem()
    if problem:
        raise CliError("%s: %s" % (path, problem))
    if skill.skipped:
        print("Skipped symlinks: %s" % ", ".join(skill.skipped))
    result = upload_draft(url, skill, args.note or "")
    print("%s %s: %s" % (result["status"].capitalize(), result["name"], result["review_url"]))
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    roots = [Path(p).expanduser() for p in args.paths] or default_skill_dirs()
    candidates, managed = find_skills([r for r in roots if r.exists()])
    if not candidates:
        print("No skills found in: %s" % ", ".join(str(r) for r in roots))
        return 0
    in_hub = hub_skill_digests(url)
    in_inbox = inbox_digests(url)
    to_upload: list[LocalSkill] = []
    first_by_name: dict[str, LocalSkill] = {}
    rows: list[tuple[str, str, str]] = []
    for path in candidates:
        skill = load_local_skill(path)
        problem = skill.problem()
        if problem:
            rows.append((skill.name or path.name, "invalid: " + problem, skill.source))
            continue
        earlier = first_by_name.get(skill.name)
        if earlier is not None:
            same = "same content" if earlier.digest == skill.digest else "different content, kept the first"
            rows.append((skill.name, "duplicate (%s)" % same, skill.source))
            continue
        first_by_name[skill.name] = skill
        if skill.digest in in_hub.get(skill.name, set()):
            rows.append((skill.name, "already in the hub", skill.source))
        elif in_inbox.get(skill.name) == skill.digest:
            rows.append((skill.name, "already in your inbox", skill.source))
        else:
            rows.append((skill.name, "changed vs hub" if skill.name in in_hub else "new", skill.source))
            to_upload.append(skill)
    for path in managed:
        rows.append((path.name, "synced from the hub (skipped)", str(path)))
    width = max(len(r[0]) for r in rows)
    status_width = max(len(r[1]) for r in rows)
    for name, status, source in rows:
        print("%s  %s  %s" % (name.ljust(width), status.ljust(status_width), source))
    if not to_upload:
        print("\nNothing to import.")
        return 0
    print("\n%d skill(s) to save as drafts in your inbox. Nothing is published until you review them." % len(to_upload))
    if args.dry_run or not confirm(args, "Upload them now?"):
        return 0
    failed = 0
    for skill in to_upload:
        try:
            result = upload_draft(url, skill, "Imported by agent-hub from %s" % skill.source)
            print("%s %s" % (result["status"], result["name"]))
        except CliError as exc:
            failed += 1
            print("failed  %s" % exc, file=sys.stderr)
    print("\nReview and publish them at %s/inbox" % url)
    return 1 if failed else 0


def plugin_root(names: list[str]) -> str:
    manifests = [n for n in names if n.endswith(".claude-plugin/plugin.json") and n.count("/") <= 2]
    if ".claude-plugin/plugin.json" in manifests:
        return ""
    if len(manifests) == 1:
        return manifests[0][: -len(".claude-plugin/plugin.json")]
    raise CliError("archive has no .claude-plugin/plugin.json")


def cmd_export_plugin(args: argparse.Namespace) -> int:
    url = hub_url(args.url)
    catalog, _, plugin = args.plugin.partition("/")
    if not plugin:
        catalog, plugin = "standards", catalog
    listed = [p for p in api(url, "/api/catalogs/%s/plugins" % urllib.parse.quote(catalog)) if p["name"] == plugin]
    if not listed:
        raise CliError("plugin %s not found in %s" % (plugin, catalog))
    target = Path(args.dir).expanduser() if args.dir else Path("plugins") / plugin
    if not args.dir and not target.is_dir():
        raise CliError("%s not found; pass the plugin folder of your git checkout as DIR" % target)
    status, raw, _ = http("GET", listed[0]["archive_url"], headers=auth_headers(url), timeout=60)
    if status != 200:
        raise CliError("download failed (HTTP %s)" % status)
    if hashlib.sha256(raw).hexdigest() != listed[0]["sha256"]:
        raise CliError("downloaded archive does not match its sha256")
    changes: list[tuple[Path, bytes]] = []
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = [i.filename for i in zf.infolist() if not i.is_dir()]
        root = plugin_root(names)
        remote = set()
        for name in names:
            rel = name[len(root) :]
            parts = Path(rel).parts
            if not name.startswith(root) or not rel or ".." in parts or rel.startswith("/") or "\\" in rel:
                continue
            remote.add(rel)
            data = zf.read(name)
            dest = target / rel
            if not dest.exists() or dest.read_bytes() != data:
                changes.append((dest, data))
    local_only = sorted(
        p.relative_to(target).as_posix()
        for p in target.rglob("*")
        if target.exists() and p.is_file() and p.relative_to(target).as_posix() not in remote
    )
    print("%s/%s %s -> %s" % (catalog, plugin, listed[0]["version"], target))
    for dest, _ in changes:
        print("  %s %s" % ("update" if dest.exists() else "add   ", dest.relative_to(target).as_posix()))
    if local_only:
        print("Only in %s (left as is): %s" % (target, ", ".join(local_only)))
    if not changes:
        print("Already up to date.")
        return 0
    if args.dry_run or not confirm(args, "Write %d file(s)?" % len(changes)):
        return 0
    for dest, data in changes:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    print("Done. Review with `git diff`, then commit so the next release keeps these files.")
    return 0


# --------------------------------------------------------------------------- main


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agent-hub", description="Agent Hub CLI")
    p.add_argument("--url", help="hub URL (default: saved config or AGENT_HUB_URL)")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("login", help="sign in with a device code (opens the browser)")
    s.add_argument("--no-browser", action="store_true")
    s.add_argument("--with-token", action="store_true", help="read a personal access token from stdin (CI, servers)")
    s.set_defaults(func=cmd_login)
    sub.add_parser("logout", help="revoke and forget stored tokens").set_defaults(func=cmd_logout)
    sub.add_parser("status", help="show user, catalogs and token state").set_defaults(func=cmd_status)
    sub.add_parser("token", help="print the Claude Code headersHelper JSON").set_defaults(func=cmd_token)
    s = sub.add_parser(
        "reload", help="sign in if needed, refresh the hub marketplaces and update all installed hub plugins"
    )
    s.add_argument("--no-login", action="store_true", help="fail instead of opening the browser when signed out")
    s.add_argument("--codex", action="store_true", help="also re-sync the Codex skills (~/.agents/skills)")
    s.set_defaults(func=cmd_reload)
    s = sub.add_parser("setup-claude", help="add Agent Hub marketplaces to ~/.claude/settings.json")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(func=cmd_setup_claude)
    s = sub.add_parser("setup-codex", help="sync skills into ~/.agents/skills and print the Codex MCP config")
    s.add_argument("--skills-dir")
    s.add_argument("--write-mcp", action="store_true", help="append the MCP server to ~/.codex/config.toml")
    s.set_defaults(func=cmd_setup_codex)
    s = sub.add_parser("init-repo", help="wire a repository: .claude/settings.json, CLAUDE.md, AGENTS.md")
    s.add_argument("path", nargs="?", default=".")
    s.add_argument("--client", help="client slug, e.g. pils")
    s.add_argument(
        "--cloud-sync",
        action="store_true",
        help="add a SessionStart hook that loads hub skills in claude.ai/code cloud sessions",
    )
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(func=cmd_init_repo)
    s = sub.add_parser("save", help="save one skill folder or .skill file as a draft in your hub inbox")
    s.add_argument("path")
    s.add_argument("--note", help="note shown when you review the draft")
    s.set_defaults(func=cmd_save)
    s = sub.add_parser(
        "import",
        help="save every local skill the hub does not have yet as drafts (default: ~/.claude, ~/.codex, ~/.agents)",
    )
    s.add_argument("paths", nargs="*", help="skill folders, folders of skills, or .skill files")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(func=cmd_import)
    s = sub.add_parser("export-plugin", help="write a plugin's current hub version into your git checkout")
    s.add_argument("plugin", help="catalog/plugin, e.g. standards/core (catalog defaults to standards)")
    s.add_argument("dir", nargs="?", help="plugin folder to update (default: plugins/<plugin>)")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(func=cmd_export_plugin)
    s = sub.add_parser("push-claude-skills", help="upload a catalog's skills to the Claude API Skills endpoint")
    s.add_argument("--catalog", default="standards")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(func=cmd_push_claude_skills)
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if Path(sys.argv[0]).name == "agent-hub-token" and not argv:
        return cmd_token(argparse.Namespace(url=None))
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except CliError as exc:
        print("agent-hub: %s" % exc, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
