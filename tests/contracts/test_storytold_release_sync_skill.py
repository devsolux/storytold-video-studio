"""The storytold-release-sync skill must match the repo it tells an agent to change.

AGENTS.md and CLAUDE.md send an agent to this skill to move the pinned Storytold release.
It names the adopt script's flags, the pinned catalog and the files that carry the pin, so
a renamed flag or moved file would send the agent somewhere that no longer exists.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from scripts.adopt_storytold_catalog import VIDEO_ROLES

ROOT = Path(__file__).resolve().parents[2]
NAME = "storytold-release-sync"
SKILL = ROOT / ".agents" / "skills" / NAME / "SKILL.md"
CATALOG = ROOT / "src" / "storytold_video" / "resources" / "native" / "native_apps.json"


def _skill() -> str:
    return SKILL.read_text(encoding="utf-8")


def test_skill_has_frontmatter_named_after_its_folder():
    head = _skill().split("---")[1]
    assert re.search(r"^name: " + NAME + r"$", head, re.M)
    assert re.search(r"^description: \S", head, re.M)


def test_agent_instructions_and_index_point_to_the_skill():
    link = f".agents/skills/{NAME}/SKILL.md"
    for name in ("AGENTS.md", "CLAUDE.md"):
        assert link in (ROOT / name).read_text(encoding="utf-8"), f"{name} omits {link}"
    assert f"`{NAME}`" in (ROOT / "skills" / "INDEX.md").read_text(encoding="utf-8")
    assert (ROOT / ".claude" / "skills" / NAME / "SKILL.md").is_file()


def test_adopt_command_uses_the_script_flags():
    script = (ROOT / "scripts" / "adopt_storytold_catalog.py").read_text(encoding="utf-8")
    flags = set(re.findall(r'add_argument\(\s*"(--[a-z-]+)"', script))
    used = set(re.findall(r"(?<![\w-])(--(?:source|release-tag|tags-file|check|apps))\b", _skill()))
    assert used >= {"--source", "--release-tag", "--tags-file", "--check"}
    assert used <= flags


def test_named_repo_paths_exist():
    # Section 3 names upstream Storytold paths; every other section names this repo's.
    text = re.sub(r"## 3\..*?(?=\n## 4\.)", "", _skill(), flags=re.S)
    assert "## 4." in text and "config/apps.json" not in text
    paths = set(re.findall(r"`((?:src|scripts|config|docs|tests)/[\w./-]+)`", text))
    assert "src/storytold_video/native/workspace.py" in paths
    paths |= {"NOTICE.md", "CHANGELOG.md", "AGENTS.md"}
    missing = sorted(p for p in paths if not (ROOT / p).exists())
    assert not missing, missing


def test_pin_reader_matches_the_catalog_and_tags_file():
    source = json.loads(CATALOG.read_text(encoding="utf-8"))["source"]
    assert "['source']" in _skill() and "release_tag" in _skill() and "commit" in _skill()
    tags = (ROOT / "config" / "storytold_release_tags.txt").read_text(encoding="utf-8")
    assert f"{source['release_tag']}={source['commit']}" in tags.splitlines()


def test_adopted_apps_come_from_the_script():
    assert "VIDEO_ROLES" in _skill()
    assert {"filmcraft", "vectorcraft"} <= set(VIDEO_ROLES)
