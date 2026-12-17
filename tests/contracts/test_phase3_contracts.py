"""Phase 3 contract tests — instruction-driven architecture.

Tests the local TTS tools, pipeline manifests, style playbooks,
stage director skills, meta skills, and the animated-explainer pipeline.
Remote generation goes through host-connected MCP servers.
"""

import builtins
import shutil
from pathlib import Path

import pytest

from storytold_video.pipeline_loader import (
    get_required_tools,
    get_stage_order,
    get_stage_review_focus,
    get_stage_skill,
    list_pipelines,
    load_pipeline,
)
from storytold_video.playbooks.playbook_loader import (
    list_playbooks,
    load_playbook,
)
from storytold_video.tools.audio.music_library import MusicLibrary
from storytold_video.tools.audio.piper_tts import PiperTTS
from storytold_video.tools.audio.tts_selector import TTSSelector
from storytold_video.tools.base_tool import ToolStatus, ToolTier
from storytold_video.tools.tool_registry import ToolRegistry

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# ---- TTS Provider Tools ----


class TestPiperTTS:
    def test_identity(self):
        tool = PiperTTS()
        info = tool.get_info()
        assert info["name"] == "piper_tts"
        assert info["tier"] == "voice"
        assert info["capability"] == "tts"
        assert info["provider"] == "piper"

    def test_cost_is_free(self):
        tool = PiperTTS()
        assert tool.estimate_cost({"text": "anything"}) == 0.0

    def test_capabilities(self):
        tool = PiperTTS()
        assert "text_to_speech" in tool.capabilities
        assert "offline_generation" in tool.capabilities

    def test_status_requires_piper_executable_even_if_python_package_imports(self, monkeypatch):
        """F-12 regression: Piper generation shells out to `piper`, so importing
        the Python package is not enough to mark the provider available."""
        original_import = builtins.__import__
        original_which = shutil.which

        def fake_import(name, *args, **kwargs):
            if name == "piper":
                return object()
            return original_import(name, *args, **kwargs)

        monkeypatch.setattr(
            shutil, "which", lambda cmd: None if cmd == "piper" else original_which(cmd)
        )
        monkeypatch.setattr(builtins, "__import__", fake_import)

        assert PiperTTS().get_status() == ToolStatus.UNAVAILABLE


class TestNewToolsRegistry:
    def test_all_register(self):
        reg = ToolRegistry()
        reg.register(PiperTTS())
        reg.register(TTSSelector())
        reg.register(MusicLibrary())
        assert len(reg.list_all()) == 3

    def test_voice_tier_tools(self):
        reg = ToolRegistry()
        reg.register(PiperTTS())
        reg.register(TTSSelector())
        reg.register(MusicLibrary())
        voice_tools = reg.get_by_tier(ToolTier.VOICE)
        assert len(voice_tools) == 2
        names = {t.name for t in voice_tools}
        assert names == {"piper_tts", "tts_selector"}


class TestCapabilityMetadata:
    def test_tts_tools_expose_capability_provider_and_location(self):
        tool = PiperTTS()
        info = tool.get_info()
        assert info["capability"] == "tts"
        assert info["provider"] == "piper"
        assert info["usage_location"].endswith("tools\\audio\\piper_tts.py") or info[
            "usage_location"
        ].endswith("src/storytold_video/tools/audio/piper_tts.py")
        assert "related_skills" in info
        assert "fallback_tools" in info

    def test_provider_specific_tts_tools_register(self):
        reg = ToolRegistry()
        reg.register(PiperTTS())
        reg.register(TTSSelector())
        assert {tool.name for tool in reg.get_by_capability("tts")} == {
            "piper_tts",
            "tts_selector",
        }
        assert {tool.name for tool in reg.get_by_provider("piper")} == {"piper_tts"}

    def test_registry_catalog_views(self):
        reg = ToolRegistry()
        reg.register(PiperTTS())
        catalog = reg.capability_catalog()
        assert "tts" in catalog
        providers = {item["provider"] for item in catalog["tts"] if item["provider"] != "selector"}
        # Remote TTS goes through host-connected MCP servers; the only
        # in-repo TTS provider left is local Piper.
        assert providers == {"piper"}


