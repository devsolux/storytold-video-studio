"""Three verified hosted video models, ranked offline, for the user to choose from.

For hosted text-to-video, image/reference-to-video and video extension, the host's
first reply leads with up to three models in a fixed order:

    1  Lowest cost            the lowest total price that clears the brief's
                              measured-quality requirements
    2  Balanced               the largest quality gain relative to the extra cost
                              between 1 and 3
    3  Best measured quality  the highest comparable result within budget

The host extracts the brief's requirements and gathers the evidence: catalog pages,
live tool schemas, pricing responses, account checks and reviewed evaluation records.
This module validates that evidence, prices the whole requested work, assigns the
numbers, renders the comparison and returns structured reasons and exclusions,
deterministically and offline. The host shows the output unchanged. When the helper is
unavailable or the evidence fails validation (:class:`EvidenceError`) there is no list,
never a hand-picked one.

The comparison is a narrow exception to the platform-first order of
:mod:`storytold_video.native.hosted_routing`: it compares eligible models across
platforms and specialists. Eligibility still comes from
:func:`~storytold_video.native.hosted_routing.check_offer`, against the same usable
budget for every alternative. The generic router, the local selectors and every other
operation keep their order.

What the helper checks: that every displayed fact joins to a record by exact server,
tool, model, operation and settings; per-case evaluation outcomes (a score, URL or
``verified`` flag alone is refused), their counts, dates, settings, sample size and
shared test set; a local evaluation artifact's SHA-256; quote freshness, billing
units, minimums, rounding, fees and credit conversions; finite, non-negative numbers;
and that the host's later submission matches the saved choice.

What it must trust the host to have collected: that catalog pages, tool schemas,
pricing responses and balances were read live from the named servers at the stated
times, and that the case results came from the cited review.

Procedure: ``skills/meta/hosted-route-selection.md`` ("Hosted video: three verified
choices"). Persisted choices live in :mod:`storytold_video.state.production_state`.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, fields, is_dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

from storytold_video.native.hosted_routing import (
    BLOCKED,
    MULTI_MODEL_PLATFORMS,
    PENDING,
    Offer,
    Requirement,
    Verdict,
    catalog_models,
    check_offer,
    platform_id,
    route_changes,
    submission_blockers,
)
from storytold_video.native.inventory import DEFAULT_MAX_AGE

COMPARISON_VERSION = "hosted-video-choice/1"
POLICY_VERSION = "hosted-video-eval/1"
VIDEO_OPERATIONS = ("video_generation", "image_to_video", "video_extension")
LABELS = {1: "Lowest cost", 2: "Balanced", 3: "Best measured quality"}
PINNED_LABEL = "Your pinned model"
UNVERIFIED_LABEL = "Quality unverified"
SOURCE_KINDS = ("project_review", "reviewed_benchmark")
OUTCOMES = ("passed", "failed", "generation_failed")
UNITS = ("second", "job", "output")
CURRENCIES = ("usd", "credits")
QUOTE_SOURCES = ("pricing_tool", "pricing_page")
PREFERENCES = ("lowest_cost", "highest_quality")
MODES = ("ranked", "pinned", "quality_unverified", "none")

_OPERATION_PHRASES = {
    "video_generation": "video generation",
    "image_to_video": "image-to-video generation",
    "video_extension": "video extension",
}
_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
_WORDS.update({8: "eight", 9: "nine", 10: "ten"})


class EvidenceError(ValueError):
    """The evidence cannot support a comparison. Report the reason and show no list."""


# --- values ----------------------------------------------------------------------


def _number(value: Any, name: str, *, positive: bool = False) -> Fraction:
    """A finite, non-negative exact number from an int, a decimal string, ``"n/d"`` or a float."""
    if isinstance(value, bool) or value is None:
        raise EvidenceError(f"{name} must be a number, not {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise EvidenceError(f"{name} must be finite, not {value!r}")
    try:
        if isinstance(value, (float, Decimal, str)):
            number = Fraction(str(value).strip())
        else:
            number = Fraction(value)
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        raise EvidenceError(f"{name} must be a finite number, not {value!r}") from exc
    if number < 0 or (positive and number == 0):
        raise EvidenceError(f"{name} must be {'positive' if positive else 'non-negative'}")
    return number


def _optional_number(value: Any, name: str, *, positive: bool = False) -> Fraction | None:
    return None if value is None else _number(value, name, positive=positive)


def _when(value: Any, name: str) -> datetime:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError as exc:
            raise EvidenceError(f"{name} must be an ISO 8601 time, not {value!r}") from exc
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise EvidenceError(f"{name} must be a time with a timezone")
    return value.astimezone(UTC)


def _day(value: Any, name: str) -> date:
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value)
        except ValueError as exc:
            raise EvidenceError(f"{name} must be a YYYY-MM-DD date, not {value!r}") from exc
    if not isinstance(value, date) or isinstance(value, datetime):
        raise EvidenceError(f"{name} must be a date")
    return value


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EvidenceError(f"{name} must be a non-empty string")
    return value


def _settings(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise EvidenceError(f"{name} must be an object")
    out = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise EvidenceError(f"{name} keys must be strings")
        if isinstance(item, float):
            raise EvidenceError(f"{name}.{key}: write numbers as strings or integers")
        if not isinstance(item, (str, int, bool)) and item is not None:
            raise EvidenceError(f"{name}.{key} must be a string, integer, boolean or null")
        out[key] = item
    return out


def _names(value: Any, name: str) -> frozenset[str]:
    if isinstance(value, str) or not isinstance(value, Iterable):
        raise EvidenceError(f"{name} must be a list of names")
    items = list(value)
    if not all(isinstance(v, str) for v in items):
        raise EvidenceError(f"{name} must be a list of names")
    return frozenset(items)


def _set(obj: Any, name: str, value: Any) -> None:
    object.__setattr__(obj, name, value)


def _frac(f: Fraction) -> str:
    return f"{f.numerator}/{f.denominator}"


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def money(f: Fraction) -> str:
    """USD for display, rounded half up to cents (exact values are compared before this)."""
    return f"${_dec(f).quantize(Decimal('0.01'), ROUND_HALF_UP)}"


def _plain(f: Fraction) -> str:
    """A rate or quantity: at least two decimals for money-like values, at most four."""
    if f.denominator == 1:
        return str(f.numerator)
    value = _dec(f).quantize(Decimal("0.0001"), ROUND_HALF_UP).normalize()
    text = format(value, "f")
    if "." in text and len(text.split(".")[1]) < 2:
        text = format(_dec(f).quantize(Decimal("0.01"), ROUND_HALF_UP), "f")
    return text


def _canon(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: _canon(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Fraction):
        return _frac(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, Mapping):
        return {str(k): _canon(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (set, frozenset)):
        return sorted(_canon(v) for v in value)
    if isinstance(value, (list, tuple)):
        return [_canon(v) for v in value]
    return value


def digest(value: Any) -> str:
    """SHA-256 of the canonical JSON form of ``value``."""
    text = json.dumps(_canon(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sorted_records(records: Iterable[Any]) -> list[Any]:
    return sorted((_canon(r) for r in records), key=lambda r: json.dumps(r, sort_keys=True))


# --- evidence ------------------------------------------------------------------------


@dataclass(frozen=True)
class Job:
    """One billable generation in the requested work (a shot), in the order of the plan."""

    id: str
    seconds: Fraction
    outputs: int = 1

    def __post_init__(self) -> None:
        _text(self.id, "job id")
        _set(self, "seconds", _number(self.seconds, f"job {self.id} seconds", positive=True))
        if isinstance(self.outputs, bool) or not isinstance(self.outputs, int) or self.outputs < 1:
            raise EvidenceError(f"job {self.id} outputs must be a positive integer")


@dataclass(frozen=True)
class Workload:
    """The full requested work for one hosted video operation, as the brief states it.

    ``task`` names the evaluation task that matches the brief. ``settings`` are the
    target output settings every route must deliver; ``controls`` the tool controls the
    brief needs. ``sample`` is the job approved first, which counts toward the batch.
    ``sends`` says what the selected server would receive. ``model`` is a model the user
    pinned, which may be quoted without a benchmark.
    """

    operation: str
    task: str
    jobs: tuple[Job, ...]
    settings: Mapping[str, Any] = field(default_factory=dict)
    controls: frozenset[str] = frozenset()
    sample: str | None = None
    sends: tuple[str, ...] = ()
    uploads_assets: bool = False
    model: str | None = None
    hard_cap_usd: Fraction | None = None
    job_noun: str = "shot"
    scope: str | None = None

    def __post_init__(self) -> None:
        if self.operation not in VIDEO_OPERATIONS:
            raise EvidenceError(f"{self.operation!r} is not a hosted video operation")
        _text(self.task, "workload task")
        jobs = tuple(self.jobs)
        if not jobs or not all(isinstance(j, Job) for j in jobs):
            raise EvidenceError("the workload needs at least one job")
        ids = [j.id for j in jobs]
        if len(ids) != len(set(ids)):
            raise EvidenceError("the workload lists a job twice")
        _set(self, "jobs", jobs)
        _set(self, "settings", _settings(self.settings, "workload settings"))
        _set(self, "controls", _names(self.controls, "workload controls"))
        _set(self, "sample", self.sample if self.sample is not None else ids[0])
        if self.sample not in ids:
            raise EvidenceError(f"sample {self.sample!r} is not a job in the workload")
        if isinstance(self.sends, str):
            raise EvidenceError("workload sends must be a list")
        _set(self, "sends", tuple(_text(s, "workload sends") for s in self.sends))
        if not isinstance(self.uploads_assets, bool):
            raise EvidenceError("uploads_assets must be true or false")
        _set(self, "hard_cap_usd", _optional_number(self.hard_cap_usd, "hard_cap_usd"))
        _text(self.job_noun, "job_noun")

    @property
    def remaining(self) -> tuple[Job, ...]:
        return tuple(j for j in self.jobs if j.id != self.sample)

    def job(self, job_id: str) -> Job:
        for j in self.jobs:
            if j.id == job_id:
                return j
        raise EvidenceError(f"job {job_id!r} is not in the workload")


@dataclass(frozen=True)
class Route:
    """One tool and exact model on one connected server, read from its live schema.

    ``model`` is the id the tool takes (``None`` when the tool picks silently);
    ``canonical`` the publisher's exact model revision, shared by documented aliases.
    ``accepts`` lists the settings the tool takes; ``defaults`` what the server fills in
    itself. ``fit`` is the host's opinion of the brief fit: this comparison ignores it.
    """

    platform: str
    server: str
    tool: str
    operation: str
    model: str | None
    label: str
    canonical: str | None = None
    account: str | None = None
    accepts: frozenset[str] = frozenset()
    defaults: Mapping[str, Any] = field(default_factory=dict)
    controls: frozenset[str] = frozenset()
    fit: float = 0.0

    def __post_init__(self) -> None:
        for name in ("platform", "server", "tool", "operation", "label"):
            _text(getattr(self, name), f"route {name}")
        _set(self, "platform", platform_id(self.platform))
        if self.model is not None:
            _text(self.model, "route model")
        _set(self, "canonical", self.canonical or self.model)
        _set(self, "accepts", _names(self.accepts, "route accepts"))
        _set(self, "defaults", _settings(self.defaults, "route defaults"))
        _set(self, "controls", _names(self.controls, "route controls"))
        if isinstance(self.fit, bool) or not isinstance(self.fit, (int, float)):
            raise EvidenceError("route fit must be a number")
        if not math.isfinite(self.fit):
            raise EvidenceError("route fit must be finite")

    @property
    def key(self) -> tuple[str, str, str | None, str]:
        return (self.server, self.tool, self.model, self.operation)


@dataclass(frozen=True)
class Account:
    """Read-only account evidence: entitlement and the live usable balance in its unit."""

    platform: str
    account: str
    currency: str
    balance: Fraction | None
    entitled: bool | None
    outstanding: Fraction = Fraction(0)
    excluded_models: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        _set(self, "platform", platform_id(_text(self.platform, "account platform")))
        _text(self.account, "account")
        if self.currency not in CURRENCIES:
            raise EvidenceError(f"account currency must be one of {CURRENCIES}")
        _set(self, "balance", _optional_number(self.balance, f"{self.account} balance"))
        _set(self, "outstanding", _number(self.outstanding, f"{self.account} outstanding"))
        if self.entitled not in (True, False, None):
            raise EvidenceError("account entitled must be true, false or null")
        _set(self, "excluded_models", _names(self.excluded_models, "excluded_models"))


@dataclass(frozen=True)
class Quote:
    """A live price for one route: the rate, billing unit and the settings it priced."""

    id: str
    server: str
    tool: str
    model: str
    operation: str
    source: str
    source_kind: str
    checked_at: datetime
    unit: str
    rate: Fraction
    currency: str = "usd"
    settings: Mapping[str, Any] = field(default_factory=dict)
    expires_at: datetime | None = None
    minimum_units: Fraction = Fraction(0)
    increment: Fraction | None = None
    fee_per_job: Fraction = Fraction(0)
    usd_per_credit: Fraction | None = None
    conversion_source: str | None = None
    upper_bound: bool = False
    assumptions: str | None = None

    def __post_init__(self) -> None:
        for name in ("id", "server", "tool", "model", "operation", "source"):
            _text(getattr(self, name), f"quote {name}")
        if self.source_kind not in QUOTE_SOURCES:
            raise EvidenceError(f"quote source_kind must be one of {QUOTE_SOURCES}")
        _set(self, "checked_at", _when(self.checked_at, f"quote {self.id} checked_at"))
        if self.expires_at is not None:
            _set(self, "expires_at", _when(self.expires_at, f"quote {self.id} expires_at"))
        if self.unit not in UNITS:
            raise EvidenceError(f"quote unit must be one of {UNITS}")
        if self.currency not in CURRENCIES:
            raise EvidenceError(f"quote currency must be one of {CURRENCIES}")
        _set(self, "rate", _number(self.rate, f"quote {self.id} rate"))
        _set(self, "settings", _settings(self.settings, f"quote {self.id} settings"))
        _set(self, "minimum_units", _number(self.minimum_units, "minimum_units"))
        _set(self, "increment", _optional_number(self.increment, "increment", positive=True))
        _set(self, "fee_per_job", _number(self.fee_per_job, "fee_per_job"))
        rate = _optional_number(self.usd_per_credit, "usd_per_credit", positive=True)
        _set(self, "usd_per_credit", rate)
        if self.currency == "usd" and rate is not None:
            raise EvidenceError(f"quote {self.id} is in USD and needs no credit conversion")
        if rate is not None and not (self.conversion_source or "").strip():
            raise EvidenceError(f"quote {self.id}: a credit conversion needs its documented source")
        if not isinstance(self.upper_bound, bool):
            raise EvidenceError("upper_bound must be true or false")
        if self.upper_bound and not (self.assumptions or "").strip():
            raise EvidenceError(f"quote {self.id}: an upper bound needs its assumptions")

    @property
    def key(self) -> tuple[str, str, str, str]:
        return (self.server, self.tool, self.model, self.operation)


@dataclass(frozen=True)
class Case:
    """One test case of an evaluation. A failed generation counts as a failure.

    ``seconds`` is the measured time from submission to result, when the evaluation
    timed it; a speed requirement needs it for every delivered case.
    """

    id: str
    outcome: str
    critical: bool = False
    seconds: Fraction | None = None

    def __post_init__(self) -> None:
        _text(self.id, "case id")
        if self.outcome not in OUTCOMES:
            raise EvidenceError(f"case {self.id} outcome must be one of {OUTCOMES}")
        if not isinstance(self.critical, bool):
            raise EvidenceError(f"case {self.id} critical must be true or false")
        _set(
            self,
            "seconds",
            _optional_number(self.seconds, f"case {self.id} seconds", positive=True),
        )


@dataclass(frozen=True)
class Evaluation:
    """A reviewed evaluation of one exact model revision on one task, case by case."""

    id: str
    title: str
    source: str
    source_kind: str
    evaluated_on: date
    model: str
    operation: str
    task: str
    rubric: str
    test_set: str
    criteria: tuple[str, ...]
    settings: Mapping[str, Any]
    cases: tuple[Case, ...]
    case_noun: str = "shot"

    def __post_init__(self) -> None:
        for name in ("id", "title", "source", "model", "operation", "task", "rubric", "test_set"):
            _text(getattr(self, name), f"evaluation {name}")
        if self.source_kind not in SOURCE_KINDS:
            raise EvidenceError(f"evaluation source_kind must be one of {SOURCE_KINDS}")
        _set(self, "evaluated_on", _day(self.evaluated_on, f"evaluation {self.id} date"))
        if isinstance(self.criteria, str):
            raise EvidenceError("evaluation criteria must be a list")
        _set(self, "criteria", tuple(_text(c, "criterion") for c in self.criteria))
        if not self.criteria:
            raise EvidenceError(f"evaluation {self.id} names no criteria")
        _set(self, "settings", _settings(self.settings, f"evaluation {self.id} settings"))
        cases = tuple(self.cases)
        if not cases or not all(isinstance(c, Case) for c in cases):
            raise EvidenceError(f"evaluation {self.id} carries no case results")
        if len({c.id for c in cases}) != len(cases):
            raise EvidenceError(f"evaluation {self.id} lists a case twice")
        _set(self, "cases", cases)
        _text(self.case_noun, "case_noun")

    @property
    def protocol(self) -> tuple[str, str, str]:
        return (self.task, self.rubric, self.test_set)

    @property
    def total(self) -> int:
        return len(self.cases)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.cases if c.outcome == "passed")

    @property
    def critical_failures(self) -> int:
        return sum(1 for c in self.cases if c.critical and c.outcome != "passed")

    @property
    def pass_rate(self) -> Fraction:
        return Fraction(self.passed, self.total)

    @property
    def generation_failures(self) -> int:
        return sum(1 for c in self.cases if c.outcome == "generation_failed")

    def on_time(self, limit: Fraction) -> int | None:
        """Cases delivered within ``limit`` seconds; ``None`` if a delivered case was not
        timed. A failed generation never counts as delivered."""
        delivered = [c for c in self.cases if c.outcome != "generation_failed"]
        if any(c.seconds is None for c in delivered):
            return None
        return sum(1 for c in delivered if c.seconds <= limit)


@dataclass(frozen=True)
class Evidence:
    """Everything the host gathered for one comparison. ``catalogs`` maps a server to its
    catalog pages (``{"models": [...], "next": cursor}``), in the order they were read."""

    workload: Workload
    routes: tuple[Route, ...]
    accounts: tuple[Account, ...] = ()
    quotes: tuple[Quote, ...] = ()
    evaluations: tuple[Evaluation, ...] = ()
    catalogs: Mapping[str, Sequence[Mapping[str, Any]]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name, kind in (
            ("routes", Route),
            ("accounts", Account),
            ("quotes", Quote),
            ("evaluations", Evaluation),
        ):
            items = tuple(getattr(self, name))
            if not all(isinstance(i, kind) for i in items):
                raise EvidenceError(f"{name} must hold {kind.__name__} records")
            _set(self, name, items)
        _set(self, "catalogs", {str(k): tuple(v) for k, v in dict(self.catalogs).items()})


@dataclass(frozen=True)
class EvaluationPolicy:
    """Which evaluations may rank models for a brief. Defaults are versioned.

    ``min_pass_rate`` and the other limits apply to every model under the one protocol
    chosen for the brief; :meth:`stricter` applies the user's stricter requirements and
    never weakens a default. ``max_quote_age`` bounds how long a quote that states no
    expiry may be shown; it is read again before every submission.

    The brief's explicit constraints are pass/fail checks on the same evaluation:
    ``required_criteria`` must all be among the evaluation's criteria;
    ``max_job_seconds`` needs at least ``on_time_share`` of all cases delivered within
    that many seconds, every delivered case timed; ``max_generation_failure_rate`` caps
    the share of failed generations. A model without the measurement is not ranked.
    """

    version: str = POLICY_VERSION
    source_precedence: tuple[str, ...] = SOURCE_KINDS
    max_age: timedelta = timedelta(days=180)
    min_cases: int = 50
    min_pass_rate: Fraction = Fraction(1, 2)
    max_critical_failures: int | None = None
    max_quote_age: timedelta = DEFAULT_MAX_AGE
    required_criteria: frozenset[str] = frozenset()
    max_job_seconds: Fraction | None = None
    on_time_share: Fraction = Fraction(9, 10)
    max_generation_failure_rate: Fraction | None = None

    def __post_init__(self) -> None:
        _set(self, "min_pass_rate", _number(self.min_pass_rate, "min_pass_rate"))
        if self.min_pass_rate > 1:
            raise EvidenceError("min_pass_rate cannot exceed 1")
        if not set(self.source_precedence) <= set(SOURCE_KINDS):
            raise EvidenceError(f"source_precedence may name only {SOURCE_KINDS}")
        _set(self, "required_criteria", _names(self.required_criteria, "required_criteria"))
        _set(
            self,
            "max_job_seconds",
            _optional_number(self.max_job_seconds, "max_job_seconds", positive=True),
        )
        _set(self, "on_time_share", _number(self.on_time_share, "on_time_share", positive=True))
        if self.on_time_share > 1:
            raise EvidenceError("on_time_share cannot exceed 1")
        _set(
            self,
            "max_generation_failure_rate",
            _optional_number(self.max_generation_failure_rate, "max_generation_failure_rate"),
        )
        if self.max_generation_failure_rate is not None and self.max_generation_failure_rate > 1:
            raise EvidenceError("max_generation_failure_rate cannot exceed 1")

    @property
    def requirements(self) -> list[str]:
        """The brief's explicit constraints beyond the pass rate, in words."""
        out = []
        if self.required_criteria:
            out.append(f"{_join(sorted(self.required_criteria))} measured")
        if self.max_job_seconds is not None:
            out.append(f"results within {_plain(self.max_job_seconds)} seconds")
        if self.max_generation_failure_rate is not None:
            out.append(f"at most {_percent(self.max_generation_failure_rate)} failed generations")
        return out

    def stricter(
        self,
        *,
        min_pass_rate: Any = None,
        min_cases: int | None = None,
        max_age: timedelta | None = None,
        max_critical_failures: int | None = None,
        required_criteria: Iterable[str] | None = None,
        max_job_seconds: Any = None,
        max_generation_failure_rate: Any = None,
    ) -> EvaluationPolicy:
        """Apply the user's requirements; a looser value leaves the default in force."""
        out = self
        if required_criteria is not None:
            extra = _names(required_criteria, "required_criteria")
            out = replace(out, required_criteria=out.required_criteria | extra)
        if max_job_seconds is not None:
            limit = _number(max_job_seconds, "max_job_seconds", positive=True)
            current = out.max_job_seconds
            out = replace(out, max_job_seconds=limit if current is None else min(current, limit))
        if max_generation_failure_rate is not None:
            rate = _number(max_generation_failure_rate, "max_generation_failure_rate")
            current = out.max_generation_failure_rate
            out = replace(
                out, max_generation_failure_rate=rate if current is None else min(current, rate)
            )
        if min_pass_rate is not None:
            rate = _number(min_pass_rate, "min_pass_rate")
            out = replace(out, min_pass_rate=max(out.min_pass_rate, rate))
        if min_cases is not None:
            out = replace(out, min_cases=max(out.min_cases, min_cases))
        if max_age is not None:
            out = replace(out, max_age=min(out.max_age, max_age))
        if max_critical_failures is not None:
            limit = out.max_critical_failures
            out = replace(
                out,
                max_critical_failures=(
                    max_critical_failures if limit is None else min(limit, max_critical_failures)
                ),
            )
        return out


