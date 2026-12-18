"""Whether a native app may be routed to, with every fact kept separate.

Installed, registered, direct, launch-compliant, version-verified, launchable,
connected and operation-available are distinct observations (Storytold's
doctor ``observations`` model). Native routing requires all of them; anything
the host or this process cannot establish stays ``unverified`` and blocks only
the operations that need it. Nothing here starts a process, installs,
registers or edits a host configuration: every ``fix`` is a proposal the user
approves and runs.

Chain of evidence for one app:

1. registration (static host config) names a server and the command it launches;
2. the command must be the app's own ``<app>-cli`` (direct), with the catalog launch;
3. the executable's SHA-256 must match a binary Storytold reviewed (version known);
4. the adopted launch rules must accept that version (roots, headless, windowless);
5. the registered root folders must exist (rooted apps refuse to start otherwise);
6. the host must report that server connected in a fresh inventory;
7. the operations the plan needs must be in the server's live tool/command list.
"""

from __future__ import annotations

import os
import stat
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from storytold_video.native import inventory as inv
from storytold_video.native.catalog import NativeCatalog, binary_identity, load_catalog
from storytold_video.native.registration import direct_registration_command, discover


@lru_cache(maxsize=64)
def _identity_cached(path: str, key: tuple[tuple[int, ...], ...]) -> dict[str, Any]:
    return binary_identity(path)


def _stat_key(st: os.stat_result) -> tuple[int, ...]:
    # Mode and link count feed the hygiene problems; ctime moves on chmod, link and rename.
    return (
        st.st_dev,
        st.st_ino,
        st.st_mode,
        st.st_nlink,
        st.st_size,
        st.st_mtime_ns,
        st.st_ctime_ns,
    )


def _identity(path: str) -> dict[str, Any]:
    try:
        st = os.lstat(path)
        key = (_stat_key(st),) + ((_stat_key(os.stat(path)),) if stat.S_ISLNK(st.st_mode) else ())
    except (OSError, ValueError):  # missing, dangling, or a path the OS refuses (NUL byte)
        return binary_identity(path)
    return dict(_identity_cached(path, key))


def _launch(reg: dict[str, Any]) -> tuple[Any, ...]:
    """What a registration makes the host start: transport, command and args."""
    args = reg.get("args")
    return (
        reg.get("transport") or "stdio",
        reg.get("command"),
        None if args is None else tuple(args),
    )


def _describe(reg: dict[str, Any]) -> str:
    kind = "direct" if reg["direct"] else "indirect"
    if reg["direct"]:
        kind += ", compliant" if reg["compliant"] else ", non-compliant"
    what = (
        Path(reg["command"]).name if isinstance(reg.get("command"), str) else reg.get("transport")
    )
    return f"{reg['host']} ({kind}: `{what}`)"


def _blocker(code: str, message: str, fix: str | None = None) -> dict[str, str]:
    row = {"code": code, "message": message}
    if fix:
        row["fix"] = fix
    return row


