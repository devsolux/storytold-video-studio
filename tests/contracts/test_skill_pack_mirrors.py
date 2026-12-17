"""Packs in .claude/skills (Claude Code project skills) are copies of .agents/skills.

.agents/skills is the canonical Layer 3 location (skills/INDEX.md). A pack that also
appears under .claude/skills must be identical, file for file, so no host reads a
different version of the same skill. d3-viz once drifted: its .claude copy named
.js templates that only exist as .jsx.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CLAUDE = ROOT / ".claude" / "skills"
AGENTS = ROOT / ".agents" / "skills"
IGNORED = {".DS_Store", "__pycache__"}


def _files(pack: Path) -> dict[str, bytes]:
    return {
        path.relative_to(pack).as_posix(): path.read_bytes()
        for path in sorted(pack.rglob("*"))
        if path.is_file() and not IGNORED & set(path.relative_to(pack).parts)
    }


PACKS = sorted(p.name for p in CLAUDE.iterdir() if p.is_dir()) if CLAUDE.is_dir() else []


@pytest.mark.parametrize("name", PACKS)
def test_claude_pack_is_a_copy_of_the_layer_three_pack(name):
    assert (AGENTS / name).is_dir(), f".claude/skills/{name} has no .agents/skills/{name}"
    assert _files(CLAUDE / name) == _files(AGENTS / name), (
        f".claude/skills/{name} differs from .agents/skills/{name}"
    )
