"""Phase 2 contract tests — Enhancement Layer tools."""

import pytest

from storytold_video.tools.analysis.scene_detect import SceneDetect
from storytold_video.tools.base_tool import BaseTool, ToolResult, ToolTier
from storytold_video.tools.graphics.image_selector import ImageSelector
from storytold_video.tools.tool_registry import ToolRegistry

PHASE2_TOOLS = [
    SceneDetect,
    ImageSelector,
]


# ---- Contract: every tool inherits BaseTool and has required fields ----


class TestPhase2ToolContracts:
    @pytest.mark.parametrize("tool_cls", PHASE2_TOOLS)
    def test_inherits_base_tool(self, tool_cls):
        assert issubclass(tool_cls, BaseTool)

    @pytest.mark.parametrize("tool_cls", PHASE2_TOOLS)
    def test_has_required_identity(self, tool_cls):
        tool = tool_cls()
        assert tool.name
        assert tool.version
        assert tool.tier in ToolTier
        assert len(tool.capabilities) > 0

    @pytest.mark.parametrize("tool_cls", PHASE2_TOOLS)
    def test_get_info_returns_valid_dict(self, tool_cls):
        tool = tool_cls()
        info = tool.get_info()
        assert isinstance(info, dict)
        assert info["name"] == tool.name
        assert info["status"] in ["available", "unavailable", "degraded"]

    @pytest.mark.parametrize("tool_cls", PHASE2_TOOLS)
    def test_execute_is_implemented(self, tool_cls):
        tool = tool_cls()
        assert callable(tool.execute)

    @pytest.mark.parametrize("tool_cls", PHASE2_TOOLS)
    def test_dry_run_returns_dict(self, tool_cls):
        tool = tool_cls()
        result = tool.dry_run({})
        assert isinstance(result, dict)
        assert result["tool"] == tool.name


# ---- Contract: unique names, all CORE tier ----


class TestPhase2ToolNames:
    def test_unique_names(self):
        names = [cls().name for cls in PHASE2_TOOLS]
        assert len(names) == len(set(names))

    def test_expected_names(self):
        names = {cls().name for cls in PHASE2_TOOLS}
        expected = {"scene_detect", "image_selector"}
        assert names == expected

    def test_expected_tiers(self):
        for cls in PHASE2_TOOLS:
            tool = cls()
            if tool.name == "image_selector":
                assert tool.tier == ToolTier.GENERATE
            else:
                assert tool.tier == ToolTier.CORE, f"{tool.name} should be CORE"


# ---- Contract: discoverable via registry ----


class TestPhase2ToolDiscovery:
    def test_all_phase2_tools_discoverable(self):
        reg = ToolRegistry()
        reg.discover("storytold_video.tools")
        for cls in PHASE2_TOOLS:
            name = cls().name
            assert reg.get(name) is not None, f"{name} not discovered"


# ---- Contract: error handling for missing inputs ----


class TestPhase2ErrorHandling:
    def test_scene_detect_missing_file(self):
        tool = SceneDetect()
        r = tool.execute({"input_path": "/nonexistent.mp4"})
        assert not r.success

    def test_image_selector_no_provider(self):
        tool = ImageSelector()
        # Will fail if no API key or local model
        r = tool.execute({"prompt": "test"})
        # Either succeeds (provider available) or fails gracefully
        assert isinstance(r, ToolResult)
