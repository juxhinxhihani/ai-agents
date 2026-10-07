"""The CLI and installer on Linux (oldest and newest supported Python) inside containers."""

import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration
HUB = Path(__file__).resolve().parents[2]

SCRIPT = r"""
set -e
cp /src/cli/agent_hub_cli.py /tmp/agent-hub && chmod +x /tmp/agent-hub
python3 /tmp/agent-hub --help >/dev/null
echo ah_pat_linuxtest123 | python3 /tmp/agent-hub --url https://hub.example.com login --with-token
ln -sf /tmp/agent-hub /tmp/agent-hub-token
/tmp/agent-hub-token
echo
stat -c '%a' "$HOME/.config/agent-hub/credentials.json"
sh -n /src/installer/install.sh && echo installer-ok
"""


@pytest.mark.skipif(shutil.which("docker") is None, reason="docker not available")
@pytest.mark.parametrize("image", ["python:3.9-slim", "python:3.14-slim"])
def test_cli_on_linux(image: str) -> None:
    proc = subprocess.run(  # noqa: S603
        ["docker", "run", "--rm", "-v", f"{HUB}:/src:ro", image, "sh", "-c", SCRIPT],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    lines = proc.stdout.strip().splitlines()
    assert '{"Authorization": "Bearer ah_pat_linuxtest123"}' in lines
    assert "600" in lines and "installer-ok" in lines
