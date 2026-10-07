"""Load the single-file CLI as a module for tests."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

CLI_PATH = Path(__file__).resolve().parents[1] / "cli" / "agent_hub_cli.py"


def load_cli() -> ModuleType:
    spec = importlib.util.spec_from_file_location("agent_hub_cli", CLI_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["agent_hub_cli"] = module
    spec.loader.exec_module(module)
    return module
