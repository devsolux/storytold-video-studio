"""Render-runtime governance: the artifact schemas (render_runtime is always
'native'), the post-render self-review in src/storytold_video/review/final_review.py (runtime swap and
transcript checks), decision-log governance, slideshow risk and the discovery
summary's cp1252 safety.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from storytold_video.paths import SCHEMAS_DIR
from storytold_video.tools.video.video_compose import VideoCompose


def test_animation_proposal_director_has_no_hardcoded_costs_or_keys():
    """Regression: multiple audit rounds found hardcoded per-unit dollar costs
    and specific API key names in the animation proposal-director. Uses a
    regex to catch the ENTIRE class of drift, not just specific strings. Covers
    the whole file, not just Step 3 — dry-run round 3 found hardcoded values
    surviving in the decision matrix and Common Pitfalls after Step 3 was
    cleaned."""
    import re

    body = (
        Path(__file__).resolve().parent.parent.parent
        / "skills"
        / "pipelines"
        / "animation"
        / "proposal-director.md"
    ).read_text(encoding="utf-8")

    # Only flag NON-ZERO dollar figures. `$0` and `$0.00` labeling something
    # as free is fine (local tools don't drift in cost), but any real price
    # ($0.05, $3-15, etc.) is drift-prone and must come from estimate_cost.
    dollar_pattern = re.compile(
        r"\$(?!0(?!\.?\d*[1-9]))"  # dollar sign
        r"\d+(?:[.,]\d+)?"  # integer or decimal part
        r"(?:\s*-\s*\$?\d+(?:[.,]\d+)?)?"  # optional range tail
    )
    env_var_pattern = re.compile(r"\b[A-Z][A-Z0-9_]*(?:_API_KEY|_API_TOKEN|_KEY|_TOKEN)\b")
    # Lines in anti-pattern bullets or registry-pointer bullets are allowed
    # to mention banned shapes as counter-examples.
    anti_pattern_markers = [
        "do not hardcode",
        "do not fill in",
        "don't type them from memory",
        "drift between releases",
        "governance regression",
        "if you find yourself typing",
        "read each missing tool",
        "do not fill in a dollar figure",
    ]

    violations: list[tuple[int, str]] = []
    for lineno, line in enumerate(body.splitlines(), start=1):
        if not (dollar_pattern.search(line) or env_var_pattern.search(line)):
            continue
        if any(marker in line.lower() for marker in anti_pattern_markers):
            continue
        if line.strip() in ("```", "```python", "```bash"):
            continue
        violations.append((lineno, line.strip()[:140]))

    if violations:
        formatted = "\n".join(f"  line {n}: {text}" for n, text in violations)
        raise AssertionError(
            f"Hardcoded cost figures or env var names in "
            f"animation/proposal-director.md. Director skills must pull these "
            f"from the registry (estimate_cost / install_instructions) because "
            f"provider pricing drifts between releases. Violations:\n{formatted}"
        )
    assert "discovery_summary" in body or "estimate_cost" in body, (
        "Animation proposal-director must reference discovery_summary() "
        "or estimate_cost so agents know where live pricing comes from."
    )


def test_discovery_summary_is_cp1252_safe(monkeypatch, tmp_path):
    """Regression: on Windows cp1252 stdout, printing any string with an
    em-dash crashes with UnicodeEncodeError (or renders as `?` / mojibake).
    discovery_summary() post-processes its output via
    _scrub_unicode_dashes so preflight pasting works on every shell.
    This protects preflight even if a future tool author writes em-dashes
    into install_instructions."""
    import json

    from storytold_video.tools.tool_registry import _scrub_unicode_dashes, registry

    # Direct unit test of the helper.
    dirty = "one \u2014 two \u2013 three \u2018quoted\u2019"
    clean = _scrub_unicode_dashes(dirty)
    assert "\u2014" not in clean
    assert "\u2013" not in clean
    assert "--" in clean

    # And the summary itself is scrubbed. HOME points at an empty folder so the
    # passive native discovery never reads the developer's real host configs.
    monkeypatch.setenv("HOME", str(tmp_path))
    registry.discover()
    summary_json = json.dumps(registry.discovery_summary())
    assert "\u2014" not in summary_json, (
        "em-dash leaked into discovery_summary — Windows cp1252 users "
        "will see mojibake in preflight."
    )
    assert "\u2013" not in summary_json, "en-dash leaked"
    # Nested structures must also be scrubbed.
    nested = _scrub_unicode_dashes({"a": ["x \u2014 y", {"b": "c \u2014 d"}]})
    assert "\u2014" not in json.dumps(nested)


def test_agent_guide_references_discovery_summary():
    """Regression: docs/AGENT_GUIDE.md must route agents to discovery_summary
    instead of dumping support_envelope raw. If this gets reverted a fresh-
    session agent will paste the firehose into chat."""

    root = Path(__file__).resolve().parent.parent.parent
    guide = (root / "docs/AGENT_GUIDE.md").read_text(encoding="utf-8")
    assert "discovery_summary" in guide, (
        "docs/AGENT_GUIDE.md must reference discovery_summary() as the primary "
        "preflight helper — without this, agents fall back to the firehose."
    )


def test_schemas_require_render_runtime_at_the_approval_boundary():
    """Proposal runtime is required after approval, but not while awaiting it."""
    import json

    from jsonschema import ValidationError

    from storytold_video.schemas.artifacts import validate_artifact
    from tests.contracts.test_phase0_contracts import sample_artifact

    ed = json.loads(
        (SCHEMAS_DIR / "artifacts" / "edit_decisions.schema.json").read_text(encoding="utf-8")
    )
    assert "render_runtime" in ed["required"], (
        "edit_decisions.schema.json must require render_runtime — missing means "
        "governance bypass (silent runtime swap)."
    )

    pp = json.loads(
        (SCHEMAS_DIR / "artifacts" / "proposal_packet.schema.json").read_text(encoding="utf-8")
    )
    pp_prod = pp["properties"]["production_plan"]
    assert "render_runtime" not in pp_prod["required"], (
        "proposal_packet.production_plan must defer render_runtime until "
        "the user approves the proposal."
    )

    pending = sample_artifact("proposal_packet")
    pending["approval"] = {"status": "pending"}
    pending["production_plan"].pop("render_runtime")
    validate_artifact("proposal_packet", pending)

    for approval_status in ("approved", "approved_with_changes"):
        approved = sample_artifact("proposal_packet")
        approved["approval"]["status"] = approval_status
        approved["production_plan"].pop("render_runtime")
        with pytest.raises(ValidationError, match="render_runtime"):
            validate_artifact("proposal_packet", approved)


def test_runtime_swap_detected_flips_when_proposal_packet_disagrees(tmp_path):
    """Regression: runtime_swap_detected was previously dead code because the
    check read a metadata field no one writes. The fix accepts
    `proposal_packet` directly so the signal actually fires."""
    # Build a minimal real MP4 so final_review can probe it.
    import subprocess

    mp4 = tmp_path / "tiny.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=#000000:s=320x240:d=2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )

    edit_decisions = {
        "version": "1.0",
        # hand-edited after approval: disagrees with what the proposal locked
        "render_runtime": "unreviewed-runtime",
        "renderer_family": "animation-first",
        "cuts": [{"id": "c1", "source": "x", "in_seconds": 0, "out_seconds": 2}],
    }
    proposal_packet = {"production_plan": {"render_runtime": "native"}}

    review = VideoCompose()._run_final_review(mp4, edit_decisions, proposal_packet)
    pp = review["checks"]["promise_preservation"]
    assert pp.get("runtime_swap_detected") is True
    assert "runtime_swap_check" in pp
    assert "detected" in pp["runtime_swap_check"]
    # And the human-readable issues list mentions the swap.
    assert any("render_runtime changed" in i for i in pp.get("issues", []))


def test_runtime_swap_detected_stays_false_when_proposal_matches(tmp_path):
    import subprocess

    mp4 = tmp_path / "tiny.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=#000000:s=320x240:d=2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )
    edit_decisions = {
        "version": "1.0",
        "render_runtime": "native",
        "cuts": [{"id": "c1", "source": "x", "in_seconds": 0, "out_seconds": 2}],
    }
    proposal_packet = {"production_plan": {"render_runtime": "native"}}
    review = VideoCompose()._run_final_review(mp4, edit_decisions, proposal_packet)
    pp = review["checks"]["promise_preservation"]
    assert pp.get("runtime_swap_detected", False) is False
    assert "ok" in pp["runtime_swap_check"]
    assert pp["render_runtime_used"] == "native"


def _valid_runtime_decision(options: list[dict]) -> dict:
    """Build a minimal schema-valid decision_log entry with given options."""
    return {
        "decision_id": "d-runtime-1",
        "stage": "proposal",
        "category": "render_runtime_selection",
        "subject": "composition runtime",
        "options_considered": options,
        "selected": options[0]["option_id"],
        "reason": "fit-for-brief",
    }


def test_decision_log_accepts_render_runtime_selection_with_both_options():
    """Schema-level: a render_runtime_selection decision lists every option
    that was weighed, not just the winner. This is the contract the reviewer
    enforces."""
    import json

    try:
        import jsonschema
    except ImportError:  # pragma: no cover
        pytest.skip("jsonschema not installed")

    schema = json.loads(
        (SCHEMAS_DIR / "artifacts" / "decision_log.schema.json").read_text(encoding="utf-8")
    )

    log = {
        "version": "1.0",
        "project_id": "p-test",
        "decisions": [
            _valid_runtime_decision(
                [
                    {
                        "option_id": "native",
                        "label": "Native (FilmCraft timeline and export)",
                        "score": 1.0,
                        "reason": "the only executable runtime; edit stays editable in FilmCraft",
                    },
                    {
                        "option_id": "plates_only",
                        "label": "Deliver rendered plates without a timeline",
                        "score": 0.2,
                        "reason": "no editable timeline; the user would assemble the cut by hand",
                    },
                ]
            )
        ],
    }
    # No raise = valid.
    jsonschema.validate(log, schema)


def test_transcript_comparison_catches_literal_punctuation_leak(tmp_path):
    """Regression: Chirp3-HD (and some other TTS engines) read literal `...`
    as the word 'dot' in audio output. This failure is invisible to
    volume-based audio spotchecks but ships audio that literally says
    'dot dot dot' twelve times. The transcript_comparison check catches
    this automatically before the video is marked pass."""
    import json

    # Real-world example: user's script had `...` everywhere for dramatic
    # pause, Chirp read them all as "dot", transcript contains "dot dot dot"
    # phrases the script never had.
    script_text = (
        "A computer just did in five minutes what would take every machine on Earth, "
        "running since the Big Bang, ten septillion years to finish. "
        "We may have gotten help from parallel universes."
    )
    transcript_data = {
        "word_timestamps": [
            {"word": "A", "start": 0.0, "end": 0.1},
            {"word": "computer", "start": 0.1, "end": 0.5},
            {"word": "just", "start": 0.5, "end": 0.7},
            {"word": "did", "start": 0.7, "end": 0.9},
            {"word": "in", "start": 0.9, "end": 1.0},
            {"word": "five", "start": 1.0, "end": 1.3},
            {"word": "minutes", "start": 1.3, "end": 1.7},
            {"word": "dot", "start": 1.7, "end": 1.9},  # leak!
            {"word": "dot", "start": 1.9, "end": 2.1},  # leak!
            {"word": "dot", "start": 2.1, "end": 2.3},  # leak!
            {"word": "what", "start": 2.5, "end": 2.8},
            {"word": "would", "start": 2.8, "end": 3.0},
            {"word": "take", "start": 3.0, "end": 3.3},
            {"word": "every", "start": 3.3, "end": 3.6},
            {"word": "machine", "start": 3.6, "end": 4.0},
            {"word": "on", "start": 4.0, "end": 4.2},
            {"word": "Earth", "start": 4.2, "end": 4.6},
            {"word": "running", "start": 4.7, "end": 5.1},
            {"word": "since", "start": 5.1, "end": 5.4},
            {"word": "the", "start": 5.4, "end": 5.5},
            {"word": "Big", "start": 5.5, "end": 5.8},
            {"word": "Bang", "start": 5.8, "end": 6.2},
            {"word": "ten", "start": 6.2, "end": 6.5},
            {"word": "septillion", "start": 6.5, "end": 7.3},
            {"word": "years", "start": 7.3, "end": 7.7},
            {"word": "to", "start": 7.7, "end": 7.9},
            {"word": "finish", "start": 7.9, "end": 8.3},
            {"word": "dot", "start": 8.3, "end": 8.5},  # another leak
            {"word": "We", "start": 9.0, "end": 9.2},
            {"word": "may", "start": 9.2, "end": 9.4},
            {"word": "have", "start": 9.4, "end": 9.6},
            {"word": "gotten", "start": 9.6, "end": 9.9},
            {"word": "help", "start": 9.9, "end": 10.3},
            {"word": "from", "start": 10.3, "end": 10.5},
            {"word": "parallel", "start": 10.5, "end": 11.0},
            {"word": "universes", "start": 11.0, "end": 11.7},
        ]
    }
    transcript_path = tmp_path / "transcript.json"
    transcript_path.write_text(json.dumps(transcript_data), encoding="utf-8")

    result = VideoCompose._compare_transcript_to_script(transcript_path, script_text)

    # Must catch the punctuation leak
    assert result["spurious_punctuation_words"], (
        "transcript_comparison failed to detect the 'dot' leak from literal ... punctuation."
    )
    leak_counts = {entry["word"]: entry["count"] for entry in result["spurious_punctuation_words"]}
    assert leak_counts.get("dot") == 4, f"Expected 4 'dot' leaks, got {leak_counts}"

    # Must produce a CRITICAL-severity issue message
    issue_text = " ".join(result["issues"]).lower()
    assert "tts punctuation leak" in issue_text
    assert "not in the script" in issue_text

    # Must NOT mark the transcript as matching
    assert result["transcript_matches_script"] is False


def test_transcript_comparison_passes_clean_audio(tmp_path):
    """Clean audio with no punctuation leaks must NOT trigger a false
    positive."""
    import json

    script_text = "The quick brown fox jumps over the lazy dog."
    transcript_data = {
        "word_timestamps": [
            {"word": "The", "start": 0.0, "end": 0.1},
            {"word": "quick", "start": 0.1, "end": 0.4},
            {"word": "brown", "start": 0.4, "end": 0.7},
            {"word": "fox", "start": 0.7, "end": 1.0},
            {"word": "jumps", "start": 1.0, "end": 1.3},
            {"word": "over", "start": 1.3, "end": 1.6},
            {"word": "the", "start": 1.6, "end": 1.7},
            {"word": "lazy", "start": 1.7, "end": 2.0},
            {"word": "dog", "start": 2.0, "end": 2.3},
        ]
    }
    transcript_path = tmp_path / "transcript.json"
    transcript_path.write_text(json.dumps(transcript_data), encoding="utf-8")

    result = VideoCompose._compare_transcript_to_script(transcript_path, script_text)
    assert result["spurious_punctuation_words"] == []
    assert result["transcript_matches_script"] is True
    assert result["word_accuracy"] >= 0.9
    # issues may still have informational content but no CRITICAL TTS leak
    assert not any("tts punctuation leak" in i.lower() for i in result["issues"])


def test_transcript_comparison_graceful_when_inputs_missing(tmp_path):
    """When transcript or script is unavailable, the check should NOT
    crash — it should record the skip in issues so the silence is visible."""
    # No transcript
    result = VideoCompose._compare_transcript_to_script(None, "some script text")
    assert any("not provided" in i for i in result["issues"])

    # No script
    dummy = tmp_path / "t.json"
    dummy.write_text('{"word_timestamps": []}', encoding="utf-8")
    result = VideoCompose._compare_transcript_to_script(dummy, "")
    assert any("not provided" in i for i in result["issues"])

    # Transcript file missing
    result = VideoCompose._compare_transcript_to_script(tmp_path / "nonexistent.json", "script")
    assert any("not provided" in i for i in result["issues"])


def test_run_final_review_includes_transcript_comparison_section(tmp_path):
    """Regression: the `transcript_comparison` section must ALWAYS appear in
    the final_review output — even when the caller doesn't provide a
    transcript. A missing section = silent governance failure."""
    import subprocess

    # Build a minimal MP4 so _run_final_review can probe it.
    mp4 = tmp_path / "out.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=#000000:s=320x240:d=2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )

    review = VideoCompose()._run_final_review(
        mp4,
        edit_decisions={
            "version": "1.0",
            "renderer_family": "animation-first",
            "render_runtime": "native",
            "cuts": [{"id": "c1", "source": "x", "in_seconds": 0, "out_seconds": 2}],
        },
    )
    assert "transcript_comparison" in review["checks"], (
        "final_review must always include a transcript_comparison section. "
        "When the caller doesn't provide a transcript, the section should "
        "still appear with a 'skipped' issue entry — not be omitted."
    )
    tc = review["checks"]["transcript_comparison"]
    assert any("not provided" in i for i in tc["issues"])


def test_proposal_packet_schema_accepts_render_runtime():
    schema_path = SCHEMAS_DIR / "artifacts" / "proposal_packet.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    props = schema["properties"]["production_plan"]["properties"]
    assert "render_runtime" in props
    assert "renderer_family" in props
    assert props["render_runtime"]["enum"] == ["native"]


def test_schemas_accept_voice_performance_contract():
    script_schema = json.loads(
        (SCHEMAS_DIR / "artifacts" / "script.schema.json").read_text(encoding="utf-8")
    )
    assert "voice_performance" in script_schema["properties"]
    section_props = script_schema["properties"]["sections"]["items"]["properties"]
    assert "delivery_cues" in section_props
    assert "provider_text" in section_props["delivery_cues"]["properties"]

    proposal_schema = json.loads(
        (SCHEMAS_DIR / "artifacts" / "proposal_packet.schema.json").read_text(encoding="utf-8")
    )
    voice_selection = proposal_schema["properties"]["production_plan"]["properties"][
        "voice_selection"
    ]["properties"]
    assert "delivery_style" in voice_selection
    assert "pacing_policy" in voice_selection
    assert "sample_approval_required" in voice_selection

    asset_schema = json.loads(
        (SCHEMAS_DIR / "artifacts" / "asset_manifest.schema.json").read_text(encoding="utf-8")
    )
    asset_props = asset_schema["properties"]["assets"]["items"]["properties"]
    assert "voice_performance" in asset_props
    assert "provider_settings" in asset_props["voice_performance"]["properties"]


def test_edit_decisions_schema_accepts_render_runtime():
    schema_path = SCHEMAS_DIR / "artifacts" / "edit_decisions.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    assert "render_runtime" in schema["properties"]
    assert schema["properties"]["render_runtime"]["enum"] == ["native"]


def test_final_review_tracks_runtime_and_swap():
    schema_path = SCHEMAS_DIR / "artifacts" / "final_review.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    pp = schema["properties"]["checks"]["properties"]["promise_preservation"]["properties"]
    assert "render_runtime_used" in pp
    assert "runtime_swap_detected" in pp
    assert pp["render_runtime_used"]["enum"] == ["native"]


def test_decision_log_has_render_runtime_category():
    schema_path = SCHEMAS_DIR / "artifacts" / "decision_log.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    category_enum = schema["properties"]["decisions"]["items"]["properties"]["category"]["enum"]
    assert "render_runtime_selection" in category_enum


def test_slideshow_risk_accepts_render_runtime():
    from storytold_video.review.slideshow_risk import score_slideshow_risk

    scenes = [
        {
            "type": "image",
            "description": "Opening shot of city",
            "shot_language": {"shot_size": "wide"},
            "shot_intent": "establish",
        },
        {
            "type": "text_card",
            "description": "Title overlay",
            "shot_language": {"shot_size": "medium"},
            "shot_intent": "announce",
        },
    ]
    out = score_slideshow_risk(scenes, render_runtime="native")
    assert out["render_runtime"] == "native"
    assert out["verdict"] in {"strong", "acceptable", "revise", "fail"}


def test_final_review_finds_a_project_relative_caption_source(tmp_path):
    """subtitles.source is written relative to the project (assets/subtitles.srt), as the
    planner resolves it; the burn-in check must find it there, not only in the cwd."""
    import subprocess

    mp4 = tmp_path / "renders" / "final.mp4"
    mp4.parent.mkdir()
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "subtitles.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nHallo\n")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=#000000:s=320x240:d=2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )
    edit_decisions = {
        "version": "1.0",
        "renderer_family": "explainer-teacher",
        "render_runtime": "native",
        "cuts": [{"id": "c1", "source": "x", "in_seconds": 0, "out_seconds": 2}],
        "subtitles": {"enabled": True, "source": "assets/subtitles.srt", "style": "burn"},
    }
    review = VideoCompose()._run_final_review(mp4, edit_decisions, project_dir=tmp_path)
    check = review["checks"]["subtitle_check"]
    assert check["subtitles_present"] is True and check["issues"] == []


def test_final_review_flags_a_motion_led_promise_cut_mostly_from_stills(tmp_path):
    """Regression: the silent-downgrade check read delivery_promise["type"], a field no
    promise has (the field is promise_type), so it never fired."""
    import subprocess

    mp4 = tmp_path / "final.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=#000000:s=320x240:d=2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )

    def review(sources):
        edit_decisions = {
            "version": "1.0",
            "renderer_family": "explainer-teacher",
            "render_runtime": "native",
            "cuts": [
                {"id": f"c{i}", "source": s, "in_seconds": 0, "out_seconds": 1}
                for i, s in enumerate(sources)
            ],
            "metadata": {
                "delivery_promise": {"promise_type": "motion_led", "motion_required": True}
            },
        }
        return VideoCompose()._run_final_review(mp4, edit_decisions)["checks"][
            "promise_preservation"
        ]

    stills = review(["a.png", "b.png", "c.png", "d.mp4"])
    assert stills["motion_ratio_actual"] == 0.25
    assert stills["silent_downgrade_detected"] is True
    assert any("silent downgrade" in i for i in stills["issues"])

    motion = review(["a.mp4", "b.mp4", "c.mp4", "d.png"])
    assert motion["silent_downgrade_detected"] is False
