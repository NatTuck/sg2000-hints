# Vendor manuals

Documents we keep locally so the notes and slides can cite primary sources
rather than blog posts. Downloaded, not written by us — check the licence in
each before redistributing outside the course.

Paths below are relative to the repository root.

## SoC

| file | what it is | why it matters |
|---|---|---|
| `pdfs/sg2000_trm_en.pdf` | SG2000 Technical Reference Manual | The authoritative source for the chip: the 0.5 TOPS INT8 TPU, `clk_tpu = fpll/3 = 500 MHz`, the `tiu`/`tdma` register blocks at `0xc100000`/`0xc101000`, the clock tree, the memory map. Everything else is commentary. |
| `docs/sg200x-software-developers-manual-en.md` | SG200x Software Developer's Manual | The SDK layout and the library inventory — names `cviruntime`, `cvikernel`, `cvibuilder`, `cvimath` and what each layer is for. Useful for orienting in `/mnt/system`. |

## NPU

| file | what it is | why it matters |
|---|---|---|
| `pdfs/tdl-sdk-software-development-guide-en.pdf` | TDL SDK Development Guide | The turnkey layer: face, YOLO, pose, OCR pipelines, and the `cvi_tdl` API that the ~60 sample binaries on the board are built on. |

Not filed here, because it ships inside the toolchain rather than as a
document: TPU-MLIR's **CV18xx appendix**
(`docs/quick_start/source_en/Appx.02_cv18xx_guide.rst` upstream, and inside
`tools/venv` once `examples/npu/setup-tools.sh` has run). It is the only
document that describes converting a model for this exact chip, and it is the
one we actually use.

## Sources

- <https://github.com/sophgo/sophgo-doc> — SG200X manual and TRM
- <https://github.com/milkv-duo/cvitek-tdl-sdk-sg200x> — TDL SDK guide, headers,
  and prebuilt `cv181x` cvimodels
- <https://github.com/sophgo/tpu-mlir> — the compiler
- <https://milkv.io/docs/duo/application-development/tpu/tpu-introduction> —
  Milk-V's TPU page (thin; points at the TDL SDK)