# --- loading host JSON -------------------------------------------------------------------


def _build(cls: type, raw: Any, where: str) -> Any:
    if not isinstance(raw, Mapping):
        raise EvidenceError(f"{where} must be an object")
    names = {f.name for f in fields(cls)}
    unknown = sorted(set(raw) - names)
    if unknown:
        raise EvidenceError(f"{where} has unknown fields {unknown}")
    try:
        return cls(**raw)
    except TypeError as exc:
        raise EvidenceError(f"{where}: {exc}") from exc


def _load_evaluation(raw: Any, base_dir: Path | None, where: str) -> Evaluation:
    if not isinstance(raw, Mapping):
        raise EvidenceError(f"{where} must be an object")
    raw = dict(raw)
    artifact = raw.pop("artifact", None)
    cases = raw.pop("cases", None)
    claimed = {k: raw.pop(k) for k in ("passed", "total") if k in raw}
    source = raw.get("source", "")
    if artifact is not None:
        if not isinstance(artifact, Mapping) or set(artifact) != {"path", "sha256"}:
            raise EvidenceError(f"{where} artifact needs exactly path and sha256")
        if base_dir is None:
            raise EvidenceError(f"{where} names a local artifact; pass the project folder")
        base = Path(base_dir).resolve()
        path = (base / str(artifact["path"])).resolve()
        if base not in path.parents or not path.is_file():
            raise EvidenceError(f"{where} artifact {artifact['path']!r} is not in the project")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != artifact["sha256"]:
            raise EvidenceError(f"{where} artifact {artifact['path']!r} does not match its hash")
        try:
            content = json.loads(data.decode("utf-8"))
        except ValueError as exc:
            raise EvidenceError(f"{where} artifact is not JSON") from exc
        if not isinstance(content, Mapping):
            raise EvidenceError(f"{where} artifact must be a JSON object")
        for key in ("model", "operation", "task", "rubric", "test_set"):
            if key in content and content[key] != raw.get(key):
                raise EvidenceError(f"{where}: the artifact's {key} contradicts the record")
        if cases is not None and cases != content.get("cases"):
            raise EvidenceError(f"{where}: the cases contradict the artifact")
        cases = content.get("cases")
        if source != artifact["path"] and not str(source).startswith(("https://", "http://")):
            raise EvidenceError(f"{where}: the source must be the artifact path or a URL")
    elif not str(source).startswith(("https://", "http://")):
        raise EvidenceError(f"{where}: the source must be a retrievable URL or a local artifact")
    if not isinstance(cases, list) or not cases:
        raise EvidenceError(f"{where} carries no case results: a score alone proves nothing")
    raw["cases"] = tuple(_build(Case, c, f"{where} case {i}") for i, c in enumerate(cases))
    evaluation = _build(Evaluation, raw, where)
    expect = {"passed": evaluation.passed, "total": evaluation.total}
    for key, value in claimed.items():
        if value != expect[key]:
            raise EvidenceError(f"{where} claims {key}={value!r}; its cases give {expect[key]}")
    return evaluation


