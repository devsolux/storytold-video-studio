"""Passive view of how a host registered each native app: direct, indirect or non-compliant.

Ported from Storytold ``storytold_tools/doctor.py`` (``host_configs``,
``registrations``, ``runnable``): host configuration files are *parsed, never
executed*. Asking a host to list its servers (``claude mcp list``) can start
every registered server to health-check it, so this module never does that.

Only each server's transport, ``command`` and ``args`` are kept. ``env``,
headers, account data and every other field of these files are never read
into results or logs.

A registration found here is evidence of what the host *would* launch, not
proof that the host loaded, approved or connected it; the live connection is
reported separately by the host (see :mod:`lib.native.inventory`).

Classification of one registration against the adopted catalog:

* ``direct``      stdio transport whose command is an absolute path to the
                  app's own ``<app>-cli`` executable.
* ``indirect``    any other transport or command: a launcher package, a
                  forwarding or bridge server, ``npx``/``uvx``/``node``/
                  ``python``/``docker``/a shell. Never routed as native, never
                  modified.
* launch compliance compares the args to the catalog launch exactly
  (``{work}``/``{outputs}`` bind to the registered root folders, which must be
  ``outputs == work/outputs`` and exist, or the app cannot start).
"""

from __future__ import annotations

import json
import os
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from storytold_video.native.catalog import NativeCatalog, load_catalog

MAX_CONFIG = 8 * 1024 * 1024
FORWARDERS = {
    "npx",
    "npm",
    "pnpm",
    "bunx",
    "bun",
    "yarn",
    "uvx",
    "uv",
    "pipx",
    "node",
    "deno",
    "python",
    "python3",
    "docker",
    "podman",
    "sh",
    "bash",
    "zsh",
    "cmd",
    "cmd.exe",
    "powershell",
    "pwsh",
    "env",
}


ConfigKey = str | tuple[str, ...]


def host_configs(
    env: Mapping[str, str], cwd: Path, home: Path
) -> list[tuple[str, Path, ConfigKey]]:
    """Static registration sources, user scope first (as Storytold's doctor reads them).

    Local divergence: Claude Code's local scope (``projects[<cwd>].mcpServers`` in
    ``~/.claude.json``) is read too, because it outranks the project and user scopes in
    that host; a server name registered differently there must not go unseen.
    """
    codex_home = Path(env["CODEX_HOME"]) if env.get("CODEX_HOME") else home / ".codex"
    claude_home = Path(env["CLAUDE_CONFIG_DIR"]) if env.get("CLAUDE_CONFIG_DIR") else home
    return [
        ("codex", codex_home / "config.toml", "mcp_servers"),
        ("claude_user", claude_home / ".claude.json", "mcpServers"),
        ("codex_project", cwd / ".codex" / "config.toml", "mcp_servers"),
        ("claude_project", cwd / ".mcp.json", "mcpServers"),
        ("claude_local", claude_home / ".claude.json", ("projects", str(cwd), "mcpServers")),
    ]


def _string_list(value: object) -> list[str] | None:
    return (
        list(value) if isinstance(value, list) and all(isinstance(v, str) for v in value) else None
    )


def read_registrations(path: Path, key: ConfigKey) -> dict[str, dict[str, Any]]:
    """Server name -> {transport, command, args} from one TOML or JSON host config.

    ``key`` is the servers table, or a path to it (``("projects", <cwd>, "mcpServers")``);
    a missing table on the way means no registrations.
    """
    if path.stat().st_size > MAX_CONFIG:
        raise ValueError("host config exceeds the size limit")
    data = path.read_bytes()
    try:
        parsed = (
            tomllib.loads(data.decode("utf-8"))
            if path.suffix == ".toml"
            else json.loads(data.decode("utf-8"))
        )
    except (ValueError, UnicodeError, RecursionError):
        # Fixed message: parser text can quote bytes of a file that also holds account data.
        raise ValueError(
            f"not valid {'TOML' if path.suffix == '.toml' else 'JSON'} (or nested too deeply)"
        ) from None
    if not isinstance(parsed, dict):
        raise ValueError("host config must be an object/table")
    servers: Any = parsed
    for part in (key,) if isinstance(key, str) else key:
        servers = servers.get(part, {})
        if not isinstance(servers, dict):
            # Name the table without the folder path (the message lands in results).
            raise ValueError(
                f"{key if isinstance(key, str) else '.'.join((key[0], '<this folder>', key[-1]))} "
                "must be an object/table"
            )
    out: dict[str, dict[str, Any]] = {}
    for name, row in servers.items():
        if not isinstance(row, dict):
            out[str(name)] = {"transport": "unknown", "command": None, "args": None}
            continue
        transport = (
            row.get("type")
            or row.get("transport")
            or ("stdio" if "command" in row else ("http" if "url" in row else "unknown"))
        )
        out[str(name)] = {
            "transport": str(transport),
            "command": row.get("command") if isinstance(row.get("command"), str) else None,
            "args": _string_list(row.get("args", [])),
        }
    return out


