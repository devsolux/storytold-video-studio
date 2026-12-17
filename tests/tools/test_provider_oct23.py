"""Network-free regression coverage for the direct speech-to-text analysis tool."""

import pytest


@pytest.mark.parametrize(
    "module,cls,field",
    [
        ("storytold_video.tools.analysis.mistral_stt", "MistralSTT", "audio_path"),
    ],
)
def test_media_inputs_participate_in_cache_identity(module, cls, field):
    import importlib

    from storytold_video.tools.base_tool import Determinism

    tool = getattr(importlib.import_module(module), cls)()
    assert field in tool.idempotency_key_fields
    assert tool.determinism == Determinism.STOCHASTIC
