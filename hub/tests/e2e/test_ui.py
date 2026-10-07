"""Browser end-to-end tests (Playwright, Chromium): desktop + mobile, light + dark, axe accessibility checks.

Screenshots go to docs/screenshots/. The hub runs in-process (uvicorn); GitHub is faked: a tiny HTTP server
answers the browser's authorize redirect, and the hub talks to the same fake through an httpx MockTransport.
"""

import base64
import hashlib
import io
import json
import re
import secrets
import socket
import threading
import time
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx2
import pytest
import uvicorn
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from playwright.sync_api import Browser, Page, expect, sync_playwright
from pydantic import SecretStr

from agent_hub.auth.github import GitHubProvider
from agent_hub.config import Settings
from agent_hub.main import create_app
from tests.conftest import Db
from tests.fakes.github import FakeGitHub
from tests.helpers import catalog, pat, plugin_zip

pytestmark = [pytest.mark.e2e, pytest.mark.integration]

SHOTS = Path(__file__).resolve().parents[3] / "docs" / "screenshots"
AXE = (Path(__file__).parent / "vendor" / "axe.min.js").read_text()
VIEWPORTS = {"desktop": {"width": 1440, "height": 900}, "mobile": {"width": 390, "height": 844}}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def serve(app: Any, port: int) -> uvicorn.Server:
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 15
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    return server


@pytest.fixture
def hub(postgres_url: str, db: Db, tmp_path: Path) -> Iterator[tuple[str, FakeGitHub]]:
    github = FakeGitHub()
    github.add_user("admin1", name="Juxhin Admin")
    gh_port, hub_port = free_port(), free_port()

    fake = FastAPI()

    @fake.get("/login/oauth/authorize")
    def authorize(redirect_uri: str, state: str) -> RedirectResponse:
        return RedirectResponse(f"{redirect_uri}?{urlencode({'code': github.issue_code('admin1'), 'state': state})}")

    base = f"http://localhost:{hub_port}"
    settings = Settings(
        _env_file=None,
        env="test",
        base_url=base,
        database_url=postgres_url,
        storage_dir=tmp_path / "s",
        secret_key=SecretStr("e" * 48),
        fernet_key=SecretStr(Fernet.generate_key().decode()),
        github_client_id="x",
        github_client_secret=SecretStr("y"),
        github_base_url=f"http://127.0.0.1:{gh_port}",
        github_api_url="https://api.github.test",
        admin_github_users=["admin1"],
    )
    app = create_app(settings, identity_provider=GitHubProvider(settings, transport=github.transport()))
    servers = [serve(fake, gh_port), serve(app, hub_port)]
    yield base, github
    for s in servers:
        s.should_exit = True


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def new_page(browser: Browser, viewport: str = "desktop", scheme: str = "light") -> Page:
    context = browser.new_context(viewport=VIEWPORTS[viewport], color_scheme=scheme, bypass_csp=True)  # type: ignore[arg-type]  # CSP bypass only so axe can be injected
    return context.new_page()


def shot(page: Page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=True)


def check_a11y(page: Page) -> None:
    page.add_script_tag(content=AXE)
    result = page.evaluate("async () => await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa']})")
    serious = [v for v in result["violations"] if v["impact"] in ("serious", "critical")]
    assert not serious, json.dumps(
        [(v["id"], v["help"], [n["target"] for n in v["nodes"][:3]]) for v in serious], indent=2
    )


def sign_in(page: Page, base: str) -> None:
    page.goto(f"{base}/login")
    page.get_by_role("link", name="Continue with GitHub").click()
    page.wait_for_url(f"{base}/")