def app_status(
    app: str,
    *,
    registrations: list[dict[str, Any]],
    inventory: dict[str, Any] | None,
    catalog: NativeCatalog,
    now: datetime | None = None,
    max_age: timedelta = inv.DEFAULT_MAX_AGE,
    required_tools: Iterable[str] = (),
    required_commands: Iterable[str] = (),
) -> dict[str, Any]:
    row = catalog.apps[app]
    regs = [r for r in registrations if r["app"] == app]
    blockers: list[dict[str, str]] = []
    obs: dict[str, Any] = {}

    direct = [r for r in regs if r["direct"]]
    indirect = [r for r in regs if not r["direct"]]
    obs["registration"] = {
        "value": [
            {
                "server": r["server"],
                "host": r["host"],
                "direct": r["direct"],
                "compliant": r["compliant"],
                "problems": r["problems"],
            }
            for r in regs
        ],
        "freshness": "observed",
    }
    chosen = next((r for r in direct if r["compliant"]), direct[0] if direct else None)
    work = (chosen or {}).get("roots", {}) or {}
    fix_register = direct_registration_command(app, work.get("work"), catalog)

    if not regs:
        blockers.append(
            _blocker(
                "not_registered",
                f"No host registration launches {row['executable']}.",
                f"After approval, register it directly: `{fix_register}`",
            )
        )
    elif not direct:
        blockers.append(
            _blocker(
                "registration_indirect",
                f"{row['name']} is reachable only through {', '.join(r['server'] for r in indirect)}, "
                "which is not a direct native launch; it is excluded from native routing and left unchanged.",
                f"Optionally add a direct registration under another name: `{direct_registration_command(app, None, catalog, name=app + '-direct')}`",
            )
        )
    if chosen:
        # The host connects one registration per server name, chosen by its own scope precedence
        # (Claude Code: local > project > user), and the inventory names only the server. Every
        # registration under that name must launch the same thing, or the live server cannot be
        # tied to the binary judged here.
        namesakes = [r for r in registrations if r["server"] == chosen["server"]]
        if len({_launch(r) for r in namesakes}) > 1:
            blockers.append(
                _blocker(
                    "registration_ambiguous",
                    f"Server `{chosen['server']}` is registered differently in "
                    + ", ".join(_describe(r) for r in namesakes)
                    + "; the host connects only one of them, so the connected server cannot be "
                    "tied to the reviewed binary.",
                    f"After approval, make every `{chosen['server']}` registration the same direct "
                    f"catalog launch (`{fix_register}`), or remove or rename the others.",
                )
            )

    identity = None
    if chosen:
        identity = _identity(chosen["command"])
        # The hash is cached; which release it matches is always judged against *this* catalog.
        identity["reviewed"] = (
            catalog.identify(identity["sha256"]) if identity.get("sha256") else None
        )
        reviewed = identity["reviewed"]
        # A reviewed hash of another app (a GridCraft build saved as filmcraft-cli) says nothing
        # about this app's version or launch rules.
        wrong_app = reviewed if reviewed and reviewed.get("app") != app else None
        if wrong_app:
            reviewed = identity["reviewed"] = None
        obs["executable"] = {
            "value": "present" if identity["present"] else "absent",
            "path": identity["path"],
            "sha256": identity.get("sha256"),
            "problems": identity["problems"],
            "freshness": "observed",
        }
        obs["version"] = {
            "value": reviewed["version"] if reviewed else None,
            "verified": bool(reviewed),
            "basis": "binary SHA-256 vs Storytold-reviewed releases",
            "first_reviewed_in": reviewed and reviewed["first_reviewed_in"],
            "pinned_release": row["release"]["version"],
            "freshness": "observed",
        }
        if wrong_app:
            obs["version"]["identified_as"] = {
                "app": wrong_app.get("app"),
                "version": wrong_app.get("version"),
            }
        if not chosen["compliant"]:
            blockers.append(
                _blocker(
                    "registration_noncompliant",
                    f"{chosen['server']}: " + "; ".join(chosen["problems"]),
                    f"After approval, replace the registration with the catalog launch: `{fix_register}`",
                )
            )
        if not identity["present"]:
            blockers.append(_blocker("not_installed", f"{identity['path']} is missing."))
        elif identity["problems"]:
            blockers.append(_blocker("binary_untrusted", "; ".join(identity["problems"])))
        if wrong_app:
            other = catalog.apps.get(wrong_app.get("app"), {}).get("name") or wrong_app.get("app")
            blockers.append(
                _blocker(
                    "binary_wrong_app",
                    f"{identity['path']} is the reviewed {other} {wrong_app.get('version')} binary, "
                    f"not {row['name']}; it is never routed as {row['name']}.",
                    f"Install the reviewed release {row['release']['tag']} from {row['repository']}/releases "
                    "and register that binary.",
                )
            )
        elif not reviewed:
            blockers.append(
                _blocker(
                    "version_unverified",
                    f"{row['executable']} does not match any binary Storytold reviewed, so its version "
                    "and window routing are unknown (fail closed).",
                    f"Install the reviewed release {row['release']['tag']} from {row['repository']}/releases",
                )
            )
        else:
            policy = catalog.launch_policy(app, reviewed["version"])
            obs["launch_policy"] = policy
            if not policy["launchable"]:
                blockers.append(
                    _blocker(
                        "version_unsupported",
                        f"{row['name']} {reviewed['version']}: " + "; ".join(policy["reasons"]),
                        f"Install the reviewed release {row['release']['tag']} (do not lower the catalog rules).",
                    )
                )
        if row["confinement"] == "os_only":
            obs["confinement"] = {
                "value": "os_user_wide",
                "note": "no native file roots; use OS isolation for sensitive media",
            }
        else:
            obs["confinement"] = {
                "value": "native_roots",
                "roots": chosen.get("roots"),
                "note": "root flags are not an OS sandbox",
            }

    fresh = inv.freshness(inventory, now=now, max_age=max_age)
    live = None
    if chosen:
        live = inv.server(inventory, chosen["server"])
    obs["connection"] = {
        "value": live["status"] if live else None,
        "inventory": fresh["value"],
        "freshness": "host_reported" if live else "not_checked",
    }
    if regs and chosen:
        if fresh["value"] == "absent":
            blockers.append(
                _blocker(
                    "connection_unverified",
                    "No host inventory: the live connection is unknown.",
                    "Record the host's connected MCP servers (capability_inventory) in this session.",
                )
            )
        elif fresh["value"] != "fresh":
            blockers.append(
                _blocker(
                    "inventory_stale",
                    f"Host inventory is {fresh['value']}; refresh it before Execute.",
                )
            )
        elif live is None or live["status"] != "connected":
            msg = (
                f"Server `{chosen['server']}` is {live['status'] if live else 'not listed'} in this host session"
                + (f": {live.get('error')}" if live and live.get("error") else ".")
            )
            blockers.append(
                _blocker(
                    "not_connected", msg, "Fix the blocker above, then start a new host session."
                )
            )

    tools = set((live or {}).get("tools", []))
    commands = set((live or {}).get("native_commands", []))
    missing_tools = sorted(set(required_tools) - tools) if live else sorted(required_tools)
    missing_cmds = sorted(set(required_commands) - commands) if live else sorted(required_commands)
    obs["operations"] = {
        "required_tools": sorted(required_tools),
        "required_commands": sorted(required_commands),
        "missing_tools": missing_tools,
        "missing_commands": missing_cmds,
    }
    if live and live.get("status") == "connected":
        if missing_tools:
            blockers.append(
                _blocker("required_tool_missing", f"Live tool list lacks {missing_tools}.")
            )
        if missing_cmds:
            blockers.append(
                _blocker(
                    "required_command_missing",
                    f"Live command list lacks {missing_cmds} (discover with command_list before planning).",
                )
            )

    return {
        "app": app,
        "name": row["name"],
        "purpose": row["purpose"],
        "roles": row["video_roles"],
        "server": chosen["server"] if chosen else None,
        "eligible": not blockers,
        "blockers": blockers,
        "observations": obs,
        "card": row["card"],
    }


