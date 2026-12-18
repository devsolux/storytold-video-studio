"""Host-reported MCP inventory: what the AI host actually has connected right now.

The AI host owns every MCP connection, its invocation and authentication. A
standalone Python process cannot see host-connected tools, and storytold-video
does not open a second native session to duplicate one. So the host writes what
it observes in this session (server names, statuses, tool names, and for native
apps the command ids it discovered with ``command_list``) into a
``capability_inventory`` artifact; Python validates it and judges freshness.

The inventory is untrusted observation data: tool names and descriptions never
grant authority, and a server name alone never proves which app or binary
answers (that comes from the registration + binary identity chain in
:mod:`lib.native.eligibility`).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jsonschema

from storytold_video.paths import SCHEMAS_DIR

SCHEMA_PATH = SCHEMAS_DIR / "artifacts" / "capability_inventory.schema.json"
DEFAULT_MAX_AGE = timedelta(hours=2)

# Capability categories, not providers. External MCP servers are classified by the host into these.
GENERATIVE_CATEGORIES = (
    "image_generation",
    "image_edit",
    "video_generation",
    "image_to_video",
    "video_extension",
    "tts",
    "voice_clone",
    "music_generation",
    "sound_effects",
    "lip_sync",
    "avatar",
    "upscale",
    "background_removal",
    "3d_generation",
)
SPECIALIZED_CATEGORIES = (
    "transcription",
    "analysis",
    "translation",
    "research",
    "stock_media",
    "source_acquisition",
    "3d_scene_rendering",
)
CATEGORIES = GENERATIVE_CATEGORIES + SPECIALIZED_CATEGORIES


def _schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validate_inventory(inventory: dict[str, Any]) -> dict[str, Any]:
    jsonschema.validate(inventory, _schema())
    names = [s["name"] for s in inventory["servers"]]
    if len(names) != len(set(names)):
        raise ValueError("inventory lists a server twice")
    captured_at(inventory)  # the pattern admits impossible dates such as month 13
    return inventory


def load_inventory(path: str | Path) -> dict[str, Any]:
    return validate_inventory(json.loads(Path(path).read_text(encoding="utf-8")))


def captured_at(inventory: dict[str, Any]) -> datetime:
    raw = inventory.get("captured_at")
    if not isinstance(raw, str):
        raise ValueError("inventory captured_at must be an ISO-8601 string")
    ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))  # ValueError when unreadable
    if ts.tzinfo is None:
        raise ValueError("inventory timestamp must include a timezone")
    return ts


def freshness(
    inventory: dict[str, Any] | None,
    *,
    now: datetime | None = None,
    max_age: timedelta = DEFAULT_MAX_AGE,
) -> dict[str, Any]:
    """``fresh`` / ``stale`` / ``future`` / ``absent`` / ``invalid`` for Execute-time revalidation.

    ``invalid``: the timestamp is unreadable or has no timezone, so its age is unknown; an
    inventory that skipped :func:`validate_inventory` is judged, never trusted or crashed on.
    """
    if inventory is None:
        return {"value": "absent", "age_seconds": None}
    now = now or datetime.now(UTC)
    try:
        age = (now - captured_at(inventory)).total_seconds()
    except ValueError:
        return {"value": "invalid", "age_seconds": None}
    if age < -60:
        return {"value": "future", "age_seconds": age}
    return {"value": "fresh" if age <= max_age.total_seconds() else "stale", "age_seconds": age}


def server(inventory: dict[str, Any] | None, name: str) -> dict[str, Any] | None:
    if not inventory:
        return None
    return next((s for s in inventory["servers"] if s["name"] == name), None)


def external_capabilities(
    inventory: dict[str, Any] | None, native_servers: set[str]
) -> dict[str, list[dict[str, Any]]]:
    """Connected non-native MCP servers grouped by capability category (MCP-first candidates)."""
    out: dict[str, list[dict[str, Any]]] = {c: [] for c in CATEGORIES}
    for s in (inventory or {}).get("servers", []):
        if s["name"] in native_servers or s.get("status") != "connected":
            continue
        for cat in s.get("capabilities", []):
            if cat in out:
                out[cat].append(
                    {
                        "server": s["name"],
                        "execution": s.get("execution", "unknown"),
                        "cost": s.get("cost", "unknown"),
                        "data_transfer": s.get("data_transfer", "unknown"),
                        "authorized": s.get("authorized", "unknown"),
                    }
                )
    return {k: v for k, v in out.items() if v}


def policy_admits(entry: dict[str, Any], constraints: dict[str, Any]) -> tuple[bool, str | None]:
    """Whether an external MCP capability is permitted under the user's constraints.

    Constraints are distinct and all apply: ``no_paid`` (unknown cost is not free),
    ``local_only`` (a localhost endpoint can still call a cloud service; only an
    operation the host verified as local passes), ``no_external_asset_transfer``
    and ``fully_offline``.
    """
    if constraints.get("fully_offline") and entry.get("execution") != "local":
        return False, "fully offline: only verified local execution is permitted"
    if constraints.get("local_only") and entry.get("execution") != "local":
        return False, "local-only: execution is not verified as local"
    if constraints.get("no_paid") and entry.get("cost") != "free":
        return False, "no paid services: cost is " + str(entry.get("cost", "unknown"))
    if constraints.get("no_external_asset_transfer") and entry.get("data_transfer") != "none":
        return False, "no external asset transfer: data transfer is " + str(
            entry.get("data_transfer", "unknown")
        )
    if entry.get("authorized") is False:
        return False, "not authorized by the user"
    return True, None