def load_evidence(data: Mapping[str, Any], *, base_dir: str | Path | None = None) -> Evidence:
    """Build :class:`Evidence` from the host's JSON; unknown fields and bad values raise.

    ``data`` holds ``workload`` (with ``jobs``), ``routes``, ``accounts``, ``quotes``,
    ``evaluations`` and ``catalogs``. An evaluation carries its ``cases`` or an
    ``artifact`` (``path`` under ``base_dir`` and ``sha256``) holding them.
    """
    if not isinstance(data, Mapping):
        raise EvidenceError("the evidence must be an object")
    unknown = sorted(
        set(data) - {"workload", "routes", "accounts", "quotes", "evaluations", "catalogs"}
    )
    if unknown:
        raise EvidenceError(f"the evidence has unknown fields {unknown}")
    raw_workload = data.get("workload")
    if not isinstance(raw_workload, Mapping):
        raise EvidenceError("the evidence needs a workload")
    workload_fields = dict(raw_workload)
    workload_fields["jobs"] = tuple(
        _build(Job, j, f"job {i}") for i, j in enumerate(workload_fields.get("jobs") or [])
    )
    workload = _build(Workload, workload_fields, "workload")
    lists = {}
    for name in ("routes", "accounts", "quotes", "evaluations"):
        value = data.get(name, [])
        if not isinstance(value, list):
            raise EvidenceError(f"{name} must be a list")
        lists[name] = value
    catalogs = data.get("catalogs", {})
    if not isinstance(catalogs, Mapping):
        raise EvidenceError("catalogs must map servers to pages")
    return Evidence(
        workload=workload,
        routes=tuple(_build(Route, r, f"route {i}") for i, r in enumerate(lists["routes"])),
        accounts=tuple(_build(Account, a, f"account {i}") for i, a in enumerate(lists["accounts"])),
        quotes=tuple(_build(Quote, q, f"quote {i}") for i, q in enumerate(lists["quotes"])),
        evaluations=tuple(
            _load_evaluation(e, Path(base_dir) if base_dir else None, f"evaluation {i}")
            for i, e in enumerate(lists["evaluations"])
        ),
        catalogs=catalogs,
    )


# --- pricing -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Price:
    """The whole requested work at one quote: per job, sample, remaining batch and total."""

    jobs: tuple[tuple[str, Fraction], ...]
    native: tuple[tuple[str, Fraction], ...]
    sample_usd: Fraction
    remaining_usd: Fraction
    total_usd: Fraction
    total_native: Fraction
    upper_bound: bool


def _job_native(quote: Quote, job: Job) -> Fraction:
    per_output = job.seconds if quote.unit == "second" else Fraction(1)
    billable = max(per_output, quote.minimum_units)
    if quote.increment:
        billable = quote.increment * math.ceil(billable / quote.increment)
    units = billable * job.outputs if quote.unit in ("second", "output") else billable
    return units * quote.rate + quote.fee_per_job


def _to_usd(quote: Quote, native: Fraction) -> Fraction | None:
    if quote.currency == "usd":
        return native
    return None if quote.usd_per_credit is None else native * quote.usd_per_credit


def job_usd(quote: Quote, job: Job) -> Fraction | None:
    """The USD price of one job at ``quote`` (``None`` without a documented conversion)."""
    return _to_usd(quote, _job_native(quote, job))


def price(quote: Quote, workload: Workload) -> Price | None:
    """Price every job of ``workload`` at ``quote``; ``None`` when USD cannot be derived."""
    native = tuple((j.id, _job_native(quote, j)) for j in workload.jobs)
    usd = []
    for job_id, value in native:
        converted = _to_usd(quote, value)
        if converted is None:
            return None
        usd.append((job_id, converted))
    by_id = dict(usd)
    sample = by_id[workload.sample]
    total = sum(by_id.values(), Fraction(0))
    return Price(
        jobs=tuple(usd),
        native=native,
        sample_usd=sample,
        remaining_usd=total - sample,
        total_usd=total,
        total_native=sum((v for _, v in native), Fraction(0)),
        upper_bound=quote.upper_bound,
    )


