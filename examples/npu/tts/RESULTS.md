# TTS on the NPU: what works and what doesn't

## It works end to end

```
text -> espeak-ng (IPA) -> token ids -> encoder (CPU) -> vocoder (NPU) -> WAV
```

Steady state, measured through the web API on the frog board:

| stage | ms |
|---|---|
| phonemise (espeak-ng) | ~140 |
| encoder (`duration.onnx`, CPU via onnxruntime) | ~230 |
| vocoder (NPU, bucketed, resident) | ~384 |
| **total** | **~760** |

For 1.82 s of audio. **2.4× faster than real time**, and the compute-heavy
stage is the one on the NPU.

The split is forced by the shapes, not chosen for elegance:

- the **encoder** output length is `sum(predicted durations)` — data-dependent,
  so no static TPU graph can express it. But it is only 3.6 MB and takes ~230 ms
  on the C906.
- the **vocoder** needs static shapes, which bucketing supplies, and it is the
  expensive part — exactly the right thing to put on the accelerator.

Board requirements:

```sh
sudo apt install -y python3-numpy python3-onnxruntime espeak-ng
```

`phonemizer` is not packaged for Debian, but it is a thin wrapper over
espeak-ng, so `espeak-ng -q --ipa` does the same job.

## The model


`owensong/Inflect-Nano-v2-ONNX` — this is the right one, and better than
expected:

- `duration.onnx` 3.6 MB (encoder + duration predictor)
- `decode.onnx` 12.6 MB (flow + HiFi-GAN vocoder)
- 16.2 MB total, comfortable in the 64 MB carveout
- **Both graphs are RNG-free.** The VITS stochastic sampling is externalised as
  a `zp_noise` *input* tensor, so feeding zeros gives deterministic output.
  This is what killed Piper (`RandomNormalLike` → `UNREACHABLE` in
  `RandnLike.cpp`).
- It ships the **text frontend** (`inflect_nano_v2_frontend.py`,
  `runtime/text/`) that the vendor's own TTS sample omits entirely.

Shapes: `text_len = 2·n_phonemes + 1`, `wav_len = 256·mel_len`, 24 kHz.

## decode.onnx: the real bug was `Gather`, not bf16

**First blocker.** TPU-MLIR hit:

```
TgReverseKernel.cpp:18: Assertion `(axis == 0 || axis == 3)` failed
```

It generated four `tpu.Reverse {axis = 1}` ops from
`/flow/flows.{1,3,5,7}/Slice`, which are channel flips —
`starts=[-1], ends=[INT64_MIN], axes=[1], steps=[-1]`. The steps tensor comes
from a **Constant node**, not an initializer, so a naive scan of the graph
initializers misses them.

**The mistake that cost a day.** Replacing each flip with
`Gather(axis=1, reversed_indices)` compiles cleanly and produces a model that
runs at 7x real time — and is completely wrong. Isolated test:

```
expected:  channel 0 = 127 ... channel 127 = 0     (reversed)
NPU:       channel 0 =   0 ... channel 127 = 127   (identity!)
```

**TPU-MLIR's `Gather` on cv181x silently ignores the index vector.** It is a
pass-through. Four missing flips scramble the entire VITS flow, which is why
the output was uncorrelated (0.025) and why the spectrum lost its high band.
It looked exactly like precision loss, and it was not.

The diagnostic that separated them: feed **constant inputs** (0.5, 0.1, 1.0,
0.0 — all exact in bf16). Precision cannot change a constant-input result;
the NPU produced rms 0.0294 against the reference's 0.00415, so the fault was
structural.

**The working fix.** Express the flip as
`Transpose(1,0,2) -> Slice(axis 0, step -1) -> Transpose(1,0,2)`, because the
backend *does* support `Reverse` on axis 0. Verified in isolation first
(`ch0=127`, `ch127=0`), then applied to the vocoder.

**bf16 is fine.** After the fix:

| test | wave corr | spectrum corr |
|---|---|---|
| constant inputs | +0.9983 | 0.9993 |
| random inputs | +0.9311 | 0.9819 |
| **full text pipeline** | **+0.9468** | **0.9774** |

rms 0.0604 (reference) vs 0.0625 (NPU). What remains is bf16 rounding noise,
which is what bf16 should cost.

Runtime is unchanged at 333 ms for 224 mel frames (2.39 s of audio, 7.2x real
time).

**Lesson worth keeping:** a compiler that accepts an op and silently ignores
part of it is worse than one that rejects it. `Gather` here fails open. Any
substitution made to work around a backend limitation needs its own isolated
test before it is trusted.

## Bucketing: dynamic shapes into static ones

The vocoder's output length depends on the text, so one cvimodel per length is
useless. The standard answer is to compile a small set of static shapes and
pick the smallest that fits. That works, and it is cheap:

