"""Routing helpers shared by the capability selectors.

Selectors (``video_selector``, ``image_selector``, ``tts_selector``) choose only
among *local* generation tools: tools that run on this machine and need no
network (local GPU inference, a local ComfyUI server, Piper). Remote
generation is never done from Python: when no local tool fits, a selector
returns a structured ``host_mcp`` route telling the AI host to use an MCP
server from its host-reported capability inventory
(``src/storytold_video/schemas/artifacts/capability_inventory.schema.json``). Server names are
never invented here; the host picks one from the inventory and applies the
user's policy (no-paid, local-only, no-external-asset-transfer, fully-offline,
unknown cost is never free) via ``lib.native.inventory.policy_admits``.

Stock/source tools (Pexels, Pixabay) may share a generation capability name in
the registry, but they search and download existing media, so they are not
ranked as generation providers.

A tool that talks to a generation server (ComfyUI) is local only while that
server is on this machine: its client sends workflows and reference images to
whatever URL is configured, so a remote host is not local.
"""

from __future__ import annotations

import ipaddress
from typing import Any
from urllib.parse import urlsplit

#: Runtimes that execute on this machine (``ToolRuntime.LOCAL`` / ``LOCAL_GPU``).
LOCAL_RUNTIMES = frozenset({"local", "local_gpu"})


def is_loopback_url(url: str) -> bool:
    """True when *url* names this machine: ``localhost``, 127.0.0.0/8 or ``::1``."""
    if not isinstance(url, str) or not url.strip():
        return False
    url = url.strip()
    try:
        host = urlsplit(url if "://" in url else f"http://{url}").hostname
    except ValueError:
        return False
    if not host:
        return False
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def generation_server_url(tool: Any) -> str | None:
    """The server URL a tool's client sends work to (e.g. ComfyUI), if it has one."""
    url = getattr(getattr(tool, "_client", None), "server_url", None)
    return url if isinstance(url, str) else None


def is_local_generator(tool: Any) -> bool:
    """True for a tool that generates on this machine without network access."""
    if getattr(tool, "provider", None) == "selector":
        return False
    runtime = getattr(tool, "runtime", None)
    if getattr(runtime, "value", runtime) not in LOCAL_RUNTIMES:
        return False
    profile = getattr(tool, "resource_profile", None)
    if getattr(profile, "network_required", False):
        return False
    # A local runtime flag is static; the configured server decides where the work goes.
    server_url = generation_server_url(tool)
    return server_url is None or is_loopback_url(server_url)


def is_stock_source(tool: Any) -> bool:
    """True for a stock search/download tool (it finds media, it does not generate)."""
    return any(str(cap).startswith("stock_") for cap in (getattr(tool, "capabilities", None) or []))


def host_mcp_route(capability: str, reason: str, **details: Any) -> dict[str, Any]:
    """Structured hand-off: the host should use a connected MCP server.

    ``capability`` is a capability-inventory category (for example
    ``video_generation``); the host matches it against the servers it reported
    connected. No server name is suggested.
    """
    from storytold_video.native.inventory import CATEGORIES

    if capability not in CATEGORIES:
        raise ValueError(f"{capability!r} is not a capability-inventory category")
    route: dict[str, Any] = {
        "route": "host_mcp",
        "capability": capability,
        "reason": reason,
    }
    route.update({k: v for k, v in details.items() if v is not None})
    return route


def host_mcp_result(capability: str, reason: str, **details: Any):
    """A failed ToolResult (nothing was generated) carrying the host_mcp route."""
    from storytold_video.tools.base_tool import ToolResult

    route = host_mcp_route(capability, reason, **details)
    return ToolResult(
        success=False,
        data=route,
        error=(
            f"{reason} Use a host-connected MCP server with capability "
            f"'{capability}' from the capability inventory."
        ),
    )


