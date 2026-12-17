"""validate_accessibility sizes fonts from the playbook's body size_multiplier.

The body size is size_multiplier x 24px (MIN_VIDEO_BODY_SIZE_PX), and the
type scale, which gives the caption size, starts from that body size.
"""

from storytold_video.playbooks.playbook_loader import validate_accessibility


def _font_messages(typography: dict) -> list[str]:
    result = validate_accessibility({"typography": typography})
    return [i["message"] for i in result["issues"] if i["category"] == "font_size"]


def _body(multiplier: float | None = None) -> dict:
    spec = {"font": "Inter", "weight": 400}
    if multiplier is not None:
        spec["size_multiplier"] = multiplier
    return spec


def test_default_body_size_is_the_minimum_and_passes():
    # 24px body; major third caption = 24 / 1.25 = 19px.
    assert _font_messages({"body": _body(), "scale_system": "major_third"}) == []


def test_small_body_multiplier_is_flagged_and_shrinks_the_caption():
    # 0.75 x 24 = 18px body; caption = 18 / 1.25 = 14px.
    messages = _font_messages({"body": _body(0.75), "scale_system": "major_third"})

    assert any(m.startswith("Body size (18px, size_multiplier 0.75)") for m in messages)
    assert any(m.startswith("Caption size (14px)") for m in messages)


def test_large_body_multiplier_lifts_the_caption_above_the_minimum():
    # Starting from 24px, a golden-ratio caption is 15px and would be flagged;
    # 1.5 x 24 = 36px body gives a 22px caption.
    assert _font_messages({"body": _body(), "scale_system": "golden"}) == [
        "Caption size (15px) is below 16px. May be unreadable on mobile video."
    ]
    assert _font_messages({"body": _body(1.5), "scale_system": "golden"}) == []


def test_small_body_is_flagged_without_a_scale_system():
    messages = _font_messages(
        {"body": _body(0.9), "stat_card": {"font": "Inter", "size_multiplier": 3.0}}
    )

    assert messages == [
        "Body size (21.6px, size_multiplier 0.9) is below the 24px minimum for video readability."
    ]
