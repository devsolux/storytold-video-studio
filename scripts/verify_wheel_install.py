"""Build the storytold-video wheel and check it in a clean environment.

Copies the sources to a temporary folder outside the checkout (its path has a
space in it), builds the sdist and, from it, the wheel, installs the wheel into
a fresh virtualenv and runs every check from outside the checkout:

- the package imports from the virtualenv, not from the checkout;
- with no workspace, anything that writes project data stops with a clear error;
- registry discovery, pipeline manifests, JSON schemas, the native catalog,
  built-in playbooks, ComfyUI workflows and the default config all load from the
  wheel, and match what the checkout finds;
- ``storytold-video paths`` finds the instruction library in the wheel (the guide,
  skills and Layer 3 packs, byte for byte as setup.py selects them in the checkout),
  and ``storytold-video python`` runs the virtualenv's interpreter;
- a synthetic project written through the checkpoint API is what Backlot
  (``storytold-backlot serve``) lists and serves, with its static assets.

No paid providers, no model downloads, no native apps. Installing the wheel's
declared dependencies needs a package index, or ``--offline`` with a warm uv
cache.

    python scripts/verify_wheel_install.py [--no-isolation] [--offline] [--keep]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_FILES = ("pyproject.toml", "setup.py", "README.md", "LICENSE", "NOTICE.md")
PATH_ENV = (
    "STORYTOLD_VIDEO_WORKSPACE",
    "STORYTOLD_VIDEO_PROJECTS_DIR",
    "PYTHONPATH",
    "MUSIC_LIBRARY_DIR",
)
PROJECT_ID = "wheel-check-demo"
# A temporary home folder for every probe (set in main), so the ~/storytold-video
# default workspace never reaches the real one.
_HOME: Path | None = None

# Runs inside an environment; prints one JSON object. argv[1]: "inventory" or "write".
PROBE = r"""
import json, sys
import storytold_video
from storytold_video import paths

out = {"package": storytold_video.__file__,
       "checkout": str(paths.CHECKOUT_ROOT) if paths.CHECKOUT_ROOT else None,
       "workspace": str(paths.WORKSPACE_ROOT) if paths.WORKSPACE_ROOT else None}

if sys.argv[1] == "default-workspace":
    from storytold_video.state.checkpoint import init_project
    out["project"] = str(init_project("default-workspace-demo", title="x", pipeline_type="cinematic"))
    out["projects_dir"] = str(paths.projects_dir())

elif sys.argv[1] == "inventory":
    import jsonschema
    from storytold_video.config_model import StorytoldVideoConfig
    from storytold_video.native.catalog import load_catalog
    from storytold_video.pipeline_loader import list_pipelines, load_pipeline
    from storytold_video.playbooks.playbook_loader import list_playbooks
    from storytold_video.schemas.artifacts import list_schemas, load_schema
    from storytold_video.tools.tool_registry import registry

    registry.discover()
    schema_files = sorted(p.relative_to(paths.SCHEMAS_DIR).as_posix() for p in paths.SCHEMAS_DIR.rglob("*.json"))
    for rel in schema_files:
        schema = json.loads((paths.SCHEMAS_DIR / rel).read_text(encoding="utf-8"))
        jsonschema.validators.validator_for(schema).check_schema(schema)
    for name in list_schemas():
        load_schema(name)
    pipelines = list_pipelines()
    for name in pipelines:
        load_pipeline(name)  # validates against the manifest schema and the native catalog
    workflows = sorted(p.name for p in paths.COMFYUI_WORKFLOWS_DIR.glob("*.json"))
    for name in workflows:
        json.loads((paths.COMFYUI_WORKFLOWS_DIR / name).read_text(encoding="utf-8"))
    StorytoldVideoConfig.load()
    builtin_playbooks = sorted(p.stem for p in paths.PLAYBOOKS_DIR.glob("*.yaml"))
    listed = set(list_playbooks())  # built-ins plus the workspace's custom ones
    assert set(builtin_playbooks) <= listed, (builtin_playbooks, listed)
    out.update({
        "tools": sorted(registry.list_all()),
        "pipelines": sorted(pipelines),
        "schemas": schema_files,
        "native_apps": sorted(load_catalog().apps),
        "playbooks": builtin_playbooks,
        "comfyui_workflows": workflows,
        "backlot_ui": sorted(p.name for p in paths.BACKLOT_UI_DIR.iterdir()),
    })

elif sys.argv[1] == "write":
    from storytold_video.state.checkpoint import PROJECTS_DIR, init_project, write_checkpoint
    project = init_project(sys.argv[2], title="Wheel check", pipeline_type="cinematic")
    written = write_checkpoint(PROJECTS_DIR, sys.argv[2], "research", "in_progress", {}, pipeline_type="cinematic")
    out.update({"projects_dir": str(PROJECTS_DIR), "project": str(project), "checkpoint": str(written)})

