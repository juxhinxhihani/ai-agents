import hashlib
import hmac

import pytest

from agent_hub import webhooks


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/hook",
        "ftp://example.com",
        "https://user:pw@example.com/x",
        "https:///x",
        "",
        "javascript:alert(1)",
    ],
)
def test_rejects_unsafe_urls(url: str) -> None:
    with pytest.raises(webhooks.WebhookError):
        webhooks.validate_url(url)


def test_accepts_public_https_url() -> None:
    assert (
        webhooks.validate_url("  https://hooks.slack.com/services/T/B/X  ") == "https://hooks.slack.com/services/T/B/X"
    )


def test_signature_is_hmac_sha256_of_the_body() -> None:
    body = b'{"event":"plugin.published"}'
    expected = "sha256=" + hmac.new(b"whsec_x", body, hashlib.sha256).hexdigest()
    assert webhooks.sign("whsec_x", body) == expected
    assert webhooks.sign("other", body) != expected


def test_message_has_slack_text_and_details() -> None:
    msg = webhooks.message("plugin.skill_added", "standards/core@1.2.0", {"skills": ["a", "b"]}, "https://hub.test")
    assert msg["event"] == "plugin.skill_added"
    assert "standards/core@1.2.0: a, b" in msg["text"] and msg["text"].endswith("https://hub.test/whats-new")
    yanked = webhooks.message("plugin.yanked", "standards/core@1.0.0", {"reason": "bad build"}, "https://hub.test")
    assert "(bad build)" in yanked["text"]


def test_unknown_events_are_not_fired() -> None:
    class App:  # fire() must return before touching app state
        pass

    webhooks.fire(App(), "login.failed", "x", {})