def effective_settings(route: Route, target: Mapping[str, Any]) -> tuple[dict[str, Any], list]:
    """What the tool will actually send: target values it accepts, server defaults otherwise.

    Returns the settings and ``(status, message)`` problems: a default that differs from
    the target blocks the route, a setting the tool neither takes nor documents leaves it
    pending.
    """
    out = dict(route.defaults)
    problems = []
    for key, value in target.items():
        if key in route.accepts:
            out[key] = value
        elif key in route.defaults:
            if route.defaults[key] != value:
                problems.append(
                    (BLOCKED, f"the server sends {key}={route.defaults[key]!r}, not {value!r}")
                )
        else:
            problems.append((PENDING, f"the tool neither takes nor documents {key}"))
    return out, problems


# --- the comparison -----------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    route: Route
    quote: Quote
    price: Price
    settings: Mapping[str, Any]
    offer: Offer
    verdict: Verdict
    quality: Evaluation | None = None

    @property
    def cost(self) -> Fraction:
        return self.price.total_usd

    @property
    def q(self) -> Fraction:
        return self.quality.pass_rate if self.quality else Fraction(0)

    @property
    def option_id(self) -> str:
        return f"{self.route.canonical}@{self.route.server}/{self.route.tool}"


@dataclass(frozen=True)
class Option:
    key: str
    number: int | None
    labels: tuple[str, ...]
    candidate: Candidate
    gain: Fraction | None = None


@dataclass(frozen=True)
class Exclusion:
    """A route, model or evidence record left out, with every reason."""

    label: str
    status: str
    reasons: tuple[str, ...]
    server: str | None = None
    tool: str | None = None
    model: str | None = None


@dataclass(frozen=True)
class Comparison:
    mode: str
    workload: Workload
    options: tuple[Option, ...]
    recommended: str | None
    exclusions: tuple[Exclusion, ...]
    rejected: tuple[Exclusion, ...]
    gaps: tuple[str, ...]
    protocol: tuple[str, str, str] | None
    policy: EvaluationPolicy
    preference: str | None
    now: datetime
    inputs_digest: str
    evidence_ids: Mapping[str, tuple[str, ...]]
    reasons: tuple[str, ...] = ()

    def option(self, key: str) -> Option:
        for opt in self.options:
            if opt.key == key:
                return opt
        raise KeyError(key)

    def snapshot(self, *, subject: str) -> dict[str, Any]:
        """The displayed list, for :meth:`ProductionState.offer_choices` (no secrets)."""
        workload = self.workload
        return {
            "comparison_version": COMPARISON_VERSION,
            "subject": _text(subject, "subject"),
            "mode": self.mode,
            "operation": workload.operation,
            "created_at": self.now.isoformat(),
            "policy": _canon(self.policy),
            "preference": self.preference,
            "protocol": list(self.protocol) if self.protocol else None,
            "workload": {
                "task": workload.task,
                "jobs": [
                    {"id": j.id, "seconds": _frac(j.seconds), "outputs": j.outputs}
                    for j in workload.jobs
                ],
                "sample": workload.sample,
                "settings": dict(workload.settings),
                "controls": sorted(workload.controls),
                "sends": list(workload.sends),
                "uploads_assets": workload.uploads_assets,
                "scope": workload.scope,
                "model": workload.model,
                "job_noun": workload.job_noun,
            },
            "options": [_option_record(o) for o in self.options],
            "recommended": self.recommended,
            "reasons": list(self.reasons),
            "exclusions": [_canon(e) for e in self.exclusions],
            "rejected": [_canon(e) for e in self.rejected],
            "gaps": list(self.gaps),
            "evidence": {
                "inputs_digest": self.inputs_digest,
                **{k: list(v) for k, v in self.evidence_ids.items()},
            },
        }


def _option_record(o: Option) -> dict[str, Any]:
    c = o.candidate
    q = c.quote
    return {
        "key": o.key,
        "number": o.number,
        "labels": list(o.labels),
        "option_id": c.option_id,
        "label": c.route.label,
        "canonical": c.route.canonical,
        "model": c.route.model,
        "platform": c.route.platform,
        "server": c.route.server,
        "tool": c.route.tool,
        "account": c.route.account,
        "operation": c.route.operation,
        "controls": sorted(c.route.controls),
        "settings": dict(c.settings),
        "quote": {
            "id": q.id,
            "source": q.source,
            "source_kind": q.source_kind,
            "checked_at": q.checked_at.isoformat(),
            "expires_at": q.expires_at.isoformat() if q.expires_at else None,
            "unit": q.unit,
            "rate": _frac(q.rate),
            "currency": q.currency,
            "minimum_units": _frac(q.minimum_units),
            "increment": _frac(q.increment) if q.increment else None,
            "fee_per_job": _frac(q.fee_per_job),
            "usd_per_credit": _frac(q.usd_per_credit) if q.usd_per_credit else None,
            "conversion_source": q.conversion_source,
            "upper_bound": q.upper_bound,
            "assumptions": q.assumptions,
        },
        "price": {
            "jobs": {job_id: _frac(v) for job_id, v in c.price.jobs},
            "sample_usd": _frac(c.price.sample_usd),
            "remaining_usd": _frac(c.price.remaining_usd),
            "total_usd": _frac(c.price.total_usd),
            "total_native": _frac(c.price.total_native),
            "upper_bound": c.price.upper_bound,
            "display_total": money(c.price.total_usd),
        },
        "quality": (
            {
                "evaluation": c.quality.id,
                "passed": c.quality.passed,
                "cases": c.quality.total,
                "source": c.quality.source,
                "evaluated_on": c.quality.evaluated_on.isoformat(),
            }
            if c.quality
            else None
        ),
        "gain": _frac(o.gain) if o.gain is not None else None,
    }


def _platform_rank(platform: str) -> int:
    if platform in MULTI_MODEL_PLATFORMS:
        return MULTI_MODEL_PLATFORMS.index(platform)
    return len(MULTI_MODEL_PLATFORMS)


def _tie(c: Candidate) -> tuple:
    r = c.route
    return (_platform_rank(r.platform), r.canonical or "", r.server, r.tool, r.account or "")


def _excluded(route: Route, status: str, *reasons: str) -> Exclusion:
    return Exclusion(
        label=route.label,
        status=status,
        reasons=tuple(reasons),
        server=route.server,
        tool=route.tool,
        model=route.canonical,
    )


def _unique(records: Iterable[Any], key: Any, what: str) -> list[Any]:
    """Identical repeats collapse; two different records under one identity contradict."""
    seen: dict[Any, Any] = {}
    for record in records:
        k = key(record)
        if k in seen and seen[k] != record:
            raise EvidenceError(f"two different {what} records for {k!r}")
        seen.setdefault(k, record)
    return list(seen.values())


def _evaluation_problems(
    ev: Evaluation,
    workload: Workload,
    canonicals: set[str],
    now: datetime,
    policy: EvaluationPolicy,
) -> list[str]:
    why = []
    if ev.operation != workload.operation:
        why.append(f"measured {ev.operation}, not {workload.operation}")
    if ev.task != workload.task:
        why.append(f"measured task {ev.task!r}, not {workload.task!r}")
    if ev.model not in canonicals:
        why.append(f"{ev.model!r} matches no model in the live catalogs")
    if ev.source_kind not in policy.source_precedence:
        why.append(f"the policy does not accept {ev.source_kind} sources")
    today = now.date()
    if ev.evaluated_on > today:
        why.append("dated in the future")
    elif today - ev.evaluated_on > policy.max_age:
        why.append(f"older than {policy.max_age.days} days")
    if ev.total < policy.min_cases:
        why.append(f"{ev.total} cases; the policy needs at least {policy.min_cases}")
    missing = sorted(policy.required_criteria - set(ev.criteria))
    if missing:
        why.append(f"does not measure {_join(missing)}")
    for key, value in workload.settings.items():
        if key not in ev.settings:
            why.append(f"does not state {key}")
        elif ev.settings[key] != value:
            why.append(f"measured {key}={ev.settings[key]!r}, not {value!r}")
    return why


def _shortfalls(ev: Evaluation, policy: EvaluationPolicy) -> list[tuple[str, str]]:
    """``(status, reason)`` for each requirement the evaluation does not show is met."""
    out = []
    nouns = _plural(ev.case_noun, 2)
    if ev.pass_rate < policy.min_pass_rate:
        need = math.ceil(policy.min_pass_rate * ev.total)
        out.append(
            (
                "below_requirement",
                f"passed {ev.passed}/{ev.total}; the brief needs at least {need}/{ev.total}",
            )
        )
    limit = policy.max_critical_failures
    if limit is not None and ev.critical_failures > limit:
        out.append(
            (
                "below_requirement",
                f"{ev.critical_failures} critical failures; the brief allows {limit}",
            )
        )
    rate = policy.max_generation_failure_rate
    if rate is not None and Fraction(ev.generation_failures, ev.total) > rate:
        allowed = math.floor(rate * ev.total)
        out.append(
            (
                "below_requirement",
                f"{ev.generation_failures}/{ev.total} {nouns} failed to generate; the brief "
                f"allows at most {allowed}/{ev.total}",
            )
        )
    if policy.max_job_seconds is not None:
        seconds = _plain(policy.max_job_seconds)
        on_time = ev.on_time(policy.max_job_seconds)
        if on_time is None:
            out.append(
                (
                    "unmeasured",
                    f"the evaluation did not time every delivered {ev.case_noun}; the brief "
                    f"needs results within {seconds} seconds",
                )
            )
        else:
            need = math.ceil(policy.on_time_share * ev.total)
            if on_time < need:
                out.append(
                    (
                        "below_requirement",
                        f"{on_time}/{ev.total} {nouns} arrived within {seconds} seconds; the "
                        f"brief needs at least {need}/{ev.total}",
                    )
                )
    return out


