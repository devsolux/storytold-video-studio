"""Base for the direct speech-to-text API analysis tool (``mistral_stt``).

Remote generation goes through host-connected MCP servers; this base serves
only speech-to-text analysis. Prices require explicit quotes.
"""

from __future__ import annotations

import os
from abc import abstractmethod

from jsonschema import validate

from storytold_video.tools.base_tool import (
    BaseTool,
    Determinism,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)
from storytold_video.tools.provider_pricing import PriceQuoteRequired


class SpeechAPI(BaseTool):
    determinism = Determinism.STOCHASTIC
    tier = ToolTier.VOICE
    capability = "tts"
    runtime = ToolRuntime.API
    stability = ToolStability.EXPERIMENTAL
    resource_profile = ResourceProfile(network_required=True)
    retry_policy = RetryPolicy(max_retries=0)
    agent_skills = []
    capabilities = ["text_to_speech"]
    side_effects = ["calls a paid speech API", "writes audio and alignment files"]
    idempotency_key_fields = [
        "text",
        "model",
        "model_id",
        "voice_id",
        "language",
        "output_format",
        "speed",
        "with_timestamps",
    ]

    def __init__(self):
        self.idempotency_key_fields = sorted(
            set(self.input_schema.get("properties", {})) - {"output_path"}
        )

    def get_status(self):
        return ToolStatus.AVAILABLE if os.getenv(self.credential) else ToolStatus.UNAVAILABLE

    def estimate_cost(self, inputs):
        raise PriceQuoteRequired("Obtain a current account-specific speech quote")

    def execute(self, inputs):
        try:
            validate(inputs, self.input_schema)
            key = os.getenv(self.credential)
            if not key:
                raise ValueError(self.install_instructions)
            return self.generate(inputs, key)
        except Exception as exc:
            # requests exception text may contain signed URLs; no request body/header logging.
            return ToolResult(success=False, error=f"{self.name}: {type(exc).__name__}: {exc}")

    @abstractmethod
    def generate(self, inputs, key):
        pass
