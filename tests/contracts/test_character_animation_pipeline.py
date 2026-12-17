"""Contract tests for the local character-animation pipeline."""

from storytold_video.native.filmcraft import build_plan
from storytold_video.pipeline_loader import get_required_tools, get_stage_order, load_pipeline
from storytold_video.schemas.artifacts import ARTIFACT_NAMES, validate_artifact
from storytold_video.tools.character.character_animation import (
    ActionTimelineCompiler,
    CharacterAnimationReviewer,
    CharacterSpecGenerator,
    PoseLibraryBuilder,
    SvgRigBuilder,
)
from storytold_video.tools.tool_registry import registry
from storytold_video.tools.video.video_compose import VideoCompose

PLANNING_TOOLS = {
    "character_spec_generator",
    "svg_rig_builder",
    "pose_library_builder",
    "action_timeline_compiler",
    "character_animation_reviewer",
}


def test_character_animation_manifest_contract():
    manifest = load_pipeline("character-animation")

    assert manifest["name"] == "character-animation"
    assert get_stage_order(manifest) == [
        "research",
        "proposal",
        "script",
        "character_design",
        "rig_plan",
        "scene_plan",
        "assets",
        "edit",
        "compose",
        "publish",
    ]
    assert PLANNING_TOOLS.issubset(set(get_required_tools(manifest)))


def test_character_artifacts_are_registered():
    assert {
        "character_design",
        "rig_plan",
        "pose_library",
        "action_timeline",
        "character_qa_report",
    }.issubset(set(ARTIFACT_NAMES))


def test_character_tools_discover_in_registry():
    registry.discover()

    names = {tool.name for tool in registry.get_by_capability("character_animation")}
    assert PLANNING_TOOLS.issubset(names)


def test_character_animation_smoke_flow(tmp_path):
    character_result = CharacterSpecGenerator().execute(
        {
            "characters": [
                {
                    "id": "mouse_lead",
                    "role": "curious lead",
                    "body_type": "mouse with tail",
                    "required_actions": ["idle", "gesture", "tail_swish"],
                },
                {
                    "id": "bird_friend",
                    "role": "expressive sidekick",
                    "body_type": "round bird",
                    "required_actions": ["idle", "wing_flap", "react"],
                },
            ],
            "output_path": str(tmp_path / "character_design.json"),
        }
    )
    assert character_result.success
    character_design = character_result.data["character_design"]
    validate_artifact("character_design", character_design)

    rig_result = SvgRigBuilder().execute(
        {
            "character_design": character_design,
            "output_path": str(tmp_path / "rig_plan.json"),
        }
    )
    assert rig_result.success
    rig_plan = rig_result.data["rig_plan"]
    validate_artifact("rig_plan", rig_plan)

    pose_result = PoseLibraryBuilder().execute(
        {"rig_plan": rig_plan, "output_path": str(tmp_path / "pose_library.json")}
    )
    assert pose_result.success
    pose_library = pose_result.data["pose_library"]
    validate_artifact("pose_library", pose_library)

    scene_plan = {
        "version": "1.0",
        "scenes": [
            {
                "id": "scene-1",
                "type": "character_scene",
                "start_seconds": 0,
                "end_seconds": 4,
                "description": "The mouse discovers a glowing seed while the bird reacts.",
                "hero_moment": True,
                "character_actions": [
                    {
                        "character_id": "mouse_lead",
                        "emotion": "surprised",
                        "action_sequence": ["anticipate", "perform", "settle"],
                    },
                    {
                        "character_id": "bird_friend",
                        "emotion": "surprised",
                        "action_sequence": ["react", "follow", "settle"],
                    },
                ],
            }
        ],
    }
    validate_artifact("scene_plan", scene_plan)
    timeline_result = ActionTimelineCompiler().execute(
        {
            "scene_plan": scene_plan,
            "character_ids": ["mouse_lead", "bird_friend"],
            "output_path": str(tmp_path / "action_timeline.json"),
        }
    )
    assert timeline_result.success
    action_timeline = timeline_result.data["action_timeline"]
    validate_artifact("action_timeline", action_timeline)
    assert {action["character_id"] for action in action_timeline["scenes"][0]["actions"]} == {
        "mouse_lead",
        "bird_friend",
    }

    # The preview is now a frame rendered by the native animation app (for
    # example AniCraft's anicraft_render); the reviewer only needs it on disk.
    preview_path = tmp_path / "preview.png"
    preview_path.write_bytes(b"\x89PNG\r\n\x1a\n")

    qa_result = CharacterAnimationReviewer().execute(
        {
            "rig_plan": rig_plan,
            "pose_library": pose_library,
            "action_timeline": action_timeline,
            "preview_path": str(preview_path),
            "output_path": str(tmp_path / "character_qa_report.json"),
        }
    )
    assert qa_result.success
    qa_report = qa_result.data["character_qa_report"]
    validate_artifact("character_qa_report", qa_report)
    assert qa_report["status"] == "pass"
    assert qa_report["checks"]["schema_valid"] is True