def _select_protocol(
    valid: list[Evaluation],
    canonicals: set[str],
    policy: EvaluationPolicy,
    explicit: tuple[str, str, str] | None,
) -> tuple[str, str, str] | None:
    groups: dict[tuple[str, str, str], list[Evaluation]] = {}
    for ev in valid:
        groups.setdefault(ev.protocol, []).append(ev)
    for key, group in groups.items():
        models = [ev.model for ev in group]
        repeated = sorted({m for m in models if models.count(m) > 1})
        if repeated:
            raise EvidenceError(
                f"more than one {key} evaluation of {repeated}: supply one reviewed run per model"
            )
        if len({frozenset(c.id for c in ev.cases) for ev in group}) > 1:
            raise EvidenceError(f"the {key} evaluations do not test the same cases")
    if explicit is not None:
        explicit = tuple(explicit)
        if explicit not in groups:
            raise EvidenceError(f"no valid evaluation follows the requested protocol {explicit}")
        return explicit
    if not groups:
        return None

    def rank(item: tuple[tuple[str, str, str], list[Evaluation]]) -> tuple:
        key, group = item
        precedence = min(policy.source_precedence.index(ev.source_kind) for ev in group)
        coverage = len({ev.model for ev in group} & canonicals)
        latest = max(ev.evaluated_on for ev in group)
        return (precedence, -coverage, -latest.toordinal(), key)

    return min(groups.items(), key=rank)[0]


def _frontier(measured: list[Candidate]) -> tuple[list[Candidate], list[Exclusion]]:
    kept, dropped = [], []
    ordered = sorted(measured, key=lambda c: (c.cost, -c.q, _tie(c)))
    for c in ordered:
        dominator = next(
            (
                d
                for d in ordered
                if d is not c and d.cost <= c.cost and d.q >= c.q and (d.cost < c.cost or d.q > c.q)
            ),
            None,
        )
        twin = next((d for d in kept if d.cost == c.cost and d.q == c.q), None)
        if dominator is not None:
            dropped.append(
                _excluded(
                    c.route,
                    "dominated",
                    f"{dominator.route.label} costs no more ({money(dominator.cost)}) and passed "
                    f"at least as many ({dominator.quality.passed}/{dominator.quality.total})",
                )
            )
        elif twin is not None:
            dropped.append(
                _excluded(
                    c.route,
                    "tied",
                    f"ties {twin.route.label} on cost and quality; kept by the stable order",
                )
            )
        else:
            kept.append(c)
    return kept, dropped


def _inputs_digest(
    evidence: Evidence,
    *,
    inventory: Mapping[str, Any] | None,
    usable_budget_usd: Fraction,
    constraints: Mapping[str, Any] | None,
    policy: EvaluationPolicy,
    preference: str | None,
    protocol: tuple[str, str, str] | None,
    now: datetime,
) -> str:
    inv = dict(inventory or {})
    if "servers" in inv:
        inv["servers"] = sorted(inv["servers"], key=lambda s: str(s.get("name")))
    return digest(
        {
            "version": COMPARISON_VERSION,
            "workload": evidence.workload,
            "routes": _sorted_records(evidence.routes),
            "accounts": _sorted_records(evidence.accounts),
            "quotes": _sorted_records(evidence.quotes),
            "evaluations": _sorted_records(evidence.evaluations),
            "catalogs": evidence.catalogs,
            "inventory": inv,
            "usable_budget_usd": usable_budget_usd,
            "constraints": dict(constraints or {}),
            "policy": policy,
            "preference": preference,
            "protocol": list(protocol) if protocol else None,
            "now": now,
        }
    )


def compare(
    evidence: Evidence,
    *,
    inventory: Mapping[str, Any] | None,
    usable_budget_usd: Any,
    now: datetime,
    constraints: Mapping[str, Any] | None = None,
    policy: EvaluationPolicy | None = None,
    preference: str | None = None,
    protocol: tuple[str, str, str] | None = None,
) -> Comparison:
    """Validate the evidence, price the work and number up to three models.

    Every route is checked with :func:`check_offer` against the same usable budget (the
    prices are mutually exclusive). ``preference`` (``lowest_cost`` or
    ``highest_quality``) changes only the recommendation. ``protocol`` names an existing
    evaluation protocol the user chose. Raises :class:`EvidenceError` on malformed or
    contradictory evidence.
    """
    if not isinstance(now, datetime) or now.tzinfo is None:
        raise EvidenceError("now must be a time with a timezone")
    now = now.astimezone(UTC)
    if preference is not None and preference not in PREFERENCES:
        raise EvidenceError(f"preference must be one of {PREFERENCES}")
    policy = policy or EvaluationPolicy()
    budget = _number(usable_budget_usd, "usable_budget_usd")
    workload = evidence.workload

    routes = _unique(evidence.routes, lambda r: r.key, "route")
    quotes = _unique(evidence.quotes, lambda q: q.id, "quote")
    accounts = {
        (a.platform, a.account): a
        for a in _unique(evidence.accounts, lambda a: (a.platform, a.account), "account")
    }
    evaluations = _unique(evidence.evaluations, lambda e: e.id, "evaluation")

    exclusions: list[Exclusion] = []
    rejected: list[Exclusion] = []
    gaps: list[str] = []

    listed: dict[str, tuple[frozenset[str], bool] | None] = {}
    for server_name in sorted({r.server for r in routes if r.operation == workload.operation}):
        pages = evidence.catalogs.get(server_name)
        if pages is None:
            listed[server_name] = None
            gaps.append(f"{server_name}'s catalog was not read, so its models are unverified.")
            continue
        models, complete = catalog_models(pages)
        listed[server_name] = (models, complete)
        if not complete:
            gaps.append(
                f"{server_name}'s catalog was incomplete, so the comparison covers only the "
                "models it listed."
            )

    by_route: dict[tuple, Quote] = {}
    for q in sorted(quotes, key=lambda q: q.id):
        if q.key in by_route:
            raise EvidenceError(
                f"two different quotes for {q.key!r}: keep one live quote per route"
            )
        by_route[q.key] = q
    route_keys = {r.key for r in routes}
    for key, q in sorted(by_route.items(), key=lambda kv: kv[1].id):
        if key not in route_keys:
            rejected.append(
                Exclusion(
                    label=f"quote {q.id}",
                    status="rejected",
                    reasons=("the quote matches no route read from a live schema",),
                    server=q.server,
                    tool=q.tool,
                    model=q.model,
                )
            )

    requirement = Requirement(
        workload.operation,
        controls=workload.controls,
        hard_cap_usd=float(workload.hard_cap_usd) if workload.hard_cap_usd is not None else None,
    )
    candidates: list[Candidate] = []
    for route in sorted(routes, key=lambda r: (r.server, r.tool, r.model or "")):
        if route.operation != workload.operation:
            continue
        if route.model is None:
            exclusions.append(_excluded(route, BLOCKED, "the tool picks its model silently"))
            continue
        if workload.model and workload.model not in (route.model, route.canonical):
            exclusions.append(_excluded(route, BLOCKED, f"not the pinned model {workload.model!r}"))
            continue
        settings, problems = effective_settings(route, workload.settings)
        quote = by_route.get(route.key)
        cost = None
        if quote is None:
            problems.append((PENDING, "no live quote for this route"))
        else:
            for key in workload.settings:
                if key not in quote.settings:
                    problems.append((PENDING, f"the quote does not state {key}"))
            for key, value in quote.settings.items():
                if key in settings and settings[key] != value:
                    problems.append(
                        (
                            PENDING,
                            f"the quote priced {key}={value!r}; the tool sends {settings[key]!r}",
                        )
                    )
            if quote.checked_at > now:
                problems.append((BLOCKED, "the quote's check time is in the future"))
            cost = price(quote, workload)
            if cost is None:
                problems.append((PENDING, "no documented credit conversion to USD"))
        catalog = listed.get(route.server)
        if catalog is None:
            model_listed = None
        else:
            models, complete = catalog
            model_listed = True if route.model in models else (False if complete else None)
        account = accounts.get((route.platform, route.account)) if route.account else None
        entitled = None
        balance = None
        outstanding = 0.0
        if account is not None:
            entitled = account.entitled
            if entitled and route.canonical in account.excluded_models:
                entitled = False
            if quote is not None and account.currency != quote.currency:
                problems.append(
                    (
                        PENDING,
                        f"the quote is in {quote.currency}; the balance in {account.currency}",
                    )
                )
            elif account.balance is not None:
                balance = float(account.balance)
                outstanding = float(account.outstanding)
        deadline = None
        if quote is not None:
            deadline = quote.expires_at or quote.checked_at + policy.max_quote_age
        offer = Offer(
            platform=route.platform,
            server=route.server,
            tool=route.tool,
            operation=route.operation,
            model=route.model,
            model_listed=model_listed,
            controls=route.controls,
            account=route.account,
            entitled=entitled,
            units=float(cost.total_native) if cost else None,
            balance=balance,
            outstanding=outstanding,
            usd=float(cost.total_usd) if cost else None,
            quote_expires_at=deadline,
            fit=float(route.fit),
        )
        verdict = check_offer(
            offer,
            requirement,
            inventory=inventory,
            usable_budget_usd=float(budget),
            constraints=constraints,
            now=now,
        )
        messages = [m for _, m in problems] + [r.message for r in verdict.reasons]
        if problems or not verdict.eligible:
            status = (
                BLOCKED
                if any(s == BLOCKED for s, _ in problems) or verdict.status == BLOCKED
                else PENDING
            )
            exclusions.append(_excluded(route, status, *messages))
            continue
        candidates.append(Candidate(route, quote, cost, settings, offer, verdict))

    # Equivalent routes to one model revision: keep the lowest total cost.
    kept: list[Candidate] = []
    groups: dict[str, list[Candidate]] = {}
    for c in candidates:
        groups.setdefault(c.route.canonical or "", []).append(c)
    for _, group in sorted(groups.items()):
        group.sort(key=lambda c: (c.cost, _tie(c)))
        kept.append(group[0])
        for other in group[1:]:
            exclusions.append(
                _excluded(
                    other.route,
                    "duplicate",
                    f"{group[0].route.server} / {group[0].route.tool} serves the same model for "
                    f"{money(group[0].cost)}",
                )
            )

    canonicals = {r.canonical for r in routes if r.operation == workload.operation and r.canonical}
    valid: list[Evaluation] = []
    for ev in sorted(evaluations, key=lambda e: e.id):
        why = _evaluation_problems(ev, workload, canonicals, now, policy)
        if why:
            rejected.append(Exclusion(ev.title, "rejected", tuple(why), model=ev.model))
        else:
            valid.append(ev)
    chosen = _select_protocol(valid, canonicals, policy, protocol)
    records = {ev.model: ev for ev in valid if ev.protocol == chosen} if chosen else {}

    measured: list[Candidate] = []
    unmeasured: list[Candidate] = []
    for c in kept:
        ev = records.get(c.route.canonical or "")
        if ev is None:
            unmeasured.append(c)
            continue
        c = replace(c, quality=ev)
        if workload.model:
            measured.append(c)
            continue
        short = _shortfalls(ev, policy)
        if short:
            statuses = {status for status, _ in short}
            status = "below_requirement" if "below_requirement" in statuses else "unmeasured"
            exclusions.append(_excluded(c.route, status, *(why for _, why in short)))
            if status == "unmeasured":
                gaps.append(
                    f"{c.route.label} on {c.route.server} / {c.route.tool} lacks a measurement "
                    f"the brief needs ({short[0][1]}), so it is not ranked."
                )
            continue
        measured.append(c)

    options: list[Option] = []
    recommended: str | None = None
    reasons: list[str] = []
    if workload.model:
        mode = "pinned"
        pinned = sorted(measured + unmeasured, key=lambda c: (c.cost, _tie(c)))
        if pinned:
            c = pinned[0]
            options = [Option("1", 1, (PINNED_LABEL,), c)]
            recommended = "1"
            if c.quality is None:
                reasons.append("the pinned model is quoted without a comparable evaluation")
            else:
                if c.quality.pass_rate < policy.min_pass_rate:
                    need = math.ceil(policy.min_pass_rate * c.quality.total)
                    gaps.append(
                        f"{c.route.label} passed {c.quality.passed}/{c.quality.total} in the "
                        f"evaluation; the brief asks for at least {need}."
                    )
                for _, why in _shortfalls(c.quality, policy):
                    if not why.startswith("passed "):
                        gaps.append(f"{c.route.label} does not meet the brief: {why}.")
        else:
            mode = "none"
    elif measured:
        mode = "ranked"
        for c in unmeasured:
            exclusions.append(_excluded(c.route, "unmeasured", "no comparable evaluation"))
            gaps.append(
                f"{c.route.label} on {c.route.server} / {c.route.tool} has no comparable "
                "evaluation, so it is not ranked."
            )
        frontier, dropped = _frontier(measured)
        exclusions.extend(dropped)
        lowest = min(frontier, key=lambda c: (c.cost, -c.q, _tie(c)))
        best = min(frontier, key=lambda c: (-c.q, c.cost, _tie(c)))
        if lowest is best:
            options = [Option("1", 1, (LABELS[1], LABELS[3]), lowest)]
            recommended = "1"
            reasons.append("one model is both the lowest cost and the best measured quality")
        else:
            c1, q1 = lowest.cost, lowest.q
            dc, dq = best.cost - c1, best.q - q1
            middle = [c for c in frontier if c is not lowest and c is not best]
            gains = {id(c): (c.q - q1) / dq - (c.cost - c1) / dc for c in middle}
            balanced = min(middle, key=lambda c: (-gains[id(c)], c.cost, _tie(c)), default=None)
            options.append(Option("1", 1, (LABELS[1],), lowest))
            if balanced is not None:
                options.append(Option("2", 2, (LABELS[2],), balanced, gains[id(balanced)]))
                reasons.append(
                    f"option 2 captures {_frac((balanced.q - q1) / dq)} of the quality gain "
                    f"from 1 to 3 for {_frac((balanced.cost - c1) / dc)} of the extra cost: "
                    f"gain {_frac(gains[id(balanced)])}"
                )
            options.append(Option("3", 3, (LABELS[3],), best))
            for c in middle:
                if c is not balanced:
                    exclusions.append(
                        _excluded(
                            c.route,
                            "not_selected",
                            f"gain {_frac(gains[id(c)])} is below option 2's "
                            f"{_frac(gains[id(balanced)])}",
                        )
                    )
            if preference == "lowest_cost":
                recommended = "1"
            elif preference == "highest_quality":
                recommended = "3"
            elif balanced is not None and gains[id(balanced)] > 0:
                recommended = "2"
            else:
                recommended = "1"
                reasons.append("no middle option gains more quality than its share of the cost")
    elif unmeasured:
        mode = "quality_unverified"
        cheapest = sorted(unmeasured, key=lambda c: (c.cost, _tie(c)))
        options = [
            Option(c.route.canonical or c.route.label, None, (UNVERIFIED_LABEL,), c)
            for c in cheapest[:3]
        ]
        for c in cheapest[3:]:
            exclusions.append(_excluded(c.route, "not_selected", "three cheaper models are listed"))
        reasons.append("no comparable evaluation covers any eligible model")
        if policy.requirements:
            gaps.append(
                "Nothing measured shows whether they meet your other requirements: "
                f"{_join(policy.requirements)}."
            )
    else:
        mode = "none"

    return Comparison(
        mode=mode,
        workload=workload,
        options=tuple(options),
        recommended=recommended,
        exclusions=tuple(exclusions),
        rejected=tuple(rejected),
        gaps=tuple(gaps),
        protocol=chosen,
        policy=policy,
        preference=preference,
        now=now,
        inputs_digest=_inputs_digest(
            evidence,
            inventory=inventory,
            usable_budget_usd=budget,
            constraints=constraints,
            policy=policy,
            preference=preference,
            protocol=chosen,
            now=now,
        ),
        evidence_ids={
            "quotes": tuple(sorted(o.candidate.quote.id for o in options)),
            "evaluations": tuple(
                sorted(o.candidate.quality.id for o in options if o.candidate.quality)
            ),
        },
        reasons=tuple(reasons),
    )


