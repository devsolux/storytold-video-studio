"""Remake timing: reference time, media trim points and output frames stay apart."""

from __future__ import annotations

import copy
import json
from fractions import Fraction

import pytest

from storytold_video.planning.remake_timing import (
    TimingError,
    build_mapping,
    interval_seconds,
    map_events,
    resolve_binding,
    resolve_moments,
)
from tests.remake.conftest import full_plan, observations, proposal_plan


def _plan_30_to_24():
    plan = full_plan()
    return plan, observations()


def test_the_worked_example_maps_the_beam_onto_frames_120_to_160():
    plan, obs = _plan_30_to_24()
    mapping = build_mapping(plan, obs)
    assert mapping.problems == []
    beam = map_events(mapping, obs, ["E4"])["E4"]
    assert (beam["status"], beam["start"], beam["end"]) == ("ok", 120, 160)
    # Half-open: frames 120 and 159 belong to the beam, frame 160 to the next interval.
    first_detail = map_events(mapping, obs, ["E5"])["E5"]
    assert first_detail["start"] == 160
    assert beam["end"] == first_detail["start"]


def test_the_retained_range_maps_onto_the_whole_target():
    plan, obs = _plan_30_to_24()
    mapping = build_mapping(plan, obs)
    assert mapping.frame(Fraction(150, 30)) == 0
    assert mapping.frame(Fraction(750, 30)) == 360
    assert mapping.frame(Fraction(390, 30)) == 120


def test_mapping_is_reproducible_after_a_round_trip_through_json():
    plan, obs = _plan_30_to_24()
    first = map_events(build_mapping(plan, obs), obs, ["E1", "E2", "E3", "E4", "E5", "E6", "E7"])
    plan2, obs2 = json.loads(json.dumps(plan)), json.loads(json.dumps(obs))
    second = map_events(
        build_mapping(plan2, obs2), obs2, ["E1", "E2", "E3", "E4", "E5", "E6", "E7"]
    )
    assert first == second


def test_fractional_rates_share_each_boundary_without_gap_or_overlap():
    obs = observations()
    obs["timebase"] = {"status": "verified", "fps": "30000/1001"}
    plan = proposal_plan()
    plan["target"]["fps"] = "24000/1001"
    # Back-to-back events of 7 reference frames each, across the whole range.
    obs["events"] = [
        {
            "id": f"X{i}",
            "kind": "other",
            "interval": {"start": 150 + 7 * i, "end": 157 + 7 * i, "unit": "frame"},
            "description": "slice",
            "basis": "agent_observation",
        }
        for i in range(80)
    ]
    mapping = build_mapping(plan, obs)
    rows = map_events(mapping, obs, [e["id"] for e in obs["events"]])
    spans = [rows[f"X{i}"] for i in range(80)]
    for left, right in zip(spans, spans[1:], strict=False):
        assert left["end"] == right["start"]
    # Exact rational arithmetic: 600 reference frames become 360 output frames, so each
    # 7-frame slice is exactly 21/5 output frames; boundaries are rounded, slices are not.
    assert Fraction(spans[1]["exact_start"]) - Fraction(spans[0]["exact_start"]) == Fraction(21, 5)
    assert {s["end"] - s["start"] for s in spans} <= {4, 5}


def test_a_one_frame_event_keeps_one_frame():
    plan, obs = _plan_30_to_24()
    obs["events"].append(
        {
            "id": "E9",
            "kind": "detail",
            "interval": {"start": 390, "end": 391, "unit": "frame"},
            "description": "a glint",
            "basis": "agent_observation",
        }
    )
    row = map_events(build_mapping(plan, obs), obs, ["E9"])["E9"]
    assert (row["status"], row["start"], row["end"]) == ("ok", 120, 121)


def test_an_event_too_short_for_the_output_rate_is_reported_collapsed():
    plan, obs = _plan_30_to_24()
    # Before the anchor 240 reference frames become 120: one frame is half an output frame.
    obs["events"].append(
        {
            "id": "E9",
            "kind": "detail",
            "interval": {"start": 161, "end": 162, "unit": "frame"},
            "description": "a flash",
            "basis": "agent_observation",
        }
    )
    row = map_events(build_mapping(plan, obs), obs, ["E9"])["E9"]
    assert row["status"] == "collapsed"
    assert "no whole frame" in row["notes"][-1]


