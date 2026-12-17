from storytold_video.review.delivery_promise import PromiseType, classify_from_brief


def test_classify_from_brief_source_led_reclassification_clears_motion_requirement() -> None:
    promise = classify_from_brief("talking-head", {"has_footage": True})

    assert promise.promise_type == PromiseType.SOURCE_LED
    assert promise.source_required is True
    assert promise.motion_required is False


def test_classify_from_brief_explicit_motion_override_survives_reclassification() -> None:
    promise = classify_from_brief(
        "talking-head",
        {"has_footage": True, "motion_required": True},
    )

    assert promise.promise_type == PromiseType.SOURCE_LED
    assert promise.motion_required is True


def test_classify_from_brief_avatar_defaults_stay_motion_required_without_footage() -> None:
    promise = classify_from_brief("talking-head", {})

    assert promise.promise_type == PromiseType.AVATAR_PRESENTER
    assert promise.motion_required is True


def test_validate_cuts_judges_an_asset_id_source_by_its_manifest_entry() -> None:
    from storytold_video.review.delivery_promise import DeliveryPromise

    promise = DeliveryPromise.from_dict({"promise_type": "motion_led", "motion_required": True})
    cuts = [{"id": "c1", "source": "video-scene-1"}, {"id": "c2", "source": "card-2"}]
    assets = [
        {"id": "video-scene-1", "type": "video", "path": "assets/video/scene-1.mp4"},
        {"id": "card-2", "type": "image", "path": "assets/images/card-2.png"},
    ]

    assert promise.validate_cuts(cuts)["motion_ratio"] == 0.0
    assert promise.validate_cuts(cuts, assets)["motion_ratio"] == 0.5