# --- rendering ---------------------------------------------------------------------------


def _count(n: int) -> str:
    return _WORDS.get(n, str(n))


def _plural(noun: str, n: int) -> str:
    return noun if n == 1 else f"{noun}s"


def _join(items: Sequence[str]) -> str:
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _percent(f: Fraction) -> str:
    value = (_dec(f) * 100).quantize(Decimal("0.01"), ROUND_HALF_UP).normalize()
    return f"{format(value, 'f')}%"


def _long_date(d: date) -> str:
    return f"{d.day} {d:%B} {d.year}"


def _settings_phrase(settings: Mapping[str, Any]) -> str:
    parts = []
    rest = dict(settings)
    aspect = rest.pop("aspect_ratio", None)
    resolution = rest.pop("resolution", None)
    if aspect and resolution:
        parts.append(f"{aspect} at {resolution}")
    elif aspect or resolution:
        parts.append(str(aspect or resolution))
    if "audio" in rest:
        audio = rest.pop("audio")
        parts.append("with audio" if audio else "without audio")
    parts.extend(f"{k} {v}" for k, v in sorted(rest.items()))
    if not parts:
        return "the requested settings"
    head = parts[0]
    tail = parts[1:]
    if tail and tail[0].startswith(("with", "without")):
        head = f"{head} {tail.pop(0)}"
    return _join([head, *tail])


def _rate(quote: Quote, noun: str) -> str:
    per = {"second": "s", "job": noun, "output": "output"}[quote.unit]
    if quote.currency == "usd":
        text = f"${_plain(quote.rate)}/{per}"
    else:
        text = f"{_plain(quote.rate)} credits/{per}"
    if quote.fee_per_job:
        fee = (
            f"${_plain(quote.fee_per_job)}"
            if quote.currency == "usd"
            else f"{_plain(quote.fee_per_job)} credits"
        )
        text += f" + {fee}/{noun}"
    return text


def _total(price_: Price, *, bold: bool = True) -> str:
    text = f"up to {money(price_.total_usd)}" if price_.upper_bound else money(price_.total_usd)
    return f"**{text}**" if bold else text


def _passes_lead(c: Comparison) -> list[str]:
    by_number = {o.number: o.candidate for o in c.options if o.number is not None}
    noun = next((o.candidate.quality.case_noun for o in c.options if o.candidate.quality), "case")
    if c.mode == "pinned":
        cand = by_number[1]
        if cand.quality:
            measured = (
                f"It passed {cand.quality.passed} of {cand.quality.total} "
                f"{_plural(cand.quality.case_noun, cand.quality.total)} in the evaluation below."
            )
        else:
            measured = "No comparable evaluation measures it for this brief."
        return [f"You asked for {cand.route.label}, so I quoted it on its own. {measured}"]
    rec = int(c.recommended)
    one = by_number[1]
    if len(by_number) == 1:
        return [
            "I recommend **1**. It is both the lowest-cost and the best-measured model "
            "for this brief."
        ]
    three = by_number[3]
    two = by_number.get(2)
    total = one.quality.total

    def more(a: Candidate, b: Candidate) -> tuple[int, str]:
        return a.quality.passed - b.quality.passed, money(a.cost - b.cost)

    if c.preference == "lowest_cost":
        head = "You asked for the lowest cost, so I recommend **1**."
    elif c.preference == "highest_quality":
        head = "You asked for the best measured quality, so I recommend **3**."
    else:
        head = f"I recommend **{rec}**."
    sentences = [head]
    if rec == 2:
        d, extra = more(two, one)
        sentences.append(
            f"It passed {d} more {_plural(noun, d)} out of {total} than option 1 for {extra} more."
        )
        d, extra = more(three, two)
        passes = "pass" if d == 1 else "passes"
        sentences.append(f"Option 3 gained another {d} {passes} for an extra {extra}.")
    elif rec == 3:
        d, extra = more(three, one)
        sentences.append(
            f"It passed {d} more {_plural(noun, d)} out of {total} than option 1 for {extra} more."
        )
    else:
        d, extra = more(three, one)
        if two is not None:
            d2, extra2 = more(two, one)
            sentences.append(
                f"Option 2 passed {d2} more {_plural(noun, d2)} out of {total} for {extra2} more, "
                f"and option 3 passed {d} more for {extra} more."
            )
            if c.preference is None:
                sentences.append(
                    "Option 2's share of the quality gain is no larger than its share of the "
                    "extra cost."
                )
        else:
            sentences.append(
                f"Option 3 passed {d} more {_plural(noun, d)} out of {total} for {extra} more."
            )
    return sentences


