"""The packaged Reel skill, used the way an installed host plugin uses it.

As for Backlot, the plugin ZIP is extracted into a scratch plugin cache. The package goes
into a separate site folder with its instruction library, as the wheel carries it, and the
home folder is a third folder. Every path contains spaces and none is the checkout. Each
command runs from the plugin cache, so nothing resolves through the source checkout or the
working directory. No host, provider or network is involved.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import pytest
from packaging_helpers import REPO_ROOT, copy_library, copy_package, run_python, tree_files

from storytold_video.cli import describe

CLI = "import sys; from storytold_video.cli import main; raise SystemExit(main(sys.argv[1:]))"
GUIDE_REF = re.compile(r"(?<![\w./-])((?:skills|\.agents/skills)/[\w./-]+\.(?:md|yaml))")


def _skill(cache: Path) -> str:
    return (cache / "skills" / "reel" / "SKILL.md").read_text(encoding="utf-8")


@pytest.fixture
def site(spaced_tmp: Path) -> Path:
    """The package as an installed wheel holds it, library included."""
    site = copy_package(spaced_tmp / "site packages")
    copy_library(site / "storytold_video" / "library")
    return site


def test_skill_runs_the_installed_locator_first(plugin_cache):
    text = _skill(plugin_cache)
    block = re.search(r"```bash\n(.*?)\n\s*```", text, re.S).group(1).strip()
    assert block == "storytold-video paths"
    scripts = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]["scripts"]
    assert scripts["storytold-video"] == "storytold_video.cli:main"


def test_skill_translates_every_path_and_command_the_locator_reports(plugin_cache):
    text = _skill(plugin_cache)
    info = describe()
    for checkout_path in info["guide_paths"]:
        assert checkout_path in text, checkout_path
    for guide_command, replacement in info["commands"].items():
        assert guide_command in text, guide_command
        assert replacement in text, replacement


def test_every_skill_the_guide_names_is_in_the_library(site):
    library = site / "storytold_video" / "library"
    guide = (library / "docs" / "AGENT_GUIDE.md").read_text(encoding="utf-8")
    refs = set(GUIDE_REF.findall(guide))
    assert refs
    assert sorted(r for r in refs if not (library / r).is_file()) == []


def test_a_production_starts_from_the_plugin_cache_in_the_default_workspace(
    plugin_cache, site, spaced_tmp
):
    home = spaced_tmp / "home folder"
    env = {"HOME": str(home), "USERPROFILE": str(home)}
    cache_before = tree_files(plugin_cache)

    def cli(*args: str):
        result = run_python(
            CLI, pythonpath=site, cwd=plugin_cache, env=env, args=["-c", CLI, *args]
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    # 1. Locate this copy, as the skill says.
    info = json.loads(cli("paths"))
    library = site / "storytold_video" / "library"
    assert info["source"] == "installed"
    assert Path(info["guide"]) == library / "docs" / "AGENT_GUIDE.md"
    projects = (home / "storytold-video").resolve() / "projects"
    assert Path(info["projects"]) == projects

    # 2. What the guide routes to is where guide_paths says.
    paths = {k: Path(v) for k, v in info["guide_paths"].items()}
    assert "## Running From an Installed Copy" in Path(info["guide"]).read_text(encoding="utf-8")
    assert (paths["skills/"] / "meta" / "onboarding.md").is_file()
    assert (paths[".agents/skills/"] / "ffmpeg" / "SKILL.md").is_file()
    manifests = paths["src/storytold_video/"] / "resources" / "pipelines"
    assert (manifests / "animated-explainer.yaml").is_file()

    # 3. The guide's own commands, translated, start a project in the default workspace.
    cli(
        "python",
        "-c",
        "from storytold_video.state.checkpoint import init_project; "
        "init_project('reel-demo', title='Reel demo', pipeline_type='animated-explainer')",
    )
    assert (projects / "reel-demo" / "project.json").is_file()
    catalog = json.loads(
        cli(
            "python",
            "-c",
            "from storytold_video.tools.tool_registry import registry; import json; "
            "registry.discover(); print(json.dumps(registry.capability_catalog()))",
        )
    )
    assert catalog

    # The plugin cache and the library are read-only input.
    assert tree_files(plugin_cache) == cache_before
    assert not (plugin_cache / "projects").exists()