| mel_len | ms | audio | real-time | model size |
|---|---|---|---|---|
| 128 | 192.6 | 1.37 s | 7.1× | 7.6 MB |
| 256 | 379.3 | 2.73 s | 7.2× | 8.5 MB |
| 512 | 800.2 | 5.46 s | 6.8× | 11.3 MB |

Scaling is linear in `mel_len`, so the vocoder is compute-bound and the fixed
per-inference cost is amortised by 128 frames. `vocoder.py` picks the bucket,
zero-pads the mel inputs along the time axis, keeps `y_mask` at 1 over the
padding so the vocoder sees no hard edge, runs, and trims the output to
`mel_len × 256` samples. Verified: a 200-frame input selects the 256 bucket and
returns exactly 51200 samples.

**Keep the model resident.** The first version shelled out to `run_npz.py` per
request, which cost **3127 ms** for the same work — because
`CVI_NN_RegisterModel` allocates the weights and command buffer in ION on every
invocation. Holding the handle:

```
first call (loads model): 519 ms
second call (resident):   385 ms   = 5.5x real-time
```

An 8× difference from a purely structural change. Any web backend has to keep
the model loaded; per-request registration makes the demo feel broken.

## duration.onnx: run it on the CPU instead

TPU-MLIR rejects it — `UNREACHABLE at .../Interfaces/Range.cpp:75` — because the
duration expansion uses `Range` with a data-dependent limit, and the output
length is `sum(predicted durations)`. The three `Range` nodes are one over
`text_len` (the position mask) and two over `mel_len`, so even bucketing
`text_len` leaves the `mel_len` ones dynamic.

But the encoder does not have to run on the NPU. **`python3-onnxruntime` is
available for riscv64 in Debian** (1.21.0), and the encoder is only 3.6 MB:

```
$ sudo apt install -y python3-onnxruntime

n_phonemes=20  -> mel_len=107   encoder 137.1 ms   audio 1.14 s
n_phonemes=50  -> mel_len=278   encoder 367.0 ms   audio 2.97 s
```

367 ms on the C906 for the whole encoder. Combined with a resident vocoder at
~385 ms, a sentence synthesises in well under a second — comfortably inside the
20 s budget, and the expensive part (the vocoder) is the part on the NPU.

That is the right split: **encoder on the CPU, vocoder on the NPU**, because
the vocoder is the compute-heavy stage and the encoder is small and
shape-dynamic.

(The Debian `onnxruntime` package prints a wall of duplicate-schema
registration errors on import. They are harmless noise, not failures.)

## Original note: why the NPU path is blocked

```
UNREACHABLE executed at .../Interfaces/Range.cpp:75
```

The `Range` op comes from the duration expansion, and the output length is
`sum(predicted durations)` — data-dependent. A static-shape graph cannot
express it. This is the architecture, not a toolchain bug.

And it matters because the "duration" model is also the **encoder**: it
produces `m_p_exp` and `logs_p_exp`, which the vocoder needs. It cannot simply
be dropped.

Workaround: cut the graph at the encoder output (shape `[1,128,text_len]`,
static), compute durations on the CPU — even a flat "N frames per phoneme"
gives robotic but intelligible prosody — expand, and feed the fixed-`mel_len`
vocoder. That turns the unsolvable dynamic op into a CPU-side loop.

## Where that leaves the demo

| stage | status |
|---|---|
| text → phonemes → token ids | available (`inflect_nano_v2_frontend.py` + `runtime/text/`) |
| encoder (`duration.onnx`) | **blocked** by `Range`; needs a graph cut |
| vocoder (`decode.onnx`) | **compiles and runs at 7.2× real time**, but bf16 output is degraded |
| web plumbing | done — `server.py` + `synth.py`, stub backend |

Two independent problems, both real, neither fatal:

1. The encoder needs surgery to become static.
2. The vocoder needs more precision than the TPU offers, or a vocoder that
   tolerates bf16 better.

For (2) the honest next test is to quantify how much of the degradation is
audible — spectrum correlation 0.59 with the top two octaves gutted is very
likely muffled speech rather than noise, but that is a guess until someone
listens.

## Reproducing

```sh
# host
python3 -c "..."                 # see the Gather surgery above
model_transform --model_name dec2 --model_def decode_noflip.onnx \
  --input_shapes [[1,128,224],[1,128,224],[1,1,224],[1,128,224],[1]] \
  --test_input dec_in.npz --test_result dec_ref.npz --mlir dec2.mlir
model_deploy --mlir dec2.mlir --chip cv181x --quantize BF16 \
  --model dec2_bf16.cvimodel --skip_validation

# board
sudo apt install -y python3-numpy
sudo python3 run_npz.py dec2_bf16.cvimodel voc_in.npz out.npz 10
```
