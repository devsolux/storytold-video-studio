"""The hosted route guidance in the docs and skills matches the host-side helper."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest

from storytold_video.native import hosted_routing, hosted_video_choice
from storytold_video.native.hosted_routing import (
    MULTI_MODEL_PLATFORMS,
    PLATFORM_NAMES,
    proposal_order,
)
from storytold_video.state.production_state import ProductionState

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


# --- hosted video: three verified choices ------------------------------------------------

GUIDE = ROOT / "docs" / "AGENT_GUIDE.md"
GALLERY = ROOT / "docs" / "PROMPT_GALLERY.md"
VIDEO_HELPERS = (
    "load_evidence",
    "compare",
    "render",
    "accept_reply",
    "confirmation",
    "provider_selection_entry",
    "bound_requirement",
    "selection_blockers",
)


def _anchor(heading: str) -> str:
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    return {_anchor(h) for h in re.findall(r"^#+ (.+)$", _text(path), flags=re.M)}


def test_the_guide_leads_hosted_video_with_three_verified_choices():
    guide = _text(GUIDE)
    section = _section(guide, "### Hosted Video: Three Verified Choices First")
    for label in hosted_video_choice.LABELS.values():
        assert f"| {label} |" in section
    for text in (
        "hosted_video_choice",
        "first reply",
        "ends and waits",
        "Show its output unchanged",
        "one exception to the platform-first order",
        "offer_choices",
        "accept_reply",
        "provider_selection_entry",
        "selection_blockers",
        "No uploads, generation, test renders, reservations or downloads",
        "pass/fail checks",
        "read again first",
    ):
        assert text in section, text
    assert "#hosted-video-three-verified-choices-first" in guide


def test_the_skill_documents_the_procedure_and_names_real_helpers():
    skill = _text(SKILL)
    section = _section(skill, "## Hosted video: three verified choices")
    for name in VIDEO_HELPERS:
        assert f"{name}" in section, name
        assert callable(getattr(hosted_video_choice, name))
    for method in ("offer_choices", "choice_list", "cancel_choices", "record_choice_submission"):
        assert method in section and callable(getattr(ProductionState, method))
    assert "gain = (Q - Q1) / (Q3 - Q1) - (C - C1) / (C3 - C1)" in section
    assert hosted_video_choice.POLICY_VERSION in section
    policy = hosted_video_choice.EvaluationPolicy()
    assert f"at most {policy.max_age.days} days old" in section
    assert f"at least {policy.min_cases} cases" in section
    assert "at least 1/2" in section and policy.min_pass_rate == 1 / 2
    for field in ("required_criteria", "max_job_seconds", "max_generation_failure_rate"):
        assert f"`{field}`" in section and getattr(policy, field) in (None, frozenset())
    assert "9 in 10" in section and policy.on_time_share * 10 == 9
    assert "route_changes" in section and "quote_checked_at" in section


def test_the_provider_guide_states_the_exception_and_the_read_only_checks():
    text = _text(PROVIDERS)
    block = _section(text, "### Choosing a hosted route")
    assert "**Hosted video is the one exception.**" in block
    assert "read-only checks only" in block
    assert "three verified choices" in _section(text, "#### Scenarios")


@pytest.mark.parametrize(
    "path",
    [
        "skills/pipelines/cinematic/proposal-director.md",
        "skills/pipelines/cinematic/asset-director.md",
        "skills/pipelines/explainer/proposal-director.md",
        "skills/pipelines/explainer/asset-director.md",
        "skills/pipelines/animation/asset-director.md",
        "skills/pipelines/hybrid/asset-director.md",
    ],
)
def test_director_skills_carry_the_users_video_model_pick(path):
    assert "three verified choices" in _text(ROOT / path)


def test_the_gallery_example_is_exactly_what_the_helper_renders():
    from tests.native.video_choice_fixture import (
        BUDGET,
        CAPABILITIES,
        NOW,
        POLICY,
        evidence,
        inventory,
    )

    text = _text(GALLERY)
    start = text.index("<!-- video-choice-example:start -->\n") + len(
        "<!-- video-choice-example:start -->\n"
    )
    block = text[start : text.index("<!-- video-choice-example:end -->")]
    shown = "\n".join(line[2:] if line.startswith("> ") else "" for line in block.splitlines())
    comparison = hosted_video_choice.compare(
        evidence(), inventory=inventory(), usable_budget_usd=BUDGET, now=NOW, policy=POLICY
    )
    assert shown == hosted_video_choice.render(comparison, capabilities=CAPABILITIES)


@pytest.mark.parametrize("path", [GUIDE, SKILL, PROVIDERS, GALLERY])
def test_same_file_and_cross_file_anchors_resolve(path):
    for target, anchor in re.findall(r"\]\(([^)#:]*)#([\w-]+)\)", _text(path)):
        linked = (path.parent / target).resolve() if target else path
        if linked.suffix == ".md":
            assert anchor in _anchors(linked), f"{path.name} links to missing #{anchor}"


def test_the_skill_example_is_what_the_helper_renders():
    from tests.native.video_choice_fixture import (
        BUDGET,
        CAPABILITIES,
        NOW,
        POLICY,
        evidence,
        inventory,
    )

    section = _section(_text(SKILL), "## Hosted video: three verified choices")
    start = section.index("Menu lines):\n") + len("Menu lines):\n")
    block = section[start : section.index("The user replies")]
    shown = " ".join(line[2:] if line.startswith("> ") else line for line in block.splitlines())
    comparison = hosted_video_choice.compare(
        evidence(), inventory=inventory(), usable_budget_usd=BUDGET, now=NOW, policy=POLICY
    )
    rendered = hosted_video_choice.render(comparison, capabilities=CAPABILITIES)
    assert " ".join(shown.replace(">", " ").split()) == " ".join(rendered.replace(">", " ").split())


def _confirmation(tmp_path) -> str:
    from tests.native.video_choice_fixture import BUDGET, NOW, POLICY, SUBJECT, evidence, inventory

    comparison = hosted_video_choice.compare(
        evidence(), inventory=inventory(), usable_budget_usd=BUDGET, now=NOW, policy=POLICY
    )
    state = ProductionState(tmp_path / "perfume-ad")
    list_id = state.offer_choices(comparison.snapshot(subject=SUBJECT))
    return hosted_video_choice.accept_reply(state, list_id, "Use 2 to generate.").message


def test_the_gallery_and_skill_confirmations_are_what_accept_reply_returns(tmp_path):
    message = _confirmation(tmp_path)
    gallery = _text(GALLERY)
    start = gallery.index("<!-- video-choice-confirmation:start -->\n") + len(
        "<!-- video-choice-confirmation:start -->\n"
    )
    block = gallery[start : gallery.index("<!-- video-choice-confirmation:end -->")]
    assert block.strip().removeprefix("> ") == message

    section = _section(_text(SKILL), "## Hosted video: three verified choices")
    after = section[section.index("The user replies") :]
    quoted = " ".join(line[2:] for line in after.splitlines() if line.startswith("> "))
    assert quoted == message
