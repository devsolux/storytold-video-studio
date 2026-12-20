"""Synthetic evidence for the hosted video comparison (no real models, quotes or reviews).

A 15-second vertical perfume ad: three 5-second shots, 1080p, no audio, opening on a
slow orbit around the bottle. Seven models faced the same 100 product shots; a shot
passes only when it keeps the bottle's shape, follows the camera move and shows no
visible flicker. The brief needs at least 80 passes.

    model      server / tool   rate         passes  whole work
    Swift v1   A / render      $0.07/s      82      $1.05   -> 1 Lowest cost
    Orbit v2   A / render      $0.09/s      92      $1.35   -> 2 Balanced, recommended
    Glass v3   B / create      $0.12/s      95      $1.80   -> 3 Best measured quality
    Dash v1    B / create      $0.04/s      79      $0.60   below the 80-pass requirement
    Lumen v1   C / generate    $0.08/s      85      $1.20   qualifies, smaller gain than Orbit
    Prism v2   C / generate    $0.11/s      90      $1.65   dominated by Orbit
    Halo v4    D / video       2 credits/s  94      $2.00   dominated by Glass (15 credits = $1)

Every amount, name and result here is test data.
"""

from __future__ import annotations

import copy
from datetime import UTC, datetime

from storytold_video.native.hosted_video_choice import EvaluationPolicy, load_evidence
from storytold_video.native.inventory import validate_inventory

NOW = datetime(2026, 12, 20, 14, 10, tzinfo=UTC)
CHECKED = "2026-12-20T14:05:00+00:00"
SETTINGS = {"aspect_ratio": "9:16", "resolution": "1080p", "audio": False}
POLICY = EvaluationPolicy().stricter(min_pass_rate="80/100")
BUDGET = "5.00"
CAPABILITIES = {
    "native": "FilmCraft is ready for export.",
    "mcp": "Hosted video is available on two servers.",
    "local": "No local video model is ready.",
}
SUBJECT = "Product shots (video_generation)"

# label, canonical model, platform, server, tool, account, quote, passes
MODELS = [
    ("Swift v1", "swift/v1", "muapi", "A", "render", "acct-a", {"rate": "0.07"}, 82),
    ("Orbit v2", "orbit/v2", "muapi", "A", "render", "acct-a", {"rate": "0.09"}, 92),
    ("Glass v3", "glass/v3", "fal", "B", "create", "acct-b", {"rate": "0.12"}, 95),
    ("Dash v1", "dash/v1", "fal", "B", "create", "acct-b", {"rate": "0.04"}, 79),
    ("Lumen v1", "lumen/v1", "kling", "C", "generate", "acct-c", {"rate": "0.08"}, 85),
    ("Prism v2", "prism/v2", "kling", "C", "generate", "acct-c", {"rate": "0.11"}, 90),
    (
        "Halo v4",
        "halo/v4",
        "replicate",
        "D",
        "video",
        "acct-d",
        {
            "rate": "2",
            "currency": "credits",
            "usd_per_credit": "1/15",
            "conversion_source": "https://example.test/d/credits",
        },
        94,
    ),
]
WINNERS = [
    ("1", "Swift v1", "A", "$1.05"),
    ("2", "Orbit v2", "A", "$1.35"),
    ("3", "Glass v3", "B", "$1.80"),
]


def cases(passes: int, *, total: int = 100, generation_failed: int = 2) -> list[dict]:
    out = []
    for i in range(total):
        if i < passes:
            outcome = "passed"
        elif i < passes + generation_failed:
            outcome = "generation_failed"
        else:
            outcome = "failed"
        out.append({"id": f"shot-{i + 1:03d}", "outcome": outcome})
    return out