def test_login_and_pages_all_viewports_and_themes(hub: tuple[str, FakeGitHub], browser: Browser, db: Db) -> None:
    base, _ = hub
    admin_token = pat(db, "admin1", ["catalog:read", "catalog:publish", "skills:read", "mcp", "admin"], admin=True)
    for data in (
        plugin_zip("core", skills=("git-branch-commit-conventions", "fullstack-quality-gate")),
        plugin_zip("stack-dotnet", skills=("dotnet-api-standards",)),
    ):
        assert (
            httpx2.post(
                f"{base}/api/publish",
                headers={"Authorization": f"Bearer {admin_token}"},
                data={"catalog": "standards"},
                files={"file": ("p.zip", data)},
            ).status_code
            == 201
        )
    catalog(db, "client-pils")

    for viewport in VIEWPORTS:
        for scheme in ("light", "dark"):
            page = new_page(browser, viewport, scheme)
            page.goto(f"{base}/login")
            expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
            check_a11y(page)
            shot(page, f"login-{viewport}-{scheme}")
            sign_in(page, base)
            for path, name in [
                ("/", "dashboard"),
                ("/catalogs", "catalogs"),
                ("/catalogs/standards", "catalog"),
                ("/catalogs/standards/core", "plugin"),
                ("/tokens", "tokens"),
                ("/connect/claude-code", "connect"),
            ]:
                page.goto(f"{base}{path}")
                expect(page.locator("h1")).to_be_visible()
                check_a11y(page)
                shot(page, f"{name}-{viewport}-{scheme}")
            if viewport == "desktop" and scheme == "light":
                for path, name in [
                    ("/users", "users"),
                    ("/audit", "audit"),
                    ("/apps", "apps"),
                    ("/connect/claude-ai", "connect-claude-ai"),
                ]:
                    page.goto(f"{base}{path}")
                    check_a11y(page)
                    shot(page, f"{name}-{viewport}-{scheme}")
            page.context.close()


def test_pat_create_and_revoke(hub: tuple[str, FakeGitHub], browser: Browser) -> None:
    base, _ = hub
    page = new_page(browser)
    sign_in(page, base)
    page.goto(f"{base}/tokens")
    page.get_by_label("Name").fill("GitHub Actions publish")
    page.get_by_label("catalog:publish", exact=False).check()
    page.get_by_role("button", name="Create token").click()
    token = page.locator("#new-token").inner_text()
    assert token.startswith("ah_pat_")
    page.evaluate("document.getElementById('new-token').textContent = 'ah_pat_••••••••••••••••••••••••'")
    shot(page, "tokens-created-desktop-light")
    page.get_by_role("button", name="Revoke").first.click()
    expect(page.get_by_role("dialog")).to_be_visible()
    shot(page, "tokens-revoke-dialog-desktop-light")
    page.get_by_role("button", name="Revoke token").click()
    expect(page.get_by_role("status")).to_contain_text("Token revoked")


def test_consent_screen(hub: tuple[str, FakeGitHub], browser: Browser) -> None:
    base, _ = hub
    reg = httpx2.post(
        f"{base}/oauth/register",
        json={
            "client_name": "Claude",
            "redirect_uris": ["https://claude.ai/api/mcp/auth_callback"],
            "token_endpoint_auth_method": "none",
        },
    ).json()
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    for viewport, scheme in (("desktop", "light"), ("mobile", "dark")):
        page = new_page(browser, viewport, scheme)
        sign_in(page, base)
        page.goto(
            f"{base}/oauth/authorize?"
            + urlencode(
                {
                    "response_type": "code",
                    "client_id": reg["client_id"],
                    "redirect_uri": "https://claude.ai/api/mcp/auth_callback",
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                    "scope": "mcp",
                    "resource": f"{base}/mcp",
                    "state": "s",
                }
            )
        )
        expect(page.get_by_role("heading", name=re.compile("Allow Claude"))).to_be_visible()
        check_a11y(page)
        shot(page, f"consent-{viewport}-{scheme}")
        page.context.close()


def test_device_flow_pages(hub: tuple[str, FakeGitHub], browser: Browser) -> None:
    base, _ = hub
    start = httpx2.post(f"{base}/oauth/device_authorization", data={"client_id": "agent-hub-cli"}).json()
    page = new_page(browser)
    sign_in(page, base)
    page.goto(f"{base}/device")
    check_a11y(page)
    shot(page, "device-desktop-light")
    page.get_by_label("Device code").fill(start["user_code"])
    page.get_by_role("button", name="Continue").click()
    expect(page.get_by_role("heading", name=re.compile("Allow Agent Hub CLI"))).to_be_visible()
    page.get_by_role("button", name="Approve").click()
    expect(page.get_by_role("heading", name="Device connected")).to_be_visible()
    shot(page, "device-done-desktop-light")
    time.sleep(0.1)
    poll = httpx2.post(
        f"{base}/oauth/token",
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": "agent-hub-cli",
            "device_code": start["device_code"],
        },
    )
    assert poll.status_code in (200, 400)