def _coverage(c: Comparison) -> list[str]:
    n = len(c.options)
    phrase = _settings_phrase(c.workload.settings)
    subject = {1: "It covers", 2: "Both cover"}.get(n, f"All {_count(n)} cover")
    out = [f"{subject} {phrase}."]
    remaining = len(c.workload.remaining)
    if remaining:
        noun = c.workload.job_noun
        out.append(
            f"The first approved {noun} counts toward the final {_count(len(c.workload.jobs))}."
        )
    return out


def _table(c: Comparison, *, numbered: bool) -> str:
    noun = c.workload.job_noun
    remaining = len(c.workload.remaining)
    case_noun = next(
        (o.candidate.quality.case_noun for o in c.options if o.candidate.quality), noun
    )
    head = ["Choice"] if numbered else []
    head += ["Model · MCP server / tool"]
    head += [f"{case_noun.capitalize()}s passed" if numbered else "Quality"]
    head += ["Live rate", f"First {noun}"]
    if remaining:
        head.append(f"Other {remaining} {_plural(noun, remaining)}")
    head.append("Video total")
    align = ["---"] * (len(head) - (3 + bool(remaining))) + ["---:"] * (3 + bool(remaining))
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join(align) + "|"]
    for o in c.options:
        cand = o.candidate
        row = []
        if numbered:
            text = " · ".join([str(o.number), *o.labels])
            if o.key == c.recommended:
                text = f"**{text} · Recommended**"
            row.append(text)
        row.append(f"{cand.route.label} · {cand.route.server} / {cand.route.tool}")
        if numbered:
            row.append(
                f"{cand.quality.passed}/{cand.quality.total}" if cand.quality else "not measured"
            )
        else:
            row.append("quality unverified")
        row.append(_rate(cand.quote, noun))
        row.append(money(cand.price.sample_usd))
        if remaining:
            row.append(money(cand.price.remaining_usd))
        row.append(_total(cand.price))
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _notes(c: Comparison, capabilities: Mapping[str, str] | None) -> list[str]:
    out = []
    shown = [o.candidate for o in c.options]
    reviews: dict[tuple[str, str], list[Evaluation]] = {}
    for cand in shown:
        if cand.quality:
            reviews.setdefault((cand.quality.title, cand.quality.source), []).append(cand.quality)
    for (title, source), evs in sorted(reviews.items()):
        days = sorted({ev.evaluated_on for ev in evs})
        when = _join([_long_date(d) for d in days])
        criteria = _join(list(evs[0].criteria))
        total = evs[0].total
        out.append(
            f"The {when} {title} (`{source}`) measured {criteria} on the same {total} "
            f"{_plural(evs[0].case_noun, total)}."
        )
    if reviews:
        out.append("These results describe past tests.")
    if c.mode == "ranked":
        out.extend(_measured_limits(c))
    checks: dict[tuple[str, str], list[Quote]] = {}
    for cand in shown:
        q = cand.quote
        stamp = q.checked_at.strftime("%H:%M UTC")
        if q.checked_at.date() != c.now.date():
            stamp += f" on {_long_date(q.checked_at.date())}"
        checks.setdefault((q.source_kind, stamp), []).append(q)
    for (kind, stamp), qs in sorted(checks.items()):
        servers = sorted({q.server for q in qs})
        if kind == "pricing_tool":
            noun = (
                "pricing tool"
                if len(servers) == 1 and len({q.source for q in qs}) == 1
                else "pricing tools"
            )
            out.append(f"I checked {_join(servers)}'s {noun} at {stamp}.")
        else:
            sources = sorted({q.source for q in qs})
            out.append(f"I read {_join(servers)}'s official pricing ({_join(sources)}) at {stamp}.")
    for cand in shown:
        q = cand.quote
        if q.usd_per_credit is not None:
            per_usd = 1 / q.usd_per_credit
            out.append(
                f"{q.server} bills in credits at {_plain(per_usd)} credits per USD "
                f"({q.conversion_source})."
            )
        if q.minimum_units:
            unit = {"second": "s", "job": "", "output": " outputs"}[q.unit]
            out.append(
                f"{cand.route.server} / {cand.route.tool} bills at least "
                f"{_plain(q.minimum_units)}{unit} per {c.workload.job_noun}."
            )
        if q.increment:
            out.append(
                f"{cand.route.server} / {cand.route.tool} rounds each "
                f"{c.workload.job_noun} up to {_plain(q.increment)}-{q.unit} steps."
            )
    for o in c.options:
        q = o.candidate.quote
        if q.upper_bound:
            name = f"Option {o.number}" if o.number else o.candidate.route.label
            out.append(f"{name}'s price is an upper bound: {q.assumptions}")
    n = len(c.options)
    fits = {1: "It fits", 2: "Both fit"}.get(n, f"All {_count(n)} fit")
    out.append(f"{fits} your budget and available credits.")
    phrase = _OPERATION_PHRASES[c.workload.operation]
    if c.workload.scope:
        out.append(f"These choices cover {c.workload.scope}.")
    out.append(f"These estimates cover {phrase} only.")
    if c.workload.sends:
        out.append(f"The selected server would receive {_join(list(c.workload.sends))}.")
    out.extend(c.gaps)
    for key in ("native", "mcp", "local"):
        line = (capabilities or {}).get(key)
        if line:
            out.append(line)
    return out


def _measured_limits(c: Comparison) -> list[str]:
    """What the evaluation measured against the brief's speed and reliability limits."""
    evs = [o.candidate.quality for o in c.options if o.candidate.quality]
    if not evs:
        return []
    total, noun = evs[0].total, _plural(evs[0].case_noun, evs[0].total)
    who = "it" if len(evs) == 1 else "each"
    out = []
    limit = c.policy.max_job_seconds
    if limit is not None:
        least = min(ev.on_time(limit) or 0 for ev in evs)
        out.append(
            f"In those tests {who} delivered at least {least} of the {total} {noun} within "
            f"{_plain(limit)} seconds."
        )
    if c.policy.max_generation_failure_rate is not None:
        most = max(ev.generation_failures for ev in evs)
        subject = "it failed" if len(evs) == 1 else "none failed"
        out.append(f"In those tests {subject} to generate more than {most} of the {total} {noun}.")
    return out


def _question(c: Comparison) -> str:
    keys = [f"**{o.number}**" for o in c.options if o.number is not None]
    tail = "Choosing a model doesn't authorize charges or uploads."
    if len(keys) == 1:
        return f"Should I use it? Reply **1** to choose it, or ask to change the settings. {tail}"
    choices = _join(keys).replace(" and ", " or ")
    return f"Which model should I use? Reply {choices}, or ask to change the settings. {tail}"


def render(comparison: Comparison, *, capabilities: Mapping[str, str] | None = None) -> str:
    """The first reply's comparison, as Markdown, ending with one selection question.

    ``capabilities`` holds the compact Capability Menu lines under ``native``, ``mcp``
    and ``local``, rendered in that order.
    """
    c = comparison
    if c.mode == "none":
        lines = ["No hosted video model qualifies for this brief yet."]
        for e in c.exclusions[:6]:
            where = f" on {e.server} / {e.tool}" if e.server else ""
            lines.append(f"- {e.label}{where}: {'; '.join(e.reasons)}.")
        lines.extend(f"- {g}" for g in c.gaps)
        statuses = {e.status for e in c.exclusions}
        if PENDING in statuses:
            step = "refresh the evidence named above (a quote, balance or catalog check)"
        elif "below_requirement" in statuses:
            step = "share another reviewed evaluation or change the requirement"
        elif "unmeasured" in statuses:
            step = "share a reviewed evaluation that measures what the brief requires"
        else:
            step = "connect or authorize a server that offers this operation"
        body = "\n".join(lines)
        caps = [(capabilities or {}).get(k) for k in ("native", "mcp", "local")]
        caps_text = " ".join(x for x in caps if x)
        return "\n\n".join(
            p
            for p in (
                body,
                caps_text,
                f"The smallest useful next step is to {step}. What would you like to do?",
            )
            if p
        )
    if c.mode == "quality_unverified":
        lead = (
            "No comparable evaluation measures these models for this brief, so their quality "
            "is unverified. Here are the eligible models by price."
        )
        question = (
            "I can rank them with an existing evaluation if you have one. To choose by price "
            "and capabilities alone, name the model you want. Choosing a model doesn't "
            "authorize charges or uploads."
        )
        return "\n\n".join(
            [lead, _table(c, numbered=False), " ".join(_notes(c, capabilities)), question]
        )
    lead = " ".join(_passes_lead(c) + _coverage(c))
    return "\n\n".join(
        [lead, _table(c, numbered=True), " ".join(_notes(c, capabilities)), _question(c)]
    )


# --- the user's reply ------------------------------------------------------------------------

_NUMBER = re.compile(r"(?<![\w.$/:])([0-9]+)(?![\w%/:]|\.\d)")


@dataclass(frozen=True)
class Resolution:
    """``selected`` (with ``key``), ``clarify`` or ``stale``; only ``selected`` binds."""

    kind: str
    key: str | None = None
    message: str = ""
    replayed: bool = False


def _name_pattern(name: str) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)" + re.escape(name.lower()) + r"(?!\w)")


def resolve_reply(
    snapshot: Mapping[str, Any], reply: str, *, opt_in_unverified: bool = False
) -> Resolution:
    """Match an explicit number or an unambiguous model name against the saved list.

    Never re-ranks. A bare "yes", an absent number, two different options or a name in
    a quality-unverified list without the user's opt-in all ask again.
    """
    options = list(snapshot.get("options") or [])
    numbered = {o["number"]: o["key"] for o in options if o.get("number") is not None}
    if numbered:
        ask = (
            "Which model should I use? Reply "
            + _join([f"**{n}**" for n in sorted(numbered)]).replace(" and ", " or ")
            + "."
        )
    else:
        ask = "Which model would you like? Name it as listed."
    if not options:
        return Resolution("clarify", message="There is no model to choose from.")
    text = " ".join(str(reply).split()).lower()
    picks: set[str] = set()
    spans = []
    for o in options:
        for name in {o.get("label"), o.get("canonical"), o.get("model")} - {None, ""}:
            for m in _name_pattern(str(name)).finditer(text):
                picks.add(o["key"])
                spans.append(m.span())
    stripped = list(text)
    for start, end in spans:
        stripped[start:end] = " " * (end - start)
    numbers = {int(m.group(1)) for m in _NUMBER.finditer("".join(stripped))}
    invalid = sorted(n for n in numbers if n not in numbered)
    picks |= {numbered[n] for n in numbers if n in numbered}
    if invalid and not picks:
        return Resolution("clarify", message=f"There is no option {invalid[0]}. {ask}")
    if len(picks) > 1 or (invalid and picks):
        return Resolution("clarify", message=f"Your reply names more than one option. {ask}")
    if not picks:
        return Resolution("clarify", message=ask)
    key = picks.pop()
    if snapshot.get("mode") == "quality_unverified" and not opt_in_unverified:
        return Resolution(
            "clarify",
            key=None,
            message=(
                "These models have no comparable evaluation. Do you want to choose by price "
                "and capabilities alone?"
            ),
        )
    return Resolution("selected", key=key)