def route(label, model_id, platform, server, tool, account, **over) -> dict:
    data = {
        "platform": platform,
        "server": server,
        "tool": tool,
        "operation": "video_generation",
        "model": model_id,
        "label": label,
        "account": account,
        "accepts": ["aspect_ratio", "resolution", "audio", "duration"],
        "controls": ["camera_motion", "duration"],
        "fit": 0.5,
    }
    data.update(over)
    return data


def quote(canonical, server, tool, *, qid=None, **over) -> dict:
    data = {
        "id": qid or f"q-{canonical.replace('/', '-')}",
        "server": server,
        "tool": tool,
        "model": canonical,
        "operation": "video_generation",
        "source": f"{server}/pricing",
        "source_kind": "pricing_tool",
        "checked_at": CHECKED,
        "unit": "second",
        "rate": "0.10",
        "settings": dict(SETTINGS),
    }
    data.update(over)
    return data


def evaluation(canonical, passes, **over) -> dict:
    data = {
        "id": f"ev-{canonical.replace('/', '-')}",
        "title": "Product Orbit v1 review",
        "source": "https://reviews.example.test/product-orbit-v1",
        "source_kind": "project_review",
        "evaluated_on": "2026-12-10",
        "model": canonical,
        "operation": "video_generation",
        "task": "product-orbit",
        "rubric": "product-orbit-rubric/1",
        "test_set": "product-orbit-shots/1",
        "criteria": ["bottle shape", "camera movement", "flicker"],
        "settings": dict(SETTINGS),
        "cases": cases(passes),
    }
    data.update(over)
    return data


def raw_evidence() -> dict:
    routes, quotes, evaluations = [], [], []
    for label, canonical, platform, server, tool, account, q, passes in MODELS:
        routes.append(route(label, canonical, platform, server, tool, account))
        quotes.append(quote(canonical, server, tool, **q))
        evaluations.append(evaluation(canonical, passes))
    servers = sorted({m[3] for m in MODELS})
    catalogs = {s: [{"models": [m[1] for m in MODELS if m[3] == s], "next": None}] for s in servers}
    accounts = [
        {
            "platform": "muapi",
            "account": "acct-a",
            "currency": "usd",
            "balance": "50",
            "entitled": True,
        },
        {
            "platform": "fal",
            "account": "acct-b",
            "currency": "usd",
            "balance": "20",
            "entitled": True,
        },
        {
            "platform": "kling",
            "account": "acct-c",
            "currency": "usd",
            "balance": "10",
            "entitled": True,
        },
        {
            "platform": "replicate",
            "account": "acct-d",
            "currency": "credits",
            "balance": "300",
            "entitled": True,
        },
    ]
    return {
        "workload": {
            "operation": "video_generation",
            "task": "product-orbit",
            "jobs": [{"id": f"shot-{i}", "seconds": "5"} for i in (1, 2, 3)],
            "settings": dict(SETTINGS),
            "controls": ["camera_motion"],
            "sends": ["the shot prompts"],
        },
        "routes": routes,
        "accounts": accounts,
        "quotes": quotes,
        "evaluations": evaluations,
        "catalogs": catalogs,
    }


def inventory(servers=("A", "B", "C", "D"), tools=None, **over) -> dict:
    tools = tools or {"A": ["render"], "B": ["create"], "C": ["generate"], "D": ["video"]}
    entries = []
    for name in servers:
        entry = {
            "name": name,
            "status": "connected",
            "tools": list(tools.get(name, [])),
            "capabilities": ["video_generation"],
            "execution": "remote",
            "cost": "paid",
            "data_transfer": "uploads_inputs",
            "authorized": True,
        }
        entry.update(over.get(name, {}))
        entries.append({k: v for k, v in entry.items() if v is not None})
    return validate_inventory(
        {
            "version": "1.0",
            "kind": "host_capability_inventory",
            "captured_at": NOW.isoformat(),
            "host": "test-host",
            "servers": entries,
        }
    )


def evidence(raw: dict | None = None):
    return load_evidence(copy.deepcopy(raw if raw is not None else raw_evidence()))
