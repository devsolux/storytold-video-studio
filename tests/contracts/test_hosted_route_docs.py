"""The hosted route guidance in the docs and skills matches the host-side helper."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest

from storytold_video.native import hosted_routing
from storytold_video.native.hosted_routing import (
    MULTI_MODEL_PLATFORMS,
    PLATFORM_NAMES,
    proposal_order,
)

ROOT = Path(__file__).resolve().parents[2]
PROVIDERS = ROOT / "docs" / "PROVIDERS.md"
SKILL = ROOT / "skills" / "meta" / "hosted-route-selection.md"
PRIORITY = " → ".join(PLATFORM_NAMES[p] for p in MULTI_MODEL_PLATFORMS)
BY_NAME = {name: key for key, name in PLATFORM_NAMES.items()}


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    level = heading.split(" ", 1)[0]
    pattern = r"^#{1," + str(len(level)) + r"} "
    ends = [m.start() for m in re.finditer(pattern, text, flags=re.M)]
    following = [e for e in ends if e > start]
    return text[start : following[0] if following else len(text)]


def _rows(block: str) -> list[list[str]]:
    rows = []
    for line in block.splitlines():
        if line.startswith("|") and not re.match(r"^\|[-| ]+\|$", line):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows[1:]  # without the header


@pytest.mark.parametrize(
    "path",
    [
        "docs/PROVIDERS.md",
        "docs/AGENT_GUIDE.md",
        "docs/PROJECT_CONTEXT.md",
        "docs/CAPABILITY_MATRIX.md",
        "skills/meta/hosted-route-selection.md",
        "skills/INDEX.md",
    ],
)
def test_the_priority_is_stated_as_the_helper_applies_it(path):
    assert PRIORITY in _text(ROOT / path).replace("\n", " ")


def test_the_multi_model_server_table_lists_platforms_in_priority_order():
    text = _text(PROVIDERS)
    start = text.index("**Multi-model platforms**")
    table = text[start : text.index("\n\n**", start)]
    names = [re.match(r"\[([^\]]+)\]", row[0]).group(1) for row in _rows(table)]
    aliases = {"muapi.ai": "MuAPI", "fal.ai": "fal"}
    assert [BY_NAME[aliases.get(n, n)] for n in names] == list(MULTI_MODEL_PLATFORMS)


def test_the_evidence_table_covers_each_platform_in_priority_order():
    block = _section(_text(PROVIDERS), "#### Evidence to verify on each platform")
    assert [BY_NAME[row[0]] for row in _rows(block)] == list(MULTI_MODEL_PLATFORMS)


def test_the_64_combination_table_matches_the_helper():
    text = _text(PROVIDERS)
    start = text.index("<summary>Proposal order for all 64 combinations")
    block = text[start : text.index("</details>", start)]
    rows = _rows(block)
    assert len(rows) == 64
    seen = set()
    wins: Counter = Counter()
    for connected, order in rows:
        platforms = [] if connected == "None" else [BY_NAME[n] for n in connected.split(", ")]
        key = frozenset(platforms)
        assert key not in seen, connected
        seen.add(key)
        expected = proposal_order(platforms)
        if not expected:
            assert order == "Evaluate connected specialists"
        else:
            assert order == " → ".join(PLATFORM_NAMES[p] for p in expected)
        wins[expected[0] if expected else None] += 1
    assert wins == {
        "muapi": 32,
        "fal": 16,
        "runway": 8,
        "atlas_cloud": 4,
        "comfy_cloud": 2,
        "replicate": 1,
        None: 1,
    }
    assert "MuAPI wins 32, fal 16, Runway 8, Atlas Cloud 4, Comfy Cloud 2 and\nReplicate 1" in block


def test_the_skill_is_indexed_and_named_by_the_agent_guide():
    guide = _text(ROOT / "docs" / "AGENT_GUIDE.md")
    assert "skills/meta/hosted-route-selection.md" in guide
    assert "### Hosted Route Priority" in guide
    assert "`meta/hosted-route-selection.md`" in _text(ROOT / "skills" / "INDEX.md")


def test_helpers_named_in_the_skill_exist():
    skill = _text(SKILL)
    for name in (
        "check_offer",
        "decide",
        "plan_routes",
        "route_changes",
        "submission_blockers",
        "catalog_models",
        "model_listed",
    ):
        assert f"`{name}" in skill, name
        assert callable(getattr(hosted_routing, name))


@pytest.mark.parametrize("path", [SKILL, PROVIDERS])
def test_relative_links_resolve(path):
    for target in re.findall(r"\]\(([^)#:]+)(?:#[^)]*)?\)", _text(path)):
        assert (path.parent / target).exists(), f"{path.name} links to missing {target}"
