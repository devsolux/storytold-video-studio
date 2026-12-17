# Capability Extension Protocol

## When to Use

When you encounter a production need that no existing tool covers. The agent can extend the system — but with guardrails. This replaces the blanket "do NOT write ad-hoc Python scripts" rule with a structured protocol.

## Assessment First

Before writing anything, classify the gap:

| Gap Type | Example | Action |
|----------|---------|--------|
| **One-off transform** | Custom image crop, color adjustment on a still | First a native app (PhotoCraft, LightCraft, VectorCraft); only if none fits, a project-scoped Python script that writes a new file |
| **Recurring visual need** | New illustration style, custom chart type | Generate a custom playbook, or a project-local native template (a VectorCraft artboard, an EffectCraft composition) reused within this project |
| **Missing remote capability** | User wants a model or service that no connected server offers | Ask the user to connect an MCP server that provides the capability to their host; record it in the capability inventory. Never write a remote service wrapper and never ask for credentials |
| **Missing local capability** | A local, deterministic processing step no tool covers | Create a minimal local tool wrapper (rules below) |
| **Missing knowledge** | Agent doesn't know how to prompt a specific model | Use web search to learn, then document as a Layer 3 skill |

Composition is never a gap to fill with a script: cutting, concatenating, overlaying, burning captions, mixing and encoding the deliverable belong to FilmCraft (and SoundCraft for a bounced mix). FFmpeg may only inspect media (`skills/core/ffmpeg.md`).

## Rules for Ad-Hoc Scripts

Scripts are allowed ONLY when:
1. No existing tool covers the need (verified against registry via preflight)
2. The script is idempotent (safe to re-run)
3. The script produces a file artifact in the project workspace
4. The script is logged in the decision log: `category: "capability_extension"`
5. The user is informed: "I wrote a custom script for X because no existing tool handles Y"
6. The script does NOT call external services (remote generation goes only through admitted host MCP servers)
7. The script does NOT produce or modify the deliverable timeline or export

Scripts go in: `projects/<project-name>/scripts/`

### Script Template

```python
"""<One-line description of what this script does>

Created by capability extension protocol because: <reason no existing tool covers this>
Decision log entry: <decision_id>
"""
import sys
from pathlib import Path

def main(input_path: str, output_path: str) -> None:
    # Idempotent: check if output already exists
    out = Path(output_path)
    if out.exists():
        print(f"Output already exists: {out}")
        return

    # ... transformation logic ...

    print(f"Created: {out}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
```

## Rules for Custom Playbooks

When the existing playbooks don't match the brief:
1. Use `src/storytold_video/playbooks/playbook_generator.py` to create a new playbook
2. Base it on the closest existing playbook if possible
3. Validate against `src/storytold_video/schemas/styles/playbook.schema.json`
4. Save to `styles/custom/<project-name>.yaml`
5. Log as decision: `category: "playbook_selection"`, `subject: "custom playbook created"`

## Rules for New Skills (Technique Learning)

When the agent discovers technique knowledge during web research:
1. Document it as a project-scoped skill: `projects/<project-name>/skills/<name>.md`
2. Follow the Layer 3 skill format:
   - Provider name and version
   - Provider-specific prompting patterns
   - Optimal parameters for this use case
   - Quality tips and known failure modes
   - Source URLs for the information
3. Reference it in the decision log
4. Suggest promoting to `.agents/skills/` if it's generally useful

## Rules for Tool Wrappers

When a user needs a local capability that isn't in the registry (local inference, deterministic analysis or file preparation):
1. The agent can create a minimal `BaseTool` subclass
2. Save to `projects/<project-name>/tools/<name>.py`
3. It MUST inherit from `BaseTool` and implement the full contract (input_schema, execute, capabilities, etc.)
4. It MUST be registered before use
5. Log as decision: `category: "capability_extension"`
6. It runs locally: no network calls, no credentials, no environment-variable setup. Model weights it would fetch need a `model_download` approval at Execute
7. Remote services are not wrapped: they are reached only through MCP servers the user connected and the policies admit

## What Is Still Forbidden

- Bypassing the pipeline (all production still goes through stages)
- Calling external services directly, or asking the user for credentials or key setup
- Writing scripts or tools that compose, mix or encode the deliverable outside FilmCraft/SoundCraft
- Modifying existing tools in `src/storytold_video/tools/` (create wrappers, don't modify originals)
- Skipping the decision log
- Writing scripts that have side effects beyond their output file (no sending emails, no pushing to remote, no deleting files outside project workspace)

## Decision Log Entry Format

Every extension must be logged:

```json
{
  "decision_id": "ext-001",
  "stage": "<current stage>",
  "category": "capability_extension",
  "subject": "Created custom <script|playbook|skill|tool> for <purpose>",
  "options_considered": [
    {"option_id": "existing-tool", "label": "<closest existing tool>", "rejected_because": "<why it doesn't work>"},
    {"option_id": "extension", "label": "<what was created>", "reason": "<why this approach>"}
  ],
  "selected": "extension",
  "reason": "<concise justification>",
  "user_visible": true,
  "confidence": 0.8
}
```