def test_events_outside_or_across_the_range_are_flagged():
    plan, obs = _plan_30_to_24()
    obs["events"] += [
        {
            "id": "OUT",
            "kind": "other",
            "interval": {"start": 0, "end": 100, "unit": "frame"},
            "description": "before the range",
            "basis": "agent_observation",
        },
        {
            "id": "EDGE",
            "kind": "other",
            "interval": {"start": 120, "end": 180, "unit": "frame"},
            "description": "across the start",
            "basis": "agent_observation",
        },
    ]
    rows = map_events(build_mapping(plan, obs), obs, ["OUT", "EDGE", "NOPE"])
    assert rows["OUT"]["status"] == "out_of_range"
    assert rows["EDGE"]["status"] == "partial" and rows["EDGE"]["start"] == 0
    assert rows["NOPE"]["status"] == "unknown_event"


@pytest.mark.parametrize(
    "anchor,code",
    [
        (
            {"id": "a", "source": {"value": 100, "unit": "frame"}, "target_frame": 10},
            "anchor_out_of_range",
        ),
        (
            {"id": "a", "source": {"value": 400, "unit": "frame"}, "target_frame": 400},
            "anchor_out_of_range",
        ),
        (
            {"id": "a", "source": {"value": 400, "unit": "frame"}, "target_frame": 100},
            "anchor_reversed",
        ),
        (
            {"id": "zz", "source": {"value": 390, "unit": "frame"}, "target_frame": 130},
            "anchor_duplicate",
        ),
    ],
)
def test_bad_anchors_are_reported_and_skipped(anchor, code):
    plan, obs = _plan_30_to_24()
    plan["anchors"].append(anchor)
    mapping = build_mapping(plan, obs)
    assert [p["code"] for p in mapping.problems] == [code]
    # The good anchor still holds.
    assert map_events(mapping, obs, ["E4"])["E4"]["start"] == 120


def test_an_anchor_that_stops_time_collapses_the_segment():
    plan, obs = _plan_30_to_24()
    plan["anchors"].append(
        {"id": "b", "source": {"value": 420, "unit": "frame"}, "target_frame": 120}
    )
    mapping = build_mapping(plan, obs)
    assert [p["code"] for p in mapping.problems] == ["anchor_collapse"]
    assert map_events(mapping, obs, ["E4"])["E4"]["status"] == "ok"


def test_frames_need_a_verified_timebase():
    obs = observations()
    obs["timebase"] = {"status": "variable", "note": "rates disagree"}
    with pytest.raises(TimingError):
        interval_seconds({"start": 150, "end": 750, "unit": "frame"}, None)
    plan = proposal_plan()
    with pytest.raises(TimingError):
        build_mapping(plan, obs)


def test_variable_rate_media_maps_with_verified_timestamps():
    obs = observations()
    obs["timebase"] = {"status": "variable", "note": "rates disagree"}
    obs["selected_range"] = {"start": 5, "end": 25, "unit": "second"}
    obs["events"] = [
        {
            "id": "E4",
            "kind": "reveal",
            "interval": {"start": 13, "end": 15, "unit": "second"},
            "description": "beam",
            "basis": "agent_observation",
        }
    ]
    plan = proposal_plan()
    plan["reference"]["selected_range"] = {"start": 5, "end": 25, "unit": "second"}
    plan["anchors"] = [{"id": "a", "source": {"value": 13, "unit": "second"}, "target_frame": 120}]
    row = map_events(build_mapping(plan, obs), obs, ["E4"])["E4"]
    assert (row["start"], row["end"]) == (120, 160)


@pytest.mark.parametrize("bad", [{"start": 5, "end": 5}, {"start": 6, "end": 5}])
def test_empty_or_reversed_intervals_are_rejected(bad):
    with pytest.raises(TimingError):
        interval_seconds({**bad, "unit": "second"}, None)


# --------------------------------------------------------------------- binding resolution

TIMELINE = {
    "fps": "24",
    "duration_frames": 120,
    "cuts": [
        {"id": "C1", "kind": "video", "start": 0, "frames": 48, "source_in": "2", "speed": "1"},
        {
            "id": "C2",
            "kind": "video",
            "start": 48,
            "frames": 48,
            "source_in": "0",
            "speed": "2",
            "transition_in": {"kind": "cross_dissolve", "frames": 12, "align": "center"},
        },
        {"id": "C3", "kind": "title", "start": 96, "frames": 24, "source_in": "0", "speed": "1"},
    ],
    "overlays": [
        {"id": "o1", "index": 1, "start": 10, "frames": 30},
        {"id": "o2", "index": 2, "start": 20, "frames": 30},
    ],
    "sfx": [{"id": "s1", "index": 1, "start": 50}],
}