def test_character_reviewer_success_false_when_qa_finds_issues():
    """
    CharacterAnimationReviewer surfaces QA failures via status/issues, not success.

    success=True means the tool executed successfully; the QA verdict lives in
    character_qa_report.status and character_qa_report.issues — matching the
    pattern used by visual_qa.py (success=True, verdict in validation_passed).
    compose-director gates on report.status, not result.success.
    """
    result = CharacterAnimationReviewer().execute(
        {
            # Minimal rig_plan with missing joints — will trigger schema issues
            "rig_plan": {"characters": [{"id": "char1", "role": "lead"}]},
            "pose_library": {},
            "action_timeline": {},
            "review_level": "static",
        }
    )

    qa_report = result.data["character_qa_report"]
    assert result.success is True, "tool execution must succeed even when QA finds issues"
    assert qa_report["status"] == "revise", (
        f"Expected status='revise' for a broken rig, got '{qa_report['status']}'"
    )
    assert len(qa_report["issues"]) > 0, "Expected at least one issue for a broken rig"


def test_character_style_is_normalized_for_schema(tmp_path):
    result = CharacterSpecGenerator().execute(
        {
            "characters": [{"id": "style_test", "role": "lead", "body_type": "round"}],
            "style": {
                "name": "flat-motion-graphics",
                "palette": ["#ff8f68", "#75b8ff"],
                "unexpected": "should not leak into artifact",
            },
            "output_path": str(tmp_path / "character_design.json"),
        }
    )

    assert result.success
    character_design = result.data["character_design"]
    validate_artifact("character_design", character_design)
    assert character_design["style"] == {
        "visual_style": "flat-motion-graphics",
        "palette": ["#ff8f68", "#75b8ff"],
    }


def _single_character_planning():
    character_design = (
        CharacterSpecGenerator()
        .execute(
            {"characters": [{"id": "mouse_lead", "role": "lead", "body_type": "mouse with tail"}]}
        )
        .data["character_design"]
    )
    rig_plan = SvgRigBuilder().execute({"character_design": character_design}).data["rig_plan"]
    pose_library = PoseLibraryBuilder().execute({"rig_plan": rig_plan}).data["pose_library"]
    scene_plan = {
        "version": "1.0",
        "scenes": [
            {
                "id": "scene-1",
                "type": "character_scene",
                "description": "Mouse reacts to a tiny surprise.",
                "start_seconds": 0,
                "end_seconds": 1,
                "character_actions": [
                    {
                        "character_id": "mouse_lead",
                        "emotion": "surprised",
                        "action_sequence": ["anticipate", "perform", "settle"],
                    }
                ],
            }
        ],
    }
    validate_artifact("scene_plan", scene_plan)
    action_timeline = (
        ActionTimelineCompiler()
        .execute({"scene_plan": scene_plan, "character_ids": ["mouse_lead"]})
        .data["action_timeline"]
    )
    return rig_plan, pose_library, action_timeline


def test_character_animation_hands_a_native_export_to_filmcraft(tmp_path):
    """The planning artifacts drive a native animation export (AniCraft or
    EffectCraft), which FilmCraft places on the timeline: render_runtime
    'native'."""
    _, _, action_timeline = _single_character_planning()
    duration = max(float(scene["end_seconds"]) for scene in action_timeline["scenes"])

    export = tmp_path / "assets" / "character-scene.mov"
    export.parent.mkdir()
    export.write_bytes(b"native animation export stand-in")
    asset_manifest = {
        "version": "1.0",
        "assets": [
            {
                "id": "character_scene",
                "type": "video",
                "path": str(export),
                "source_tool": "anicraft",
                "scene_id": "scene-1",
                "duration_seconds": duration,
                "format": "mov",
            }
        ],
        "total_cost_usd": 0,
    }
    edit_decisions = {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "animation-first",
        "cuts": [
            {
                "id": "character-scene",
                "source": "character_scene",
                "in_seconds": 0,
                "out_seconds": duration,
            }
        ],
    }
    validate_artifact("asset_manifest", asset_manifest)
    validate_artifact("edit_decisions", edit_decisions)

    plan = build_plan(
        edit_decisions,
        asset_manifest,
        project_dir=tmp_path / "proj",
        sequence={"width": 1280, "height": 720, "fps": 24},
        media_durations={str(export): duration},
    )
    assert plan["sequence"]["duration_frames"] == round(duration * 24)
    assert [m["path"] for m in plan["media"]] == [str(export)]
    places = [s for s in plan["steps"] if s["command"] == "timeline.place"]
    assert [p["params"]["track"] for p in places] == ["V1"]
    assert "file.exportMedia" in plan["required"]["commands"]


def test_character_animation_compose_refuses_an_unrenderable_asset(tmp_path):
    """A composition source that is not a rendered video/image/audio file (an HTML
    scene) never reaches FilmCraft: the plan is blocked, nothing is written."""
    composition = tmp_path / "scene" / "character-scene.html"
    composition.parent.mkdir(parents=True)
    composition.write_text("<template></template>", encoding="utf-8")
    edit = {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "animation-first",
        "cuts": [
            {
                "id": "character-scene",
                "source": "character_scene_html",
                "in_seconds": 0,
                "out_seconds": 1,
            }
        ],
    }
    result = VideoCompose().execute(
        {
            "operation": "plan",
            "edit_decisions": edit,
            "asset_manifest": {
                "version": "1.0",
                "assets": [
                    {"id": "character_scene_html", "type": "animation", "path": str(composition)}
                ],
            },
            "project_dir": str(tmp_path),
        }
    )
    assert not result.success and result.data["blockers"]
    assert not (tmp_path / "renders").exists()
