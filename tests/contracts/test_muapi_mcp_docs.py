"""The muapi.ai guide in docs/PROVIDERS.md matches the inventory schema, policies and tracker."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from storytold_video.native.inventory import (
    external_capabilities,
    policy_admits,
    validate_inventory,
)
from storytold_video.tools.cost_tracker import CostTracker

ROOT = Path(__file__).resolve().parents[2]
PROVIDERS = ROOT / "docs" / "PROVIDERS.md"
POLICIES = ("no_paid", "local_only", "no_external_asset_transfer", "fully_offline")


def _section() -> str:
    text = PROVIDERS.read_text(encoding="utf-8")
    start = text.index("### Using muapi.ai")
    return text[start : text.index("\n### ", start + 1)]


def _entry() -> dict:
    blocks = re.findall(r"```json\n(.*?)```", _section(), flags=re.S)
    assert len(blocks) == 1, "the muapi guide should show one inventory entry"
    return json.loads(blocks[0])


def _inventory(entry: dict) -> dict:
    return {
        "version": "1.0",
        "kind": "host_capability_inventory",
        "captured_at": "2026-12-17T10:00:00+00:00",
        "host": "claude-code",
        "servers": [entry],
    }


def _tool_table() -> dict[str, str]:
    rows = {}
    for line in _section().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[0].startswith("`"):
            for tool in re.findall(r"`([a-z0-9_*]+)`", cells[0]):
                rows[tool] = cells[1]
    return rows


def test_inventory_example_is_valid_and_classified_by_capability():
    entry = _entry()
    validate_inventory(_inventory(entry))
    grouped = external_capabilities(_inventory(entry), native_servers=set())
    assert set(grouped) == set(entry["capabilities"])
    assert all(c[0]["server"] == "muapi" for c in grouped.values())


def test_every_capability_and_listed_tool_is_explained_in_the_table():
    entry, table = _entry(), _tool_table()
    for tool in entry["tools"]:
        assert tool in table, f"{tool} is not described in the muapi tool table"
    described = " ".join(table.values())
    for capability in entry["capabilities"]:
        assert f"`{capability}`" in described, f"{capability} has no tool in the table"


def test_muapi_is_paid_remote_and_uploads_so_every_policy_excludes_it():
    entry = _entry()
    assert (entry["execution"], entry["cost"], entry["data_transfer"]) == (
        "remote",
        "paid",
        "uploads_inputs",
    )
    assert policy_admits(entry, {}) == (True, None)
    for policy in POLICIES:
        admitted, reason = policy_admits(entry, {policy: True})
        assert not admitted and reason, policy


@pytest.mark.parametrize(
    "method", ["estimate", "reserve", "record_job", "reconcile", "pending_jobs"]
)
def test_tracker_methods_named_in_the_guide_exist(method):
    assert f"CostTracker.{method}" in _section() or f"`{method}`" in _section()
    assert callable(getattr(CostTracker, method))


def test_guide_keeps_account_payment_and_publishing_tools_away_from_the_agent():
    section = _section()
    never = section[section.index("**Tools the agent never calls.**") :]
    for tool in ("muapi_account_topup", "muapi_keys_*", "muapi_social_*"):
        assert f"`{tool}`" in never
    assert "never in this repository" in section