# ---- Animated Explainer Pipeline ----


class TestAnimatedExplainerManifest:
    def test_loads(self):
        manifest = load_pipeline("animated-explainer")
        assert manifest["name"] == "animated-explainer"
        assert manifest["version"] == "2.0"

    def test_all_stages_present(self):
        manifest = load_pipeline("animated-explainer")
        stage_names = get_stage_order(manifest)
        expected = [
            "research",
            "proposal",
            "script",
            "scene_plan",
            "assets",
            "edit",
            "compose",
            "publish",
        ]
        assert stage_names == expected

    def test_every_stage_has_skill(self):
        manifest = load_pipeline("animated-explainer")
        for stage in manifest["stages"]:
            assert "skill" in stage, f"Stage {stage['name']} missing skill"
            skill = get_stage_skill(manifest, stage["name"])
            assert skill is not None
            assert skill.startswith("pipelines/explainer/")

    def test_every_stage_has_review_focus(self):
        manifest = load_pipeline("animated-explainer")
        for stage in manifest["stages"]:
            focus = get_stage_review_focus(manifest, stage["name"])
            assert len(focus) >= 3, f"Stage {stage['name']} needs more review focus items"

    def test_required_tools_complete(self):
        manifest = load_pipeline("animated-explainer")
        tools = get_required_tools(manifest)
        expected = {"tts_selector", "image_selector", "video_compose"}
        for t in expected:
            assert t in tools, f"Missing required tool: {t}"

    def test_creative_stages_require_human_approval(self):
        manifest = load_pipeline("animated-explainer")
        approval_stages = {"proposal", "script", "scene_plan", "publish"}
        for stage in manifest["stages"]:
            if stage["name"] in approval_stages:
                assert stage.get("human_approval_default") is True, (
                    f"Stage {stage['name']} should require human approval"
                )

    def test_listed(self):
        assert "animated-explainer" in list_pipelines()


# ---- Style Playbooks ----


class TestStylePlaybooks:
    def test_all_listed(self):
        playbooks = list_playbooks()
        assert "clean-professional" in playbooks
        assert "flat-motion-graphics" in playbooks
        assert "minimalist-diagram" in playbooks

    @pytest.mark.parametrize(
        "name", ["clean-professional", "flat-motion-graphics", "minimalist-diagram"]
    )
    def test_loads_and_validates(self, name):
        pb = load_playbook(name)
        assert pb["identity"]["name"]
        assert pb["identity"]["category"]

    @pytest.mark.parametrize(
        "name", ["clean-professional", "flat-motion-graphics", "minimalist-diagram"]
    )
    def test_has_required_sections(self, name):
        pb = load_playbook(name)
        assert "visual_language" in pb
        assert "typography" in pb
        assert "motion" in pb
        assert "audio" in pb
        assert "asset_generation" in pb
        assert "quality_rules" in pb
        assert len(pb["quality_rules"]) >= 3

    @pytest.mark.parametrize(
        "name", ["clean-professional", "flat-motion-graphics", "minimalist-diagram"]
    )
    def test_color_palette_complete(self, name):
        pb = load_playbook(name)
        palette = pb["visual_language"]["color_palette"]
        assert "primary" in palette
        assert "accent" in palette
        assert "background" in palette
        assert "text" in palette

    @pytest.mark.parametrize(
        "name", ["clean-professional", "flat-motion-graphics", "minimalist-diagram"]
    )
    def test_pacing_rules_present(self, name):
        pb = load_playbook(name)
        pacing = pb["motion"]["pacing_rules"]
        assert "min_scene_hold_seconds" in pacing
        assert "max_scene_hold_seconds" in pacing

    def test_compatible_with_manifest(self):
        manifest = load_pipeline("animated-explainer")
        available = list_playbooks()
        compat = manifest.get("compatible_playbooks", {})
        # compatible_playbooks is a dict with recommended/also_works lists
        playbook_names = compat.get("recommended", []) + compat.get("also_works", [])
        for name in playbook_names:
            assert name in available, f"Manifest references unavailable playbook: {name}"