def native_status(
    apps: Iterable[str] | None = None,
    *,
    inventory: dict[str, Any] | None = None,
    env: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    home: Path | None = None,
    catalog: NativeCatalog | None = None,
    now: datetime | None = None,
    requirements: Mapping[str, Mapping[str, Iterable[str]]] | None = None,
) -> dict[str, Any]:
    """Passive status of every adopted app (or ``apps``); ``requirements[app] = {tools, commands}``."""
    catalog = catalog or load_catalog()
    found = discover(env=env, cwd=cwd, home=home, catalog=catalog)
    names = list(apps) if apps else list(catalog.apps)
    requirements = requirements or {}
    rows = [
        app_status(
            a,
            registrations=found["registrations"],
            inventory=inventory,
            catalog=catalog,
            now=now,
            required_tools=requirements.get(a, {}).get("tools", ()),
            required_commands=requirements.get(a, {}).get("commands", ()),
        )
        for a in names
    ]
    native_servers = {r["server"] for r in found["registrations"]}
    return {
        "version": "1.0",
        "catalog_source": {k: catalog.source[k] for k in ("repository", "release_tag", "commit")},
        "apps": rows,
        "eligible": [r["app"] for r in rows if r["eligible"]],
        "host_config_errors": found["errors"],
        "scopes_inspected": found["scopes_inspected"],
        "inventory": inv.freshness(inventory, now=now),
        "external_mcp": inv.external_capabilities(inventory, native_servers),
        "notice": (
            "Passive: host configs are parsed and binaries hashed, nothing is launched. "
            "A registration is not a connection; only the host session reports one."
        ),
    }


def require_native(
    app: str,
    *,
    inventory: dict[str, Any] | None,
    tools: Iterable[str] = (),
    commands: Iterable[str] = (),
    **kwargs: Any,
) -> dict[str, Any]:
    """Execute-time revalidation for one app; raises :class:`NativeBlocked` with structured blockers."""
    status = native_status(
        [app],
        inventory=inventory,
        requirements={app: {"tools": tools, "commands": commands}},
        **kwargs,
    )
    row = status["apps"][0]
    if not row["eligible"]:
        raise NativeBlocked(app, row["blockers"])
    return row


class NativeBlocked(RuntimeError):
    def __init__(self, app: str, blockers: list[dict[str, str]]) -> None:
        self.app = app
        self.blockers = blockers
        super().__init__(f"{app}: " + "; ".join(b["message"] for b in blockers))
