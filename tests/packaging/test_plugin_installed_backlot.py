"""The packaged Backlot skill, used the way an installed host plugin uses it.

The plugin ZIP is extracted into a scratch plugin cache, the Python package is copied
to a separate site folder, and the projects live in a third, writable folder. Every
path contains spaces and none is the checkout. The skill's command then runs from the
plugin cache, so nothing can resolve through the source checkout or the ambient working
directory. The browser call is stubbed; nothing is installed and no host is involved.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
import tomllib
import urllib.request
from pathlib import Path

import pytest
from packaging_helpers import _PATH_ENV, REPO_ROOT, copy_package, load_plugin_package, run_json

pp = load_plugin_package()
PROJECT_ID = "plugin-demo"

SEED = r"""
import json
from storytold_video import paths
from storytold_video.state import checkpoint
checkpoint.init_project("plugin-demo", title="Plugin demo", pipeline_type="cinematic")
checkpoint.write_checkpoint(checkpoint.PROJECTS_DIR, "plugin-demo", "research", "in_progress", {},
                            pipeline_type="cinematic")
print(json.dumps({"projects": str(paths.projects_dir())}))
"""

# The skill's `open` command, with only the browser call stubbed out.
OPEN = r"""
import sys, webbrowser
webbrowser.open = lambda *args, **kwargs: True
from storytold_video.backlot.__main__ import main
raise SystemExit(main(sys.argv[1:]))
"""


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _get(url: str) -> bytes:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=2) as response:
        return response.read()


def _env(site: Path, home: Path, extra: dict[str, str]) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in _PATH_ENV}
    env.update(
        PYTHONPATH=str(site),
        PYTHONDONTWRITEBYTECODE="1",
        HOME=str(home),
        USERPROFILE=str(home),
        NO_PROXY="127.0.0.1,localhost",
        no_proxy="127.0.0.1,localhost",
    )
    env.update(extra)
    return env


@pytest.fixture
def plugin_cache(spaced_tmp: Path) -> Path:
    """The plugin as a host cache holds it: extracted from the ZIP users receive."""
    src = pp.load_source(REPO_ROOT)
    zip_path = spaced_tmp / "build output" / src.zip_name
    pp.build_zip(src, zip_path)
    cache = spaced_tmp / "plugin cache" / src.name / src.version
    pp.extract_zip(zip_path, cache)
    pp.validate_package(cache, src)
    return cache


def test_skill_names_the_installed_entry_points(plugin_cache):
    text = (plugin_cache / "skills" / "backlot" / "SKILL.md").read_text(encoding="utf-8")
    block = re.search(r"```bash\n(.*?)\n\s*```", text, re.S).group(1).strip()
    assert block == "storytold-backlot open <project-id>"
    scripts = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]["scripts"]
    assert scripts["storytold-backlot"] == "storytold_video.backlot.__main__:main"
    assert "`python -m storytold_video.backlot open <project-id>`" in text
    # No checkout-only command or path is the primary route.
    assert "python -m backlot" not in block


@pytest.mark.parametrize("layout", ["workspace", "projects_dir"])
def test_backlot_command_runs_from_the_plugin_cache(plugin_cache, spaced_tmp, layout):
    site = copy_package(spaced_tmp / "site packages")
    home = spaced_tmp / "home folder"
    if layout == "workspace":
        workspace = spaced_tmp / "writable work space"
        settings = {"STORYTOLD_VIDEO_WORKSPACE": str(workspace)}
        expected_projects = workspace / "projects"
    else:
        expected_projects = spaced_tmp / "projects elsewhere"
        settings = {"STORYTOLD_VIDEO_PROJECTS_DIR": str(expected_projects)}

    seeded = run_json(SEED, pythonpath=site, cwd=plugin_cache, env=settings)
    assert Path(seeded["projects"]) == expected_projects
    assert (expected_projects / PROJECT_ID).is_dir()

    port = _free_port()
    env = _env(site, home, {**settings, "BACKLOT_PORT": str(port)})
    server = subprocess.Popen(
        [sys.executable, "-m", "storytold_video.backlot", "serve", "--port", str(port)],
        cwd=plugin_cache,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    try:
        deadline = time.time() + 30
        while True:
            try:
                _get(f"http://127.0.0.1:{port}/api/health")
                break
            except OSError:
                if server.poll() is not None or time.time() > deadline:
                    pytest.fail(f"Backlot server did not start: {server.stderr.read().decode()}")
                time.sleep(0.3)

        # The server is up, so `open` must not spawn another one.
        opened = subprocess.run(
            [sys.executable, "-c", OPEN, "open", PROJECT_ID],
            cwd=plugin_cache,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert opened.returncode == 0, opened.stdout + opened.stderr
        assert f"backlot: http://127.0.0.1:{port}/p/{PROJECT_ID}" in opened.stdout

        listed = json.loads(_get(f"http://127.0.0.1:{port}/api/projects"))
        assert PROJECT_ID in [p["project_id"] for p in listed]
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    # The plugin cache is read-only input: running the skill wrote nothing into it.
    assert sorted(
        p.relative_to(plugin_cache).as_posix() for p in plugin_cache.rglob("*") if p.is_file()
    ) == [
        ".claude-plugin/plugin.json",
        "LICENSE",
        "NOTICE.md",
        "plugin.json",
        "skills/backlot/SKILL.md",
        "skills/backlot/agents/openai.yaml",
    ]
