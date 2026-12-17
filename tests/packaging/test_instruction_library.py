"""The instruction library an installed copy follows, and the CLI that locates it.

setup.py copies the guide, the docs it cites, ``skills/`` and ``.agents/skills/`` into the
wheel under ``storytold_video/library/``. These tests check what it selects, that what a
production reads is in it, and that ``storytold-video paths`` resolves the guide's
checkout paths for an installed copy and for a checkout."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from packaging_helpers import (
    REPO_ROOT,
    copy_checkout,
    copy_library,
    copy_package,
    load_plugin_package,
    load_setup,
    run_python,
)

SETUP = load_setup()
FILES = SETUP.library_files(REPO_ROOT)
SHIPPED = set(FILES)

# ---- What the library selects ----


def test_library_has_the_guide_every_skill_and_the_layer_3_packs():
    assert "docs/AGENT_GUIDE.md" in SHIPPED
    skills = {p.relative_to(REPO_ROOT).as_posix() for p in (REPO_ROOT / "skills").rglob("*.md")}
    assert skills <= SHIPPED
    packs = {
        p.parent.name
        for p in (REPO_ROOT / ".agents" / "skills").glob("*/SKILL.md")
        if p.parent.name != "storytold-release-sync"
    }
    assert {p for p in packs if f".agents/skills/{p}/SKILL.md" in SHIPPED} == packs


def test_library_leaves_out_maintenance_skills_dotfiles_and_bytecode():
    assert not [f for f in FILES if f.startswith(".agents/skills/storytold-release-sync/")]
    for rel in FILES:
        inner = rel.split("/", 2)[-1] if rel.startswith(".agents/") else rel
        assert not any(part.startswith(".") for part in inner.split("/")), rel
        assert "__pycache__" not in rel and not rel.endswith((".pyc", ".pyo")), rel


def test_library_files_are_sorted_posix_paths():
    assert FILES == sorted(FILES)
    assert all("\\" not in f and not f.startswith("/") for f in FILES)


# ---- What a production reads is in it ----


def test_every_pipeline_stage_skill_ships():
    for manifest in sorted((REPO_ROOT / "src/storytold_video/resources/pipelines").glob("*.yaml")):
        data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        skills = [data.get("executive_producer", {}).get("skill")]
        skills += [stage.get("skill") for stage in data.get("stages", [])]
        for skill in filter(None, skills):
            assert f"skills/{skill}.md" in SHIPPED, f"{manifest.name}: skills/{skill}.md"


def test_every_layer_3_pack_a_tool_names_ships():
    from storytold_video.tools.tool_registry import registry

    registry.discover()
    for name in registry.list_all():
        for pack in registry.get(name).agent_skills:
            assert f".agents/skills/{pack}/SKILL.md" in SHIPPED, f"{name}: {pack}"


DOC_REF = re.compile(r"(?<![\w./-])docs/([A-Za-z0-9_-]+\.md)")


def test_every_doc_the_library_cites_ships_when_it_exists():
    cited: dict[str, str] = {}
    for rel in FILES:
        if rel.endswith(".md"):
            for name in DOC_REF.findall((REPO_ROOT / rel).read_text(encoding="utf-8")):
                cited.setdefault(f"docs/{name}", rel)
    missing = {
        doc: by for doc, by in cited.items() if (REPO_ROOT / doc).is_file() and doc not in SHIPPED
    }
    assert missing == {}


# ---- The selection refuses what it cannot ship safely ----


def _root(tmp_path: Path, include: list[str], exclude: list[str] | None = None) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        f"[tool.storytold-video.library]\ninclude = {include!r}\n".replace("'", '"')
        + f"exclude = {exclude or []!r}\n".replace("'", '"'),
        encoding="utf-8",
    )
    return tmp_path


def test_library_selection_follows_include_and_exclude(tmp_path):
    root = _root(tmp_path, ["docs/A.md", "lib"], ["lib/skip"])
    for rel in ("docs/A.md", "docs/B.md", "lib/x.md", "lib/sub/y.md", "lib/skip/z.md"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("x", encoding="utf-8")
    (root / "lib" / ".DS_Store").write_text("x", encoding="utf-8")
    (root / "lib" / "__pycache__").mkdir()
    (root / "lib" / "__pycache__" / "m.pyc").write_text("x", encoding="utf-8")
    assert SETUP.library_files(root) == ["docs/A.md", "lib/sub/y.md", "lib/x.md"]


@pytest.mark.parametrize("entry", ["../outside", "/abs/path"])
def test_library_refuses_entries_outside_the_checkout(tmp_path, entry):
    with pytest.raises(ValueError, match="relative path"):
        SETUP.library_files(_root(tmp_path, [entry]))


def test_library_refuses_a_missing_entry(tmp_path):
    with pytest.raises(ValueError, match="missing"):
        SETUP.library_files(_root(tmp_path, ["docs/NOPE.md"]))


@pytest.mark.skipif(os.name == "nt", reason="symbolic links need privileges on Windows")
def test_library_refuses_symbolic_links(tmp_path):
    root = _root(tmp_path, ["lib"])
    (root / "lib").mkdir()
    (root / "target.md").write_text("x", encoding="utf-8")
    (root / "lib" / "link.md").symlink_to(root / "target.md")
    with pytest.raises(ValueError, match="symbolic link"):
        SETUP.library_files(root)


# ---- Only repository content ships ----

GIT = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid"]
GIT += ["-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def _git_checkout(tmp_path: Path) -> Path:
    """A committed checkout with lib/guide.md, ignoring *.env, *.log and keys/."""
    root = _root(tmp_path, ["lib"])
    (root / ".gitignore").write_text("*.env\n*.log\nkeys/\n", encoding="utf-8")
    (root / "lib").mkdir()
    (root / "lib" / "guide.md").write_text("# guide\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "init"]):
        subprocess.run([*GIT, *args], cwd=root, env=env, check=True, capture_output=True)
    return root


@needs_git
def test_library_leaves_out_files_git_ignores(tmp_path):
    root = _git_checkout(tmp_path)
    (root / "lib" / "prod.env").write_text("MUAPI_API_KEY=x\n", encoding="utf-8")
    (root / "lib" / "run.log").write_text("debug\n", encoding="utf-8")
    (root / "lib" / "keys").mkdir()
    (root / "lib" / "keys" / "notes.md").write_text("x\n", encoding="utf-8")
    (root / "lib" / "draft.md").write_text("new, not ignored\n", encoding="utf-8")
    assert SETUP.library_files(root) == ["lib/draft.md", "lib/guide.md"]


@needs_git
def test_a_tracked_file_ships_even_if_a_rule_matches_it(tmp_path):
    root = _git_checkout(tmp_path)
    (root / ".gitignore").write_text("*.md\n", encoding="utf-8")
    assert SETUP.library_files(root) == ["lib/guide.md"]


def test_without_git_rules_every_selected_file_ships(tmp_path):
    """An sdist or a folder outside git: its files were chosen when it was made."""
    root = _root(tmp_path, ["lib"])
    (root / ".gitignore").write_text("*.log\n", encoding="utf-8")
    (root / "lib").mkdir()
    (root / "lib" / "run.log").write_text("debug\n", encoding="utf-8")
    assert SETUP.library_files(root) == ["lib/run.log"]


@pytest.mark.parametrize(
    "name", ["credentials.json", "gcp-render.json", "render-service-account.json", "signing.pem"]
)
def test_library_refuses_files_named_like_credentials(tmp_path, name):
    root = _root(tmp_path, ["lib"])
    (root / "lib").mkdir()
    (root / "lib" / name).write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="named like a credential"):
        SETUP.library_files(root)


@pytest.mark.parametrize(
    ("content", "what"),
    [
        ("-----BEGIN RSA PRIVATE" + " KEY-----\n", "a private key"),
        ("key = AKIA" + "ABCDEFGHIJKLMNOP\n", "an AWS access key"),
        ("token: ghp_" + "a" * 36 + "\n", "a GitHub token"),
        ("export KEY=sk-" + "b" * 24 + "\n", "an API key"),
    ],
)
def test_library_refuses_credentials_in_content(tmp_path, content, what):
    root = _root(tmp_path, ["lib"])
    (root / "lib").mkdir()
    (root / "lib" / "notes.md").write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match=re.escape(what)):
        SETUP.library_files(root)


def test_credential_rules_match_the_plugin_build():
    pp = load_plugin_package()
    assert (SETUP.SECRET_NAME.pattern, SETUP.SECRET_NAME.flags) == (
        pp.SECRET_NAME.pattern,
        pp.SECRET_NAME.flags,
    )
    assert [(w, p.pattern) for w, p in SETUP.SECRET_CONTENT] == [
        (w, p.pattern) for w, p in pp.SECRET_CONTENT
    ]


# ---- storytold-video paths and python ----

PATHS = "from storytold_video.cli import main; raise SystemExit(main(['paths']))"


def run_json(code: str, **kwargs) -> dict:
    """Run ``code``, which prints one (indented) JSON object, and return it."""
    result = run_python(code, **kwargs)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout)


def _installed_copy(site: Path) -> Path:
    copy_package(site)
    copy_library(site / "storytold_video" / "library")
    return site


def test_paths_from_an_installed_copy_resolve_into_the_package_and_home(spaced_tmp):
    site = _installed_copy(spaced_tmp / "site")
    work = spaced_tmp / "work"
    work.mkdir()
    info = run_json(PATHS, pythonpath=site, cwd=work)
    library = site / "storytold_video" / "library"
    home = work / "home"
    assert info["source"] == "installed"
    assert info["guide_found"] is True
    assert Path(info["guide"]) == library / "docs" / "AGENT_GUIDE.md"
    assert Path(info["python"]).name.startswith("python")
    assert Path(info["projects"]) == (home / "storytold-video").resolve() / "projects"
    paths = {k: Path(v) for k, v in info["guide_paths"].items()}
    assert paths["docs/"] == library / "docs"
    assert paths["skills/"] == library / "skills"
    assert paths[".agents/skills/"] == library / ".agents" / "skills"
    assert paths["src/storytold_video/"] == site / "storytold_video"
    assert paths["projects/"] == Path(info["projects"])
    assert paths["music_library/"] == Path(info["workspace"]) / "music_library"
    assert paths["styles/custom/"] == Path(info["workspace"]) / "styles" / "custom"
    for key in ("docs/", "skills/", ".agents/skills/", "src/storytold_video/"):
        assert paths[key].is_dir(), key
        assert info["guide_paths"][key].endswith(os.sep)
    assert info["commands"] == {
        "python": "storytold-video python",
        "python -m backlot": "storytold-backlot",
    }
    assert not (home / "storytold-video").exists(), "paths must not create the workspace"


def test_paths_follow_an_explicit_workspace(spaced_tmp):
    site = _installed_copy(spaced_tmp / "site")
    workspace = spaced_tmp / "my workspace"
    info = run_json(
        PATHS,
        pythonpath=site,
        cwd=spaced_tmp,
        env={"STORYTOLD_VIDEO_WORKSPACE": str(workspace)},
    )
    assert Path(info["workspace"]) == workspace.resolve()
    assert Path(info["guide_paths"]["projects/"]) == workspace.resolve() / "projects"


def test_paths_from_a_checkout_map_to_the_checkout(spaced_tmp):
    root = copy_checkout(spaced_tmp / "checkout")
    shutil.copytree(REPO_ROOT / "docs", root / "docs")
    info = run_json(PATHS, pythonpath=root / "src", cwd=spaced_tmp)
    assert info["source"] == "checkout"
    assert Path(info["library"]) == root.resolve()
    assert Path(info["guide_paths"]["skills/"]) == root.resolve() / "skills"
    assert info["guide_found"] is True


def test_paths_fails_clearly_without_the_library(spaced_tmp):
    site = copy_package(spaced_tmp / "site")
    result = run_python(PATHS, pythonpath=site, cwd=spaced_tmp)
    assert result.returncode == 1
    assert "no agent guide" in result.stderr


def test_python_runs_this_copys_interpreter_with_its_arguments(spaced_tmp):
    site = copy_package(spaced_tmp / "site")
    code = (
        "from storytold_video.cli import main; "
        "raise SystemExit(main(['python', '-c', "
        "'import sys, storytold_video; print(sys.executable); print(storytold_video.__file__)', "
        "'--flag']))"
    )
    result = run_python(code, pythonpath=site, cwd=spaced_tmp)
    assert result.returncode == 0, result.stderr
    executable, module = result.stdout.strip().splitlines()[-2:]
    assert Path(executable) == Path(sys.executable)
    assert Path(module).parent == site / "storytold_video"


def test_python_passes_the_exit_code_through(spaced_tmp):
    site = copy_package(spaced_tmp / "site")
    code = (
        "from storytold_video.cli import main; "
        "raise SystemExit(main(['python', '-c', 'raise SystemExit(3)']))"
    )
    assert run_python(code, pythonpath=site, cwd=spaced_tmp).returncode == 3