def no_local_fit_reason(
    capability: str,
    registered: list[Any],
    *,
    operation: str | None = None,
) -> str:
    """Explain why no local tool was selected, without mentioning credentials."""
    from storytold_video.tools.base_tool import ToolStatus

    if not registered:
        return f"No local {capability} tool is installed."
    if not any(t.get_status() == ToolStatus.AVAILABLE for t in registered):
        names = ", ".join(sorted(t.name for t in registered))
        return f"No local {capability} tool is ready on this machine ({names} not set up)."
    if operation:
        return (
            f"No ready local {capability} tool supports operation '{operation}' "
            "with the requested constraints."
        )
    return f"No ready local {capability} tool fits the requested constraints."


def filter_explicit_route(inputs, candidates):
    tool_name = inputs.get("preferred_tool")
    host = inputs.get("hosting_provider")
    model_field = next((f for f in ("model", "model_id", "model_name") if inputs.get(f)), None)
    model = inputs.get(model_field) if model_field else None
    selected = []
    unvouched = []  # targeted open-field tools that cannot vouch for `model`
    for tool in candidates:
        if tool_name and tool.name != tool_name:
            continue
        if host and getattr(tool, "hosting_provider", tool.provider) != host:
            continue
        if model:
            props = tool.input_schema.get("properties", {})
            models = set()
            for field in ("model", "model_id", "model_name"):
                models.update(props.get(field, {}).get("enum", []))
            models.update(getattr(tool, "_MODELS", {}))
            models.update(getattr(tool, "_MODEL_ALIASES", {}))
            models.update(tool.get_info().get("model_catalog", {}))
            # Free-form model fields can't be enumerated; such a tool may still
            # vouch for a specific value (e.g. piper: an installed voice or .onnx path).
            vouch = getattr(tool, "vouches_for_model", None)
            if model not in models and not (model_field in props and vouch and vouch(model)):
                # An open field can accept a caller-pinned model without
                # claiming that unrelated free-form tools support it in auto mode.
                if not (
                    not models
                    and model_field in props
                    and (tool_name or tool.provider == inputs.get("preferred_provider"))
                ):
                    continue
                unvouched.append(tool)
        operation = inputs.get("generation_mode") or inputs.get("operation")
        routes = getattr(tool, "routes", None) or getattr(tool, "models", None)
        if isinstance(routes, dict) and operation and operation != "rank":
            model_routes = routes.get(model, {}) if model else next(iter(routes.values()), {})
            normalized = (
                "text_to_video"
                if operation == "generate" and tool.capability == "video_generation"
                else operation
            )
            if tool.capability == "image_generation":
                if normalized == "generate" and "text_to_image" in model_routes:
                    has_references = any(
                        inputs.get(key)
                        for key in ("image_url", "image_urls", "image_path", "image_paths")
                    )
                    normalized = "image_to_image" if has_references else "text_to_image"
                elif normalized == "edit" and "image_to_image" in model_routes:
                    normalized = "image_to_image"
            if normalized == "video_edit" and "video_to_video_edit" in model_routes:
                normalized = "video_to_video_edit"
            if normalized not in model_routes:
                continue
        if tool.capability == "image_generation":
            props = tool.input_schema.get("properties", {})
            if any(inputs.get(k) and k not in props for k in ("mask_path", "mask_url")):
                continue
            # Template tools (accepts_image_input) decide from the template the
            # request's ``workflow`` selects, not from the default's schema.
            accepts_image = getattr(tool, "accepts_image_input", None)
            if accepts_image is not None and accepts_image(inputs):
                props = {**props, "image_path": {}}
            if any(
                inputs.get(k) and k not in props and "images" not in props
                for k in ("image_path", "image_paths", "image_url", "image_urls")
            ):
                continue
            if operation == "precise_edit" and not (
                getattr(tool, "supports", {}).get("precise_edit")
                or isinstance(routes, dict)
                and any("precise_edit" in r for r in routes.values())
            ):
                continue
        selected.append(tool)
    # A tool that declares the model beats one that merely might accept it.
    vouched = [t for t in selected if t not in unvouched]
    return vouched or selected
