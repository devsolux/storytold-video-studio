"""Local character-animation contract tools.

These tools provide deterministic artifact generation and validation for the
character-animation pipeline. They intentionally keep creative orchestration in
skills and manifests; Python only creates and reviews structured planning
artifacts (character design, rig plan, pose library, action timeline, QA report).

The animation itself is made in a native app (AniCraft or EffectCraft) and
assembled in FilmCraft.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from storytold_video.schemas.artifacts import validate_artifact
from storytold_video.tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    ToolResult,
    ToolStability,
    ToolTier,
)


def _write_json(path: str | None, data: dict[str, Any]) -> list[str]:
    if not path:
        return []
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return [str(out)]


def _slug(value: str) -> str:
    chars = [c.lower() if c.isalnum() else "-" for c in value.strip()]
    return "-".join("".join(chars).split("-")).strip("-") or "character"


def _normalize_style(style: Any) -> dict[str, Any]:
    if not isinstance(style, dict):
        return {}
    normalized: dict[str, Any] = {}
    visual_style = style.get("visual_style") or style.get("name") or style.get("style")
    if visual_style:
        normalized["visual_style"] = str(visual_style)
    palette = style.get("palette")
    if isinstance(palette, list):
        normalized["palette"] = [str(color) for color in palette]
    for key in ["line_style", "texture"]:
        if style.get(key):
            normalized[key] = str(style[key])
    return normalized


class CharacterSpecGenerator(BaseTool):
    name = "character_spec_generator"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "character_animation"
    provider = "storytold-video"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC
    resource_profile = ResourceProfile(cpu_cores=1, ram_mb=128, vram_mb=0, disk_mb=10)
    agent_skills = ["character-rigging", "pose-library-design"]
    capabilities = ["draft_character_design", "normalize_character_specs"]
    best_for = ["Converting approved concepts into structured character_design artifacts"]
    not_good_for = ["Generating artwork pixels or finished animation"]
    input_schema = {
        "type": "object",
        "properties": {
            "characters": {"type": "array"},
            "brief": {"type": "string"},
            "style": {"type": "object"},
            "output_path": {"type": "string"},
        },
    }
    output_schema = {"type": "object", "properties": {"character_design": {"type": "object"}}}
    artifact_schema = {"artifact": "character_design"}
    side_effects = ["optionally writes character_design JSON to output_path"]
    user_visible_verification = ["Review character count, action list, and emotional range"]

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        start = time.time()
        raw_characters = inputs.get("characters") or [
            {
                "id": "main_character",
                "role": "lead character",
                "body_type": "simple rounded cartoon character",
                "style": "local rigged cartoon",
                "required_emotions": ["neutral", "curious", "happy", "surprised"],
                "required_actions": ["idle", "blink", "look", "gesture"],
            }
        ]
        characters: list[dict[str, Any]] = []
        for raw in raw_characters:
            name = raw.get("id") or raw.get("name") or raw.get("display_name") or "character"
            characters.append(
                {
                    "id": _slug(str(name)),
                    "display_name": raw.get("display_name", str(name).replace("_", " ").title()),
                    "role": raw.get("role", "supporting character"),
                    "body_type": raw.get("body_type", "simple cartoon body"),
                    "style": raw.get(
                        "style", inputs.get("style", {}).get("visual_style", "cartoon")
                    ),
                    "silhouette_notes": raw.get("silhouette_notes", ""),
                    "required_emotions": raw.get(
                        "required_emotions", ["neutral", "happy", "surprised"]
                    ),
                    "required_actions": raw.get("required_actions", ["idle", "blink", "look"]),
                    "required_views": raw.get("required_views", ["front", "side"]),
                    "props": raw.get("props", []),
                    "constraints": raw.get("constraints", []),
                }
            )
        artifact = {
            "version": "1.0",
            "style": _normalize_style(inputs.get("style", {})),
            "characters": characters,
            "metadata": {
                "source": "character_spec_generator",
                "brief": inputs.get("brief", ""),
            },
        }
        artifacts = _write_json(inputs.get("output_path"), artifact)
        return ToolResult(
            success=True,
            data={"character_design": artifact},
            artifacts=artifacts,
            duration_seconds=round(time.time() - start, 2),
        )


class SvgRigBuilder(BaseTool):
    name = "svg_rig_builder"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "character_animation"
    provider = "storytold-video"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC
    resource_profile = ResourceProfile(cpu_cores=1, ram_mb=128, vram_mb=0, disk_mb=10)
    agent_skills = ["character-rigging", "svg-character-animation", "gsap-core", "gsap-timeline"]
    capabilities = ["draft_svg_rig_plan", "define_parts_pivots_layers"]
    input_schema = {
        "type": "object",
        "required": ["character_design"],
        "properties": {
            "character_design": {"type": "object"},
            "output_path": {"type": "string"},
        },
    }
    artifact_schema = {"artifact": "rig_plan"}
    side_effects = ["optionally writes rig_plan JSON to output_path"]
    user_visible_verification = ["Check pivots and layers before asset generation"]

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        start = time.time()
        design = inputs["character_design"]
        rig_characters: list[dict[str, Any]] = []
        for character in design.get("characters", []):
            cid = character["id"]
            actions = character.get("required_actions", [])
            base_parts = [
                ("body", "torso", 20, None, [320, 380]),
                ("head", "head", 40, "body", [320, 220]),
                ("eye_left", "eye", 50, "head", [288, 210]),
                ("eye_right", "eye", 50, "head", [352, 210]),
                ("pupil_left", "pupil", 51, "eye_left", [288, 210]),
                ("pupil_right", "pupil", 51, "eye_right", [352, 210]),
                ("mouth", "mouth", 52, "head", [320, 260]),
                ("arm_left", "limb", 35, "body", [260, 330]),
                ("arm_right", "limb", 35, "body", [380, 330]),
                ("leg_left", "limb", 10, "body", [285, 470]),
                ("leg_right", "limb", 10, "body", [355, 470]),
            ]
            if "tail" in character.get("body_type", "").lower() or "mouse" in cid:
                base_parts.append(("tail", "tail", 5, "body", [245, 425]))
            if any("wing" in a for a in actions) or "bird" in cid:
                base_parts.extend(
                    [
                        ("wing_left", "wing", 30, "body", [275, 330]),
                        ("wing_right", "wing", 30, "body", [365, 330]),
                    ]
                )
            parts = [
                {
                    "id": part_id,
                    "kind": kind,
                    "layer": layer,
                    **({"parent": parent} if parent else {}),
                }
                for part_id, kind, layer, parent, _ in base_parts
            ]
            joints = {
                part_id: {
                    "pivot": pivot,
                    "rotation": [-35, 35] if kind in {"head", "tail"} else [-75, 95],
                    "scale": [0.8, 1.2],
                }
                for part_id, kind, _, _, pivot in base_parts
            }
            required_poses = sorted(
                set(["idle", "blink", "look_left", "look_right", "surprised"] + actions)
            )
            rig_characters.append(
                {
                    "character_id": cid,
                    "rig_type": "svg_rig",
                    "parts": parts,
                    "joints": joints,
                    "layers": [p["id"] for p in sorted(parts, key=lambda p: p["layer"])],
                    "views": character.get("required_views", ["front", "side"]),
                    "required_poses": required_poses,
                    "required_actions": actions,
                    "risks": [
                        "Generated pivots are first-pass estimates; review with preview frames.",
                    ],
                }
            )
        artifact = {
            "version": "1.0",
            "characters": rig_characters,
            "metadata": {"source": self.name},
        }
        artifacts = _write_json(inputs.get("output_path"), artifact)
        return ToolResult(
            success=True,
            data={"rig_plan": artifact},
            artifacts=artifacts,
            duration_seconds=round(time.time() - start, 2),
        )


class PoseLibraryBuilder(BaseTool):
    name = "pose_library_builder"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "character_animation"
    provider = "storytold-video"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC
    resource_profile = ResourceProfile(cpu_cores=1, ram_mb=128, vram_mb=0, disk_mb=10)
    agent_skills = ["pose-library-design", "character-rigging", "svg-character-animation"]
    capabilities = ["draft_pose_library", "draft_action_cycles"]
    input_schema = {
        "type": "object",
        "required": ["rig_plan"],
        "properties": {"rig_plan": {"type": "object"}, "output_path": {"type": "string"}},
    }
    artifact_schema = {"artifact": "pose_library"}
    side_effects = ["optionally writes pose_library JSON to output_path"]

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        start = time.time()
        characters = []
        for rig in inputs["rig_plan"].get("characters", []):
            cid = rig["character_id"]
            poses = {
                "idle": {"description": "Neutral readable hold", "parts": {}, "hold_frames": 24},
                "blink": {
                    "description": "Quick eye close/open",
                    "parts": {"eye_left": {"scaleY": 0.08}, "eye_right": {"scaleY": 0.08}},
                    "hold_frames": 3,
                    "transition": "power1.inOut",
                },
                "look_left": {
                    "description": "Gaze shifts left",
                    "parts": {"pupil_left": {"x": -6}, "pupil_right": {"x": -6}},
                    "hold_frames": 18,
                },
                "look_right": {
                    "description": "Gaze shifts right",
                    "parts": {"pupil_left": {"x": 6}, "pupil_right": {"x": 6}},
                    "hold_frames": 18,
                },
                "surprised": {
                    "description": "Head lifts, eyes widen, mouth opens",
                    "parts": {"head": {"y": -4, "rotation": -4}, "mouth": {"shape": "small_o"}},
                    "expression": "surprised",
                    "hold_frames": 24,
                    "transition": "back.out",
                },
            }
            for action in rig.get("required_actions", []):
                poses.setdefault(
                    action,
                    {
                        "description": f"First-pass pose for {action}",
                        "parts": {},
                        "hold_frames": 18,
                        "transition": "power2.inOut",
                    },
                )
            characters.append(
                {
                    "character_id": cid,
                    "poses": poses,
                    "mouth_shapes": {
                        "closed": {"description": "Neutral closed mouth"},
                        "small_o": {"description": "Small open mouth for surprise or vowel"},
                        "wide": {"description": "Wide open mouth"},
                        "smile": {"description": "Smile shape"},
                    },
                    "action_cycles": {
                        "walk": ["walk_contact", "walk_passing"],
                        "breathe": ["idle"],
                    },
                }
            )
        artifact = {"version": "1.0", "characters": characters, "metadata": {"source": self.name}}
        artifacts = _write_json(inputs.get("output_path"), artifact)
        return ToolResult(
            success=True,
            data={"pose_library": artifact},
            artifacts=artifacts,
            duration_seconds=round(time.time() - start, 2),
        )


class ActionTimelineCompiler(BaseTool):
    name = "action_timeline_compiler"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "character_animation"
    provider = "storytold-video"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC
    resource_profile = ResourceProfile(cpu_cores=1, ram_mb=128, vram_mb=0, disk_mb=10)
    agent_skills = ["pose-library-design", "svg-character-animation", "gsap-timeline"]
    capabilities = ["compile_scene_actions", "draft_action_timeline"]
    input_schema = {
        "type": "object",
        "required": ["scene_plan"],
        "properties": {
            "scene_plan": {"type": "object"},
            "character_ids": {"type": "array", "items": {"type": "string"}},
            "fps": {"type": "number"},
            "output_path": {"type": "string"},
        },
    }
    artifact_schema = {"artifact": "action_timeline"}
    side_effects = ["optionally writes action_timeline JSON to output_path"]

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        start = time.time()
        character_ids = inputs.get("character_ids") or ["main_character"]
        scenes = []
        for scene in inputs["scene_plan"].get("scenes", []):
            start_s = scene.get("start_seconds", 0)
            end_s = scene.get("end_seconds", start_s + 3)
            duration = max(0.1, end_s - start_s)
            actions = []
            for index, character_id in enumerate(character_ids):
                offset = min(duration * 0.08 * index, duration * 0.2)
                is_primary = index == 0
                actions.extend(
                    [
                        {
                            "at_seconds": start_s + offset,
                            "duration_seconds": min(0.5, duration / 4),
                            "character_id": character_id,
                            "action": "anticipate" if is_primary else "react",
                            "pose": "idle",
                            "easing": "power2.out",
                        },
                        {
                            "at_seconds": start_s + duration * 0.25 + offset,
                            "duration_seconds": duration * 0.35,
                            "character_id": character_id,
                            "action": "perform" if is_primary else "follow",
                            "pose": (
                                "surprised"
                                if scene.get("hero_moment") or not is_primary
                                else "look_right"
                            ),
                            "easing": "back.out",
                            "notes": scene.get("description", ""),
                        },
                        {
                            "at_seconds": start_s + duration * 0.7 + offset,
                            "duration_seconds": duration * 0.25,
                            "character_id": character_id,
                            "action": "settle",
                            "pose": "idle",
                            "easing": "power2.inOut",
                        },
                    ]
                )
            scenes.append(
                {
                    "scene_id": scene["id"],
                    "start_seconds": start_s,
                    "end_seconds": end_s,
                    "camera": {"framing": scene.get("framing", "medium")},
                    "background": scene.get("description", ""),
                    "effects": [],
                    "actions": actions,
                }
            )
        artifact = {
            "version": "1.0",
            "fps": inputs.get("fps", 30),
            "scenes": scenes,
            "metadata": {"source": self.name},
        }
        artifacts = _write_json(inputs.get("output_path"), artifact)
        return ToolResult(
            success=True,
            data={"action_timeline": artifact},
            artifacts=artifacts,
            duration_seconds=round(time.time() - start, 2),
        )


class CharacterAnimationReviewer(BaseTool):
    name = "character_animation_reviewer"
    version = "0.1.0"
    tier = ToolTier.ANALYZE
    capability = "character_animation"
    provider = "storytold-video"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC
    resource_profile = ResourceProfile(cpu_cores=1, ram_mb=128, vram_mb=0, disk_mb=10)
    agent_skills = ["character-animation-qa"]
    capabilities = ["review_character_artifacts", "draft_character_qa_report"]
    input_schema = {
        "type": "object",
        "properties": {
            "rig_plan": {"type": "object"},
            "pose_library": {"type": "object"},
            "action_timeline": {"type": "object"},
            "preview_path": {"type": "string"},
            "review_level": {
                "type": "string",
                "enum": ["static", "preview", "final"],
                "default": "static",
            },
            "preview_checked": {"type": "boolean", "default": False},
            "frame_samples_checked": {"type": "boolean", "default": False},
            "output_path": {"type": "string"},
        },
    }
    artifact_schema = {"artifact": "character_qa_report"}
    side_effects = ["optionally writes character_qa_report JSON to output_path"]

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        start = time.time()
        issues: list[str] = []
        rig = inputs.get("rig_plan") or {}
        poses = inputs.get("pose_library") or {}
        timeline = inputs.get("action_timeline") or {}
        preview_path = inputs.get("preview_path")
        review_level = inputs.get("review_level", "static")
        preview_checked = bool(inputs.get("preview_checked", False))
        frame_samples_checked = bool(inputs.get("frame_samples_checked", False))
        assets_exist = True
        if not preview_path:
            assets_exist = False
            issues.append("Preview path is required for character animation QA.")
        elif not Path(preview_path).exists():
            assets_exist = False
            issues.append(f"Preview path does not exist: {preview_path}")
        pivots_defined = (
            all(bool(character.get("joints")) for character in rig.get("characters", []))
            if rig
            else False
        )
        poses_defined = (
            all(bool(character.get("poses")) for character in poses.get("characters", []))
            if poses
            else False
        )
        actions_timed = (
            all(bool(scene.get("actions")) for scene in timeline.get("scenes", []))
            if timeline
            else False
        )
        if not pivots_defined:
            issues.append("Rig plan is missing joints/pivots for one or more characters.")
        if not poses_defined:
            issues.append("Pose library is missing poses for one or more characters.")
        if not actions_timed:
            issues.append("Action timeline has scenes without timed actions.")
        schema_valid = True
        for artifact_name, artifact in [
            ("rig_plan", rig),
            ("pose_library", poses),
            ("action_timeline", timeline),
        ]:
            if not artifact:
                continue
            try:
                validate_artifact(artifact_name, artifact)
            except Exception as exc:
                schema_valid = False
                issues.append(f"{artifact_name} schema validation failed: {exc}")
        if review_level in {"preview", "final"} and not preview_checked:
            issues.append(
                "A visual check of the rendered preview stills is required for preview/final QA."
            )
        if review_level == "final" and not frame_samples_checked:
            issues.append("Frame sample check is required for final QA.")
        status = "pass" if not issues else "revise"
        report = {
            "version": "1.0",
            "status": status,
            "preview_path": preview_path or "",
            "checks": {
                "schema_valid": schema_valid,
                "assets_exist": assets_exist,
                "pivots_defined": pivots_defined,
                "poses_defined": poses_defined,
                "actions_timed": actions_timed,
                "motion_detected": actions_timed,
                "preview_checked": preview_checked,
                "frame_samples_checked": frame_samples_checked,
            },
            "issues": issues,
            "recommended_action": "present_to_user" if status == "pass" else "fix_rig",
            "metadata": {
                "source": self.name,
                "confidence": "static artifact review; run Playwright/FFmpeg checks in compose for final output",
            },
        }
        artifacts = _write_json(inputs.get("output_path"), report)
        return ToolResult(
            success=True,
            data={"character_qa_report": report},
            artifacts=artifacts,
            duration_seconds=round(time.time() - start, 2),
        )
