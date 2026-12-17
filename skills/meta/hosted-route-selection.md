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
  eligible, equivalent offers with comparable fresh quotes; the default order breaks ties.
- Recalculate the whole plan after each selection (`plan_routes` does this), so several jobs
  cannot claim the same remaining credits.

### 5. Recommend

Per production need, present a short recommendation:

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
