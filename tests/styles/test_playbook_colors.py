"""Playbook color checks: hex or CSS rgb()/rgba() colors, as the overlays use,
and color-blind warnings reported once per color pair."""

import pytest

from storytold_video.playbooks.playbook_loader import (
    _composite_alpha,
    _parse_color,
    check_color_blind_safety,
    validate_accessibility,
)


@pytest.mark.parametrize(
    "color",
    ["rgba(10, 10, 26, 0.7)", "rgba(10,10,26,70%)", "rgb(10 10 26 / 0.7)", "RGBA(10, 10, 26, .7)"],
)
def test_css_rgba_spellings_parse_alike(color):
    assert _parse_color(color) == (10, 10, 26, 0.7)


@pytest.mark.parametrize(
    ("color", "expected"),
    [
        ("#0A0A1A", (10, 10, 26, 1.0)),
        ("#abc", (170, 187, 204, 1.0)),
        ("#00000080", (0, 0, 0, 128 / 255)),
        ("rgb(100%, 0%, 50%)", (255, 0, 128, 1.0)),
    ],
)
def test_hex_and_rgb_colors_parse(color, expected):
    assert _parse_color(color) == expected


@pytest.mark.parametrize("color", ["hsl(0, 0%, 0%)", "rgba(1, 2)", "rgb(a, b, c)", "#12345", "red"])
def test_unsupported_colors_are_rejected_by_name(color):
    with pytest.raises(ValueError, match="Unsupported color"):
        _parse_color(color)


def test_translucent_rgba_is_composited_onto_the_background():
    assert _composite_alpha("rgba(0, 0, 0, 0.5)", "#FFFFFF") == "#808080"


@pytest.mark.parametrize("overlay_bg", ["rgba(255, 255, 255, 0.9)", "#FFFFFFE6"])
def test_rgba_overlay_contrast_is_checked(overlay_bg):
    # Light grey text on a near-white overlay fails WCAG AA whichever way the
    # overlay color is written.
    playbook = {
        "visual_language": {"color_palette": {"background": "#FFFFFF", "text": "#000000"}},
        "overlays": {"callout": {"bg": overlay_bg, "text": "#EEEEEE"}},
    }

    result = validate_accessibility(playbook)

    assert not result["pass"]
    assert any(i.get("pair", "").startswith("overlay.callout") for i in result["issues"])


def _pairs(issues):
    return [(i["type"], {i["color_a"], i["color_b"]}) for i in issues]


def test_a_repeated_color_counts_once_in_any_spelling():
    result = check_color_blind_safety(["#EF4444", "#06B6D4", "#ef4444", "rgb(239, 68, 68)"])

    assert result["colors_analyzed"] == 2
    assert _pairs(result["issues"]) == [("protanopia", {"#EF4444", "#06B6D4"})]


def test_a_pair_matching_two_hue_ranges_is_reported_once():
    # Blue 240 and yellow 60 fall in both tritanopia blue/yellow ranges.
    result = check_color_blind_safety(["#4040FF", "#FFFF40"])

    assert _pairs(result["issues"]) == [("tritanopia", {"#4040FF", "#FFFF40"})]


def test_colors_shared_by_accent_and_chart_palette_are_warned_once():
    playbook = {
        "visual_language": {
            "color_palette": {
                "background": "#FFFFFF",
                "text": "#000000",
                "accent": ["#EF4444", "#06B6D4"],
            }
        },
        "chart_palette": ["#06B6D4", "#EF4444", "#2563EB"],
    }

    result = validate_accessibility(playbook)

    color_blind = [i for i in result["issues"] if i["category"] == "color_blind"]
    assert [i["message"] for i in color_blind] == [
        "#EF4444 and #06B6D4 may be indistinguishable for protanopia viewers"
    ]
