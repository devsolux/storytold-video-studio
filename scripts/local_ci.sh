#!/usr/bin/env bash
# Local CI: the checks that used to run on GitHub Actions, run on this machine.
#
#   scripts/local_ci.sh matrix [VERSION...]  per Python: fresh venv, make install-dev,
#                                            pip check, make lint, make format-check, make test,
#                                            make verify-package
#   scripts/local_ci.sh floor                the wheel advertises Requires-Python >=3.11
#                                            and pip on Python 3.10 refuses it
#   scripts/local_ci.sh extras [VERSION...]  per Python: the gpu and tts extras in fresh
#                                            venvs, pip check and an import smoke test
#
# Called by `make ci-matrix`, `make check-python-floor` and `make ci-extras`.
# Every venv is recreated under $CI_DIR (default .ci). A version keeps going after
# another fails; the exit status is non-zero if any check failed. Step output goes
# to $CI_DIR/logs/, and the tail of a failing log is printed.
#
# Environment:
#   CI_DIR          where venvs and logs go (default .ci)
#   GPU_EXTRA_INDEX extra package index for the gpu extra, e.g.
#                   https://download.pytorch.org/whl/cpu on a Linux host without a GPU
set -uo pipefail

cd "$(dirname "$0")/.."
CI_DIR="${CI_DIR:-.ci}"
LOG_DIR="$CI_DIR/logs"
DEFAULT_PYTHONS=(3.11 3.12 3.13 3.14 3.15)
# Trust floor for pip's bundled certifi; keep in step with the Makefile's bootstrap.
PIP_FLOOR='pip>=26.3.1'
# A venv selected by the caller must not stand in for the matrix interpreter.
unset VIRTUAL_ENV CONDA_PREFIX

mkdir -p "$LOG_DIR"
RESULTS=()
FAILED=0

venv_python() {
    if [ -x "$1/bin/python" ]; then printf '%s/bin/python' "$1"; else printf '%s/Scripts/python.exe' "$1"; fi
}

# step LABEL NAME COMMAND...: run COMMAND with its output in a log, record PASS/FAIL.
step() {
    local label="$1" name="$2"; shift 2
    local log="$LOG_DIR/$label-$name.log"
    if "$@" >"$log" 2>&1; then
        RESULTS+=("PASS  $label  $name")
        printf '  PASS  %s\n' "$name"
        return 0
    fi
    RESULTS+=("FAIL  $label  $name  ($log)")
    printf '  FAIL  %s (log: %s)\n' "$name" "$log"
    tail -n 40 "$log" | sed 's/^/        /'
    FAILED=1
    return 1
}

# fresh_venv VERSION DIR: recreate DIR with Python VERSION (uv when available, as
# `make venv` does) and fail unless the venv really runs that minor version.
fresh_venv() {
    # Only ever recreate a directory this script owns.
    case "$2" in "$CI_DIR"/?*) ;; *) echo "refusing to recreate $2 (outside $CI_DIR)"; return 1 ;; esac
    rm -rf "$2"
    make --no-print-directory venv PYTHON_VERSION="$1" VENV_DIR="$2" || return 1
    "$(venv_python "$2")" -c "import sys; v = '%d.%d' % sys.version_info[:2]; print(sys.executable, sys.version); sys.exit(0 if v == '$1' else 'venv runs Python ' + v + ', expected $1: install Python $1 (uv python install $1)')"
}

run_matrix() {
    local v venv py
    for v in "$@"; do
        echo "==> Python $v"
        venv="$CI_DIR/venv-$v"
        step "$v" venv fresh_venv "$v" "$venv" || continue
        py="$(venv_python "$venv")"
        step "$v" install-dev make --no-print-directory install-dev PYTHON_VERSION="$v" VENV_DIR="$venv" || continue
        step "$v" pip-check "$py" -m pip check || continue
        step "$v" lint make --no-print-directory lint PYTHON_VERSION="$v" VENV_DIR="$venv" || continue
        step "$v" format-check make --no-print-directory format-check PYTHON_VERSION="$v" VENV_DIR="$venv" || continue
        step "$v" test make --no-print-directory test PYTHON_VERSION="$v" VENV_DIR="$venv" || continue
        step "$v" verify-package make --no-print-directory verify-package PYTHON_VERSION="$v" VENV_DIR="$venv" || continue
    done
}

build_wheel() {
    local py
    py="$(venv_python "$CI_DIR/floor-build")"
    rm -rf "$CI_DIR/floor-dist"
    # sdist first, then the wheel from it: a direct --wheel build would leave
    # setuptools' build/ tree (with a second native catalog) in the checkout.
    "$py" -m pip install "$PIP_FLOOR" 'build>=1.6.1,<2' &&
        "$py" -m build --outdir "$CI_DIR/floor-dist" .
}

check_metadata() {
    "$(venv_python "$CI_DIR/floor-build")" - "$CI_DIR"/floor-dist/storytold_video-*.whl <<'EOF'
import sys, zipfile
wheel = zipfile.ZipFile(sys.argv[1])
name = next(n for n in wheel.namelist() if n.endswith(".dist-info/METADATA"))
lines = wheel.read(name).decode().splitlines()
print(sys.argv[1], [line for line in lines if line.startswith("Requires-Python:")])
sys.exit(0 if "Requires-Python: >=3.11" in lines else "wheel does not advertise Requires-Python: >=3.11")
EOF
}