print(json.dumps(out))
"""

COMPARED = (
    "tools",
    "pipelines",
    "schemas",
    "native_apps",
    "playbooks",
    "comfyui_workflows",
    "backlot_ui",
)


def _library_files() -> list[str]:
    """The checkout files setup.py copies into the wheel's instruction library."""
    spec = importlib.util.spec_from_file_location("storytold_setup", REPO_ROOT / "setup.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # setup() runs only as __main__
    return module.library_files(REPO_ROOT)


def _check_library(venv: Path, package: Path, library: list[str], cwd: Path) -> list[str]:
    """``storytold-video paths`` and ``python`` from the virtualenv, outside the checkout."""
    exe = venv / ("Scripts" if os.name == "nt" else "bin") / "storytold-video"
    failures: list[str] = []
    located = json.loads(_run([str(exe), "paths"], cwd=cwd, env=_env()).stdout)
    root = package / "library"
    if located["source"] != "installed" or Path(located["library"]).resolve() != root:
        failures.append(f"storytold-video paths: library {located['library']}, not {root}")
    if not located["guide_found"]:
        failures.append(f"storytold-video paths: no guide at {located['guide']}")
    shipped = sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    )
    if shipped != library:
        missing, extra = sorted(set(library) - set(shipped)), sorted(set(shipped) - set(library))
        failures.append(f"library files differ: missing {missing[:5]}, extra {extra[:5]}")
    changed = [
        rel
        for rel in set(library) & set(shipped)
        if (root / rel).read_bytes() != (REPO_ROOT / rel).read_bytes()
    ]
    if changed:
        failures.append(f"library files differ from the checkout: {sorted(changed)[:5]}")
    default_projects = (_HOME / "storytold-video" / "projects").resolve()
    if not located["projects"] or Path(located["projects"]).resolve() != default_projects:
        failures.append(f"storytold-video paths: projects {located['projects']}")
    code = "import storytold_video, sys; print(storytold_video.__file__); print(sys.prefix)"
    ran = _run([str(exe), "python", "-c", code], cwd=cwd, env=_env()).stdout.splitlines()
    if not Path(ran[-2]).resolve().is_relative_to(venv.resolve()):
        failures.append(f"storytold-video python imported {ran[-2]}, not the virtualenv's")
    return failures


def _env(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in PATH_ENV}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if _HOME is not None:  # HOME on macOS and Linux, USERPROFILE on Windows
        env["HOME"] = env["USERPROFILE"] = str(_HOME)
    env.update(extra)
    return env


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    print("$", " ".join(f'"{c}"' if " " in c else c for c in cmd), flush=True)
    result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        raise SystemExit(
            f"command failed ({result.returncode}):\n{result.stdout[-3000:]}\n{result.stderr[-3000:]}"
        )
    return result


def _probe(python: Path, mode: str, *args: str, cwd: Path, env: dict[str, str]) -> dict:
    result = _run([str(python), "-c", PROBE, mode, *args], cwd=cwd, env=env)
    return json.loads(result.stdout.strip().splitlines()[-1])


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _get(url: str) -> tuple[int, bytes]:
    with urllib.request.urlopen(url, timeout=5) as response:  # noqa: S310 (loopback only)
        return response.status, response.read()


