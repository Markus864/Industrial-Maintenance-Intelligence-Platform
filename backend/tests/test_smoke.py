"""Smoke tests: every backend module imports, and the edge-service poller config is valid."""

import importlib
import json
import pkgutil
from pathlib import Path

import pytest

import app

REPO_ROOT = Path(__file__).resolve().parents[2]

MODULES = sorted(
    m.name for m in pkgutil.walk_packages(app.__path__, prefix="app.")
)


@pytest.mark.parametrize("module_name", MODULES)
def test_module_imports(module_name: str) -> None:
    importlib.import_module(module_name)


def test_poller_machines_config_is_valid_json() -> None:
    config = REPO_ROOT / "edge-services" / "plc-poller" / "machines.json"
    data = json.loads(config.read_text(encoding="utf-8"))
    assert data, "machines.json is empty"


def test_mock_plc_fault_map_is_valid_json() -> None:
    fault_map = REPO_ROOT / "mock-plc" / "fault_db_map.json"
    data = json.loads(fault_map.read_text(encoding="utf-8"))
    assert data, "fault_db_map.json is empty"
