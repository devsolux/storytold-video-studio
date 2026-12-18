"""upscale and face_restore fail when the result image cannot be written.

cv2.imwrite reports a failed write (an unknown extension, a full disk, an unwritable
folder) by returning False, not by raising. Its result was ignored, so the tools
reported success with an output file that does not exist. The image stack (cv2,
torch, gfpgan, realesrgan) is faked: none of it is installed in the test environment.
"""

from __future__ import annotations

import sys
import types

import pytest

from storytold_video.tools.enhancement import upscale as upscale_module
from storytold_video.tools.enhancement.face_restore import FaceRestore
from storytold_video.tools.enhancement.upscale import Upscale

pytestmark = pytest.mark.usefixtures("model_downloads_authorized")


class _Image:
    shape = (64, 64, 3)


def _fake_cv2(writes: bool):
    cv2 = types.ModuleType("cv2")
    cv2.IMREAD_COLOR = 1
    cv2.IMREAD_UNCHANGED = -1
    cv2.writes: list[str] = []

    def imwrite(path, image):
        cv2.writes.append(path)
        if writes:
            with open(path, "wb") as fh:
                fh.write(b"png")
        return writes

    cv2.imread = lambda path, flag=None: _Image()
    cv2.imwrite = imwrite
    return cv2


@pytest.fixture
def image_stack(monkeypatch):
    def install(writes: bool):
        cv2 = _fake_cv2(writes)
        monkeypatch.setitem(sys.modules, "cv2", cv2)

        torch = types.ModuleType("torch")
        torch.device = lambda name: name
        monkeypatch.setitem(sys.modules, "torch", torch)

        gfpgan = types.ModuleType("gfpgan")

        class GFPGANer:
            def __init__(self, model_path, upscale, arch, bg_upsampler=None, **kw):
                pass

            def enhance(self, img, **kw):
                return [], [object()], _Image()

        gfpgan.GFPGANer = GFPGANer
        monkeypatch.setitem(sys.modules, "gfpgan", gfpgan)

        import storytold_video.tools.video._shared as shared

        monkeypatch.setattr(shared, "get_torch_device", lambda: "cpu")
        return cv2

    return install


@pytest.fixture
def fake_upsampler(monkeypatch):
    class Upsampler:
        def enhance(self, img, outscale=4):
            return _Image(), None

    monkeypatch.setattr(Upscale, "_build_upsampler", lambda self, *a, **kw: Upsampler())
    monkeypatch.setattr(Upscale, "get_status", lambda self: upscale_module.ToolStatus.AVAILABLE)


def test_face_restore_fails_when_the_image_is_not_written(image_stack, tmp_path):
    image_stack(writes=False)
    source = tmp_path / "face.png"
    source.write_bytes(b"png")
    out = tmp_path / "restored.xyz"

    result = FaceRestore().execute({"input_path": str(source), "output_path": str(out)})

    assert result.success is False
    assert str(out) in result.error


def test_face_restore_succeeds_when_the_image_is_written(image_stack, tmp_path):
    image_stack(writes=True)
    source = tmp_path / "face.png"
    source.write_bytes(b"png")
    out = tmp_path / "restored.png"

    result = FaceRestore().execute({"input_path": str(source), "output_path": str(out)})

    assert result.success, result.error
    assert out.is_file()


def test_upscale_image_fails_when_the_image_is_not_written(image_stack, fake_upsampler, tmp_path):
    image_stack(writes=False)
    source = tmp_path / "still.png"
    source.write_bytes(b"png")
    out = tmp_path / "big.xyz"

    result = Upscale().execute({"input_path": str(source), "output_path": str(out)})

    assert result.success is False
    assert str(out) in result.error


def test_upscale_video_fails_when_a_frame_is_not_written(
    image_stack, fake_upsampler, tmp_path, monkeypatch
):
    image_stack(writes=False)
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"mp4")

    def fake_ffmpeg(self, cmd, **kwargs):
        if cmd[0] == "ffmpeg" and "frame_%06d.png" in cmd[-1]:  # frame extraction
            from pathlib import Path

            frames = Path(cmd[-1]).parent
            for i in (1, 2):
                (frames / f"frame_{i:06d}.png").write_bytes(b"png")
        return types.SimpleNamespace(returncode=0, stdout="{}", stderr="")

    monkeypatch.setattr(Upscale, "run_command", fake_ffmpeg)
    monkeypatch.setattr(Upscale, "_get_video_fps", lambda self, path: 25.0)

    result = Upscale().execute(
        {"input_path": str(source), "output_path": str(tmp_path / "big.mp4")}
    )

    assert result.success is False
    assert "frame_000001.png" in result.error