def runnable(command: object) -> bool:
    return (
        isinstance(command, str)
        and Path(command).is_absolute()
        and Path(command).is_file()
        and os.access(command, os.X_OK)
    )


def classify(
    name: str, registration: dict[str, Any], catalog: NativeCatalog | None = None
) -> dict[str, Any]:
    """Judge one registration: which app it launches, whether directly, and whether the launch is compliant."""
    catalog = catalog or load_catalog()
    command, args, transport = (
        registration.get("command"),
        registration.get("args"),
        registration.get("transport"),
    )
    result: dict[str, Any] = {
        "server": name,
        "transport": transport,
        "command": command,
        "args": args,
        "app": None,
        "direct": False,
        "compliant": False,
        "roots": None,
        "problems": [],
    }
    if transport not in (None, "stdio"):
        result["problems"].append(f"{transport} transport: not a direct local native process")
        return result
    if not isinstance(command, str):
        result["problems"].append("registration has no command")
        return result
    if "\x00" in command or any("\x00" in a for a in args or []):
        # No host can launch it, and the OS refuses the path: unusable, never stat'ed.
        result["app"] = catalog.app_for_executable(command.replace("\x00", ""))
        result["problems"].append("command or args contain a NUL byte; the host cannot launch it")
        return result
    app = catalog.app_for_executable(command)
    base = Path(command).name.lower()
    if app is None:
        hint = (
            "a launcher/forwarding command"
            if base in FORWARDERS
            else "not a reviewed native executable"
        )
        # A forwarder may still name a native app in its args; record it so the user sees which app it fronts.
        fronted = next(
            (a for a in (args or []) for x in [catalog.app_for_executable(a)] if x), None
        )
        if fronted:
            result["app"] = catalog.app_for_executable(fronted)
        result["problems"].append(f"command `{Path(command).name}` is {hint}")
        return result
    result["app"] = app
    if not Path(command).is_absolute():
        result["problems"].append(
            "command is not an absolute path (PATH lookup cannot be verified)"
        )
        return result
    result["direct"] = True
    if not runnable(command):
        result["problems"].append("registered command is missing or not executable")
    expected = catalog.expected_args(app)
    if args is None or len(args) != len(expected):
        result["problems"].append(f"launch args differ from the reviewed catalog launch {expected}")
        return result
    bound: dict[str, str] = {}
    for want, got in zip(expected, args, strict=True):
        if want in ("{work}", "{outputs}"):
            if bound.setdefault(want, got) != got:
                result["problems"].append(f"{want} is bound to two different folders")
        elif want != got:
            result["problems"].append(
                f"launch args differ from the reviewed catalog launch {expected}"
            )
            return result
    if bound:
        work, outputs = Path(bound["{work}"]), Path(bound.get("{outputs}", ""))
        roots = {
            "work": str(work),
            "outputs": str(outputs),
            "exist": work.is_dir() and outputs.is_dir(),
        }
        result["roots"] = roots
        if not (work.is_absolute() and outputs == work / "outputs"):
            result["problems"].append("output root must be exactly <work root>/outputs")
        if not roots["exist"]:
            result["problems"].append(
                f"root folders are missing ({work}); the app refuses to start without them"
            )
    result["compliant"] = not result["problems"]
    return result


def discover(
    env: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    home: Path | None = None,
    catalog: NativeCatalog | None = None,
) -> dict[str, Any]:
    """Every registration that launches (or fronts) an adopted app, across the host scopes read."""
    env = os.environ if env is None else env
    cwd = cwd or Path.cwd()
    home = home or Path.home()
    catalog = catalog or load_catalog()
    rows: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for host, path, key in host_configs(env, cwd, home):
        if not path.is_file():
            continue
        try:
            servers = read_registrations(path, key)
        except (OSError, ValueError) as exc:
            errors.append({"host": host, "config": str(path), "error": str(exc)[:300]})
            continue
        for name, reg in servers.items():
            judged = classify(name, reg, catalog)
            if judged["app"] in catalog.apps or name in catalog.apps:
                judged["app"] = judged["app"] or name
                rows.append({"host": host, "config": str(path), **judged})
    return {
        "registrations": rows,
        "errors": errors,
        "scopes_inspected": [h for h, _, _ in host_configs(env, cwd, home)],
        "notice": "Static view of host registration files; a registration is not a live connection.",
    }


def direct_registration_command(
    app: str,
    work: str | None,
    catalog: NativeCatalog | None = None,
    bin_dir: str = "<absolute path to the CLI folder>",
    name: str | None = None,
) -> str:
    """The one explicit host command that registers ``app`` directly with the catalog launch (shown, never run)."""
    catalog = catalog or load_catalog()
    row = catalog.apps[app]
    args = [
        a.replace("{work}", work or "<work root>").replace(
            "{outputs}", (work + "/outputs") if work else "<work root>/outputs"
        )
        for a in row["args"]
    ]
    exe = row["executable"] + (".exe" if os.name == "nt" else "")
    return f"claude mcp add --scope user {name or app} -- {bin_dir}/{exe} " + " ".join(args)
