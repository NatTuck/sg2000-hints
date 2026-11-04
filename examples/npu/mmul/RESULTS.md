# Matrix multiply: CPU vs NPU

Board: `debian@duos-frog-9f7f` (SG2000, `SECOND_CPU=arduino-tpu`, 64 MiB ION
carveout). Compiler: TPU-MLIR 1.30.2, `--chip cv181x`. CPU: single C906 at
1050 MHz (measured with `rdcycle`).

Operands are integers in [-8,7] so both the bf16 conversion and the int8
representation are exact and the reference is computable in int64.

## Only compare like with like

NPU bf16 and NPU int8 compute **different functions** — one rounds to bf16 on
output, the other quantises to int8. Comparing an NPU bf16 model against a CPU
int8 kernel is meaningless. The valid pairings are:

- **bf16:** NPU bf16 ↔ CPU `bfv` / `bfs`
- **int8:** NPU int8 ↔ CPU `i8v` / `i8s`

An earlier version of this document had an "NPU bf16 vs CPU int8" column. It
was wrong and its conclusions were withdrawn.

## Results

All times in ms.

| N | NPU bf16 | NPU int8 | CPU i8v | CPU i8s | CPU bfv | CPU bfs |
|---|---|---|---|---|---|---|
| 32 | 0.25 | 0.34 | 0.05 | 0.15 | 0.18 | 0.23 |
| 64 | 0.28 | 0.56 | 0.38 | 1.22 | 1.49 | 1.96 |
| 128 | 0.39 | 1.36 | 3.93 | 9.91 | 11.87 | 14.40 |
| 256 | 0.95 | 4.65 | 26.43 | 94.24 | 114.41 | 133.53 |
| 512 | 4.49 | 18.25 | 220.76 | 916.86 | 2295.38 | 1976.07 |

### bf16 — NPU vs CPU `bfv` (bit-identical output)

| N | NPU | CPU | who wins |
|---|---|---|---|
| 32 | 0.25 | 0.18 | **CPU, 1.4×** |
| 64 | 0.28 | 1.49 | NPU, 5.3× |
| 128 | 0.39 | 11.87 | NPU, 30× |
| 256 | 0.95 | 114.41 | NPU, 120× |
| 512 | 4.49 | 2295.38 | NPU, 511× |

### int8 — NPU vs CPU `i8v` (exact int32 vs one-step quantised)

| N | NPU | CPU | who wins |
|---|---|---|---|
| 32 | 0.34 | 0.05 | **CPU, 6.8×** |
| 64 | 0.56 | 0.38 | **CPU, 1.5×** |
| 128 | 1.36 | 3.93 | NPU, 2.9× |
| 256 | 4.65 | 26.43 | NPU, 5.7× |
| 512 | 18.25 | 220.76 | NPU, 12× |

## The two findings worth a slide

**1. The NPU loses below N≈64 (bf16) and N≈128 (int8).** Its fixed per-inference
cost is ~0.25–0.35 ms, so any matmul that takes the CPU less than that is a
CPU win. The accelerator only pays once there is enough work to amortise the
launch, which is the same ~0.3 ms overhead measured on the very first model we
ran.

**2. int8 is 1.4–4.9× SLOWER than bf16 on the NPU.** Reproducible across all
five sizes and over repeated runs:

| N | bf16 | int8 | int8 penalty |
|---|---|---|---|
| 32 | 0.25 | 0.34 | 1.4× |
| 64 | 0.28 | 0.56 | 2.0× |
| 128 | 0.39 | 1.36 | 3.5× |
| 256 | 0.95 | 4.65 | 4.9× |
| 512 | 4.49 | 18.25 | 4.1× |

This inverts the marketing. INT8 is the headline "0.5 TOPS" mode, and it is
the *slower* path here. The tensor map hints at why: the int8 model needs two
routines (TPU matmul → int8 intermediate → requantise/dequantise to fp32),
whereas the bf16 model is one routine. But that extra stage is over 65k
elements and should be cheap, so the cost is more likely in how the int8
matmul is tiled or which accumulator path it selects. **Cause not yet
identified** — this needs a look at the emitted TPU dialect before it goes on
a slide as an explanation.

Consequence: the NPU's advantage over the CPU is 511× in bf16 but only 12× in
int8, because the CPU has a genuinely good int8 path (16 lanes, widening MAC)
while the NPU's int8 path is underperforming.

## Correctness

| pairing | reference | result |
|---|---|---|
| CPU `i8s`/`i8v` | exact int64 A@B | **exact, max err 0** |
| CPU `bfs`/`bfv` | `bf16_round(exact)` | **exact, max err 0** |
| NPU bf16 | `bf16_round(exact)` | **exact, max err 0** |
| NPU int8 | exact int64 A@B | max err 11.0, mean 3.1 |

The NPU bf16 model accumulates in fp32 and rounds to bf16 on output — proven by
matching `bf16_round(exact)` bit-for-bit. Max error against the exact answer is
4.0 on values near 1473, which is exactly half a bf16 ULP at that magnitude.

The NPU int8 model is **not** exact: max error 11.0 against an output
quantisation step of 11.49, i.e. about one step. Input and weight thresholds
were forced to 127 so the int8 operands are exact and the accumulator scale is
1.0, but a second int8 stage (`AC_MatMul_si8` → `C_MatMul`, qscale 11.49) sits
between the matmul and the fp32 output.

## Caveats

The CPU kernels are hand-written and unoptimised: blocked int8 scalar with 4×4
register blocking, blocked int8 RVV, blocked fp32 scalar, blocked fp32 RVV.
They reach 1.27 GOPS (int8 RVV) and 0.29 GFLOP/s (fp32 RVV), which is far from
what the hardware should manage. Several attempts to improve them made things
worse.

So: **the crossover points (~N=64 bf16, ~N=128 int8) are solid** — they are set
by the NPU's fixed overhead, not by CPU kernel quality. **The large-N ratios are
an upper bound**, and the widening ratio at N=512 is partly the CPU falling off
its cache (CPU scales 20× from 256→512 where N³ predicts 8×; the NPU scales
4.6×).

## Reproducing

```
examples/npu/setup-thead.sh                      # Xuantie RVV 0.7.1 toolchain
riscv64-unknown-linux-gnu-gcc -march=rv64imafdcv0p7 -mabi=lp64d -O3 -static \
    mm_cpu.c -o mm_cpu_s                         # scalar
    -DUSE_RVV mm_cpu.c -o mm_cpu_v               # RVV
sudo python3 run_mm.py <model> <in.bin> <out.bin> 30
```
