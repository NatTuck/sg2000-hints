#!/usr/bin/env bash
#
# Toolchain smoke test: ONNX -> MLIR -> cvimodel for cv181x.
#
# Proves the host-side compiler works end to end without touching the board.
# All output lands in smoke/out/ (gitignored).
#
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$(cd ../../.. && pwd)
V=$ROOT/tools/venv/bin
PY=$V/python

if [ ! -x "$V/model_deploy" ]; then
    echo "toolchain missing; run examples/npu/setup-tools.sh first" >&2
    exit 1
fi

mkdir -p out
cd out

echo "== generate tiny.onnx =="
$PY ../mk_onnx.py

echo "== onnx -> mlir =="
$V/model_transform --model_name tiny --model_def tiny.onnx \
    --input_shapes [[1,3,32,32]] \
    --mlir tiny.mlir

echo "== mlir -> cvimodel (cv181x, bf16) =="
$V/model_deploy --mlir tiny.mlir --chip cv181x --quantize BF16 \
    --model tiny_cv181x_bf16.cvimodel

echo "== footprint =="
$V/model_tool --info tiny_cv181x_bf16.cvimodel

echo
echo "ok: $(pwd)/tiny_cv181x_bf16.cvimodel"
