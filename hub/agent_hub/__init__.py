"""Agent Hub: serves Claude Code plugins, skills and MCP to every client."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("agent-hub")
except PackageNotFoundError:  # pragma: no cover - source checkout without install
    __version__ = "0.0.0"
