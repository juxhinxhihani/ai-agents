import time
from unittest import mock

import pytest
from cryptography.fernet import Fernet

from agent_hub.auth.clients import is_cimd_client_id, redirect_uri_allowed, redirect_uri_matches
from agent_hub.auth.oauth_server import USER_CODE_ALPHABET, _user_code, canonical_resource, normalize_user_code
from agent_hub.config import Settings
from agent_hub.security.crypto import Signer, TokenCipher, new_token, sha256_hex
from agent_hub.web.deps import safe_next

HOSTS = ["claude.ai", "chatgpt.com"]


def test_signer_roundtrip_tamper_and_expiry() -> None:
    signer = Signer("secret", "p")
    token = signer.sign({"a": 1}, 60)
    assert signer.unsign(token) == {"a": 1}
    assert signer.unsign(token[:-2] + "xx") is None
    assert Signer("other", "p").unsign(token) is None
    assert Signer("secret", "other-purpose").unsign(token) is None
    assert signer.unsign("garbage") is None
    with mock.patch("time.time", return_value=time.time() + 120):
        assert signer.unsign(token) is None


def test_token_cipher() -> None:
    cipher = TokenCipher(Fernet.generate_key().decode())
    assert cipher.decrypt(cipher.encrypt("gho_x")) == "gho_x"
    assert cipher.decrypt("bogus") is None
    assert TokenCipher("").decrypt("x") is None
    with pytest.raises(RuntimeError):
        TokenCipher("").encrypt("x")


def test_tokens_are_random_and_prefixed() -> None:
    a, b = new_token("ah_at_"), new_token("ah_at_")
    assert a != b and a.startswith("ah_at_") and len(a) > 40
    assert len(sha256_hex(a)) == 64


@pytest.mark.parametrize(
    ("uri", "ok"),
    [
        ("https://claude.ai/api/mcp/auth_callback", True),
        ("https://chatgpt.com/connector_platform_oauth_redirect", True),
        ("http://127.0.0.1:3000/cb", True),
        ("http://localhost/cb", True),
        ("http://[::1]:5000/cb", True),
        ("https://evil.example/cb", False),
        ("http://claude.ai/cb", False),
        ("https://claude.ai/cb#x", False),
        ("https://a:b@claude.ai/cb", False),
        ("https://sub.claude.ai/cb", False),
        ("ftp://claude.ai/cb", False),
        ("not a url", False),
    ],
)
def test_redirect_uri_allowed(uri: str, ok: bool) -> None:
    assert redirect_uri_allowed(uri, HOSTS) is ok


def test_redirect_uri_matching_loopback_port_may_vary() -> None:
    registered = ["http://127.0.0.1:3000/cb", "https://claude.ai/cb"]
    assert redirect_uri_matches("http://127.0.0.1:49152/cb", registered)
    assert not redirect_uri_matches("http://127.0.0.1:49152/other", registered)
    assert redirect_uri_matches("https://claude.ai/cb", registered)
    assert not redirect_uri_matches("https://claude.ai/cb2", registered)


def test_cimd_client_id_detection() -> None:
    assert is_cimd_client_id("https://chatgpt.com/oauth/client.json")
    assert not is_cimd_client_id("https://chatgpt.com")
    assert not is_cimd_client_id("ahc_abc")


def test_canonical_resource() -> None:
    s = Settings(_env_file=None, base_url="https://hub.example.com")
    assert canonical_resource(s, None) == "https://hub.example.com"
    assert canonical_resource(s, "HTTPS://HUB.EXAMPLE.COM/mcp/") == "https://hub.example.com/mcp"
    assert canonical_resource(s, "https://hub.example.com/mcp#x") is None
    assert canonical_resource(s, "https://other.example.com/mcp") is None


def test_user_codes() -> None:
    code = _user_code()
    assert len(code) == 9 and code[4] == "-"
    assert set(code.replace("-", "")) <= set(USER_CODE_ALPHABET)
    assert normalize_user_code("wdjb mjht") == "WDJB-MJHT"
    assert normalize_user_code("short") == ""


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("/tokens", "/tokens"),
        ("//evil.com", "/"),
        ("https://evil.com", "/"),
        ("/\\evil", "/"),
        (None, "/"),
        ("tokens", "/"),
    ],
)
def test_safe_next(value: str | None, expected: str) -> None:
    assert safe_next(value) == expected
