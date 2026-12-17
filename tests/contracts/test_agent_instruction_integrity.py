import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _read(relative_path: str) -> str:
    return (REPO_ROOT / relative_path).read_text(encoding="utf-8")


def test_music_plans_discover_all_music_capabilities() -> None:
    instruction_files = [
        "docs/AGENT_GUIDE.md",
        "skills/pipelines/cinematic/idea-director.md",
        "skills/pipelines/cinematic/proposal-director.md",
        "skills/pipelines/documentary/idea-director.md",
        "skills/pipelines/explainer/proposal-director.md",
    ]

    for relative_path in instruction_files:
        text = _read(relative_path)
        for capability in ("music_library", "music_search", "music_generation"):
            assert f'get_by_capability("{capability}")' in text, (
                f"{relative_path} omits the {capability!r} music source"
            )


def test_explainer_directors_do_not_reference_fictitious_submit_functions() -> None:
    for stage in ("idea", "script", "scene"):
        text = _read(f"skills/pipelines/explainer/{stage}-director.md")
        assert "handle_explainer_" not in text


_PACK_ROOTS = (".agents/skills", ".claude/skills")
_SECRET_NAME = r"[A-Z0-9_]*(?:API_KEY|_KEY|TOKEN|SECRET)\b"


def _pack_markdown_files() -> list[Path]:
    files: list[Path] = []
    for root in _PACK_ROOTS:
        files.extend(sorted((REPO_ROOT / root).rglob("*.md")))
    return files


def test_skill_packs_no_secret_echoing_or_chat_credentials() -> None:
    """Generalises the former bfl-api check to every vendored pack.

    No pack may print a key ($BFL_API_KEY was the original offender), ask the
    user to paste a key into chat, or grep a key out of .env without -q.
    """
    files = _pack_markdown_files()
    assert files, "no vendored skill pack markdown found"
    for path in files:
        relative_path = path.relative_to(REPO_ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        assert "echo $BFL_API_KEY" not in text, f"{relative_path} echoes $BFL_API_KEY"
        assert not re.search(r"echo\s+[\"']?\$\{?" + _SECRET_NAME, text), (
            f"{relative_path} echoes a secret environment variable"
        )
        assert "Paste it here" not in text, f"{relative_path} requests raw API key in chat"
        assert "ask the user" not in text.lower() or "paste" not in text.lower(), (
            f"{relative_path} asks for key paste in chat"
        )
        for line in text.splitlines():
            if "grep" in line and ".env" in line and re.search(_SECRET_NAME, line):
                assert "grep -q" in line or "$(grep" in line, (
                    f"{relative_path} prints a secret from .env: {line.strip()}"
                )
