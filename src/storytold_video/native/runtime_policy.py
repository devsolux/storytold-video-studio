"""Composition runtime policy: ``native`` (FilmCraft) is the only composition runtime.

The artifact schemas accept only ``native`` for ``render_runtime``. This module is the
write-side guard used by checkpoints and the planner, so a hand-edited artifact with
any other value is refused with a clear message instead of reaching FilmCraft.
"""

from __future__ import annotations

from typing import Any

NATIVE = "native"

MESSAGE = (
    "render_runtime '{value}' ({where}) is not supported: storytold-video composes only with "
    "the native FilmCraft timeline (render_runtime 'native'). Fix the artifact and re-approve it."
)


class UnsupportedRuntimeError(ValueError):
    def __init__(self, where: str, value: Any) -> None:
        self.where = where
        self.value = value
        super().__init__(MESSAGE.format(value=value, where=where))


def runtime_fields(artifacts: dict[str, Any]) -> list[tuple[str, Any]]:
    """Every runtime value carried by the canonical artifacts in a checkpoint payload."""
    out: list[tuple[str, Any]] = []
    proposal = artifacts.get("proposal_packet")
    if isinstance(proposal, dict) and isinstance(proposal.get("production_plan"), dict):
        out.append(
            (
                "proposal_packet.production_plan.render_runtime",
                proposal["production_plan"].get("render_runtime"),
            )
        )
    edit = artifacts.get("edit_decisions")
    if isinstance(edit, dict):
        out.append(("edit_decisions.render_runtime", edit.get("render_runtime")))
    review = artifacts.get("final_review")
    if isinstance(review, dict) and isinstance(review.get("promise_preservation"), dict):
        out.append(
            (
                "final_review.promise_preservation.render_runtime_used",
                review["promise_preservation"].get("render_runtime_used"),
            )
        )
    report = artifacts.get("render_report")
    if isinstance(report, dict):
        out.append(("render_report.render_runtime", report.get("render_runtime")))
    return [(w, v) for w, v in out if v is not None]


def is_native(value: Any) -> bool:
    return isinstance(value, str) and value.lower() == NATIVE


def require_native(artifacts: dict[str, Any]) -> None:
    """Raise :class:`UnsupportedRuntimeError` when an artifact names a runtime other than native."""
    for where, value in runtime_fields(artifacts):
        if not is_native(value):
            raise UnsupportedRuntimeError(where, value)
