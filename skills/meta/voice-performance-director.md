# Voice Performance Director

Use this meta skill whenever a pipeline will generate narration with TTS: locally through
`tts_selector` (which ranks local voices such as `piper_tts`), or through an admitted host MCP
capability `tts` (or `voice_clone` for a cloned voice) when `tts_selector` returns a `host_mcp`
route or the user chose a connected server.

The goal is to make generated narration sound directed, not merely read. Do not
leave expressiveness as "read naturally" in a prompt. Carry a concrete voice
performance plan from script to asset generation, then verify it with a sample.

## Required Contract

Every narration-led script should include a top-level `voice_performance`
object and section-level `delivery_cues` where the schema allows it.

Top-level voice performance:

```json
{
  "performance_intent": "Warm, decisive product narrator with human pauses.",
  "pacing_profile": "conversational",
  "energy_curve": "measured hook, warmer middle, more deliberate close",
  "pause_policy": "Use short pauses after setup lines and longer pauses before reversals or important claims.",
  "provider_notes": {
    "piper_tts": "length_scale 1.08 for the measured hook; sentence_silence 0.45; split sections at reversals.",
    "host_mcp:tts": "Map arc and emphasis onto the controls this server's tool schema lists (style prompt, SSML breaks, speed); record server, model and settings."
  }
}
```

Section-level delivery cues:

```json
{
  "pace": "measured",
  "energy": "curious",
  "emphasis_words": ["not", "process"],
  "pause_before_seconds": 0.2,
  "pause_after_seconds": 0.7,
  "delivery_note": "Set up the contrast, then slow down on the final phrase.",
  "provider_text": "This is not just another tool. <break time=\"0.6s\"/> It is a process."
}
```

## Writing Rules

- Write spoken language, not essay language. Prefer short sentences, light
  contractions, and clear punctuation.
- Use silence as structure. Add a pause before reversals, after surprising
  claims, and before the final takeaway.
- Keep pause tags purposeful. Too many breaks sound theatrical and slow.
- Avoid generic directions such as "natural", "engaging", or "expressive"
  unless they are paired with exact pace, emphasis, pause, or energy cues.
- Prefer one delivery idea per section. If a section needs three emotional
  turns, split it.

## Route Mapping

- **Local (`tts_selector` -> `piper_tts`)**: there are no emotion controls, so the performance lives
  in the text and the segmentation. Use punctuation and short sentences, split sections where the
  delivery turns, and map the plan onto the parameters the tool has: `length_scale` for pace
  (above 1.0 is slower; keep changes small, about 0.9-1.15), `sentence_silence` for the gap
  between sentences, `speaker_id` / `model` for the voice. Put longer pauses between generated
  segments (`pause_before_seconds` / `pause_after_seconds`) when placing them on the timeline.
  Do not send SSML tags to a voice that reads them aloud. Voice models that are not cached are a
  `model_download` approval at Execute.
- **Host MCP `tts`**: read the server's own tool schema before writing `provider_text`. Map the
  plan onto the controls it actually lists (a natural-language style or instructions field,
  SSML breaks, speed, stability/style-type sliders) and keep values inside the ranges it
  declares; never assume a control from memory of another service. Announce server, model and
  voice before the first call; paid use needs a `paid_mcp` approval and unknown cost is never
  free. Model-specific prompting knowledge applies only when the admitted server offers that model.
- **Host MCP `voice_clone`**: needs the speaker's documented consent, and sending their voice
  sample to a remote server needs an `external_asset_transfer` approval. Record both.
- **Any route**: if the voice cannot carry a cue (no pause control, no emphasis), move the cue into
  the text (punctuation, sentence split) rather than dropping it.

## Sample Gate

Before batch narration generation:

1. Generate a sample from the most performance-sensitive section, not
   automatically the first section.
2. Verify voice, pace, pauses, emphasis, and emotional arc.
3. If the sample is flat, adjust the `voice_performance` plan or the route's
   settings before generating the rest.
4. Record the approved sample path, the route (local tool or MCP server, model,
   voice) and its settings in the asset manifest, and register the file in
   `src/storytold_video/state/production_state.py` with its SHA-256.

## Failure Conditions

Treat these as quality failures:

- A narration-led script has no `voice_performance` plan.
- Section directions only say "read naturally" or "expressive" with no concrete
  pause, emphasis, pace, or energy cue.
- TTS route (local tool or MCP server), voice, speed, or model changes after
  sample approval without a new sample and a re-logged `voice_selection` decision.
- Final narration is generated from raw script text while structured
  `provider_text` or `delivery_cues` were present.
