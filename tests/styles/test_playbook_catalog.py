"""Every shipped style playbook must actually load.

`list_playbooks()` advertises a playbook as selectable, `src/storytold_video/resources/pipelines/*.yaml`
offer them by name, and `lib.checkpoint._validate_style_playbook` fails closed
on anything `load_playbook()` rejects. So a playbook that is listed but does not
validate is not a cosmetic problem — it blocks `init_project()`/`write_checkpoint()`
outright, taking the whole pipeline down for that style.

These tests iterate the catalog rather than a hardcoded list, which is how
`anime-ghibli` and `premium-minimalist` slipped through: the pre-existing
coverage in tests/qa/test_07_playbook_intelligence.py names three playbooks
that were the only ones in the repo when it was written.
"""

import re

import pytest

from storytold_video.paths import SCHEMAS_DIR
from storytold_video.playbooks.playbook_loader import (
    list_playbooks,
    load_playbook,
    validate_accessibility,
)
from storytold_video.state.checkpoint import init_project

PLAYBOOK_NAMES = sorted(list_playbooks())
HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{3,8}\b")

# The overlay types edit decisions use for FilmCraft titles and graphics; a
# playbook must be able to style any of them.
RENDERER_OVERLAY_TYPES = (
    "section_title",
    "stat_reveal",
    "hero_title",
    "provider_chip",
)


def test_catalog_is_not_empty() -> None:
    assert PLAYBOOK_NAMES, "list_playbooks() found no playbooks at all"


@pytest.mark.parametrize("name", PLAYBOOK_NAMES)
def test_listed_playbook_loads_and_validates(name: str) -> None:
    """A playbook offered by the catalog must pass its own schema."""
    playbook = load_playbook(name)
    assert playbook["identity"]["name"]


@pytest.mark.parametrize("name", PLAYBOOK_NAMES)
def test_listed_playbook_passes_the_accessibility_audit(name: str) -> None:
    """Regression: `anime-ghibli` styles its overlays with CSS rgba() colors,
    which the contrast check could not parse, so its audit raised ValueError."""
    result = validate_accessibility(load_playbook(name))
    assert result["pass"], [i for i in result["issues"] if i.get("severity") == "error"]


@pytest.mark.parametrize("name", PLAYBOOK_NAMES)
def test_listed_playbook_audit_reports_each_issue_once(name: str) -> None:
    """Regression: colors shared by the accent list and chart palette, and the
    chart palette checked a second time, repeated color-blind warnings."""
    issues = validate_accessibility(load_playbook(name))["issues"]
    # The same finding about the same colors, in whichever order they are named.
    keys = [
        (
            i["category"],
            frozenset(c.upper() for c in HEX_COLOR.findall(i["message"])),
            HEX_COLOR.sub("#", i["message"]),
        )
        for i in issues
    ]
    assert len(keys) == len(set(keys)), issues


@pytest.mark.parametrize("name", PLAYBOOK_NAMES)
def test_listed_playbook_is_accepted_by_init_project(name: str, tmp_path) -> None:
    """The checkpoint writer validates style_playbook fail-closed.

    Regression: `anime-ghibli` was listed and offered by src/storytold_video/resources/pipelines/animation.yaml
    but raised CheckpointValidationError here, so no run using that style could
    write a checkpoint.
    """
    init_project(
        f"catalog-{name}",
        title="Catalog probe",
        pipeline_type="animation",
        pipeline_dir=tmp_path,
        style_playbook=name,
    )


@pytest.mark.parametrize("overlay_type", RENDERER_OVERLAY_TYPES)
def test_schema_allows_every_renderer_overlay_type(overlay_type: str) -> None:
    """The playbook schema's overlay vocabulary must track the renderer's.

    Regression: the schema allowed only stat_card/key_term/code_block — none of
    the four overlay types Explainer renders — so styling `section_title` made
    the whole playbook invalid.
    """
    import json

    schema_path = SCHEMAS_DIR / "styles" / "playbook.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    allowed = schema["properties"]["overlays"]["properties"]
    assert overlay_type in allowed
