"""Host guidance for choosing a hosted MCP route, as deterministic offline checks.

The AI host owns every MCP connection, its credentials and its invocation. This
module never calls a server, holds no credentials and keeps no model list: the
host passes in what it observed (the capability inventory, live tool schemas,
catalog pages, plan, balance and quote evidence) and gets back planning labels
and a proposal order. The labels are planning output only; the inventory
schema does not change.

Hosted generation prefers the multi-model platforms in this order:

    MuAPI -> fal -> Runway -> Atlas Cloud -> Comfy Cloud -> Replicate

For each operation the first eligible platform wins, whatever order the host
discovered the servers in. When none of the six is eligible, the eligible
connected specialists are ranked by fit, then cost. Every offer, platform or
specialist, passes the same checks:

1. admission: a fresh inventory, a connected server listing the tool and the
   operation, an affirmative user authorization and the user's policies;
2. the request: a binding platform or account, an exact pinned model that the
   live catalog lists, every required control;
3. entitlement: plan, tier, features, limits and quotas;
4. a current quote for the whole planned work, within any hard cap;
5. capacity: the live usable balance (or verified spending headroom) minus
   commitments it does not reflect yet; on a route that is not known to be
   free, nothing usable left is a shortfall before any quote;
6. the project budget: ``CostTracker.usable_budget_usd``, which already counts
   spending, reservations and the holdback.

A check that fails is ``blocked``; a check without enough evidence is
``pending_verification``; an offer is ``eligible`` only when every check
passes. Only an eligible offer may receive uploads or a generation call.

Hosted video models are put to the user as three verified choices instead
(:mod:`storytold_video.native.hosted_video_choice`), which reuses
:func:`check_offer` for eligibility; this order still breaks its exact ties.

Local selectors never import this module: they rank local tools and hand off
with the generic ``host_mcp`` route. Procedure: ``skills/meta/hosted-route-selection.md``;
platform evidence and scenarios: ``docs/PROVIDERS.md``.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from storytold_video.native.inventory import (
    CATEGORIES,
    DEFAULT_MAX_AGE,
    freshness,
    policy_admits,
    server,
)

#: Multi-model platforms in priority order.
MULTI_MODEL_PLATFORMS = ("muapi", "fal", "runway", "atlas_cloud", "comfy_cloud", "replicate")
PLATFORM_NAMES = {
    "muapi": "MuAPI",
    "fal": "fal",
    "runway": "Runway",
    "atlas_cloud": "Atlas Cloud",
    "comfy_cloud": "Comfy Cloud",
    "replicate": "Replicate",
}


def platform_id(label: str) -> str:
    """A multi-model platform's id from its id or display name, any case (``"MuAPI"`` -> ``muapi``,
    ``"Atlas Cloud"`` -> ``atlas_cloud``); any other label (a specialist) is returned unchanged."""
    key = "_".join(str(label).strip().lower().replace("-", " ").split())
    for pid, name in PLATFORM_NAMES.items():
        if key in (pid, "_".join(name.lower().split())):
            return pid
    return label


ELIGIBLE = "eligible"
BLOCKED = "blocked"
PENDING = "pending_verification"

#: Requests the user may make to rank across providers instead of by priority.
OPTIMIZATIONS = ("lowest_cost",)

#: Offer fields whose change after approval needs a new approval and decision_log entry.
MATERIAL_FIELDS = ("platform", "server", "account", "tool", "operation", "model", "controls")

_TOLERANCE = 1e-9


def _check_amount(name: str, value: float | None) -> None:
    if value is not None and (math.isnan(value) or value < 0):
        raise ValueError(f"{name} must be a non-negative number, not {value!r}")


@dataclass(frozen=True)
class Requirement:
    """What one operation needs, as the user approved or asked for it.

    ``model`` is an exact model requirement; it does not choose the serving
    platform. ``platform`` and ``account`` bind only when the user named them;
    ``server`` and ``tool`` bind only to a route the user chose from a list
    (``hosted_video_choice.bound_requirement``). ``prefer_model`` keeps an already
    approved model or voice consistent across scenes when offers are otherwise equal.
    """

    operation: str
    model: str | None = None
    controls: frozenset[str] = frozenset()
    platform: str | None = None
    account: str | None = None
    hard_cap_usd: float | None = None
    optimize: str | None = None
    prefer_model: str | None = None
    server: str | None = None
    tool: str | None = None

    def __post_init__(self) -> None:
        if self.operation not in CATEGORIES:
            raise ValueError(f"{self.operation!r} is not a capability-inventory category")
        if self.optimize is not None and self.optimize not in OPTIMIZATIONS:
            raise ValueError(f"optimize must be one of {OPTIMIZATIONS}, not {self.optimize!r}")
        _check_amount("hard_cap_usd", self.hard_cap_usd)
        object.__setattr__(self, "controls", frozenset(self.controls))
        if self.platform is not None:
            object.__setattr__(self, "platform", platform_id(self.platform))


@dataclass(frozen=True)
class Offer:
    """One concrete way to run one operation, with the evidence the host gathered.

    ``platform`` identifies the service behind ``server`` from the endpoint or
    package the host connected, never from the server's display name: one of
    :data:`MULTI_MODEL_PLATFORMS`, or any other label for a specialist.

    Evidence left as ``None`` is unverified. ``model`` is the exact model id
    the call will run (``None`` when the tool picks it); ``model_listed`` says
    whether the live catalog lists it (``False`` confirmed absent, ``None`` the
    catalog was incomplete). ``account`` is a non-secret key for the billing
    pool: aliases of one account (a hosted and a local server) share it.
    ``units`` covers every planned output (sample and batch) in the account's
    billing unit; ``balance`` is the live usable balance, remaining allowance
    or verified pay-as-you-go headroom in that unit; ``outstanding`` is what
    is committed but not yet reflected in it. ``usd`` is the same work in USD,
    converted only at a documented account rate.
    """

    platform: str
    server: str
    tool: str
    operation: str
    model: str | None = None
    model_listed: bool | None = None
    controls: frozenset[str] = frozenset()
    account: str | None = None
    entitled: bool | None = None
    units: float | None = None
    balance: float | None = None
    outstanding: float = 0.0
    usd: float | None = None
    quote_expires_at: datetime | None = None
    fit: float = 0.0
    turnaround_s: float | None = None

    def __post_init__(self) -> None:
        if self.operation not in CATEGORIES:
            raise ValueError(f"{self.operation!r} is not a capability-inventory category")
        for name in ("units", "balance", "outstanding", "usd", "turnaround_s"):
            _check_amount(name, getattr(self, name))
        if self.quote_expires_at is not None and self.quote_expires_at.tzinfo is None:
            raise ValueError("quote_expires_at must include a timezone")
        object.__setattr__(self, "controls", frozenset(self.controls))
        # A display name or another case must not demote a platform to a specialist.
        object.__setattr__(self, "platform", platform_id(self.platform))

    @property
    def multi_model(self) -> bool:
        return self.platform in MULTI_MODEL_PLATFORMS

    @property
    def pool(self) -> tuple[str, str | None]:
        """The billing pool this offer draws on: one per platform account."""
        return (self.platform, self.account)


@dataclass(frozen=True)
class Reason:
    check: str
    status: str
    message: str


@dataclass(frozen=True)
class Verdict:
    """Planning label for one offer, with every reason that kept it from eligible."""

    reasons: tuple[Reason, ...] = ()
    checked_at: datetime | None = None

    @property
    def status(self) -> str:
        if any(r.status == BLOCKED for r in self.reasons):
            return BLOCKED
        if self.reasons:
            return PENDING
        return ELIGIBLE

    @property
    def eligible(self) -> bool:
        return self.status == ELIGIBLE


@dataclass(frozen=True)
class Decision:
    """The ranked outcome for one operation.

    ``order`` holds the eligible offers, best first; ``skipped`` the others in
    priority order with their verdicts. ``alternatives`` are offers blocked
    only by the user's binding platform or account choice: the closest options
    to put to the user for approval, never to run without it.
    """

    requirement: Requirement
    order: tuple[Offer, ...] = ()
    skipped: tuple[tuple[Offer, Verdict], ...] = ()
    alternatives: tuple[Offer, ...] = ()
    verdicts: Mapping[Offer, Verdict] = field(default_factory=dict)

    @property
    def selected(self) -> Offer | None:
        return self.order[0] if self.order else None

    @property
    def specialist(self) -> bool:
        """True when no multi-model platform qualified and a specialist was chosen."""
        return self.selected is not None and not self.selected.multi_model


def proposal_order(platforms: Iterable[str]) -> list[str]:
    """The multi-model platforms in ``platforms`` in priority order (others are ignored)."""
    present = {platform_id(p) for p in platforms}
    return [p for p in MULTI_MODEL_PLATFORMS if p in present]


def catalog_models(pages: Iterable[Mapping[str, Any]]) -> tuple[frozenset[str], bool]:
    """Merge model ids from catalog pages; complete only if the last page has no next cursor.

    Each page is ``{"models": [...], "next": <cursor or None>}``, normalised by
    the host from whatever the server's search or list tool returns.
    """
    models: set[str] = set()
    complete = False
    seen = False
    for page in pages:
        seen = True
        models.update(str(m) for m in page.get("models") or [])
        complete = not page.get("next")
    return frozenset(models), seen and complete


def model_listed(model: str, pages: Iterable[Mapping[str, Any]]) -> bool | None:
    """``True`` listed, ``False`` absent from a complete catalog, ``None`` unverified."""
    models, complete = catalog_models(pages)
    if model in models:
        return True
    return False if complete else None


def _admission(
    offer: Offer,
    requirement: Requirement,
    inventory: Mapping[str, Any] | None,
    constraints: Mapping[str, Any],
    now: datetime,
    max_age: timedelta,
) -> list[Reason]:
    def no(status: str, message: str) -> list[Reason]:
        return [Reason("admission", status, message)]

    fresh = freshness(dict(inventory) if inventory else None, now=now, max_age=max_age)["value"]
    if fresh != "fresh":
        return no(PENDING, f"the capability inventory is {fresh}; refresh it")
    entry = server(dict(inventory), offer.server)
    if entry is None:
        return no(BLOCKED, f"server {offer.server!r} is not in the inventory")
    if entry.get("status") != "connected":
        return no(BLOCKED, f"server {offer.server!r} is {entry.get('status')}")
    reasons = []
    if offer.tool not in (entry.get("tools") or []):
        reasons.append(Reason("admission", BLOCKED, f"tool {offer.tool!r} is not listed live"))
    if offer.operation != requirement.operation:
        reasons.append(
            Reason(
                "admission",
                BLOCKED,
                f"offer performs {offer.operation}, not {requirement.operation}",
            )
        )
    if requirement.operation not in (entry.get("capabilities") or []):
        reasons.append(
            Reason("admission", BLOCKED, f"server does not report {requirement.operation}")
        )
    admitted, why = policy_admits(entry, dict(constraints))
    if not admitted:
        reasons.append(Reason("admission", BLOCKED, str(why)))
    elif entry.get("authorized") is not True:
        # policy_admits() rejects only an explicit false; an unknown state is not consent.
        reasons.append(Reason("admission", PENDING, "the user has not authorized this server"))
    return reasons


def _request(offer: Offer, requirement: Requirement) -> list[Reason]:
    reasons = []
    if requirement.platform and offer.platform != requirement.platform:
        reasons.append(
            Reason("binding", BLOCKED, f"the user chose platform {requirement.platform!r}")
        )
    if requirement.account and offer.account != requirement.account:
        reasons.append(Reason("binding", BLOCKED, "the user chose another account"))
    if requirement.server and offer.server != requirement.server:
        reasons.append(Reason("binding", BLOCKED, f"the user chose server {requirement.server!r}"))
    if requirement.tool and offer.tool != requirement.tool:
        reasons.append(Reason("binding", BLOCKED, f"the user chose tool {requirement.tool!r}"))
    if requirement.model:
        if offer.model is None:
            reasons.append(
                Reason("model", BLOCKED, "the tool chooses its model; a pinned model is required")
            )
        elif offer.model != requirement.model:
            reasons.append(
                Reason("model", BLOCKED, f"serves {offer.model!r}, not {requirement.model!r}")
            )
    if offer.model is not None:
        if offer.model_listed is False:
            reasons.append(Reason("model", BLOCKED, "the live catalog does not list the model"))
        elif offer.model_listed is None:
            reasons.append(
                Reason("model", PENDING, "the catalog was incomplete; the model is unverified")
            )
    missing = sorted(requirement.controls - offer.controls)
    if missing:
        reasons.append(Reason("controls", BLOCKED, "missing required controls " + str(missing)))
    return reasons


def _account(
    offer: Offer, requirement: Requirement, usable_budget_usd: float, now: datetime, paid: bool
) -> list[Reason]:
    reasons = []
    if offer.entitled is False:
        reasons.append(Reason("entitlement", BLOCKED, "the plan or account excludes this work"))
    elif offer.entitled is None:
        reasons.append(Reason("entitlement", PENDING, "plan, limits and quotas are unverified"))

    if offer.units is None:
        reasons.append(Reason("quote", PENDING, "no quote for the planned work"))
    if offer.usd is None:
        reasons.append(Reason("quote", PENDING, "no USD quote at a documented rate"))
    if offer.quote_expires_at is not None and offer.quote_expires_at <= now:
        reasons.append(Reason("quote", PENDING, "the quote has expired"))
    cap = requirement.hard_cap_usd
    if cap is not None and offer.usd is not None and offer.usd - cap > _TOLERANCE:
        reasons.append(Reason("quote", BLOCKED, f"${offer.usd:.2f} exceeds the ${cap:.2f} cap"))

    if offer.account is None:
        reasons.append(Reason("capacity", PENDING, "the account scope is unverified"))
    elif offer.balance is None:
        reasons.append(Reason("capacity", PENDING, "the live balance is unverified"))
    else:
        usable = offer.balance - offer.outstanding
        if offer.units is not None and offer.units - usable > _TOLERANCE:
            reasons.append(
                Reason(
                    "capacity",
                    BLOCKED,
                    f"needs {offer.units:g} units; {usable:g} are usable",
                )
            )
        elif offer.units is None and paid and usable <= _TOLERANCE:
            # Any paid job costs more than nothing, so no quote is needed to see the shortfall.
            reasons.append(
                Reason("capacity", BLOCKED, f"{usable:g} units are usable for paid work")
            )

    if offer.usd is not None and offer.usd - usable_budget_usd > _TOLERANCE:
        reasons.append(
            Reason(
                "budget",
                BLOCKED,
                f"${offer.usd:.2f} exceeds the usable budget ${usable_budget_usd:.2f}",
            )
        )
    return reasons


def check_offer(
    offer: Offer,
    requirement: Requirement,
    *,
    inventory: Mapping[str, Any] | None,
    usable_budget_usd: float,
    constraints: Mapping[str, Any] | None = None,
    now: datetime | None = None,
    max_age: timedelta = DEFAULT_MAX_AGE,
) -> Verdict:
    """Label one offer ``eligible``, ``blocked`` or ``pending_verification``."""
    now = now or datetime.now(UTC)
    reasons = _admission(offer, requirement, inventory, constraints or {}, now, max_age)
    reasons += _request(offer, requirement)
    entry = server(dict(inventory), offer.server) if inventory else None
    # Unknown cost is never free: only a server the inventory records as free needs no balance.
    paid = (entry or {}).get("cost") != "free"
    reasons += _account(offer, requirement, usable_budget_usd, now, paid)
    return Verdict(tuple(reasons), checked_at=now)


def _priority(offer: Offer) -> tuple[int, int]:
    if offer.multi_model:
        return (0, MULTI_MODEL_PLATFORMS.index(offer.platform))
    return (1, 0)


def _order_key(offer: Offer, requirement: Requirement) -> tuple:
    keep = requirement.prefer_model
    return (
        *_priority(offer),
        0 if keep and offer.model == keep else 1,
        -offer.fit,
        offer.usd if offer.usd is not None else math.inf,
        offer.turnaround_s if offer.turnaround_s is not None else math.inf,
        offer.server,
        offer.tool,
        offer.model or "",
    )


def rank(requirement: Requirement, checked: Iterable[tuple[Offer, Verdict]]) -> Decision:
    """Order checked offers: eligible first by platform priority, then specialists.

    Within a platform (and among specialists) the best brief fit wins, then the
    lower total cost, the faster turnaround and a stable server and model id.
    ``optimize="lowest_cost"`` orders eligible offers by cost instead, with the
    default order breaking ties.
    """
    checked = list(checked)
    if requirement.optimize == "lowest_cost":

        def key(offer: Offer) -> tuple:
            return (offer.usd, *_order_key(offer, requirement))
    else:

        def key(offer: Offer) -> tuple:
            return _order_key(offer, requirement)

    eligible = sorted((o for o, v in checked if v.eligible), key=key)
    rest = sorted(
        ((o, v) for o, v in checked if not v.eligible),
        key=lambda ov: _order_key(ov[0], requirement),
    )
    alternatives = tuple(
        o for o, v in rest if v.reasons and all(r.check == "binding" for r in v.reasons)
    )
    return Decision(
        requirement=requirement,
        order=tuple(eligible),
        skipped=tuple(rest),
        alternatives=alternatives,
        verdicts=dict(checked),
    )


def decide(
    requirement: Requirement,
    offers: Iterable[Offer],
    *,
    inventory: Mapping[str, Any] | None,
    usable_budget_usd: float,
    constraints: Mapping[str, Any] | None = None,
    now: datetime | None = None,
    max_age: timedelta = DEFAULT_MAX_AGE,
) -> Decision:
    """Check every offer for one operation and rank the result."""
    now = now or datetime.now(UTC)
    checked = [
        (
            offer,
            check_offer(
                offer,
                requirement,
                inventory=inventory,
                usable_budget_usd=usable_budget_usd,
                constraints=constraints,
                now=now,
                max_age=max_age,
            ),
        )
        for offer in offers
    ]
    return rank(requirement, checked)


def plan_routes(
    requirements: Sequence[Requirement],
    offers: Iterable[Offer],
    *,
    inventory: Mapping[str, Any] | None,
    usable_budget_usd: float,
    constraints: Mapping[str, Any] | None = None,
    now: datetime | None = None,
    max_age: timedelta = DEFAULT_MAX_AGE,
) -> list[Decision]:
    """Decide each operation in turn so no two jobs claim the same credits or budget.

    After each selection its units are added to the outstanding commitments of
    every offer in the same billing pool (platform and account; aliases share
    one, unrelated accounts never do) and its USD quote is taken from the
    usable budget before the next operation is checked. The offers in each
    decision carry those adjusted commitments.
    """
    now = now or datetime.now(UTC)
    offers = list(offers)
    claimed: dict[tuple[str, str | None], float] = {}
    budget = usable_budget_usd
    decisions = []
    for requirement in requirements:
        adjusted = [
            replace(o, outstanding=o.outstanding + claimed.get(o.pool, 0.0))
            if o.account is not None and o.pool in claimed
            else o
            for o in offers
        ]
        decision = decide(
            requirement,
            adjusted,
            inventory=inventory,
            usable_budget_usd=budget,
            constraints=constraints,
            now=now,
            max_age=max_age,
        )
        chosen = decision.selected
        if chosen is not None:
            claimed[chosen.pool] = claimed.get(chosen.pool, 0.0) + (chosen.units or 0.0)
            budget = max(0.0, budget - (chosen.usd or 0.0))
        decisions.append(decision)
    return decisions


def route_changes(approved: Offer, proposed: Offer) -> list[str]:
    """Material fields that differ from the approved route.

    Any change needs the user's approval before it runs, and a new
    ``decision_log`` entry with the same category and subject.
    """
    return [f for f in MATERIAL_FIELDS if getattr(approved, f) != getattr(proposed, f)]


def submission_blockers(
    verdict: Verdict, pending_jobs: Iterable[Mapping[str, Any]] = ()
) -> list[str]:
    """Why an upload or generation call must not be sent now (empty: it may).

    Only an eligible offer may be submitted, and only after every job already
    submitted for it (``CostTracker.pending_jobs``) is reconciled through the
    same server and account: a timed-out or ambiguous submission stays unknown
    until then and keeps its reservation.
    """
    out = []
    if not verdict.eligible:
        why = "; ".join(r.message for r in verdict.reasons)
        out.append(f"route is {verdict.status}: {why}")
    for job in pending_jobs:
        out.append(
            f"job {job.get('provider_job_id')} for {job.get('tool')} is not reconciled; "
            "check it through the same server and account before submitting again"
        )
    return out
