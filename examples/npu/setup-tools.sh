#!/usr/bin/env bash
#
# Bootstrap the TPU-MLIR toolchain into tools/ (gitignored).
#
# Everything here is host-side (x86-64). The board only ever receives
# compiled .cvimodel files and small C programs.
#
#   ./examples/npu/setup-tools.sh
#
set -euo pipefail
cd "$(dirname "$0")/../.."   # repo root

export UV_CACHE_DIR=$PWD/tools/.uv-cache
export UV_PYTHON_INSTALL_DIR=$PWD/tools/python
export PIP_CACHE_DIR=$PWD/tools/.pip-cache
mkdir -p tools

if [ -x tools/venv/bin/model_deploy ]; then
    echo "tools/venv already exists; remove it to reinstall." >&2
    exit 0
fi

echo "== python 3.10 (tpu-mlir requires >=3.10,<3.11) =="
uv python install 3.10
uv venv --seed --python 3.10 tools/venv
PY=tools/venv/bin/python

# Use pip, not uv: tpu-mlir pins opencv-python-headless==4.8.0.74, which PyPI
# has yanked, and uv refuses to resolve yanked versions. pip warns and goes on.
echo "== tpu-mlir (311 MB wheel) =="
$PY -m pip install --no-input tpu-mlir

# tpu_mlir/__init__.py imports pkg_resources, which setuptools dropped in v80.
echo "== setuptools<80 (for pkg_resources) =="
$PY -m pip install --no-input "setuptools<80"

# Undeclared runtime imports.
echo "== undeclared deps =="
$PY -m pip install --no-input psutil flatbuffers loguru pydot pydotplus \
    intervaltree jinja2 fire astunparse

# tpu-mlir pins numpy==1.24.3 and protobuf==3.20.3; the onnx stack must be
# pinned to versions that coexist with numpy 1.x, or cv2 and the MLIR bindings
# fail with "_ARRAY_API not found".
echo "== onnx stack pinned for numpy 1.24 =="
$PY -m pip install --no-input "numpy==1.24.3" "protobuf==3.20.3" \
    "onnx==1.14.1" "onnxruntime==1.17.3" "onnxsim==0.4.36"

# model_transform -> transform/OnnxOpt.py imports torch unconditionally.
# CPU-only wheel, --no-deps so it cannot drag numpy 2 back in.
echo "== torch (cpu) =="
$PY -m pip install --no-input --no-deps \
    --index-url https://download.pytorch.org/whl/cpu torch

# The wheel bundles glibc 2.35 (Ubuntu 22.04) and puts it on LD_LIBRARY_PATH.
# On a newer host that shadows the real libc and every child process dies with
# "version `GLIBC_2.36' not found". The host libc is newer and backward
# compatible, so move the bundled copies out of the loader's way.
echo "== disabling bundled glibc =="
TP=tools/venv/lib/python3.10/site-packages/tpu_mlir/lib/third_party
mkdir -p "$TP/.disabled-glibc"
for f in libc.so.6 libm.so.6 libpthread.so.0; do
    if [ -f "$TP/$f" ]; then
        mv "$TP/$f" "$TP/.disabled-glibc/$f"
        echo "   moved aside $f"
    fi
done

echo
echo "done. verify with:"
echo "  tools/venv/bin/model_deploy --help"
echo "  ./examples/npu/smoke/smoke.sh"
