"""Fail when a skill or doc cites a repo path that does not exist."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CITE = re.compile(r"`(docs/[^`\s]+)`")
SKIP = ("<", ">", "*", "$")


def _citations():
    files = [*ROOT.glob("skills/**/*.md"), *ROOT.glob("docs/**/*.md")]
    for path in sorted(files):
        for target in CITE.findall(path.read_text(encoding="utf-8")):
            if not any(marker in target for marker in SKIP):
                yield path.relative_to(ROOT).as_posix(), target


CASES = list(_citations())
assert CASES, "no citations found — did the regex drift?"


def _params():
    for source, target in CASES:
        yield pytest.param(source, target, id=f"{source}:{target}")


@pytest.mark.parametrize(("source", "target"), list(_params()))
def test_cited_path_exists(source, target):
    assert (ROOT / target).exists(), f"{source} cites missing {target}"