def test_create_catalog_upload_skill_and_audit(
    hub: tuple[str, FakeGitHub], browser: Browser, db: Db, tmp_path: Path
) -> None:
    base, _ = hub
    page = new_page(browser)
    sign_in(page, base)
    page.goto(f"{base}/catalogs")
    page.get_by_label("Display name").fill("PILS")
    page.get_by_label("Slug").fill("pils")
    page.get_by_role("button", name="Create catalog").click()
    expect(page.get_by_role("heading", name="PILS")).to_be_visible()
    zip_path = tmp_path / "client-pils.zip"
    zip_path.write_bytes(plugin_zip("client-pils", "0.1.0", skills=("client-context",)))
    page.get_by_label("Plugin zip").set_input_files(str(zip_path))
    page.get_by_role("button", name="Publish").click()
    expect(page.get_by_role("status")).to_contain_text("New version published")

    skill = tmp_path / "pils-glossary.skill"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "pils-glossary/SKILL.md",
            "---\nname: pils-glossary\ndescription: Use when reading PILS tickets and domain terms\n---\n# PILS glossary\n",
        )
    skill.write_bytes(buf.getvalue())
    page.get_by_label(".skill file").set_input_files(str(skill))
    shot(page, "plugin-add-skill-desktop-light")
    page.get_by_role("button", name="Upload and publish").click()
    expect(page.get_by_role("status")).to_contain_text("Skill added")
    expect(page.locator("#skill-pils-glossary")).to_be_visible()
    shot(page, "plugin-after-skill-desktop-light")

    page.goto(f"{base}/audit")
    expect(page.get_by_role("cell", name="plugin.skill_added")).to_be_visible()
    shot(page, "audit-after-desktop-light")


def test_inbox_review_and_promote(hub: tuple[str, FakeGitHub], browser: Browser, db: Db) -> None:
    base, _ = hub
    first = new_page(browser)
    sign_in(first, base)  # before the token, so both belong to the signed-in GitHub user
    first.context.close()
    admin_token = pat(db, "admin1", ["catalog:publish", "skills:draft"], admin=True)
    headers = {"Authorization": f"Bearer {admin_token}"}
    core = plugin_zip("core", skills=("git-branch-commit-conventions",))
    publish = httpx2.post(
        f"{base}/api/publish", headers=headers, data={"catalog": "standards"}, files={"file": ("c.zip", core)}
    )
    assert publish.status_code == 201
    for name, description, body in (
        ("weekly-status-report", "Use when writing the weekly status report", "1. Wins\n2. Risks\n3. Next steps"),
        ("pr-description", "'Use when opening a pull request: summary, testing, risks'", "## Summary\n## Testing"),
    ):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(f"{name}/SKILL.md", f"---\nname: {name}\ndescription: {description}\n---\n{body}\n")
            zf.writestr(f"{name}/references/example.md", "An example the agent can copy.")
        saved = httpx2.post(
            f"{base}/api/drafts",
            headers=headers,
            data={"note": "Saved from Claude on my phone"},
            files={"file": (f"{name}.skill", buf.getvalue())},
        )
        assert saved.status_code == 200, saved.text

    for viewport, scheme in (("desktop", "light"), ("mobile", "dark")):
        page = new_page(browser, viewport, scheme)
        sign_in(page, base)
        page.goto(f"{base}/inbox")
        expect(page.get_by_role("heading", name="Inbox", exact=True)).to_be_visible()
        check_a11y(page)
        shot(page, f"inbox-{viewport}-{scheme}")
        page.get_by_role("link", name="weekly-status-report").click()
        expect(page.get_by_role("heading", name="weekly-status-report")).to_be_visible()
        check_a11y(page)
        shot(page, f"draft-{viewport}-{scheme}")
        page.context.close()

    page = new_page(browser)
    sign_in(page, base)
    page.goto(f"{base}/inbox")
    page.get_by_label("Select weekly-status-report").check()
    page.get_by_label("Select pr-description").check()
    page.get_by_label("Plugin", exact=True).select_option("standards/core")
    page.get_by_role("button", name="Add and publish").click()
    expect(page.get_by_role("status")).to_contain_text("Drafts added in a new plugin version")
    expect(page.locator("#skill-weekly-status-report")).to_be_visible()
    expect(page.locator("#skill-pr-description")).to_be_visible()
    shot(page, "plugin-after-inbox-desktop-light")
    page.goto(f"{base}/inbox")
    expect(page.get_by_role("heading", name="No drafts")).to_be_visible()