def _check_backlot(venv: Path, workspace: Path, cwd: Path) -> dict:
    exe = venv / ("Scripts" if os.name == "nt" else "bin") / "storytold-backlot"
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    print(f"$ {exe} serve --port {port}  (STORYTOLD_VIDEO_WORKSPACE={workspace})", flush=True)
    server = subprocess.Popen(
        [str(exe), "serve", "--port", str(port)],
        cwd=cwd,
        env=_env(STORYTOLD_VIDEO_WORKSPACE=str(workspace)),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                status, body = _get(f"{base}/api/health")
                break
            except OSError:
                if server.poll() is not None or time.monotonic() > deadline:
                    raise SystemExit(
                        f"Backlot did not start:\n{server.stdout.read() if server.stdout else ''}"
                    ) from None
                time.sleep(0.2)
        health = json.loads(body)
        _, projects = _get(f"{base}/api/projects")
        board_status, board = _get(f"{base}/api/project/{PROJECT_ID}/state")
        assets = {
            path: _get(base + path)
            for path in ("/", "/ui/board.html", "/ui/board.css", "/ui/board.js", "/ui/lib.js")
        }
        return {
            "health": health,
            "projects": [p["project_id"] for p in json.loads(projects)],
            "board_status": board_status,
            "board_bytes": len(board),
            "assets": {path: (status, len(body)) for path, (status, body) in assets.items()},
        }
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--no-isolation",
        action="store_true",
        help="build with the current environment's setuptools (no download)",
    )
    parser.add_argument(
        "--offline", action="store_true", help="install dependencies from the uv cache only"
    )
    parser.add_argument("--installer", choices=("auto", "uv", "pip"), default="auto")
    parser.add_argument("--keep", action="store_true", help="keep the temporary folder")
    args = parser.parse_args(argv)

    work = Path(tempfile.mkdtemp(prefix="storytold wheel check "))
    global _HOME
    _HOME = work / "home"
    if REPO_ROOT.resolve() in work.resolve().parents:
        raise SystemExit("the temporary folder must be outside the checkout")
    failures: list[str] = []
    try:
        # 1. Build from a copy of the sources, outside the checkout.
        source = work / "source"
        shutil.copytree(
            REPO_ROOT / "src" / "storytold_video",
            source / "src" / "storytold_video",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )
        for name in SOURCE_FILES:
            shutil.copy2(REPO_ROOT / name, source / name)
        library = _library_files()
        for rel in library:
            (source / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / rel, source / rel)
        dist = work / "dist"
        _run(
            [
                sys.executable,
                "-m",
                "build",
                *(["--no-isolation"] if args.no_isolation else []),
                "--outdir",
                str(dist),
                str(source),
            ]
        )
        (wheel,) = dist.glob("storytold_video-*.whl")
        print(f"built {wheel.name}")

        # 2. A fresh virtualenv with only the wheel and its dependencies.
        venv = work / "venv"
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        use_uv = args.installer == "uv" or (args.installer == "auto" and shutil.which("uv"))
        if use_uv:
            _run(["uv", "venv", "--python", sys.executable, str(venv)])
            _run(
                [
                    "uv",
                    "pip",
                    "install",
                    "--python",
                    str(python),
                    *(["--offline"] if args.offline else []),
                    str(wheel),
                ]
            )
        else:
            _run([sys.executable, "-m", "venv", str(venv)])
            _run([str(python), "-m", "pip", "install", "--disable-pip-version-check", str(wheel)])

        # 3. Without a workspace setting: the workspace is ~/storytold-video and
        #    projects go to ~/storytold-video/projects in the (temporary) home folder.
        outside = work / "elsewhere"
        outside.mkdir()
        bare = _probe(python, "default-workspace", cwd=outside, env=_env())
        default = (_HOME / "storytold-video").resolve()
        if not Path(bare["package"]).resolve().is_relative_to(venv.resolve()):
            failures.append(f"package imported from {bare['package']}, not the clean virtualenv")
        if bare["checkout"] is not None:
            failures.append(f"installed copy found a checkout: {bare}")
        if not bare["workspace"] or Path(bare["workspace"]).resolve() != default:
            failures.append(f"default workspace {bare['workspace']} != {default}")
        default_projects = (_HOME / "storytold-video" / "projects").resolve()
        if Path(bare["projects_dir"]).resolve() != default_projects:
            failures.append(f"default projects dir {bare['projects_dir']} != {default_projects}")
        if Path(bare["project"]).resolve().parent != default_projects:
            failures.append(f"project not created in {default_projects}: {bare['project']}")

        # 3b. The instruction library and the storytold-video command.
        package = Path(bare["package"]).resolve().parent
        failures += _check_library(venv, package, library, outside)

        # 4. Resources from the wheel match the checkout.
        installed = _probe(python, "inventory", cwd=outside, env=_env())
        checkout = _probe(Path(sys.executable), "inventory", cwd=REPO_ROOT, env=_env())
        for key in COMPARED:
            if installed[key] != checkout[key]:
                failures.append(f"{key} differ: wheel={installed[key]} checkout={checkout[key]}")
            elif not installed[key]:
                failures.append(f"{key}: nothing found")

        # 5. Checkpoint writes and Backlot share the workspace's project root.
        workspace = work / "work space"
        written = _probe(
            python,
            "write",
            PROJECT_ID,
            cwd=outside,
            env=_env(STORYTOLD_VIDEO_WORKSPACE=str(workspace)),
        )
        expected_projects = (workspace / "projects").resolve()
        if Path(written["projects_dir"]).resolve() != expected_projects:
            failures.append(
                f"checkpoint projects dir {written['projects_dir']} != {expected_projects}"
            )
        if Path(written["checkpoint"]).resolve().parent != expected_projects / PROJECT_ID:
            failures.append(f"checkpoint written to {written['checkpoint']}")
        backlot = _check_backlot(venv, workspace, outside)
        if backlot["health"] != {"ok": True, "app": "backlot"}:
            failures.append(f"health: {backlot['health']}")
        if PROJECT_ID not in backlot["projects"] or backlot["board_status"] != 200:
            failures.append(f"Backlot does not see the checkpointed project: {backlot}")
        for path, (status, size) in backlot["assets"].items():
            if status != 200 or size == 0:
                failures.append(f"static asset {path}: HTTP {status}, {size} bytes")

        summary = {
            "wheel": wheel.name,
            "venv": str(venv),
            "counts": {key: len(installed[key]) for key in COMPARED} | {"library": len(library)},
            "native_apps": installed["native_apps"],
            "projects_dir": written["projects_dir"],
            "backlot": backlot,
            "failures": failures,
        }
        print(json.dumps(summary, indent=2))
    finally:
        if args.keep:
            print(f"kept {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)
    if failures:
        print("FAILED:\n- " + "\n- ".join(failures), file=sys.stderr)
        return 1
    print("wheel install verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