# ---- Skills Existence ----


class TestSkillsExist:
    SKILLS_DIR = PROJECT_ROOT / "skills"

    @pytest.mark.parametrize(
        "skill_path",
        [
            "pipelines/explainer/idea-director.md",
            "pipelines/explainer/script-director.md",
            "pipelines/explainer/scene-director.md",
            "pipelines/explainer/asset-director.md",
            "pipelines/explainer/edit-director.md",
            "pipelines/explainer/compose-director.md",
            "pipelines/explainer/publish-director.md",
        ],
    )
    def test_director_skills_exist(self, skill_path):
        full_path = self.SKILLS_DIR / skill_path
        assert full_path.exists(), f"Missing director skill: {skill_path}"
        content = full_path.read_text(encoding="utf-8")
        assert len(content) > 500, f"Skill too short to be useful: {skill_path}"

    @pytest.mark.parametrize(
        "skill_path",
        [
            "meta/reviewer.md",
            "meta/checkpoint-protocol.md",
            "meta/skill-creator.md",
        ],
    )
    def test_meta_skills_exist(self, skill_path):
        full_path = self.SKILLS_DIR / skill_path
        assert full_path.exists(), f"Missing meta skill: {skill_path}"
        content = full_path.read_text(encoding="utf-8")
        assert len(content) > 500, f"Skill too short to be useful: {skill_path}"

    @pytest.mark.parametrize(
        "skill_path",
        [
            "pipelines/explainer/idea-director.md",
            "pipelines/explainer/script-director.md",
            "pipelines/explainer/scene-director.md",
            "pipelines/explainer/asset-director.md",
            "pipelines/explainer/edit-director.md",
            "pipelines/explainer/compose-director.md",
            "pipelines/explainer/publish-director.md",
        ],
    )
    def test_director_skills_have_required_sections(self, skill_path):
        content = (self.SKILLS_DIR / skill_path).read_text(encoding="utf-8")
        assert "## When to Use" in content
        assert "## Process" in content or "## Protocol" in content
        assert "Self-Evaluate" in content or "self-evaluate" in content.lower()

    @pytest.mark.parametrize(
        "skill_path",
        [
            "meta/reviewer.md",
            "meta/checkpoint-protocol.md",
            "meta/skill-creator.md",
        ],
    )
    def test_meta_skills_have_required_sections(self, skill_path):
        content = (self.SKILLS_DIR / skill_path).read_text(encoding="utf-8")
        assert "## When to Use" in content
        assert "## Protocol" in content or "## Process" in content


# ---- Video Compose Operations ----


class TestVideoComposeOperations:
    """video_compose plans and verifies native FilmCraft work; it never renders."""

    def test_operations_are_preflight_plan_verify(self):
        from typing import Any

        from storytold_video.tools.video.video_compose import VideoCompose

        tool = VideoCompose()
        schema: Any = tool.input_schema
        assert schema["properties"]["operation"]["enum"] == ["preflight", "plan", "verify"]

    def test_render_is_not_an_operation(self):
        from storytold_video.tools.video.video_compose import VideoCompose

        tool = VideoCompose()
        result = tool.execute({"operation": "render"})
        assert not result.success
        assert result.error is not None
        assert "Unknown operation: render" in result.error

    def test_plan_rejects_missing_inputs(self):
        from storytold_video.tools.video.video_compose import VideoCompose

        tool = VideoCompose()
        result = tool.execute({"operation": "plan"})
        assert not result.success
        assert result.error is not None
        assert "edit_decisions" in result.error
