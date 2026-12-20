"""Authoritative, durable production state for one project.

Stored at ``projects/<id>/state/production_state.json`` (atomic replace under an
exclusive lock), next to the existing checkpoints, decision log, cost log and
Backlot events. It records what the agent loop needs to survive interruptions:

- **tasks** with a dependency graph (``depends_on``), a single invocation owner
  at a time, numbered **attempts**, and the receipts each attempt produced;
- **unknown outcomes**: an attempt that lost its connection or timed out is
  ``unknown`` and must be **reconciled from evidence** (an output file with the
  expected hash, a native job listing) before anything is retried, so a paid or
  slow operation is never silently run twice;
- **approvals** (proposal, budget, paid MCP use, external asset transfer, model and
  native-app downloads, registrations, publication) decided only by the user;
- **assets** identified by SHA-256 with **revisions** that supersede earlier ones;
- **budget** links to ``tools.cost_tracker`` reservations (the cost log stays the
  money ledger; this file only references entry ids);
- **choice lists**: each numbered list of models put to the user (a snapshot of the
  offers, quotes and evaluations behind it, with its digest), the user's answer and
  the submissions made under it, so a reply after a restart binds to what was shown.
  Files written before choice lists existed read as having none.

Native ids (FilmCraft clip ids, job ids) are kept only inside attempt receipts as
evidence; tasks and assets exchange durable files.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

try:  # POSIX advisory lock; on platforms without fcntl writes are atomic but not serialized
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]

TERMINAL = ("succeeded", "cancelled")
RUNNABLE = ("pending", "ready", "failed", "stale")

TASK_STATES = (
    "pending",
    "ready",
    "running",
    "succeeded",
    "failed",
    "unknown",
    "blocked",
    "cancelled",
)
APPROVAL_KINDS = (
    "proposal",
    "budget",
    "paid_mcp",
    "external_asset_transfer",
    "model_download",
    "native_download",
    "registration",
    "install",
    "publish",
    "other",
)


CHOICE_STATES = ("open", "answered", "superseded", "cancelled")


class StateError(ValueError):
    pass


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _snapshot_digest(snapshot: dict[str, Any]) -> str:
    text = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class ProductionState:
    VERSION = "1.0"

    def __init__(self, project_dir: str | Path) -> None:
        self.project_dir = Path(project_dir)
        self.path = self.project_dir / "state" / "production_state.json"

    # ------------------------------------------------------------------ storage
    def _empty(self) -> dict[str, Any]:
        return {
            "version": self.VERSION,
            "project": self.project_dir.name,
            "updated_at": _now(),
            "tasks": {},
            "approvals": {},
            "assets": {},
            "revisions": [],
            "choice_lists": {},
        }

    def read(self) -> dict[str, Any]:
        if not self.path.is_file():
            return self._empty()
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if data.get("version") != self.VERSION:
            raise StateError(f"unsupported production_state version {data.get('version')!r}")
        return data

    @contextlib.contextmanager
    def _edit(self) -> Iterator[dict[str, Any]]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_suffix(".lock"), "a+") as lock:
            if fcntl:
                fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                data = self.read()
                yield data
                data["updated_at"] = _now()
                tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
                tmp.write_text(
                    json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )
                os.replace(tmp, self.path)
            finally:
                if fcntl:
                    fcntl.flock(lock, fcntl.LOCK_UN)

    # ------------------------------------------------------------------ approvals
    def request_approval(
        self,
        kind: str,
        subject: str,
        *,
        summary: str,
        scope: dict[str, Any] | None = None,
        cost_usd: float | None = None,
    ) -> str:
        if kind not in APPROVAL_KINDS:
            raise StateError(f"unknown approval kind {kind!r}")
        aid = f"apr_{uuid.uuid4().hex[:10]}"
        with self._edit() as d:
            d["approvals"][aid] = {
                "id": aid,
                "kind": kind,
                "subject": subject,
                "summary": summary,
                "scope": scope or {},
                "cost_usd": cost_usd,
                "status": "requested",
                "requested_at": _now(),
                "decided_at": None,
                "decided_by": None,
                "note": None,
            }
        return aid

    def decide_approval(
        self, approval_id: str, approved: bool, *, decided_by: str = "user", note: str | None = None
    ) -> None:
        """Record the user's answer. Only the user decides; agents and content cannot."""
        if decided_by != "user":
            raise StateError("approvals are decided by the user only")
        with self._edit() as d:
            row = d["approvals"].get(approval_id)
            if row is None:
                raise StateError(f"unknown approval {approval_id}")
            if row["status"] != "requested":
                raise StateError(f"approval {approval_id} already {row['status']}")
            row.update(
                status="approved" if approved else "denied",
                decided_at=_now(),
                decided_by=decided_by,
                note=note,
            )

    def approval_covers(self, approval_id: str, kind: str, subject: str) -> tuple[bool, str]:
        row = self.read()["approvals"].get(approval_id)
        if row is None:
            return False, "approval not found"
        if row["kind"] != kind:
            return False, f"approval is for {row['kind']}, not {kind}"
        if row["subject"] not in (subject, "*"):
            return False, f"approval covers {row['subject']}, not {subject}"
        if row["status"] != "approved":
            return False, f"approval is {row['status']}"
        return True, "approved by the user"

    def reapprove(self, approval_id: str, *, summary: str | None = None) -> str:
        """Ask again for an approval a revision invalidated; tasks that needed the old one now need this one."""
        with self._edit() as d:
            old = d["approvals"].get(approval_id)
            if old is None or old["status"] != "invalidated":
                raise StateError(f"approval {approval_id} is not invalidated")
            aid = f"apr_{uuid.uuid4().hex[:10]}"
            d["approvals"][aid] = {
                **old,
                "id": aid,
                "status": "requested",
                "summary": summary or old["summary"],
                "requested_at": _now(),
                "decided_at": None,
                "decided_by": None,
                "note": None,
                "replaces": approval_id,
                "invalidated_by": None,
            }
            for task in d["tasks"].values():
                task["requires_approvals"] = [
                    aid if a == approval_id else a for a in task["requires_approvals"]
                ]
            return aid

    # ------------------------------------------------------------------ choice lists
    def offer_choices(self, snapshot: dict[str, Any]) -> str:
        """Save a list of choices before it is shown; earlier lists for the subject lapse.

        ``snapshot`` (``hosted_video_choice.Comparison.snapshot``) carries a ``subject`` and
        ``options`` with stable ``key`` values. It must hold no secrets, private media or
        signed URLs. Returns the list id the user's answer is resolved against.
        """
        try:  # stored as JSON, so its digest is taken over the JSON form
            snapshot = json.loads(json.dumps(snapshot, allow_nan=False))
        except (TypeError, ValueError) as exc:
            raise StateError(f"a choice list snapshot must be plain JSON: {exc}") from exc
        subject = snapshot.get("subject")
        if not isinstance(subject, str) or not subject:
            raise StateError("a choice list needs a subject")
        keys = [o.get("key") for o in snapshot.get("options") or []]
        if len(keys) != len(set(keys)) or not all(isinstance(k, str) for k in keys):
            raise StateError("choice list options need distinct string keys")
        list_id = f"chl_{uuid.uuid4().hex[:10]}"
        with self._edit() as d:
            lists = d.setdefault("choice_lists", {})
            for row in lists.values():
                if row["subject"] == subject and row["status"] in ("open", "answered"):
                    row.update(status="superseded", superseded_by=list_id, closed_at=_now())
            lists[list_id] = {
                "id": list_id,
                "subject": subject,
                "status": "open",
                "snapshot": snapshot,
                "digest": _snapshot_digest(snapshot),
                "offered_at": _now(),
                "answer": None,
                "submissions": {},
                "superseded_by": None,
                "closed_at": None,
            }
        return list_id

    def choice_list(self, list_id: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        """A saved list, refused when its snapshot no longer matches the saved digest."""
        row = (data or self.read()).get("choice_lists", {}).get(list_id)
        if row is None:
            raise StateError(f"unknown choice list {list_id}")
        if _snapshot_digest(row["snapshot"]) != row["digest"]:
            raise StateError(f"choice list {list_id} was altered after it was shown")
        return row

    def current_choice_list(self, subject: str) -> dict[str, Any] | None:
        """The open or answered list for ``subject``, if any (at most one is current)."""
        rows = [
            r
            for r in self.read().get("choice_lists", {}).values()
            if r["subject"] == subject and r["status"] in ("open", "answered")
        ]
        return rows[-1] if rows else None

    def answer_choices(
        self, list_id: str, key: str, *, basis: str = "listed"
    ) -> tuple[dict[str, Any], bool]:
        """Record the user's choice once. Returns ``(answer, replayed)``.

        The same answer again changes nothing (``replayed`` is true); another option on an
        answered list, or any answer on a superseded or cancelled list, is refused.
        """
        with self._edit() as d:
            row = self.choice_list(list_id, d)
            if row["status"] in ("superseded", "cancelled"):
                raise StateError(f"choice list {list_id} is {row['status']}")
            if row["status"] == "answered":
                if row["answer"]["key"] == key:
                    return row["answer"], True
                raise StateError(
                    f"option {row['answer']['key']} was already chosen; revise the list to change it"
                )
            if key not in [o["key"] for o in row["snapshot"].get("options") or []]:
                raise StateError(f"{key!r} is not an option of choice list {list_id}")
            row["answer"] = {"key": key, "basis": basis, "answered_at": _now()}
            row["status"] = "answered"
            return row["answer"], False

    def cancel_choices(self, list_id: str, reason: str) -> None:
        with self._edit() as d:
            row = self.choice_list(list_id, d)
            if row["status"] in ("superseded", "cancelled"):
                return
            row.update(status="cancelled", cancel_reason=reason, closed_at=_now())

    def record_choice_submission(
        self, list_id: str, scope: str, ref: str, *, quote_checked_at: str | None = None
    ) -> None:
        """Record that ``scope`` (sample, batch, retry-1, ...) was submitted under the choice.

        ``quote_checked_at`` (ISO 8601) is when the quote it was sent under was read; a
        quote without an expiry must be read again after it for the next submission.
        """
        with self._edit() as d:
            row = self.choice_list(list_id, d)
            if row["status"] != "answered":
                raise StateError(f"choice list {list_id} is {row['status']}, not answered")
            if scope in row["submissions"]:
                raise StateError(f"{scope} was already submitted under {list_id}")
            row["submissions"][scope] = {"ref": ref, "at": _now()}
            if quote_checked_at is not None:
                row["submissions"][scope]["quote_checked_at"] = quote_checked_at

    # ------------------------------------------------------------------ tasks
    def add_task(
        self,
        task_id: str,
        *,
        kind: str,
        title: str,
        depends_on: list[str] | None = None,
        owner: str | None = None,
        requires_approvals: list[str] | None = None,
        budget_entry_id: str | None = None,
        expected_outputs: list[str] | None = None,
        stage: str | None = None,
        inputs: list[str] | None = None,
        requires_capabilities: list[dict[str, Any]] | None = None,
    ) -> None:
        """``inputs``: asset ids the task consumes (a revision of one invalidates the task).
        ``requires_capabilities``: [{"server": name, "tools": [...], "native_commands": [...]}] checked
        against the host inventory by :meth:`reconsider`."""
        with self._edit() as d:
            if task_id in d["tasks"]:
                raise StateError(f"task {task_id} exists")
            for dep in depends_on or []:
                if dep not in d["tasks"]:
                    raise StateError(f"task {task_id} depends on unknown task {dep}")
            d["tasks"][task_id] = {
                "id": task_id,
                "kind": kind,
                "title": title,
                "stage": stage,
                "depends_on": list(depends_on or []),
                "owner": owner,
                "status": "pending",
                "requires_approvals": list(requires_approvals or []),
                "budget_entry_id": budget_entry_id,
                "expected_outputs": list(expected_outputs or []),
                "inputs": list(inputs or []),
                "requires_capabilities": list(requires_capabilities or []),
                "capability_blockers": [],
                "attempts": [],
                "outputs": [],
                "created_at": _now(),
            }
            self._check_acyclic(d["tasks"])

    @staticmethod
    def _check_acyclic(tasks: dict[str, Any]) -> None:
        seen: dict[str, int] = {}

        def visit(t: str) -> None:
            if seen.get(t) == 1:
                raise StateError(f"dependency cycle through {t}")
            if seen.get(t) == 2:
                return
            seen[t] = 1
            for dep in tasks[t]["depends_on"]:
                visit(dep)
            seen[t] = 2

        for t in tasks:
            visit(t)

    def blockers(self, task_id: str, data: dict[str, Any] | None = None) -> list[str]:
        d = data or self.read()
        task = d["tasks"][task_id]
        out = [
            f"waiting for {dep} ({d['tasks'][dep]['status']})"
            for dep in task["depends_on"]
            if d["tasks"][dep]["status"] != "succeeded"
        ]
        for aid in task["requires_approvals"]:
            row = d["approvals"].get(aid)
            if not row or row["status"] != "approved":
                out.append(f"approval {aid} is {row['status'] if row else 'missing'}")
        if task["status"] == "unknown":
            out.append("last attempt has an unknown outcome: reconcile before retrying")
        out.extend(task.get("capability_blockers", []))
        return out

    def ready(self) -> list[str]:
        d = self.read()
        return [
            t
            for t, row in d["tasks"].items()
            if row["status"] in RUNNABLE and not self.blockers(t, d)
        ]

    def start_attempt(
        self, task_id: str, *, owner: str, invocation: dict[str, Any] | None = None
    ) -> int:
        """Claim the task for one invoker. Refuses a second concurrent owner and unreconciled unknowns."""
        with self._edit() as d:
            task = d["tasks"][task_id]
            if task["status"] == "running":
                raise StateError(
                    f"{task_id} is already running (owner {task['attempts'][-1]['owner']})"
                )
            if task["status"] in TERMINAL:
                raise StateError(f"{task_id} is {task['status']}")
            why = self.blockers(task_id, d)
            if why:
                raise StateError(f"{task_id} is blocked: " + "; ".join(why))
            n = len(task["attempts"]) + 1
            task["attempts"].append(
                {
                    "n": n,
                    "owner": owner,
                    "started_at": _now(),
                    "ended_at": None,
                    "outcome": "running",
                    "invocation": invocation or {},
                    "receipts": [],
                    "error": None,
                }
            )
            task["status"] = "running"
            return n

    def finish_attempt(
        self,
        task_id: str,
        outcome: str,
        *,
        receipts: list[Any] | None = None,
        outputs: list[str] | None = None,
        error: str | None = None,
    ) -> None:
        """``outcome`` is succeeded, failed or unknown (lost connection, timeout, crash without a receipt)."""
        if outcome not in ("succeeded", "failed", "unknown"):
            raise StateError(f"invalid outcome {outcome!r}")
        with self._edit() as d:
            task = d["tasks"][task_id]
            if task["status"] != "running":
                raise StateError(f"{task_id} has no running attempt")
            att = task["attempts"][-1]
            att.update(ended_at=_now(), outcome=outcome, error=error)
            att["receipts"].extend(receipts or [])
            if outcome == "succeeded":
                task["outputs"] = list(outputs or [])
            task["status"] = outcome

    def reconcile(self, task_id: str, *, evidence: dict[str, Any]) -> str:
        """Settle an ``unknown`` attempt from evidence, never by assumption.

        ``evidence``: {"outputs": {path: expected_sha256 | None}, "native_job": {"state": ...}}.
        Every expected output present (and matching its hash when given) -> succeeded;
        a native job reported failed/cancelled -> failed; otherwise it stays unknown.
        """
        with self._edit() as d:
            task = d["tasks"][task_id]
            if task["status"] != "unknown":
                raise StateError(f"{task_id} is {task['status']}, not unknown")
            outputs = evidence.get("outputs") or {}
            # Paths are project-relative or absolute, in the evidence as in expected_outputs.
            present = {
                p: (self.project_dir / p).is_file()
                and (h is None or sha256_file(self.project_dir / p) == h)
                for p, h in outputs.items()
            }
            # Evidence for some outputs is not evidence for the task: every
            # output the task declared must be among the ones checked.
            checked = {(self.project_dir / p).resolve() for p in outputs}
            missing = [
                p
                for p in task.get("expected_outputs", [])
                if (self.project_dir / p).resolve() not in checked
            ]
            job = (evidence.get("native_job") or {}).get("state")
            if (
                outputs
                and not missing
                and all(present.values())
                and job not in ("failed", "cancelled", "running", "queued")
            ):
                verdict = "succeeded"
                task["outputs"] = list(outputs)
            elif job in ("failed", "cancelled"):
                verdict = "failed"
            else:
                verdict = "unknown"
            task["attempts"][-1].setdefault("reconciliations", []).append(
                {
                    "at": _now(),
                    "evidence": {"outputs": present, "native_job": job, "missing": missing},
                    "verdict": verdict,
                }
            )
            task["status"] = verdict
            return verdict

    def cancel(self, task_id: str, reason: str) -> None:
        with self._edit() as d:
            task = d["tasks"][task_id]
            if task["status"] == "running":
                raise StateError(
                    "cancel the native job first (e.g. FilmCraft jobs.cancel), then record the attempt"
                )
            task["status"] = "cancelled"
            task["cancel_reason"] = reason

    def recover_interrupted(self) -> list[str]:
        """After a crash or restart: attempts still marked running have no receipt.

        They become ``unknown`` (the request may have reached the service), never ``failed``:
        a retry is refused until :meth:`reconcile` settles them from evidence, and any budget
        reservation stays held in the cost ledger until then.
        """
        settled = []
        with self._edit() as d:
            for tid, task in d["tasks"].items():
                if task["status"] == "running":
                    task["attempts"][-1].update(
                        outcome="unknown",
                        ended_at=_now(),
                        error="interrupted before a receipt was recorded",
                    )
                    task["status"] = "unknown"
                    settled.append(tid)
        return settled

    def reconsider(self, inventory: dict[str, Any] | None) -> dict[str, list[str]]:
        """Re-check capability needs of unfinished tasks after the host's MCP connections changed.

        Only pending/ready/failed/stale tasks are touched; completed outputs, running and unknown
        attempts are left exactly as they are.
        """
        servers = {s["name"]: s for s in (inventory or {}).get("servers", [])}
        changed: dict[str, list[str]] = {"blocked": [], "unblocked": []}
        with self._edit() as d:
            for tid, task in d["tasks"].items():
                if task["status"] not in RUNNABLE or not task.get("requires_capabilities"):
                    continue
                why = []
                for need in task["requires_capabilities"]:
                    live = servers.get(need["server"])
                    if not live or live.get("status") != "connected":
                        why.append(
                            f"MCP server {need['server']} is {live['status'] if live else 'not connected'}"
                        )
                        continue
                    for key in ("tools", "native_commands"):
                        missing = sorted(set(need.get(key, [])) - set(live.get(key, [])))
                        if missing:
                            why.append(f"{need['server']} lacks {key.replace('_', ' ')} {missing}")
                before = bool(task.get("capability_blockers"))
                task["capability_blockers"] = why
                if why and not before:
                    changed["blocked"].append(tid)
                elif before and not why:
                    changed["unblocked"].append(tid)
        return changed

    # ------------------------------------------------------------------ assets
    def register_asset(
        self,
        path: str | Path,
        *,
        kind: str,
        produced_by: str | None = None,
        supersedes: str | None = None,
        reason: str | None = None,
    ) -> str:
        p = Path(path)
        digest = sha256_file(p)
        with self._edit() as d:
            # The same current file registered again is the same asset; a revert to
            # earlier bytes (``supersedes`` names another asset) is a new revision.
            for aid, row in d["assets"].items():
                if (
                    row["sha256"] == digest
                    and row["path"] == str(p)
                    and not row.get("superseded_by")
                    and supersedes in (None, aid)
                ):
                    return aid
            # Identical bytes at another path, or a revert, must not replace the
            # row of the asset that already has this digest.
            base = f"ast_{digest[:12]}"
            aid, n = base, 2
            while aid in d["assets"]:
                aid, n = f"{base}_{n}", n + 1
            revision = 1
            invalidated: dict[str, list[str]] = {"approvals": [], "tasks": []}
            if supersedes:
                old = d["assets"].get(supersedes)
                if old is None:
                    raise StateError(f"unknown asset {supersedes}")
                invalidated = self._invalidate_for_revision(d, supersedes, aid)
                revision = old["revision"] + 1
                old["superseded_by"] = aid
                d["revisions"].append(
                    {
                        "asset": supersedes,
                        "to": aid,
                        "at": _now(),
                        "reason": reason,
                        "invalidated": invalidated,
                    }
                )
            d["assets"][aid] = {
                "id": aid,
                "path": str(p),
                "sha256": digest,
                "bytes": p.stat().st_size,
                "kind": kind,
                "produced_by": produced_by,
                "revision": revision,
                "supersedes": supersedes,
                "superseded_by": None,
                "registered_at": _now(),
            }
            return aid

    @staticmethod
    def _invalidate_for_revision(
        d: dict[str, Any], old_id: str, new_id: str
    ) -> dict[str, list[str]]:
        """A revised asset invalidates only what used it: approvals scoped to it, the tasks that
        consumed it and everything downstream of those. Unrelated completed work is untouched."""
        direct = [t for t, row in d["tasks"].items() if old_id in row.get("inputs", [])]
        affected, queue = set(direct), list(direct)
        while queue:
            cur = queue.pop()
            for t, row in d["tasks"].items():
                if cur in row["depends_on"] and t not in affected:
                    affected.add(t)
                    queue.append(t)
        busy = sorted(t for t in affected if d["tasks"][t]["status"] in ("running", "unknown"))
        if busy:
            raise StateError(
                f"tasks using this asset are running or unreconciled: {busy}; settle them first"
            )
        approvals = []
        for aid, row in d["approvals"].items():
            if old_id in row.get("scope", {}).get("assets", []) and row["status"] in (
                "requested",
                "approved",
            ):
                row.update(status="invalidated", invalidated_by=new_id)
                row["scope"] = {
                    **row["scope"],
                    "assets": [new_id if a == old_id else a for a in row["scope"]["assets"]],
                }
                approvals.append(aid)
        for t in sorted(affected):
            row = d["tasks"][t]
            row["inputs"] = [new_id if a == old_id else a for a in row.get("inputs", [])]
            if row["status"] == "succeeded":
                row["status"] = "stale"
                row["stale_because"] = f"{old_id} revised to {new_id}"
        return {"approvals": approvals, "tasks": sorted(affected)}

    def current_assets(self) -> list[dict[str, Any]]:
        return [a for a in self.read()["assets"].values() if not a.get("superseded_by")]

    def stale_assets(self) -> list[dict[str, Any]]:
        """Assets whose file changed or vanished since registration."""
        out = []
        for a in self.read()["assets"].values():
            p = Path(a["path"])
            if not p.is_file() or sha256_file(p) != a["sha256"]:
                out.append(a)
        return out

    # ------------------------------------------------------------------ views
    def summary(self) -> dict[str, Any]:
        d = self.read()
        counts: dict[str, int] = {}
        for t in d["tasks"].values():
            counts[t["status"]] = counts.get(t["status"], 0) + 1
        return {
            "tasks": counts,
            "ready": self.ready(),
            "unknown": [t for t, r in d["tasks"].items() if r["status"] == "unknown"],
            "stale": [t for t, r in d["tasks"].items() if r["status"] == "stale"],
            "capability_blocked": [
                t for t, r in d["tasks"].items() if r.get("capability_blockers")
            ],
            "pending_approvals": [a for a in d["approvals"].values() if a["status"] == "requested"],
            "assets": len(d["assets"]),
            "revisions": len(d["revisions"]),
            "updated_at": d["updated_at"],
        }