# --no-deps: the refusal must come from the wheel's own Requires-Python, not from a
# dependency that also dropped 3.10 (FastAPI 0.168 has).
check_py310_refuses() {
    local py out
    py="$(venv_python "$CI_DIR/py310")"
    if out="$("$py" -m pip install --disable-pip-version-check --no-deps "$CI_DIR"/floor-dist/storytold_video-*.whl 2>&1)"; then
        echo "$out"
        echo "ERROR: the wheel installed on Python 3.10"
        return 1
    fi
    echo "$out"
    grep -E "Package 'storytold-video' requires a different Python: 3\.10\.[0-9]+ not in '>=3\.11'" <<<"$out"
}

run_floor() {
    echo "==> Python floor"
    step floor build-venv fresh_venv 3.11 "$CI_DIR/floor-build" || return
    step floor build-wheel build_wheel || return
    step floor wheel-metadata check_metadata || return
    step floor py310-venv fresh_venv 3.10 "$CI_DIR/py310" || return
    step floor py310-refuses check_py310_refuses
}

install_extra() {
    local py="$1" extra="$2"
    "$py" -m pip install "$PIP_FLOOR" || return 1
    if [ "$extra" = gpu ] && [ -n "${GPU_EXTRA_INDEX:-}" ]; then
        "$py" -m pip install -e ".[gpu]" --extra-index-url "$GPU_EXTRA_INDEX"
    else
        "$py" -m pip install -e ".[$extra]"
    fi
}

smoke_gpu() {
    "$1" - <<'EOF'
import diffusers, torch, torchaudio, torchvision, transformers
from torchvision.ops import nms
boxes = torch.tensor([[0.0, 0.0, 10.0, 10.0], [1.0, 1.0, 10.0, 10.0]])
assert nms(boxes, torch.tensor([0.9, 0.8]), 0.5).tolist() == [0]
assert torchaudio.functional.resample(torch.rand(1, 160), 16000, 8000).shape == (1, 80)
for name in ("WanPipeline", "LTXPipeline", "CogVideoXPipeline", "AutoPipelineForText2Image", "BitsAndBytesConfig"):
    getattr(diffusers, name)
from transformers import CLIPModel, CLIPProcessor  # noqa: F401
mps = getattr(torch.backends, "mps", None)
print(torch.__version__, torchvision.__version__, torchaudio.__version__, diffusers.__version__,
      transformers.__version__, "cuda" if torch.cuda.is_available() else "mps" if mps and mps.is_available() else "cpu")
EOF
}

smoke_tts() {
    "$1" -c "import onnxruntime; from piper import PiperVoice; print(onnxruntime.__version__)" &&
        "$(dirname "$1")/piper" --help >/dev/null
}

run_extras() {
    local v extra venv py label
    for v in "$@"; do
        for extra in gpu tts; do
            label="$extra-$v"
            echo "==> Extra $extra on Python $v"
            # piper-tts needs onnxruntime, which has no CPython 3.15 wheels yet
            # (microsoft/onnxruntime#33271): record the result without failing the run.
            if [ "$extra" = tts ] && [ "$v" = 3.15 ]; then
                if (fresh_venv "$v" "$CI_DIR/extra-$label" && install_extra "$(venv_python "$CI_DIR/extra-$label")" tts) \
                    >"$LOG_DIR/$label-install.log" 2>&1; then
                    RESULTS+=("XPASS $label  install (onnxruntime now installs on 3.15: drop this exception)")
                    echo "  XPASS install: onnxruntime now installs on 3.15; drop the exception in scripts/local_ci.sh"
                else
                    RESULTS+=("XFAIL $label  install (expected: onnxruntime has no cp315 wheels)")
                    echo "  XFAIL install (expected: onnxruntime has no cp315 wheels; log: $LOG_DIR/$label-install.log)"
                fi
                continue
            fi
            venv="$CI_DIR/extra-$label"
            step "$label" venv fresh_venv "$v" "$venv" || continue
            py="$(venv_python "$venv")"
            step "$label" install install_extra "$py" "$extra" || continue
            step "$label" pip-check "$py" -m pip check || continue
            step "$label" smoke "smoke_$extra" "$py" || continue
        done
    done
}

cmd="${1:-}"
[ $# -gt 0 ] && shift
versions=("$@")
[ ${#versions[@]} -eq 0 ] && versions=("${DEFAULT_PYTHONS[@]}")
case "$cmd" in
    matrix) run_matrix "${versions[@]}" ;;
    floor) run_floor ;;
    extras) run_extras "${versions[@]}" ;;
    *) echo "usage: $0 matrix|floor|extras [VERSION...]" >&2; exit 2 ;;
esac

echo
echo "==> Summary"
# Guarded: bash 3.2 (macOS /bin/bash) treats an empty array as unset under set -u.
[ ${#RESULTS[@]} -gt 0 ] && printf '  %s\n' "${RESULTS[@]}"
exit "$FAILED"
