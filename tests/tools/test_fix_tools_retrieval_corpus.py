"""Corpus.load maps clip ids to embedding rows; Corpus.save never leaves a half-written file.

load() mapped each id to its line number in index.jsonl while skipping blank lines,
so one blank line shifted every later id onto the next record (get("b") returned
"c"). save() wrote the embedding arrays in place, so a crash mid-write left a
truncated embeddings.npy.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from storytold_video.retrieval import corpus as corpus_module
from storytold_video.retrieval.corpus import EMBED_DIM, ClipRecord, Corpus


def _record(clip_id: str) -> ClipRecord:
    return ClipRecord(
        clip_id=clip_id,
        source="pexels",
        source_id=clip_id,
        source_url=f"https://example.com/{clip_id}",
        local_path=f"clips/{clip_id}.mp4",
    )


def _corpus(tmp_path, ids=("a", "b", "c")) -> Corpus:
    corp = Corpus(tmp_path / "corpus")
    for i, clip_id in enumerate(ids):
        vec = np.zeros(EMBED_DIM, dtype=np.float32)
        vec[i] = 1.0
        corp.add(_record(clip_id), vec, vec)
    corp.save()
    return corp


def test_blank_lines_in_the_index_do_not_shift_ids(tmp_path):
    corp = _corpus(tmp_path)
    rows = [json.dumps(json.loads(line)) for line in corp.index_path.read_text().splitlines()]
    corp.index_path.write_text("\n".join([rows[0], "", rows[1], "   ", rows[2]]) + "\n")

    loaded = Corpus(corp.corpus_dir)
    loaded.load()

    assert len(loaded) == 3
    for clip_id in ("a", "b", "c"):
        assert loaded.get(clip_id).clip_id == clip_id
        row = loaded._id_to_row[clip_id]
        assert loaded.clip_embeddings[row].argmax() == "abc".index(clip_id)


def test_a_crash_while_saving_embeddings_keeps_the_previous_file(tmp_path, monkeypatch):
    corp = _corpus(tmp_path)
    corp.add(_record("d"), np.ones(EMBED_DIM, dtype=np.float32), np.ones(EMBED_DIM, np.float32))

    def crash_mid_write(file, arr, *args, **kwargs):
        if hasattr(file, "write"):
            file.write(b"\x93NUMPY partial")
        else:
            with open(file, "wb") as fh:
                fh.write(b"\x93NUMPY partial")
        raise OSError("No space left on device")

    monkeypatch.setattr(corpus_module.np, "save", crash_mid_write)
    with pytest.raises(OSError):
        corp.save()
    monkeypatch.undo()

    assert np.load(corp.embed_path).shape == (3, EMBED_DIM)
    assert np.load(corp.tag_embed_path).shape == (3, EMBED_DIM)
    assert not list(corp.corpus_dir.glob("*.tmp"))
    reloaded = Corpus(corp.corpus_dir)
    reloaded.load()  # the new index row has no embedding yet: truncated to 3
    assert [r.clip_id for r in reloaded.records] == ["a", "b", "c"]