def test_a_media_span_resolves_through_the_trim_point():
    row = resolve_binding(
        {
            "layer": "picture",
            "cut_id": "C1",
            "media_interval": {"start_seconds": 3, "end_seconds": 3.5},
        },
        TIMELINE,
    )
    assert (row["status"], row["start"], row["end"]) == ("ok", 24, 36)


def test_playback_speed_and_a_centred_transition_are_respected():
    row = resolve_binding(
        {
            "layer": "picture",
            "cut_id": "C2",
            "media_interval": {"start_seconds": 0, "end_seconds": 1},
        },
        TIMELINE,
    )
    # Twice as fast: one media second is 12 output frames. The dissolve shows it 6 early.
    assert (row["start"], row["end"], row["visible_start"]) == (48, 60, 42)
    whole = resolve_binding({"layer": "picture", "cut_id": "C1"}, TIMELINE)
    assert (whole["end"], whole["visible_end"]) == (48, 54)


def test_trimmed_away_partial_and_dangling_bindings_are_reported():
    gone = resolve_binding(
        {
            "layer": "picture",
            "cut_id": "C1",
            "media_interval": {"start_seconds": 0, "end_seconds": 1},
        },
        TIMELINE,
    )
    assert gone["status"] == "trimmed_away"
    part = resolve_binding(
        {
            "layer": "picture",
            "cut_id": "C1",
            "media_interval": {"start_seconds": 1, "end_seconds": 3},
        },
        TIMELINE,
    )
    assert (part["status"], part["start"], part["end"]) == ("partial", 0, 24)
    assert resolve_binding({"layer": "picture", "cut_id": "C9"}, TIMELINE)["status"] == "dangling"
    title = resolve_binding(
        {
            "layer": "title",
            "cut_id": "C3",
            "media_interval": {"start_seconds": 0, "end_seconds": 1},
        },
        TIMELINE,
    )
    assert title["status"] == "invalid"


def test_overlapping_overlays_and_sound_onsets_resolve_independently():
    plan = {
        "moments": [
            {"id": "A", "bindings": [{"layer": "overlay", "overlay": 1}]},
            {
                "id": "B",
                "bindings": [{"layer": "overlay", "overlay": 2}, {"layer": "audio", "sfx": 1}],
            },
        ]
    }
    resolved = resolve_moments(plan, TIMELINE)
    assert resolved["A"]["span"]["start"] == 10 and resolved["A"]["span"]["end"] == 40
    assert resolved["B"]["span"] == {"start": 20, "end": 51, "visible_start": 20, "visible_end": 51}
    onset = resolved["B"]["spans"][1]
    assert onset["notes"] == ["sound length unknown: onset only (give media_interval)"]


def test_shared_media_boundaries_round_once():
    timeline = copy.deepcopy(TIMELINE)
    timeline["cuts"][0]["source_in"] = "0"
    plan = {
        "moments": [
            {
                "id": "A",
                "bindings": [
                    {
                        "layer": "picture",
                        "cut_id": "C1",
                        "media_interval": {"start_seconds": 0, "end_seconds": 0.6875},
                    }
                ],
            },
            {
                "id": "B",
                "bindings": [
                    {
                        "layer": "picture",
                        "cut_id": "C1",
                        "media_interval": {"start_seconds": 0.6875, "end_seconds": 2},
                    }
                ],
            },
        ]
    }
    resolved = resolve_moments(plan, timeline)
    assert resolved["A"]["span"]["end"] == resolved["B"]["span"]["start"]


def test_one_moment_across_cuts_spans_the_join():
    plan = {
        "moments": [
            {
                "id": "A",
                "bindings": [
                    {
                        "layer": "picture",
                        "cut_id": "C1",
                        "media_interval": {"start_seconds": 3, "end_seconds": 4},
                    },
                    {
                        "layer": "picture",
                        "cut_id": "C2",
                        "media_interval": {"start_seconds": 0, "end_seconds": 1},
                    },
                ],
            }
        ]
    }
    span = resolve_moments(plan, TIMELINE)["A"]["span"]
    # C1 shows it to its end at 48 (visible to 54 under the dissolve); C2 from 48 (visible 42).
    assert span == {"start": 24, "end": 60, "visible_start": 24, "visible_end": 60}
