# Hosted Route Selection

Use this meta skill whenever a plan needs hosted generation from a host MCP server: a
selector returned `{"route": "host_mcp", ...}`, the production plan lists a
`host_mcp:<capability>` row, or the user names a hosted model or provider. Run it at
proposal, again immediately before a sample, a batch or an authorized retry, and whenever
the account, price, model, settings, inventory or quota changes.

The platform evidence to check, the specialist candidates and worked scenarios are in
[`docs/PROVIDERS.md`](../../docs/PROVIDERS.md#choosing-a-hosted-route).

## Priority

**MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate**

- For each operation the first **eligible** platform wins, whatever order the servers were
  discovered in. The later ones are planning alternatives.
- Cover the platform's whole accessible model catalog for the operation, not a few examples.
- When none of the six is eligible, recommend the best eligible connected specialist for that
  operation (Kling, HeyGen, ElevenLabs, Meshy and the others in the provider guide).
- Apply the same plan, credit, budget and privacy checks to every provider.
- **Never spend credits to discover whether a route works.**
- **One narrow exception:** for hosted video models (`video_generation`, `image_to_video`,
  `video_extension`) the first reply puts [three verified choices](#hosted-video-three-verified-choices)
  to the user, compared across platforms and specialists by measured quality and whole-job cost.
  The platform order then only breaks exact ties between equivalent routes.

This order applies within hosted generation only. The Capability Menu still lists native apps
first, then admitted MCP capabilities, then local tools; the local selectors stay local and
their `host_mcp` hand-off stays generic (it never names a server).

## Who does what

- **The AI host** discovers servers, holds their credentials and makes every call. Python never
  opens an MCP connection, there are no vendor adapters and there is no static model list.
- **`storytold_video.native.hosted_routing`** turns the evidence the host gathered into
  planning labels and a proposal order, deterministically and offline:
  `check_offer` → `eligible` / `blocked` / `pending_verification` with reasons;
  `decide` ranks one operation; `plan_routes` ranks several so no two jobs claim the same
  credits or budget; `route_changes` lists what changed after approval;
  `submission_blockers` says whether an upload or generation call may be sent.
- **`storytold_video.native.hosted_video_choice`** turns the evidence for one hosted video
  operation into the numbered comparison, offline: `load_evidence` validates the host's JSON,
  `compare` prices the work and numbers the options, `render` writes the reply, and
  `accept_reply`, `provider_selection_entry`, `bound_requirement` and `selection_blockers`
  carry the user's pick through to execution. The saved lists live in
  `src/storytold_video/state/production_state.py` (`offer_choices`, `choice_list`).
- The labels are planning output. The capability inventory schema does not change, and never
  holds credentials, headers or private inputs.

## Procedure

### 1. Identify each server

Identify the platform behind each connected server from the endpoint or package the host
connected, never from its display name (a server key can be an opaque id). A local MCP process
that calls a hosted model is `execution: remote` for that operation. Runway MCP (the generation
server) and Runway Dev MCP are separate integrations: Dev MCP signs in to a Developer Portal
account, so its access says nothing about Runway MCP credits.

Never install, register, sign in, change connections, manage keys, top up, upgrade a plan or
publish. Those are the user's or administrator's actions.

### 2. Discover each catalog, read only

For each requested operation:

- enumerate every accessible model and variant through authorized read-only discovery,
  following pagination (`catalog_models(pages)` merges pages; an open cursor leaves the
  catalog incomplete);
- inspect the operation-specific schema, model enums and documented identifiers;
- where search is missing or incomplete, cross-check the official catalog against the callable
  tools and mark the gaps **unverified** (`model_listed(...)` returns `None`);
- treat text-to-video, first-frame, first/last-frame, reference-driven, editing and extension
  as different operations. Never infer speech synthesis from an audio label, avatar generation
  from lip sync, or 3D geometry from a rendered image;
- match exact versions for a pinned request. A tool that chooses its model silently is excluded
  from any plan that requires a specific version.

A named model is a model requirement, not a platform choice, unless the user also named the
serving platform: if MuAPI exposes the model and operation with the needed controls and
resources, MuAPI serves it even when the model's publisher has its own connected server.

### 3. Gather account evidence

For every relevant connected account that policy and authorization permit, specialists
included, use permitted read-only checks. Send no production assets.

| Check | Evidence |
|---|---|
| Admission | A fresh inventory (under two hours old), the connected server listing the tool and the operation, `authorized: true` from the user, and the four policies (`no_paid`, `local_only`, `no_external_asset_transfer`, `fully_offline`), each enforced on its own for prompts, references and downstream transfers. `policy_admits()` rejects only an explicit `false`; an unknown authorization is **pending**, not consent. Skip any probe a policy prohibits and record why. |
| Entitlement | Account or workspace, role, region, plan status, model tier, enabled features, input limits, resolution, clip length, watermark, usage rights; remaining generations, seconds, characters or GPU time, resets, expiry, concurrency and rate limits against the delivery time. An MCP allowance is checked apart from login status and any "unlimited" app plan. |
| Quote | Sample and remaining batch priced separately from current model rates: every billable unit for every output, with minimums, rounding, audio, quality, duration, resolution, references and fees. Only authorized extra takes. A variable charge gets a conservative bound with its assumptions. |
| Capacity | The live usable balance (or remaining allowance, or verified pay-as-you-go headroom) minus commitments it does not reflect yet, per billing pool. Account aliases share one pool; unrelated accounts never do. On a route not known to be free, nothing usable left blocks before any quote. Automatic purchases and overages stay outside the plan. |
| Budget | The USD quote against `CostTracker.usable_budget_usd`, which already counts spending, reservations and the holdback: do not count reservations twice. Convert credits to USD only at a documented account rate; unknown cost is never zero. |

When a balance or plan tool is absent, use current authorized account evidence or ask the
user for the minimal confirmation from the matching billing dashboard. Record the check time,
source, required units, sufficiency and blocker, never private billing details.

### 4. Label and rank

```python
from pathlib import Path

from storytold_video.native.hosted_routing import Offer, Requirement, plan_routes
from storytold_video.native.inventory import load_inventory
from storytold_video.tools.cost_tracker import CostTracker

inv = load_inventory("projects/<id>/state/capability_inventory.json")
tracker = CostTracker(budget_total_usd=<approved budget>, cost_log_path=Path("projects/<id>/cost_log.json"))
offers = [
    Offer(platform="muapi", server="<server key>", tool="<generation tool>",
          operation="image_to_video", model="<exact model id>", model_listed=True,
          controls={"first_frame", "camera_motion"}, account="<non-secret account key>",
          entitled=True, units=<credits for sample + batch>, balance=<live usable>,
          outstanding=<committed, not yet in the balance>, usd=<quote>, fit=<brief fit>),
    # ... one Offer per server, tool and model that can do the operation
]
decisions = plan_routes(
    [Requirement("image_to_video", controls={"first_frame", "camera_motion"})],
    offers,
    inventory=inv,
    usable_budget_usd=tracker.usable_budget_usd,
    constraints={"no_paid": False},
)
```

- **eligible**: every check passed. **blocked**: a confirmed incompatibility or shortfall.
  **pending_verification**: evidence is missing, incomplete or stale. Only eligible offers
  enter the executable shortlist; keep evaluating connected alternatives straight away.
- Eligible multi-model platforms come first in the fixed priority. Within a platform the best
  fit for the brief wins, then the lower total cost, the faster turnaround and a stable
  server and model id. Specialists follow, ranked the same way; an already approved model or
  voice (`prefer_model`) is kept across scenes when offers are otherwise equal.
- Preserve the user's explicit provider, account, model, creative requirements and
  constraints. If a binding choice is blocked, explain why and offer the closest eligible
  alternative (`Decision.alternatives`) for approval. A cheaper model or a shared brand name
  never authorizes a substitution, and a required control is never relaxed to keep a
  higher-ranked server.
- Rank by cost across providers only when the user asked (`optimize="lowest_cost"`), using
  eligible, equivalent offers with comparable fresh quotes; the default order breaks ties. Hosted
  video models are the exception: the [three verified choices](#hosted-video-three-verified-choices)
  always weigh whole-job cost against measured quality.
- Recalculate the whole plan after each selection (`plan_routes` does this), so several jobs
  cannot claim the same remaining credits.

### 5. Recommend

For a hosted video operation the recommendation is the
[three verified choices](#hosted-video-three-verified-choices), shown in the first reply. For
every other production need, present a short recommendation:

- the server, tool, model and settings, and why they suit the shot;
- verified capacity for the sample and for the batch, and the estimated total;
- what is transferred off the machine, and time constraints;
- the strongest eligible connected alternative, if any;
- the skipped platforms in priority order, each with its reason.

For example, for a product launch with approved packshots, prefer a qualifying MuAPI
image-to-video model that keeps the product intact and supports the required camera move. If only
fal exposes the reference controls the shot needs, propose fal for that shot. If no multi-model
route qualifies for the narration, propose a verified connected speech specialist. Ask before each
transfer of the packshots.

Distinguish measured quality from expected quality and avoid generic vendor rankings. Review a
separately approved representative sample (identity, motion, artifacts, voice sync, audio
quality) before asking for batch approval. Preserve real motion for motion-required work, and
hand verified files to FilmCraft for finishing.

If no connected option qualifies, explain the blocker and offer a verified native or local path
that meets the brief. Where useful, recommend one official MCP server for the missing
capability, with its setup documentation and its plan, privacy and billing prerequisites,
labelled as a setup option until it is connected and verified.

### 6. Approve, log and execute

- Log the choice in the `decision_log` (`category: "provider_selection"`, one `subject` per
  operation) and get the `budget`, `paid_mcp` and, for uploads, `external_asset_transfer`
  approvals in `src/storytold_video/state/production_state.py` before any charge or upload.
  A reservation is not permission to spend.
- Before each call, announce the exact server, tool, model and operation, the expected bill,
  the data to be shared and whether it is a sample or a batch. Recheck eligibility, then call
  `CostTracker.estimate` and `reserve`.
- Send the call only when `submission_blockers(verdict, tracker.pending_jobs(tool))` is empty.
  Record the job id with `CostTracker.record_job` before polling, and poll, fetch results and
  read billing through the same connection and account. Bound polling and follow the server's
  retry guidance.
- A timed-out submit or a missing response stays **unknown** until reconciled from job or
  output evidence; it keeps its reservation. A terminal failure can still be charged. Check the
  remaining budget before any authorized retry.
- Download verified outputs promptly into `projects/<id>/assets/` and record their type, size
  and SHA-256, project-relative path, source tool, the model that actually ran and the confirmed
  cost. Leave an unknown cost field absent; keep signed URLs and credentials out of provenance.

### 7. After approval

Pause before any provider, model, account, material setting or sample-to-batch change
(`route_changes(approved, proposed)` lists them). Explain the tradeoff, get approval, and append
a revised `decision_log` entry with the same category and subject, the previous choice in
`options_considered` and the reason it was replaced. If the approved account loses access, is
rate-limited or runs out of credits, stop, check for work it already accepted, update the quote
and ask before changing anything.

## Hosted video: three verified choices

For hosted text-to-video, image/reference-to-video and video extension requests, a `host_mcp`
hand-off included, the **first reply** leads with up to three models, quotes the full requested
work for each, recommends one, asks which to use, and ends. Even a single option needs an explicit
pick. Onboarding, reference analysis, local-only work, footage editing and other capabilities keep
their own paths; in a mixed project, name the shots and the operation each choice covers.

| Number | Label | Promise among the verified options for this brief |
|---|---|---|
| **1** | Lowest cost | The lowest total price that clears the same performance requirements as 2 and 3 |
| **2** | Balanced | The strongest quality gain relative to the additional cost between 1 and 3 |
| **3** | Best measured quality | The highest comparable result within budget, even if a more expensive model exists |

### Before the first reply: read-only evidence

Run the passive preflight, then only these read-only checks, for every connected and authorized
server that offers the operation, specialists included:

- every page of the accessible catalog (`catalog_models`) and the live schema of each generation
  tool: the exact model id, revision, operation, the settings the tool takes and the ones the
  server fills in itself, and the controls the brief needs;
- a live price for **each** route: the server's read-only pricing tool, or the current official
  pricing page that [`docs/PROVIDERS.md`](../../docs/PROVIDERS.md#evidence-to-verify-on-each-platform)
  allows for that platform. Record the source, UTC check time, expiry if given, billing unit,
  minimums, rounding, fees and credit conversion, priced at the inputs the tool will actually send
  (server defaults included). Never use example prices, memory, a past receipt or the balance as a
  rate, and send no private prompts or assets to obtain a quote;
- balance, plan and entitlement tools where the server has them;
- reviewed evaluation records for the brief's task (below).

No uploads, generation, test renders, reservations or downloads while preparing the choices.
Infer reasonable settings from the brief and state the pricing assumptions; if an essential input
or permission is missing and no meaningful comparison is possible, ask only for that. Never invent
authorization, account access or a spending limit.

### What counts as high performance

**Measured output quality for the requested task**, from an existing reviewed evaluation or a
trusted benchmark result. Speed, reliability, resolution, motion, reference fidelity and other
explicit constraints are pass/fail checks; never claim speed or reliability without a measurement.
A tool schema proves feature support only. Price, brand, model name, marketing, discovery order,
the host's opinion (`Offer.fit`) and the stability fallback in
`src/storytold_video/planning/scoring.py` are not quality evidence. Never invent scores or run paid
trials to fill a gap.

Each evaluation record carries its retrievable source (a URL, or a project-relative artifact with
its SHA-256), the evaluation date, the exact model revision, operation, task, effective settings,
rubric and test-set versions, the criteria, and **one outcome per case** (`passed`, `failed` or
`generation_failed`, which counts as a failure; `critical` marks a critical failure; `seconds`, the
measured time from submission to result, where the evaluation timed it). The pass rate is derived
from all cases. A typed-in score, a URL or a `verified: true` flag alone proves nothing
and is refused.

The policy (`EvaluationPolicy`, version `hosted-video-eval/1`) picks **one protocol** (task,
rubric, test set) for the brief before any price is compared: project reviews before reviewed
benchmarks, then the protocol covering the most catalog models, then the most recent. Its defaults:
evaluations at most 180 days old, at least 50 cases, a pass rate of at least 1/2 and no critical
failure limit; `stricter()` applies the user's stricter requirements (the example below needs 80
of 100) and never weakens a default. Every model under the protocol must have been tested on the
same cases; two runs of one model, mismatched settings, versions or identities are refused. The
user may name another existing protocol (`compare(..., protocol=...)`).

The brief's other explicit constraints are pass/fail checks on that same evaluation, all off by
default and set through `stricter()`:

- `required_criteria`: what must have been measured (motion, reference fidelity and so on, named
  as the evaluation names its criteria). An evaluation that lacks one cannot rank any model.
- `max_job_seconds`: a speed or deadline limit per job. At least 9 in 10 of all cases
  (`on_time_share`) must have arrived within it, a failed generation counting as late, and every
  delivered case must carry `seconds`; a model whose evaluation did not time its cases is not
  ranked.
- `max_generation_failure_rate`: reliability, the largest share of failed generations allowed.

The reply states a measured speed or reliability result only when the brief sets that limit, and
never claims either without a measurement.

When evidence covers only some candidates, the supported tiers are ranked and the gaps named. If no
comparable evaluation exists, the reply still gives prices: up to three otherwise eligible models
in cost order, unnumbered and labelled **quality unverified**, with an offer to use an existing
evaluation or to let the user choose by price and capabilities (`accept_reply(...,
opt_in_unverified=True)` once they say so). A known failure stays excluded; a requirement is never
weakened silently. A model the user pinned is quoted on its own, with or without a benchmark.

### Run the comparison

```python
import json
from datetime import UTC, datetime
from pathlib import Path

from storytold_video.native.hosted_video_choice import (
    EvaluationPolicy, compare, load_evidence, render,
)
from storytold_video.native.inventory import load_inventory
from storytold_video.state.production_state import ProductionState
from storytold_video.tools.cost_tracker import CostTracker

project = Path("projects/<id>")
evidence = load_evidence(
    json.loads((project / "state/video_choice_evidence.json").read_text()),
    base_dir=project,
)
tracker = CostTracker(budget_total_usd=<approved budget>, cost_log_path=project / "cost_log.json")
comparison = compare(
    evidence,
    inventory=load_inventory(project / "state/capability_inventory.json"),
    usable_budget_usd=tracker.usable_budget_usd,
    now=datetime.now(UTC),
    policy=EvaluationPolicy().stricter(min_pass_rate="<from the brief, e.g. 80/100>"),
)
list_id = ProductionState(project).offer_choices(
    comparison.snapshot(subject="<shots> (<operation>)")
)
print(render(comparison, capabilities={"native": "...", "mcp": "...", "local": "..."}))
```

The evidence file holds `workload` (operation, task, jobs with their seconds, target settings,
required controls, the sample job, what the server would receive), `routes` (one per server, tool
and exact model from the live schema, with `canonical` for documented aliases), `accounts`,
`quotes`, `evaluations` and `catalogs`; `load_evidence` refuses unknown fields and non-finite or
negative numbers. Print the reply unchanged. An `EvidenceError` means no list: explain the blocker
and offer the smallest useful next step.

What the helper checks: identity joins (server, tool, model, operation, settings) between catalog
entries, quotes and evaluations, rejecting unmatched or contradictory records; case counts, dates,
sample sizes, shared test sets and artifact hashes; the brief's measured requirements; quote
freshness (a quote without an expiry may be shown for two hours and is read again before every
submission), billing minimums, rounding, fees and credit conversions; eligibility through
`check_offer` against the same usable budget for every alternative. What it trusts the host for:
that catalogs, schemas, prices and balances were read live from the named servers at the stated
times, and that the case results came from the cited review.

### How the numbers are assigned

For each qualifying model, `C` is the comparable whole-job USD cost and `Q` its measured pass rate,
compared as exact fractions before display rounding. Equivalent routes to one model revision (same
publisher, revision and settings, documented aliases included) keep the lowest total cost, ties
broken by the platform priority, then model, server, tool and account ids; a new endpoint or a
different price alone never makes a distinct model.

1. Drop every model another one beats: no more cost, at least as good, and strictly better on one.
   Identical cost and quality keep one by the tie rules.
2. **1** is the lowest cost, **3** the highest quality. One model winning both is shown once as
   **1** with both labels. With only two distinct tradeoffs, **1** and **3** remain; a gap is never
   renumbered, duplicated or filled with an inferior offer.
3. Between them, `gain = (Q - Q1) / (Q3 - Q1) - (C - C1) / (C3 - C1)`; **2** is the largest gain,
   ties to the lower cost, then the stable ids.
4. Recommend **2** when its gain is positive, otherwise **1** with the actual tradeoff. An explicit
   lowest-cost or highest-quality preference changes the recommendation, never the numbers.

Prices are mutually exclusive: every alternative is checked against the same usable budget and
billing pool. Sample and remaining batch are priced separately and the sample counts once.

### The reply and the pick

`ProductionState.offer_choices` saves the displayed list before the question: the number-to-offer
mapping, operation, non-secret account, server, tool, exact model, effective settings, workload,
quote evidence, evaluation references, policy, input digest and calculation breakdown. No secrets,
private media or signed URLs. A newer list for the same subject supersedes it, and
`choice_list(list_id)` reads it back, refusing a list altered after it was shown.

- `accept_reply(state, list_id, reply)` resolves an explicit number or an unambiguous model name
  against that saved list, after a restart too, and never re-ranks. An ambiguous, invalid or stale
  reply asks again; a bare "yes" cannot choose among three; a replayed reply changes nothing.
  A pick carries the confirmation to show unchanged (`Resolution.message`, from
  `confirmation(row)`): the model, its server and the estimated price of the whole work.
- Cancel (`cancel_choices`) or revise (a new `offer_choices`) without spending.
- Append the pick to the `decision_log` with `provider_selection_entry` (`category:
  "provider_selection"`); a revision keeps the same category and subject and lists the earlier
  choice as replaced. The pick is separate from the proposal, budget, `paid_mcp`,
  `external_asset_transfer` and sample-to-batch approvals, and FilmCraft still owns composition and
  export.
- When those approvals are valid and the choice is current, proceed with the chosen model without
  asking the user to choose again. `plan_routes` with `bound_requirement(row)` keeps the chosen
  route for jobs that run together; its automatic first choice never overrides option 2 or 3.
- Before a sample, a batch or an authorized retry, gather a fresh quote and verdict and send nothing
  until `selection_blockers(state, list_id, scope=..., jobs=..., offer=..., verdict=..., quote=...,
  now=..., approvals=...)` is empty. It refuses a swapped or invented route (every material field
  `route_changes` compares), a changed price or setting (show the difference and get fresh
  approval), a stale quote, a quote stating no expiry that was not read again since the list was
  shown and since the last submission, a scope already submitted, missing approvals and
  unreconciled jobs. Record each submission with `record_choice_submission(...,
  quote_checked_at=...)`, then keep the reservation, job recording, polling and reconciliation of step 6. If eligibility
  fails, stop and explain; never substitute silently.

The worked example is synthetic: its models, quotes and review are offline test fixtures, not
measurements. The brief is a 15-second vertical
perfume ad, three 5-second shots at 1080p without audio, opening on a slow orbit; seven models faced
the same 100 product shots and the brief needs 80 passes. A $0.60 model with 79 passes falls short,
a $1.65 model with 90 and a $2.00 model with 94 are beaten on both counts, and a $1.20 model with 85
qualifies but gains less than Orbit v2 (2/65 against 24/65). `render` writes this first reply
(the last three sentences of the notes are the host's Capability Menu lines):

> I recommend **2**. It passed 10 more shots out of 100 than option 1 for $0.30 more. Option 3
> gained another 3 passes for an extra $0.45. All three cover 9:16 at 1080p without audio. The
> first approved shot counts toward the final three.

| Choice | Model · MCP server / tool | Shots passed | Live rate | First shot | Other 2 shots | Video total |
|---|---|---|---:|---:|---:|---:|
| 1 · Lowest cost | Swift v1 · A / render | 82/100 | $0.07/s | $0.35 | $0.70 | **$1.05** |
| **2 · Balanced · Recommended** | Orbit v2 · A / render | 92/100 | $0.09/s | $0.45 | $0.90 | **$1.35** |
| 3 · Best measured quality | Glass v3 · B / create | 95/100 | $0.12/s | $0.60 | $1.20 | **$1.80** |

> The 10 December 2026 Product Orbit v1 review (`https://reviews.example.test/product-orbit-v1`)
> measured bottle shape, camera movement and flicker on the same 100 shots. These results describe
> past tests. I checked A and B's pricing tools at 14:05 UTC. All three fit your budget and
> available credits. These estimates cover video generation only. The selected server would
> receive the shot prompts. FilmCraft is ready for export. Hosted video is available on two
> servers. No local video model is ready.
>
> Which model should I use? Reply **1**, **2** or **3**, or ask to change the settings. Choosing a
> model doesn't authorize charges or uploads.

The user replies "Use 2 to generate.", and `accept_reply` returns the confirmation the host
shows:

> You chose Orbit v2 on A at an estimated $1.35 for all three shots. I'll carry that choice into
> the production plan.

The host then continues through the pipeline's approvals.