def confirmation(row: Mapping[str, Any]) -> str:
    """What the host says once the user has chosen: the model, server and whole price."""
    o = chosen_option(row)
    workload = row["snapshot"]["workload"]
    noun = workload.get("job_noun") or "shot"
    n = len(workload["jobs"])
    scope = {1: f"the {noun}", 2: f"both {noun}s"}.get(n, f"all {_count(n)} {noun}s")
    price = o["price"]["display_total"]
    if o["price"]["upper_bound"]:
        price = f"up to {price}"
    return (
        f"You chose {o['label']} on {o['server']} at an estimated {price} for {scope}. "
        "I'll carry that choice into the production plan."
    )


def accept_reply(
    state: Any, list_id: str, reply: str, *, opt_in_unverified: bool = False
) -> Resolution:
    """Resolve the reply against the saved list and record the choice once.

    A selection carries :func:`confirmation` as its message. A replayed reply returns the
    recorded choice with ``replayed=True`` and changes nothing; a superseded or cancelled
    list is ``stale``.
    """
    from storytold_video.state.production_state import StateError

    row = state.choice_list(list_id)
    if row["status"] in ("superseded", "cancelled"):
        return Resolution(
            "stale",
            message="That list is no longer current; I'll show the current choices again.",
        )
    res = resolve_reply(row["snapshot"], reply, opt_in_unverified=opt_in_unverified)
    if res.kind != "selected":
        return res
    basis = (
        "price_and_capabilities" if row["snapshot"]["mode"] == "quality_unverified" else "listed"
    )
    try:
        _, replayed = state.answer_choices(list_id, res.key, basis=basis)
    except StateError as exc:
        return Resolution("clarify", message=str(exc))
    return replace(res, replayed=replayed, message=confirmation(state.choice_list(list_id)))


def chosen_option(row: Mapping[str, Any]) -> dict[str, Any]:
    """The saved option the user chose (``row`` from ``ProductionState.choice_list``)."""
    answer = row.get("answer") or {}
    for o in row["snapshot"]["options"]:
        if o["key"] == answer.get("key"):
            return o
    raise KeyError("the user has not chosen from this list")


def bound_requirement(row: Mapping[str, Any]) -> Requirement:
    """A requirement bound to the chosen route, for ``plan_routes``: no other route can win."""
    o = chosen_option(row)
    return Requirement(
        o["operation"],
        model=o["model"],
        controls=frozenset(o["controls"]) & frozenset(row["snapshot"]["workload"]["controls"]),
        platform=o["platform"],
        account=o["account"],
        server=o["server"],
        tool=o["tool"],
    )


def provider_selection_entry(
    row: Mapping[str, Any],
    *,
    decision_id: str,
    stage: str,
    replaces: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """A ``decision_log`` entry for the user's choice and the listed alternatives.

    For a revision pass the earlier list's row as ``replaces``: the entry keeps the same
    category and subject, and the earlier choice is listed as replaced.
    """
    snap = row["snapshot"]
    chosen = chosen_option(row)
    considered = []
    for o in snap["options"]:
        q = o.get("quality")
        score = float(Fraction(q["passed"], q["cases"])) if q else 0.0
        quality = f"{q['passed']}/{q['cases']} passed" if q else "quality unverified"
        name = " · ".join([str(o["number"]), *o["labels"]]) if o["number"] else o["labels"][0]
        entry = {
            "option_id": o["option_id"],
            "label": f"{name}: {o['label']} on {o['server']} / {o['tool']}",
            "score": score,
            "reason": f"{quality}; {o['price']['display_total']} for the whole work",
        }
        if o["key"] != chosen["key"]:
            entry["rejected_because"] = "the user chose another listed model"
        considered.append(entry)
    if replaces is not None:
        old = chosen_option(replaces)
        if old["option_id"] != chosen["option_id"]:
            considered.append(
                {
                    "option_id": old["option_id"],
                    "label": f"{old['label']} on {old['server']} / {old['tool']} (earlier choice)",
                    "score": 0.0,
                    "reason": "chosen from an earlier list",
                    "rejected_because": "replaced by the user's revised choice",
                }
            )
    number = f"{chosen['number']} ({', '.join(chosen['labels'])})" if chosen["number"] else ""
    return {
        "decision_id": decision_id,
        "stage": stage,
        "category": "provider_selection",
        "subject": snap["subject"],
        "options_considered": considered,
        "selected": chosen["option_id"],
        "reason": (
            f"The user chose {number + ': ' if number else ''}{chosen['label']} on "
            f"{chosen['server']} / {chosen['tool']} at an estimated "
            f"{chosen['price']['display_total']}."
        ),
        "user_visible": True,
        "user_approved": True,
    }


def selection_blockers(
    state: Any,
    list_id: str,
    *,
    scope: str,
    jobs: Sequence[str],
    offer: Offer,
    verdict: Verdict,
    quote: Quote,
    now: datetime,
    approvals: Mapping[str, str] | None = None,
    pending_jobs: Iterable[Mapping[str, Any]] = (),
    policy: EvaluationPolicy | None = None,
) -> list[str]:
    """Why a sample, batch or authorized retry of the chosen model must not be sent now.

    Checks the saved choice (answered, current, untampered), that ``offer`` and ``quote``
    are exactly the chosen route (:func:`route_changes`) and settings, that the fresh
    quote is current and gives the approved price for ``jobs``, that a quote stating no
    expiry was read again after the list and after the last submission, that ``scope``
    was not submitted before, the approvals (``budget``, ``paid_mcp``,
    ``external_asset_transfer`` for uploads and ``sample_to_batch`` once a sample ran) and
    :func:`submission_blockers`. Empty: send.
    """
    from storytold_video.state.production_state import StateError

    policy = policy or EvaluationPolicy()
    try:
        row = state.choice_list(list_id)
    except StateError as exc:
        return [str(exc)]
    if row["status"] != "answered":
        return [f"the choice list is {row['status']}: the user has not chosen a model from it"]
    snap = row["snapshot"]
    chosen = chosen_option(row)
    out = []
    approved_route = Offer(
        platform=chosen["platform"],
        server=chosen["server"],
        tool=chosen["tool"],
        operation=chosen["operation"],
        model=chosen["model"],
        controls=frozenset(chosen["controls"]),
        account=chosen["account"],
    )
    for name in route_changes(approved_route, offer):
        value, approved_value = getattr(offer, name), getattr(approved_route, name)
        verb = "is"
        if isinstance(value, frozenset):
            value, approved_value, verb = sorted(value), sorted(approved_value), "are"
        out.append(f"{name} {value!r} {verb} not the chosen {approved_value!r}: get fresh approval")
    missing = sorted(set(snap["workload"]["controls"]) - set(offer.controls))
    if missing:
        out.append(f"the route lacks the required controls {missing}")
    if quote.key != (chosen["server"], chosen["tool"], chosen["model"], chosen["operation"]):
        out.append("the quote is for another route")
    for key, value in chosen["settings"].items():
        if key in snap["workload"]["settings"] and quote.settings.get(key) != value:
            out.append(
                f"settings changed: {key} is {quote.settings.get(key)!r}, approved {value!r}"
            )
    if quote.checked_at > now:
        out.append("the quote's check time is in the future")
    deadline = quote.expires_at or quote.checked_at + policy.max_quote_age
    if deadline <= now:
        out.append("the quote is stale: check the live price again before submitting")
    if quote.expires_at is None:
        shown = datetime.fromisoformat(chosen["quote"]["checked_at"])
        earlier = [
            datetime.fromisoformat(s["quote_checked_at"])
            for s in row.get("submissions", {}).values()
            if s.get("quote_checked_at")
        ]
        if quote.checked_at <= max([shown, *earlier]):
            out.append(
                "the quote states no expiry: read the live price again before this submission"
            )
    workload_jobs = {
        j["id"]: Job(j["id"], Fraction(j["seconds"]), j["outputs"])
        for j in snap["workload"]["jobs"]
    }
    approved_prices = {k: Fraction(v) for k, v in chosen["price"]["jobs"].items()}
    unknown = [j for j in jobs if j not in workload_jobs]
    if unknown or not jobs:
        out.append(f"jobs {unknown or '[]'} are not in the approved workload")
    else:
        approved = sum((approved_prices[j] for j in jobs), Fraction(0))
        fresh_parts = [job_usd(quote, workload_jobs[j]) for j in jobs]
        if any(p is None for p in fresh_parts):
            out.append("the fresh quote has no documented credit conversion")
        else:
            fresh = sum(fresh_parts, Fraction(0))
            if fresh != approved:
                out.append(
                    f"the price for {scope} changed from {money(approved)} to {money(fresh)}: "
                    "show the difference and get fresh approval"
                )
    previous = row.get("submissions", {}).get(scope)
    if previous is not None:
        out.append(
            f"{scope} was already submitted ({previous['ref']}): reconcile it instead of "
            "submitting again"
        )
    needed = {"budget": "budget", "paid_mcp": "paid_mcp"}
    if snap["workload"]["uploads_assets"]:
        needed["external_asset_transfer"] = "external_asset_transfer"
    if scope != "sample" and "sample" in row.get("submissions", {}):
        needed["sample_to_batch"] = "other"
    for key, kind in needed.items():
        aid = (approvals or {}).get(key)
        if not aid:
            out.append(f"no {key} approval for {snap['subject']}")
            continue
        ok, why = state.approval_covers(aid, kind, snap["subject"])
        if not ok:
            out.append(f"{key} approval {aid}: {why}")
    out.extend(submission_blockers(verdict, pending_jobs))
    return out
