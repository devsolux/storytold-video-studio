"""Remake schemas are additive: earlier briefs, proposals and reviews stay valid."""

from __future__ import annotations

import copy

import jsonschema
import pytest

from storytold_video.pipeline_loader import (
    load_pipeline_readonly,
    pipeline_supports_reference_input,
    pipeline_supports_remake,
)
from storytold_video.schemas.artifacts import ARTIFACT_NAMES, validate_artifact
from tests.contracts.test_phase0_contracts import sample_artifact
from tests.remake.conftest import brief, full_plan, observations, proposal_plan


def test_remake_plan_is_a_registered_artifact():
    assert "remake_plan" in ARTIFACT_NAMES
    validate_artifact("remake_plan", proposal_plan())
    validate_artifact("remake_plan", full_plan())


def test_a_brief_without_observations_stays_valid():
    validate_artifact("video_analysis_brief", sample_artifact("video_analysis_brief"))
    historic = sample_artifact("video_analysis_brief")
    historic["structure_analysis"]["scenes"][0].update(motion_type="unknown", flow_variance=-1)
    historic["structure_analysis"]["scenes"][1].update(motion_type="motion_clip", flow_variance=2.4)
    historic["style_profile"] = {
        "audio_energy_profile": {"recommended_offset": 0.5, "has_energy_data": True}
    }
    historic["_analysis_meta"] = {
        "depth": "standard",
        "steps_completed": ["metadata"],
        "steps_failed": [],
    }
    validate_artifact("video_analysis_brief", historic)


def test_a_brief_with_observations_is_valid():
    validate_artifact("video_analysis_brief", brief())


@pytest.mark.parametrize(
    "mutate",
    [
        lambda o: o["timebase"].pop("fps"),  # verified needs the exact rate
        lambda o: o["timebase"].update(status="unknown"),  # unknown must not carry one
        lambda o: o["timebase"].update(fps="29.97"),  # rates are exact rationals
        lambda o: o["source"].update(sha256="ABC"),
        lambda o: o["events"][0].update(kind="explosion"),
        lambda o: o["events"][0].update(basis="guess"),
        lambda o: o["events"][0]["interval"].update(unit="beat"),
        lambda o: o["audio"][0].update(layer="voice"),
        lambda o: o.pop("unknowns"),
    ],
)
def test_malformed_observations_are_rejected(mutate):
    obs = observations()
    mutate(obs)
    with pytest.raises(jsonschema.ValidationError):
        validate_artifact("video_analysis_brief", brief(obs))


def test_an_unhashed_reference_and_unknown_audio_are_valid_observations():
    obs = observations()
    obs["source"] = {"sha256": None, "url": "https://example.com/v"}
    obs["timebase"] = {"status": "unknown", "method": "none"}
    obs["audio"] = [
        {
            "id": "A1",
            "layer": "unknown",
            "interval": {"start": 0, "end": 3, "unit": "second"},
            "basis": "tool_measurement",
        }
    ]
    validate_artifact("video_analysis_brief", brief(obs))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p["moments"][0].update(intent="copy"),
        lambda p: p["moments"][0].update(source_event_ids=[]),
        lambda p: p.update(moments=[]),
        lambda p: p["inputs"][0].update(role="inspiration"),
        lambda p: p["moments"][0].update(
            bindings=[{"layer": "picture", "cut_id": "C1", "frames": 3}]
        ),
        lambda p: p.update(revision=0),
    ],
)
def test_malformed_remake_plans_are_rejected(mutate):
    plan = full_plan()
    mutate(plan)
    with pytest.raises(jsonschema.ValidationError):
        validate_artifact("remake_plan", plan)


def test_a_proposal_concept_may_carry_its_remake_translation():
    packet = sample_artifact("proposal_packet")
    validate_artifact("proposal_packet", packet)
    option = copy.deepcopy(packet)
    option["concept_options"][0]["remake_translation"] = {
        "carries_over": ["the pause before the reveal", "two quick detail shots"],
        "changes": ["the rotating dial becomes a thumb press"],
        "why": "the press is the bike light's own gesture",
        "capability_gaps": [],
    }
    validate_artifact("proposal_packet", option)
    del option["concept_options"][0]["remake_translation"]["why"]
    with pytest.raises(jsonschema.ValidationError):
        validate_artifact("proposal_packet", option)


def test_only_declared_pipelines_offer_a_remake():
    for name in ("cinematic", "animated-explainer"):
        manifest = load_pipeline_readonly(name)
        assert pipeline_supports_remake(manifest)
        assert manifest["reference_input"]["remake"]["artifact"] == "remake_plan"
    for name in ("talking-head", "documentary", "clip-factory"):
        manifest = load_pipeline_readonly(name)
        assert not pipeline_supports_remake(manifest)
    assert not pipeline_supports_remake({"reference_input": {"remake": {"supported": True}}})
    assert pipeline_supports_reference_input(load_pipeline_readonly("cinematic"))
