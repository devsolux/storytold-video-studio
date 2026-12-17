"""Direct native ArtCraft integration, adopted from the reviewed Storytold source.

Modules:
    catalog       adopted catalog + launch/version rules (ported from storytold_tools/catalog.py)
    registration  passive host-registration reading (ported from storytold_tools/doctor.py)
    inventory     host-reported live MCP inventory (the host owns every MCP connection)
    hosted_routing  host guidance for hosted MCP routes: eligibility labels and priority order
    eligibility   per-app routing decision with separate observations and blockers
    workspace     staging into native roots with receipts (ported from storytold_tools/workspace.py)
    timeline      exact rational frame/tick arithmetic
    filmcraft     deterministic FilmCraft composition plans and export verification gates
    runtime_policy  native is the only render_runtime new work may write

Python never invokes a native MCP tool: the AI host does, through its own direct
connection. Python plans deterministically, revalidates, and verifies results.
"""
