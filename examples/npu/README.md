# NPU (TPU) examples

Work in progress. This directory holds everything for the SG2000's neural
accelerator — the Cvitek "TPU", internally `bm1822`, 0.5 TOPS INT8.

The board is a Milk-V Duo S running the `scpcom` Debian image. It ships the
full Cvitek runtime (`libcviruntime`, `libcvikernel`, the TDL SDK, ~60 sample
binaries) but **no models**, and its device tree declares a zero-sized ION
carveout, so the vendor stack cannot allocate memory. See
[`../../hints/tpu.md`](../../hints/tpu.md) for the full write-up.

## Layout

```
examples/npu/
  setup-tools.sh     bootstrap the host-side compiler into tools/ (gitignored)
  smoke/             toolchain check: tiny ONNX -> .cvimodel, no board needed
  probe/             board check: can the runtime allocate?
  run/               run a .cvimodel through bare CVI_NN (no camera, no VPSS)
  models/            model data; gitignored, populated by fetch scripts
```

## Toolchain

The compiler is **TPU-MLIR**, and it runs on the host (x86-64), not the board.
`setup-tools.sh` installs it into `tools/`, which is gitignored:

```sh
./examples/npu/setup-tools.sh
./examples/npu/smoke/smoke.sh      # verify
```

That leaves `tools/venv/bin/` holding `model_transform`, `model_deploy`,
`model_tool`, `run_calibration`, `model_runner`, `tpuc-opt` and friends.

The install has sharp edges, all handled by the script — worth knowing about
because they are not documented anywhere upstream:

- `tpu-mlir` requires Python `>=3.10,<3.11`, so the system Python (3.12) is
  not usable. `uv` installs a private 3.10.
- It pins `opencv-python-headless==4.8.0.74`, which PyPI has **yanked**.
  `uv` refuses yanked versions outright, so the install has to go through pip.
- `tpu_mlir/__init__.py` imports `pkg_resources`, which setuptools removed in
  v80. The wheel installs setuptools 84 and then fails to import itself.
- It pins `numpy==1.24.3`; installing `onnx` unpinned drags in numpy 2 and
  breaks `cv2` and the MLIR bindings.
- `model_transform` imports `torch` unconditionally, even for ONNX input.
- The wheel bundles glibc 2.35 and puts it on `LD_LIBRARY_PATH`, which shadows
  a newer host libc and kills every subprocess with `GLIBC_2.36 not found`.

## Manuals

Vendor documents live in `pdfs/` and `docs/`; see
[`../../docs/README.md`](../../docs/README.md).

The one that matters most for the NPU is not a PDF — it is TPU-MLIR's own
CV18xx appendix, which documents the conversion flow for this exact chip
family. With the toolchain installed it is at
`tools/venv/lib/python3.10/site-packages/tpu_mlir/`, and upstream at
`docs/quick_start/source_en/Appx.02_cv18xx_guide.rst`.

## What the compiler accepts

From `model_deploy --help`, this build supports `--chip cv181x` (our SoC)
alongside `cv180x`, `cv182x`, `cv183x`, `cv184x`, `cv186x` and the `bm`/`sg`
parts.

- **Input:** ONNX or Caffe. Not TFLite. PyTorch goes via `jit.trace` -> ONNX.
- **Quantisation:** `INT8` (symmetric or `--asymmetric`), `BF16`, `F16`.
  No FP32.
- **Shapes:** static only. One `.cvimodel` per shape; `--merge_weight` plus
  `model_tool --combine` shares weights across several.
- **Footprint:** `model_tool --info x.cvimodel` reports
  `CviModel Need ION Memory Size` — the working set the board has to find.

## Status

- [x] Manuals filed
- [x] Host toolchain installed and verified: tiny ONNX -> `cv181x` BF16
      `.cvimodel` in 6 KB, footprint 0.02 MB
- [x] Board probed — on a **stock** image nothing can run: `CVI_RT_Init`
      succeeds, the first `CVI_RT_MemAlloc(4096)` fails on the empty carveout
      and the vendor library `assert`s instead of returning an error. See
      [`probe/RESULTS.md`](probe/RESULTS.md).
- [x] Image fixed — new `SECOND_CPU=arduino-tpu` personality gives the board a
      64 MiB ION carveout while leaving the C906L to remoteproc. See
      [`npu-slides/bringup.md`](../../npu-slides/bringup.md).
- [x] Models running: `scrfd_768_432_int8` at 9.52 ms (105 FPS), and our own
      898-param convnet at 0.28 ms.
- [ ] Which TTS model, if any, survives conversion

**Known risk, unverified:** this TPU-MLIR emits `Cvimodel Version: 1.4.0`,
while the board's runtime is from the `cvitek-tpusdk-duos` 2024.12 package. If
the board rejects the model, `model_deploy --model_version` can target an
older format, and `CVI_NN_GetModelVersion` on the board will say what it
supports.
