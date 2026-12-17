# Music-led edit

A music-led edit cuts a set of supplied clips to one song: the music sets the rhythm, the pictures
follow it. storytold-video builds it natively, with FilmCraft owning the timeline and the export.
Use `audio_energy` to identify louder and quieter sections. Listen for beat
positions and set the proposed cut times before handing the edit to FilmCraft.

## When this shape fits

An uncomplicated, full-song edit from footage the user already chose: one music file, a set of
supplied clips, no reference matching, narration, titles or semantic clip selection. For authored
compositions, mixed media or reference-guided edits, use the normal cinematic or documentary
pipeline.

## Native route

1. **Analyse the music.** `audio_energy` returns energy sections. Use them, plus listening and
   `audio_probe` for duration, to mark phrase boundaries and the strongest downbeats. These are cut
   *suggestions*. The agent decides the final times and records them in `edit_decisions`.
2. **Plan the cuts.** Cut on beats or half-beats, hold longer at phrase starts, and use shorter shots
   in dense sections. Reuse clips with varying source offsets (`cuts[].in_seconds`) when the song
   outlasts the footage, and balance reuse so no clip dominates.
3. **Choose the frame.** Pick the delivery aspect ratio from the brief; if the user wants "auto",
   take the ratio closest to the majority of the source clips. Mismatched clips keep their full
   frame (`cuts[].transform.scale` to fit) rather than being cropped silently; crop only with an
   explicit `cuts[].transform.crop`. A backing colour behind a fitted clip is not planned
   (`backgroundColor` lands in the plan's `unapplied` list), so check those frames.
4. **Set the audio.** Put the song in `audio.music` (`asset_id`, `volume`, `fade_in_seconds` /
   `fade_out_seconds`, `start_seconds`, `source_in_seconds`, `end_seconds`) and choose
   `audio.source_audio` (`mute` for a pure music edit, `keep` when the clips' own sound should play
   under the song). `loop` is refused by the planner: supply a bed long enough for the programme.
5. **Compose natively.** Write `edit_decisions` with `render_runtime: "native"`, then follow
   `skills/native/filmcraft-composition.md`: `video_compose` `plan` → `preflight` → the host runs the
   FilmCraft steps (`timeline.place` at the chosen times, the song on the music track) → `verify`.
   The full song is never silently shortened; if it must be, say so and get approval.
6. **Check the result.** Sample frames around several cuts and confirm, by ear and with
   `audio_energy`, that cuts land on the intended beats. Report the measured spread honestly; cut
   placement is planned by hand, so precision depends on step 2.

## What is not available

- Automatic beat-grid detection and automatic cut placement: use `audio_energy` sections and
  agent-proposed cut times, as above.
- Side files describing the beat map: the native plan (`renders/native_composition_plan.json`) and
  the FilmCraft project are the record.

See the [capability matrix](CAPABILITY_MATRIX.md) and the
[FilmCraft composition workflow](../skills/native/filmcraft-composition.md).
