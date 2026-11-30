# Spectre & Meltdown: The Transient Execution Bug Class

**An excessively detailed overview, written as raw material for a computer-architecture lecture deck.**

This is intentionally over-detailed. Each major section can become a lecture block or a group of slides. The **Slide-ready** lines are condensed bullets you can lift directly.

---

## Contents

0. [The 30-second version](#0-the-30-second-version)
1. [Background: the microarchitecture that makes this possible](#1-background)
2. [The attack recipe](#2-the-attack-recipe)
3. [The original bugs, January 2018](#3-the-original-bugs-january-2018)
4. [The variant explosion, 2018–2025](#4-the-variant-explosion)
5. [Mitigations](#5-mitigations)
6. [Lessons, misconceptions, and teaching notes](#6-lessons-misconceptions-and-teaching-notes)
7. [Timeline](#7-timeline)
8. [Glossary](#8-glossary)
9. [References](#9-references)

---

## 0. The 30-second version

Modern CPUs guess. To keep pipelines full they predict branches, fetch ahead, execute out of order, forward loads from stores, and walk page tables speculatively. When a guess is wrong, the CPU squashes the results **architecturally** — but not the **microarchitectural** traces. Cache lines are still brought in. Branch predictors are still updated. Fill buffers and store buffers still hold data. TLB entries still exist.

A transient instruction can encode a secret into those traces, and a timer can read the secret back. That is the bug class.

- **Meltdown** (CVE-2017-5754) exploits a permission-check race: a user-mode load of kernel memory executes transiently before the fault, and the data can be encoded in the cache before the instruction is squashed.
- **Spectre v1** (CVE-2017-5753) exploits a mistrained conditional branch: the victim's own code speculatively performs an out-of-bounds access and encodes the result.
- **Spectre v2** (CVE-2017-5715) exploits a poisoned indirect-branch target: the victim speculatively jumps to an attacker-chosen gadget that encodes a secret.
- **Spectre v4 / SSB** (CVE-2018-3639) exploits store-to-load forwarding: a speculative load reads a stale value and bypasses a bounds check.
- **L1TF / Foreshadow** (CVE-2018-3615, -3620, -3646) exploits terminal page-table faults: a speculative load can read L1 data from a non-present page's physical address.
- **MDS / RIDL / ZombieLoad** (CVE-2018-12126, -12127, -12130, CVE-2019-11091) exploits fill buffers, load ports, and store buffers.
- **TAA** (CVE-2019-11135) exploits TSX asynchronous aborts to sample the same buffers.
- **SWAPGS** (CVE-2019-1125) exploits speculative execution of the `swapgs` instruction with the wrong GS base.
- **SpectreRSB, Retbleed, Inception** exploit the return stack buffer (CVE-2022-29900, CVE-2022-29901, CVE-2023-20569).
- **BHI / Spectre-BHB** (CVE-2022-0001, CVE-2022-0002) poisons branch history to bypass eIBRS/CSV2.
- **LVI** (CVE-2020-0551) injects attacker-controlled data into the victim's speculative load.
- **CrossTalk / SRBDS** (CVE-2020-0543), **CacheOut** (CVE-2020-0548/-0549) sample shared buffers and L1 evictions.
- **Downfall** (CVE-2022-40982) leaks the vector register file through AVX-512 gather.
- **Zenbleed** (CVE-2023-20593) leaks YMM register contents on Zen 2 through `vzeroupper`.
- **EntryBleed** (CVE-2022-4543) breaks KASLR with prefetch timing under KPTI.
- **Ghostwrite** (CVE-2024-44067) is a RISC-V hardware access-control bug, not speculative, but part of the same "hardware trust boundary" story.
- **SLAM** (2024) exploits linear-address-masking features to reach unmasked speculative gadgets.
- **NetSpectre** (2018) showed a remote Spectre v1 attack over a network.

The mitigations are layered: page-table isolation, retpoline, predictor flushes, buffer clearing, speculation barriers, constant-time software, and hardware changes. None is free; performance costs range from single digits to 50%+ in worst cases.

---

## 1. Background

### 1.1 The performance contract

A modern CPU is a speculation machine. The pipeline fetches, decodes, issues, executes, accesses memory, and writes back, often 4–6 instructions per cycle. A branch misprediction costs roughly 10–20 cycles on modern cores — sometimes more on wide, deep machines — so the CPU predicts branches long before they resolve. It also executes out of order: instructions are fetched and dispatched into a reorder buffer (ROB), renamed onto physical registers, and executed as soon as their inputs are ready, not necessarily in program order.

The key contract is:

- **Architectural state** (registers, memory, PC) must behave as if instructions executed in program order, with precise exceptions. On a misprediction or fault, the CPU squashes the wrong-path instructions and restores architectural state.
- **Microarchitectural state** (caches, TLBs, branch predictors, fill buffers, store buffers, load ports, execution-port usage) is **not** rolled back. It persists, it is shared, and it is observable through timing.

That gap — architectural invisibility versus microarchitectural persistence — is the entire bug class.

### 1.2 Branch prediction

Modern predictors include several structures:

- **PHT (Pattern History Table):** indexed by branch address and global/local history; predicts direction.
- **BTB (Branch Target Buffer):** caches branch targets, especially indirect branches.
- **RSB (Return Stack Buffer):** a small stack of return addresses for `call`/`ret` pairs.
- **Indirect branch predictor:** predicts targets for indirect jumps and calls.
- **Loop predictor, tagged predictors (TAGE-like), perceptron predictors:** additional structures that improve accuracy.

Predictor state is shared across contexts unless explicitly flushed. It persists across context switches. It can be **trained** by attacker-controlled code, and because predictors are finite and indexed by hashed addresses/history, attacker code can create **aliasing** — colliding with victim entries.

Two distinct operations:

- **Mistraining:** making the predictor predict a particular direction or target.
- **Poisoning:** injecting a specific target into a BTB entry or RSB entry.

### 1.3 Out-of-order and transient execution

The ROB tracks in-flight instructions. Register renaming removes false dependencies. Load/store queues and the memory disambiguation predictor allow loads to execute before older stores resolve, with store-to-load forwarding when the CPU believes it knows which store forwards. On a misprediction, the ROB is flushed and architectural state is restored — but instructions that already executed may have changed caches, TLBs, and predictors.

**Transient execution** is execution that is later squashed. The **transient window** is the time between the speculative event (mispredicted branch, unresolved load, terminal fault) and the point where the CPU resolves it and squashes the wrong path. Its length is bounded by ROB size, fetch bandwidth, and instruction dependencies — typically tens to hundreds of instructions. That window is the attacker's workspace.

### 1.4 Memory hierarchy and side channels

Typical hierarchy: 32–64 KB L1D, 256 KB–2 MB L2, several MB to tens of MB LLC, with 64-byte cache lines. The TLB, page-walk caches, fill buffers, and store buffers are additional shared structures.

Timing differences are the exfiltration channel:

- L1 hit: ~4–10 cycles.
- LLC hit: ~30–50 cycles.
- DRAM: ~100–300 cycles.

With `rdtsc`/`rdtscp`, an attacker can measure these differences. The standard primitives are:

- **Flush+Reload:** attacker and victim share memory; attacker flushes cache lines (`clflush`), victim runs, attacker times each line. A fast access means the victim brought the line in.
- **Prime+Probe:** attacker fills cache sets, victim evicts a line, attacker re-times its own lines to see which set was touched. No shared memory required.
- **Evict+Time:** attacker evicts a set, victim runs, attacker measures total access time; a slower time implies the victim used the set.

### 1.5 SMT

Simultaneous multithreading runs two hardware threads on the same physical core. They share execution ports, L1, fill buffers, and often predictors. SMT is a threat amplifier: it makes Prime+Probe on L1 practical and turns port contention into a side channel (PortSmash). Many mitigations disable SMT entirely.

### 1.6 The contract gap

The ISA promises that speculation is invisible. The microarchitecture does not preserve that promise for microarchitectural state. This is the root cause. **Speculation is not the bug; the observable residue of speculation is.**

**Slide-ready**

- Speculation is invisible architecturally, but leaves microarchitectural traces.
- Caches, TLBs, predictors, and buffers are not rolled back.
- Timing converts those traces into a communication channel.
- The bug class is "transient execution + shared microarchitectural state."

---

## 2. The attack recipe

### 2.1 Threat model

Attacker and victim share hardware. Possible boundaries:

- Same process, different code (sandboxed interpreter, JIT).
- Different processes on the same OS.
- User vs kernel.
- VM guest vs host, or guest vs guest.
- SGX enclave vs non-enclave.
- Browser tab vs another tab/site.
- Remote attacker over a network (NetSpectre).

Attacker capabilities: execute code, measure time, train predictors, share memory (for Flush+Reload), cause cache evictions, and in some cases inject data into victim memory (LVI).

### 2.2 Four stages

1. **Steer:** mistrain a conditional branch (v1), poison a BTB/RSB (v2, RSB attacks), exploit a permission race (Meltdown), exploit store forwarding (v4), or exploit a page-walk fault (L1TF).
2. **Transiently execute:** the victim's code or a gadget reads a secret and uses it in an instruction that has a microarchitectural side effect.
3. **Encode:** the secret influences a cache line, TLB entry, buffer state, or predictor state.
4. **Decode:** the attacker measures timing and recovers the secret.

### 2.3 The cache encoding primitive

The canonical gadget is:

```c
// array1: victim's data; array2: attacker's probe array
// x is out of bounds, but the branch is mistrained to be taken
y = array2[array1[x] * 4096];
```

Why 4096? A 4 KB stride (page size) defeats the hardware prefetcher and maps different secret values to different cache lines/pages. The probe array has 256 pages, one for each byte value. After the transient window, the attacker times all 256 pages; the fast one reveals the secret byte.

**Flush+Reload** is the usual decoder. **Prime+Probe** works without shared memory. **Evict+Time** is a lower-bandwidth variant.

### 2.4 Predictor poisoning

- **BTB poisoning:** attacker executes an indirect branch at an address that aliases with the victim's indirect branch in the BTB. The BTB entry is trained to point to a gadget. The victim's indirect branch mispredicts speculatively to the gadget.
- **RSB poisoning:** attacker creates unbalanced `call`/`ret` pairs, or leaves stale entries across a context switch. The victim's `ret` speculatively returns to an attacker-chosen address.
- **Branch history poisoning:** even if the attacker cannot inject a target, they can influence the **global history** used to select a predictor entry, steering the kernel to a useful gadget (BHI).
- **Training sequence and gadget choice** must produce a transient window long enough to execute the encoding gadget.

### 2.5 Why this is hard to fix

- Speculation is performance-critical; removing it costs performance.
- Microarchitectural state is invisible; software cannot directly control it.
- Shared resources are intentional (SMT, LLC, predictors).
- Defenses are partial and layered; every new predictor or buffer is a new attack surface.

**Slide-ready**

- Attack = steer + transient execute + encode + decode.
- The cache is the exfiltration channel, not the vulnerability.
- Predictors are finite, shared, and trainable.
- The transient window is the attacker's workspace.

---

## 3. The original bugs, January 2018

### 3.1 Disclosure timeline and naming

- **June 1, 2017:** Jann Horn (Google Project Zero) reports the issues to vendors under coordinated disclosure.
- **January 3, 2018:** public disclosure; "Spectre" and "Meltdown" papers; patches and advisories.
- **CVEs:**
  - Spectre v1: **CVE-2017-5753** (bounds check bypass).
  - Spectre v2: **CVE-2017-5715** (branch target injection).
  - Meltdown: **CVE-2017-5754** (rogue data cache load).

**Naming confusion:** Meltdown is also called **Spectre variant 3** or **Rogue Data Cache Load (RDCL)** in the Spectre paper. The Meltdown paper popularized the name "Meltdown" for the exploitable user-to-kernel instance. Some vendors still call it "Variant 3." It is the same underlying permission-check race.

- **Spectre** is a class of attacks, not a single bug.
- **Meltdown** is a specific instance of that class.

### 3.2 Spectre v1 — bounds check bypass (CVE-2017-5753)

**Mechanism.**

The attacker mistrains the conditional branch predictor so that a bounds check is predicted to pass even when the index is out of bounds:

```c
if (x < array1_size) {
    y = array2[array1[x] * 4096];
}
```

During the transient window:

1. The branch is predicted taken.
2. `array1[x]` loads an out-of-bounds byte — the secret.
3. That byte is multiplied by 4096 and used to index `array2`.
4. The corresponding cache line is brought into L1.
5. The bounds check eventually resolves false; the instructions are squashed, but the cache line remains.
6. The attacker times `array2` and recovers the byte.

**Why it works:** the branch predictor is wrong, the bounds check is bypassed transiently, and the out-of-bounds load is architecturally suppressed but microarchitecturally effective.

**Mitigations.**

- **Index masking / `array_index_nospec()`:** mask the index to zero if the bounds check fails, so the speculative load accesses a safe element. This is the primary Linux mitigation and a compiler/library pattern.
- **Speculation barriers:** `LFENCE` (with microcode on some vendors), `MFENCE`, or other serialization instructions after the bounds check. These are expensive and vendor-specific.
- **Compiler support:** bounds-check hoisting, `__uaccess_begin_nospec`, sanitization of user-controlled indices, and `-mfunction-return`-style hardening for related issues.
- **Software engineering:** constant-time code, avoiding secret-dependent memory access, and auditing kernel/usercopy paths.
- **No complete hardware fix:** v1 is primarily a software problem. Some CPUs expose speculation-control features, but the portable fix is code-level.

**Subvariants.**

- **BCBS — Speculative Bounds Check Bypass Store (CVE-2018-3693):** a bounds-check bypass can be used to speculatively *store* data, not just load it.
- Follow-on work (often called Spectre 1.1/1.2) showed other speculative buffering and store variants.

**Browser impact.**

- Spectre v1 is practical in JavaScript: mistrain the branch predictor, use a shared probe array, and measure with a timer.
- Browser defenses: **site isolation** (process-per-site-instance), **timer resolution reduction** (e.g., coarsening `performance.now()`), **SharedArrayBuffer restrictions**, **COOP/COEP**, and JIT hardening. These raise the bar but do not eliminate the class.

**Slide-ready**

- v1 = mistrain a conditional branch; bypass a bounds check transiently.
- Secret is encoded as a cache line; Flush+Reload recovers it.
- Fix: index masking, speculation barriers, constant-time code.
- It is a software problem, not a single hardware bug.

### 3.3 Spectre v2 — branch target injection (CVE-2017-5715)

**Mechanism.**

The attacker poisons the BTB so that a victim's indirect branch (e.g., `call *%rax`) speculatively targets a **gadget** — a code sequence that reads a secret and encodes it into the cache. The gadget can be in the victim's own code or in the kernel. The transient execution is squashed, but the cache trace remains.

**Why it is more dangerous than v1:** the attacker steers control flow, not just a condition. The gadget can be chosen to leak a specific secret, and the victim's code can be in a different privilege domain.

**Mitigations.**

- **Retpoline:** replace indirect branches with a `ret`-based trampoline. The `ret` uses the RSB, which is harder to poison than the BTB; the speculative path loops harmlessly. Software mitigation; performance cost on indirect-branch-heavy code.
- **IBRS (Indirect Branch Restricted Speculation):** restrict predictor mode across privilege boundaries. Microcode; high overhead.
- **STIBP (Single Thread Indirect Branch Predictors):** isolate single-thread indirect predictors. Microcode; moderate overhead.
- **IBPB (Indirect Branch Prediction Barrier):** flush indirect predictor state on context switch. Microcode.
- **eIBRS (Enhanced IBRS):** hardware predictor isolation between user and kernel; lower overhead than IBRS. Introduced in Ice Lake-class CPUs.
- **CET-IBT (Indirect Branch Tracking):** constrains indirect branch targets to `ENDBR` landing pads. It raises the bar but is not, by itself, a complete Spectre-v2 defense against speculative execution.
- **RSB stuffing/filling:** fill the RSB with safe entries on context switches and VM exits to prevent RSB poisoning.

**Limitations and bypasses.**

- Retpoline was bypassed by RSB attacks (SpectreRSB, Retbleed, Inception).
- eIBRS was bypassed by BHI/Spectre-BHB via branch-history poisoning.
- Predictor aliasing and finite BTB size remain fundamental issues.
- AMD and ARM have different predictor designs; ARM's **CSV2** feature (Cache Speculation Variant 2) provides hardware mitigation for v2 on many cores, but BHI showed it is incomplete.

**Slide-ready**

- v2 = poison the BTB; steer an indirect branch to a gadget.
- Gadget reads a secret and encodes it into the cache.
- Mitigations: retpoline, IBRS/eIBRS, STIBP, IBPB, CET-IBT, RSB stuffing.
- Every mitigation has been partially bypassed by a later predictor attack.

### 3.4 Meltdown — rogue data cache load (CVE-2017-5754)

**Mechanism.**

Meltdown is not a branch-prediction attack. It is a **permission-check race** in the out-of-order engine:

1. User code loads a kernel address.
2. On vulnerable Intel CPUs, the load is issued before the permission check resolves.
3. The data is returned transiently to subsequent instructions.
4. The transient instructions encode the data into the cache (e.g., `probe[secret * 4096]`).
5. The fault is delivered and the instruction is squashed — but the cache line remains.
6. The attacker recovers the byte with Flush+Reload.

**Why AMD was not affected:** AMD's design performs the permission check before the load is issued, so no transient data is returned. Some ARM Cortex-A75 cores were affected; later ARM cores were not. Intel x86 designs with out-of-order execution dating back to the mid-1990s were affected.

**Mitigations.**

- **KPTI / KAISER (Kernel Page Table Isolation):** maintain separate user and kernel page tables. While in user mode, kernel memory is not mapped. On exception, switch CR3 to the kernel page table. This prevents user-mode loads from resolving kernel addresses.
- **PCID (Process-Context Identifiers):** reduce the TLB-flush cost of CR3 switches; significantly lowers KPTI overhead.
- **Hardware:** newer Intel CPUs advertise `RDCL_NO` in `IA32_ARCH_CAPABILITIES`; AMD was not affected; ARM mitigated affected cores.
- **Performance:** KPTI costs roughly 5–30% in syscall-heavy workloads, with PCID reducing the cost. Microbenchmarks can show much larger swings; real workloads are usually at the lower end.

**Meltdown vs Spectre v3:** the Spectre paper's "Variant 3 — Rogue Data Cache Load" is the same underlying permission-check race. The Meltdown paper popularized the user-to-kernel exploit. Intel calls it RDCL.

**Slide-ready**

- Meltdown = user-mode load of kernel memory executes transiently before the fault.
- The fault is delivered, but the cache trace remains.
- AMD checks permissions before issuing the load; Intel did not.
- Fix: KPTI/KAISER + PCID; hardware `RDCL_NO` on newer CPUs.

### 3.5 Spectre v4 — speculative store bypass (CVE-2018-3639)

**Mechanism.**

Store-to-load forwarding can speculatively forward a **stale** value from an older store, bypassing a newer store that would have prevented an out-of-bounds access. If a bounds check is implemented as a store to a guard variable, a speculative load may read the old value and allow an out-of-bounds access.

**Why it matters:** it can bypass software sandboxing and bounds checks even when v1-style branch prediction is not the issue.

**Mitigations.**

- **SSBD (Speculative Store Bypass Disable):** a microcode/MSR control that disables the vulnerable speculation. Exposed in Linux as `spec_store_bypass_disable=on`.
- **ARM SSBB (Speculative Store Bypass Barrier):** a speculation barrier instruction.
- **Performance:** workload-dependent, often single digits but can be higher in store-heavy code.

**Affected:** Intel, AMD, ARM, IBM POWER8/9, and IBM z. This was one of the "Spectre-NG" variants disclosed in May 2018.

### 3.6 Spectre v3a — rogue system register read (CVE-2018-3640)

**Mechanism.**

Speculative reads of system registers (MSRs) can leak data through the cache. An attacker can mistrain the branch predictor and transiently read a system register, then encode the value.

**Mitigations.**

- Microcode updates that prevent or restrict speculative system-register reads.
- OS changes to reduce exposure.
- Largely considered mitigated on updated systems, but it is part of the "Spectre-NG" family.

### 3.7 The naming taxonomy

| Name | Mechanism | CVE |
|---|---|---|
| Spectre v1 | Bounds check bypass via conditional branch prediction | CVE-2017-5753 |
| Spectre v2 | Branch target injection via BTB poisoning | CVE-2017-5715 |
| Spectre v3 / Meltdown | Rogue data cache load; permission-check race | CVE-2017-5754 |
| Spectre v4 / SSB | Speculative store bypass | CVE-2018-3639 |
| Spectre v3a | Rogue system register read | CVE-2018-3640 |
| BCBS | Speculative bounds check bypass store | CVE-2018-3693 |

**"Spectre-NG"** was the umbrella term used in 2018 for the next-generation variants, including v4 and v3a. It is not a single CVE.

---

## 4. The variant explosion

### 4.1 Taxonomy at a glance

| Family | Mechanism | CVE(s) | Affected | Primary mitigation |
|---|---|---|---|---|
| Spectre v1 | Conditional branch mistraining; bounds bypass | CVE-2017-5753 | Almost all OoO CPUs | Index masking, fences, software hardening |
| Spectre v2 | BTB poisoning; indirect branch to gadget | CVE-2017-5715 | Intel, AMD, ARM, POWER, others | Retpoline, IBRS/eIBRS, STIBP, IBPB |
| Meltdown | Permission-check race; user reads kernel | CVE-2017-5754 | Intel x86; some ARM Cortex-A75; not AMD Zen | KPTI/KAISER, PCID, `RDCL_NO` |
| Spectre v4 / SSB | Store-to-load forwarding bypass | CVE-2018-3639 | Intel, AMD, ARM, POWER, z | SSBD, ARM SSBB |
| Spectre v3a | Speculative system register read | CVE-2018-3640 | Intel; some ARM | Microcode, OS changes |
| L1TF / Foreshadow | Terminal page fault; L1D physical-address leak | CVE-2018-3615, -3620, -3646 | Intel | PTE inversion, L1D flush, SMT off |
| MDS / RIDL / ZombieLoad / Fallout | Fill-buffer, load-port, store-buffer sampling | CVE-2018-12126, -12127, -12130, CVE-2019-11091 | Intel | MD_CLEAR (`VERW`), SMT off |
| TAA | TSX asynchronous abort buffer sampling | CVE-2019-11135 | Intel | TSX_CTRL, disable TSX |
| SWAPGS | Speculative `swapgs` with wrong GS base | CVE-2019-1125 | Intel, AMD, Hygon | Fences, entry hardening |
| SpectreRSB | RSB poisoning; return to attacker target | Related to CVE-2017-5715 | Many OoO CPUs | RSB filling, IBPB |
| LVI | Attacker-controlled data injected into speculative load | CVE-2020-0551 | Intel SGX | Fences, sanitization |
| CrossTalk / SRBDS | Shared staging-buffer leak across cores | CVE-2020-0543 | Intel | Microcode, buffer clearing |
| CacheOut | L1 eviction transfers data to leaky buffers | CVE-2020-0548, -0549 | Intel | Microcode, buffer clearing |
| BHI / Spectre-BHB | Branch history injection; bypasses eIBRS/CSV2 | CVE-2022-0001, CVE-2022-0002 | Intel, ARM | Clear BHB, BHI_CTRL, RSB stuffing |
| Retbleed | Return prediction; RSB underflow/aliasing | CVE-2022-29900 (AMD), CVE-2022-29901 (Intel) | AMD, Intel | RSB stuffing, safe RET, eIBRS |
| EntryBleed | Prefetch side channel breaks KASLR under KPTI | CVE-2022-4543 | Intel | KASLR is not enough; LASS, prefetch defenses |
| Downfall | AVX-512 gather leaks vector register file | CVE-2022-40982 | Intel 6th–11th Gen Core; Xeon 1st–4th Gen | GDS_CTRL, disable gather |
| Inception | RSB/SRAM load predictor abuse on AMD Zen | CVE-2023-20569 | AMD Zen 1–4 | SRSO, safe RET, IBPB |
| Zenbleed | `vzeroupper` leaks YMM register contents | CVE-2023-20593 | AMD Zen 2 | Microcode fix |
| Ghostwrite | RISC-V hardware access-control bug | CVE-2024-44067 | XuanTie C910/C920 | Hardware workaround; not speculative |
| SLAM | Linear-address masking exposes unmasked gadgets | Paper, 2024 | Intel, AMD, ARM | Disable LAM; software guidance |
| NetSpectre | Remote Spectre v1 over network | Paper, 2018 | Many | Constant-time, network latency |

### 4.2 L1TF / Foreshadow (CVE-2018-3615, -3620, -3646)

**Mechanism.**

L1TF exploits the page-walk machinery. When a page walk terminates with a fault (for example, a non-present page), the CPU may speculatively continue and use the **physical address** from the page-table entry as an L1D index. Because the L1D is physically indexed and tagged, it can return data from that physical address even though the page is not mapped.

The attacker crafts a page-table entry with a chosen physical address and a non-present bit, then triggers a speculative load. The load transiently reads L1D data from the chosen physical address.

**Attack surfaces.**

- **SGX:** read enclave memory from outside the enclave (CVE-2018-3615).
- **OS/SMM:** read kernel or SMM memory (CVE-2018-3620).
- **VMM:** read host memory from a guest (CVE-2018-3646).

**Mitigations.**

- **PTE inversion:** invert address bits in non-present PTEs so they point to a safe physical address. Permanently enabled; no performance impact.
- **L1D flush:** flush L1D on VM entry/exit to remove stale data.
- **SMT off:** eliminate the SMT attack surface.
- **EPT/hypervisor changes:** reduce the guest's ability to craft malicious PTEs.
- **Performance:** L1D flushing has a measurable cost in cloud/VM-heavy environments.

**Why it is Intel-specific:** it depends on Intel's EPT/page-walk behavior and L1D indexing. AMD was not affected.

### 4.3 MDS / RIDL / ZombieLoad / Fallout (CVE-2018-12126, -12127, -12130, CVE-2019-11091)

**Mechanism.**

MDS attacks sample stale data from **fill buffers**, **load ports**, and **store buffers**. These buffers hold data transiently while loads and stores are in flight. A speculative load can read data from a buffer that belongs to another context, even if the load is architecturally squashed.

Sub-variants:

- **MFBDS (CVE-2018-12130):** fill-buffer data sampling.
- **MLPDS (CVE-2018-12127):** load-port data sampling.
- **MSBDS (CVE-2018-12126):** store-buffer data sampling.
- **MDSUM (CVE-2019-11091):** uncacheable-memory data sampling.

**Attack pattern:** attacker induces the victim to load a secret into a buffer, then speculatively reads from the buffer and encodes the result.

**Mitigations.**

- **MD_CLEAR:** microcode extends the `VERW` instruction to overwrite affected buffers. The kernel issues `VERW` on context switches and privilege transitions.
- **SMT off:** removes the shared-core attack surface.
- **Linux knobs:** `mds=full,nosmt`.
- **Performance:** buffer clearing on context switches has a measurable cost, especially in syscall/context-switch-heavy workloads.

**TAA (CVE-2019-11135):** a related attack that uses TSX asynchronous aborts to sample the same fill buffers. Mitigated by disabling TSX or using `TSX_CTRL`.

### 4.4 SWAPGS (CVE-2019-1125)

**Mechanism.**

On x86, `swapgs` swaps the GS base between user and kernel. On vulnerable CPUs, speculative execution can use the **wrong** GS base — for example, the kernel GS base while still in user mode — allowing a transient gadget to read kernel memory.

**Mitigation.**

- Serialize around `swapgs` with `LFENCE` or equivalent.
- Harden kernel entry/exit paths so no speculative gadget can use the wrong GS base.
- Affects Intel, AMD, and Hygon.

### 4.5 RSB attacks: SpectreRSB, Retbleed, Inception

**The RSB.** The return stack buffer is a small stack of return addresses used to predict `ret`. It is bounded (e.g., 16–32 entries), shared across contexts, and not flushed by default. It can be poisoned by unbalanced `call`/`ret` pairs or by stale entries after a context switch.

**SpectreRSB (2018).**

- Attacker poisons an RSB entry so the victim's `ret` speculatively returns to an attacker-chosen address.
- Can cross privilege boundaries; related to Spectre v2 but uses the RSB instead of the BTB.
- Mitigations: RSB filling/clearing on context switch; IBPB clears the RSB on Intel.

**Retbleed (2022, CVE-2022-29900 AMD, CVE-2022-29901 Intel).**

- Exploits return prediction: on AMD, RSB overflow/underflow and aliasing; on Intel, RSB underflow.
- Can leak kernel memory by steering a `ret` to a gadget.
- Mitigations: RSB stuffing/filling, "safe RET" (replace `ret` with a branch to a safe `ret`), eIBRS, and predictor flushes.
- It bypassed retpoline on some CPUs.

**Inception (2023, CVE-2023-20569).**

- Affects AMD Zen 1 through Zen 4.
- Abuses the SRAM load predictor / return address predictor: it makes a `XOR` instruction appear to be a recursive `call`, overflowing the RSB with an attacker-controlled target.
- Leaks arbitrary data from an unprivileged process, even with previously deployed mitigations.
- Mitigation: **SRSO** (Speculative Return Stack Overflow), "safe RET," and IBPB on entry; Linux `srso=full,nosmt`.

**Slide-ready**

- The RSB is a predictor, just like the BTB.
- It can be poisoned, underflowed, or aliased.
- SpectreRSB → Retbleed → Inception is a continuing line of return-predictor attacks.

### 4.6 BHI / Spectre-BHB (CVE-2022-0001, CVE-2022-0002)

**Mechanism.**

The branch history buffer (BHB) is global. An attacker can poison it from userland before a kernel entry. Even if hardware prevents injecting a target directly (eIBRS on Intel, CSV2 on ARM), the poisoned history influences which predictor entry the kernel uses — steering it to a kernel gadget.

This is a **cross-privilege** Spectre-v2 revival. It also demonstrated **intra-mode** branch target injection (kernel-to-kernel), showing that same-privilege assumptions were flawed.

**Mitigations.**

- Clear the BHB on kernel entry.
- `BHI_CTRL` MSR controls on Intel.
- RSB stuffing and predictor flushing.
- eIBRS alone is not sufficient.

### 4.7 LVI — Load Value Injection (CVE-2020-0551)

**Mechanism.**

LVI is a **data injection** attack, not just a predictor attack. The attacker injects data into the victim's memory (for example, through shared memory or SGX). The victim's speculative load uses the attacker-controlled data, and a gadget encodes a secret.

**Mitigation.**

- Fences after untrusted loads (`LFENCE`, etc.).
- Sanitizing memory and controlling shared buffers.
- Performance cost: reported up to 77% on some Xeon configurations.

### 4.8 CrossTalk / SRBDS and CacheOut

**CrossTalk / SRBDS (CVE-2020-0543).**

- "Special Register Buffer Data Sampling."
- Leaks data from a shared **staging buffer** used by special-register operations.
- Unusual because it can leak **across cores**, not just within a core.
- Affects Intel; mitigated by microcode and buffer-clearing changes.

**CacheOut (CVE-2020-0548, CVE-2020-0549).**

- "L1 Data Eviction Sampling."
- As data is evicted from L1, it can be transferred back to leaky CPU buffers, where the attacker can recover it.
- Can leak from SGX enclaves and VMs.
- Mitigated by microcode and buffer-clearing changes.

### 4.9 Downfall (CVE-2022-40982)

**Mechanism.**

Downfall exploits the AVX-512 **gather** instruction. During speculative execution, the gather can leak contents of the internal **vector register file**. The attack introduces:

- **Gather Data Sampling (GDS):** sample stale vector register data.
- **Gather Value Injection (GVI):** inject a value into the vector register file and leak it.

**Affected:** Intel Core 6th–11th Gen (Skylake through Tiger Lake) and Xeon Scalable 1st–4th Gen. That is roughly 2014-era hardware onward; exposed for about nine years before disclosure.

**Mitigation.**

- Microcode `GDS_CTRL` blocks transient results of gather instructions.
- Linux `gather_data_sampling=off` disables the mitigation (not recommended).
- Fallback: disable AVX-512 on CPUs without microcode.
- Performance: up to 50% overhead in gather-heavy workloads.

### 4.10 Zenbleed (CVE-2023-20593)

**Mechanism.**

On AMD Zen 2, the `vzeroupper` instruction is supposed to zero the upper bits of YMM registers. A bug leaves stale data in the upper bits, and speculative execution can leak it.

**Impact:** can leak register contents across contexts; a serious confidentiality bug.

**Mitigation:** microcode fix; software workarounds. Affects Zen 2 specifically.

### 4.11 EntryBleed (CVE-2022-4543)

**Mechanism.**

EntryBleed is a **prefetch side channel**. On Intel, `prefetch` timing reveals whether a kernel virtual address is mapped. Under KPTI, the kernel's entry trampolines have a known offset. The attacker can find the kernel base, breaking KASLR.

**Impact:** it is an address leak, not a direct data leak, but it enables other exploits that need a known kernel base.

**Mitigation:** KASLR is not a defense; LASS (Linear Address Space Separation) on newer Intel CPUs and prefetch defenses help. KPTI alone is insufficient.

### 4.12 Ghostwrite (CVE-2024-44067)

**What it is.**

Ghostwrite is a **hardware access-control bug** in T-Head XuanTie C910 and C920 RISC-V CPUs. Unprivileged store instructions can bypass access control, allowing read/write access to physical memory and peripheral devices.

**Why it matters here.** It is not a speculative-execution attack, but it belongs in the same lecture unit: it shows that hardware trust boundaries can fail without speculation, and that RISC-V implementations are not automatically immune to the broader class.

**Fix:** hardware workaround; the researchers noted it cannot be fixed without disabling roughly half of the CPU's functionality.

### 4.13 SLAM (2024)

**Mechanism.**

SLAM (Spectre based on Linear Address Masking) exploits **linear-address masking** features — Intel LAM, ARM TBI, AMD UAI — that allow software to use untranslated upper address bits. These features can create **unmasked canonical addresses** that reach speculative gadgets, leaking kernel memory.

**Impact:** affects current and future CPUs from Intel, AMD, and ARM.

**Mitigation:** Linux disabled LAM by default; ARM published guidance; AMD pointed to existing Spectre-v2 mitigations.

### 4.14 Remote and browser attacks

**NetSpectre (2018).**

- First fully remote Spectre attack.
- Uses Spectre v1 over a network with Evict+Reload.
- Leaks roughly 15 bits per hour in the original demonstration.
- Shows that attacker code need not run on the target; network latency is the side channel.

**Browser attacks.**

- Spectre v1 in JavaScript: mistrain branches, use a shared probe array, measure with a timer.
- Spectre v2 in the browser: BTB poisoning across site instances.
- Defenses: site isolation, timer resolution reduction, SharedArrayBuffer restrictions, COOP/COEP, JIT hardening, and process isolation.
- The browser is the most exposed client because it runs untrusted code by design.

### 4.15 Adjacent, non-speculative side channels

These are not transient-execution attacks, but they share the same root cause: shared microarchitectural state plus timing.

- **PortSmash (2018):** execution-port contention; leaks which port is used; can leak keys. SMT-dependent.
- **BranchScope (2018):** branch-predictor direction side channel; leaks branch history.
- **TLBleed (2018):** TLB contention; leaks keys.
- **CacheOut, CrossTalk:** buffer/staging leaks (already covered).
- **Plundervolt (2019):** voltage glitching; not speculative.
- **GPU.zip (2023):** GPU side channel; not speculative.
- **SmashEx (2021):** SGX exception-handling attack.

**Slide-ready**

- Not every microarchitectural attack is speculative.
- The common thread is shared state + timing.
- Speculation is one way to create a transient window; buffers and predictors are others.

---

## 5. Mitigations

### 5.1 Hardware mitigations

- **Microcode:** IBRS, STIBP, IBPB, SSBD, MD_CLEAR (`VERW`), L1D_FLUSH, TSX_CTRL, GDS_CTRL, BHI_CTRL, and others.
- **New silicon:** `IA32_ARCH_CAPABILITIES` bits advertise immunity or hardware mitigation: `RDCL_NO` (Meltdown), `IBRS_ALL`/eIBRS (Spectre v2), `SSB_NO` (v4), `MDS_NO` (MDS), `TAA_NO` (TAA), `GDS_NO` (Downfall), etc.
- **ARM:** CSV2 (Cache Speculation Variant 2) provides hardware mitigation for Spectre v2 on many cores; CSV2 was shown incomplete by BHI.
- **AMD:** `SPEC_CTRL` MSR, microcode, and predictor-specific fixes (SRSO, Zenbleed).
- **Hardware fixes are partial.** Every major hardware mitigation has been followed by a bypass or a new predictor attack: retpoline → Retbleed; eIBRS → BHI; SRSO → later variants.

### 5.2 OS and hypervisor mitigations

- **KPTI/KAISER:** separate page tables for user and kernel; prevents Meltdown-style user reads of kernel memory. PCID reduces the cost.
- **Retpoline:** replaces indirect branches with a `ret`-based trampoline; software mitigation for v2; partially bypassed by RSB attacks.
- **IBRS/eIBRS/STIBP/IBPB:** predictor mode control and flushing.
- **SSBD:** disables speculative store bypass.
- **MD_CLEAR/VERW:** clears fill/load/store buffers on context switches.
- **L1D_FLUSH:** flushes L1D on VM entry/exit; PTE inversion for non-present pages.
- **RSB stuffing/filling:** fills the RSB with safe entries on context switch and VM exit.
- **BHB clearing:** clears branch history on kernel entry; BHI_CTRL.
- **SMT off:** removes the shared-core attack surface; performance cost.
- **Hypervisor:** VM entry/exit flushing, L1TF/MDS mitigations, guest isolation.
- **KASLR:** not a mitigation for transient execution; EntryBleed showed it can be broken.
- **Linux knobs:** `pti=on/off`, `spectre_v2=...`, `spec_store_bypass_disable=...`, `mds=...`, `l1tf=...`, `retbleed=...`, `srso=...`, `gather_data_sampling=...`, `zenbleed=...`.
- **Status:** `/sys/devices/system/cpu/vulnerabilities/*`; the `spectre-meltdown-checker` script.

### 5.3 Software mitigations

- **Constant-time code:** no secret-dependent branches or memory accesses.
- **Index masking:** `array_index_nospec()`, bounds-check sanitization.
- **Speculation barriers:** `LFENCE`, `MFENCE`, ARM `SSBB`/`CSDB` where applicable.
- **Compiler support:** retpoline build flags, indirect-branch thunks, sanitization.
- **CFI (Control-Flow Integrity):** constrains indirect branch targets.
- **Browser hardening:** site isolation, timer coarsening, SharedArrayBuffer restrictions, COOP/COEP, JIT hardening.
- **Formal methods:** research tools such as CheckMate and Spectector synthesize or verify speculative-execution exploits; they help find gadgets but are not complete defenses.

### 5.4 Performance costs (rough, workload-dependent)

| Mitigation | Typical cost | Notes |
|---|---|---|
| KPTI | 5–30% in syscall-heavy workloads; up to 800% in microbenchmarks | PCID greatly reduces the cost; real workloads often single digits |
| Retpoline | Significant on indirect-branch-heavy code | Software; can be bypassed by RSB attacks |
| IBRS | High overhead | eIBRS is much cheaper |
| SSBD | Single digits to ~10% | Workload-dependent |
| MDS/VERW | Measurable; context-switch-heavy workloads | SMT off adds throughput loss |
| L1TF/L1D flush | Significant in cloud/VM-heavy environments | PTE inversion itself has no cost |
| SMT off | Up to ~30% throughput loss in some workloads | Depends heavily on workload |
| Downfall | Up to 50% in gather-heavy workloads | Gather is common in AVX-512 code |
| LVI | Up to 77% on some Xeon configurations | Fences are expensive |

**Caveat:** microbenchmarks often exaggerate costs; newer hardware (PCID, eIBRS, automated mitigations) and real-world workload mixes change the picture. Always measure.

### 5.5 Detection and monitoring

- **Performance counters:** cache misses, L1D fills, branch mispredicts, TLB shoots.
- **Attack signatures:** unusual cache-miss patterns, repeated probe-array access, excessive `clflush`, suspicious branch training.
- **Tools:** `spectre-meltdown-checker`, `/sys/devices/system/cpu/vulnerabilities`.
- **Limits:** transient attacks look like benign speculative activity; detection is hard. Most defenses are preventive, not detective.

---

## 6. Lessons, misconceptions, and teaching notes

### 6.1 The big lessons

1. **The ISA is an abstraction; the microarchitecture leaks.** The architectural contract does not cover microarchitectural state.
2. **Speculation is a feature, not a bug.** The bug is the shared, persistent, observable residue of speculation.
3. **The bug class is general.** Any predictor or buffer that influences execution before validation is a potential side channel: branch predictors, RSB, BTB, load/store queues, fill buffers, TLB/page walk, vector register file, SMT.
4. **Defense is layered and partial.** Hardware, OS, hypervisor, compiler, and application mitigations all matter.
5. **Performance is part of the security budget.** Mitigations have real costs; engineering is a tradeoff.
6. **The field keeps evolving.** Every new predictor, buffer, or address-masking feature is a new attack surface.

### 6.2 Common misconceptions

- **"Spectre is one bug."** No — it is a class of attacks with many variants.
- **"Meltdown affects all CPUs."** No — primarily Intel x86 and some ARM Cortex-A75; AMD Zen was not affected.
- **"Patches fix it."** They reduce the attack surface and add friction; they do not eliminate the class.
- **"Speculation is the enemy."** No — speculation is essential to performance; the leak is the problem.
- **"You need physical access."** No — browser and network attacks exist.
- **"Cache timing is the vulnerability."** No — it is the exfiltration channel; the vulnerability is the transient execution plus shared state.
- **"SMT is safe."** No — it shares core resources and is a threat amplifier.
- **"AMD is immune."** No — Spectre v2, v4, Retbleed, Inception, Zenbleed all affect AMD.
- **"Meltdown and Spectre are the same."** No — Meltdown is a permission-check race; Spectre is a predictor-poisoning class.
- **"The CPU executes the instruction architecturally."** No — transient instructions are squashed; only their microarchitectural side effects remain.

### 6.3 Teaching and demo ideas

- **Toy cache simulator:** implement a simple set-associative cache in Python; show how a secret-dependent access changes hit/miss patterns.
- **Timing demo:** use `rdtsc`/`rdtscp` to measure L1 vs DRAM access; show a Prime+Probe proof of concept.
- **Spectre v1 PoC:** run a known PoC in a VM; show the cache timing side channel. (Use a throwaway VM; do not run on production hardware.)
- **`spectre-meltdown-checker`:** show vulnerability status before/after microcode updates.
- **Performance measurement:** run `perf` or `sysbench` with mitigations on/off; discuss the tradeoff.
- **Architecture simulation:** use gem5 or a simple scalar simulator to show the ROB, squash, and transient window.
- **Threat-model exercise:** have students map a real-world scenario (browser, cloud, phone) to attacker capabilities and mitigations.

### 6.4 Assessment questions

- Explain why Meltdown works on affected Intel CPUs but not on AMD Zen.
- Why does KPTI mitigate Meltdown but not MDS?
- Why does retpoline not stop Spectre v1?
- Compare Spectre v1 and Spectre v2: what is mistrained or poisoned in each?
- What is a "gadget," and how does an attacker choose one?
- Why is SMT a threat multiplier?
- Why is constant-time code necessary but not sufficient?
- How did BHI bypass eIBRS and CSV2?
- Why is KASLR not a defense against transient execution?
- Design a mitigation for a hypothetical new branch predictor. What are the costs?
- Analyze a PoC and label the four stages: steer, transient execute, encode, decode.
- Why is "the CPU executed the instruction" the wrong mental model?

---

## 7. Timeline

| Date | Event |
|---|---|
| June 1, 2017 | Jann Horn (Google Project Zero) reports the issues under coordinated disclosure |
| January 3, 2018 | Public disclosure of Spectre and Meltdown; CVEs assigned |
| January 2018 | Meltdown and Spectre papers; KPTI/KAISER and retpoline deployed |
| May 2018 | "Spectre-NG": Spectre v4 / SSB (CVE-2018-3639), Spectre v3a (CVE-2018-3640) |
| July 2018 | NetSpectre: remote Spectre v1 over network |
| August 2018 | L1TF / Foreshadow (CVE-2018-3615, -3620, -3646) |
| 2018 | SpectreRSB (RSB poisoning), PortSmash, BranchScope, TLBleed |
| May 2019 | MDS / RIDL / ZombieLoad (CVE-2018-12126, -12127, -12130, CVE-2019-11091) |
| August 2019 | SWAPGS (CVE-2019-1125) |
| November 2019 | TAA (CVE-2019-11135) |
| March 2020 | LVI (CVE-2020-0551) |
| June 2020 | CrossTalk / SRBDS (CVE-2020-0543); CacheOut (CVE-2020-0548/-0549) |
| March 2022 | BHI / Spectre-BHB (CVE-2022-0001, CVE-2022-0002) |
| July 2022 | Retbleed (CVE-2022-29900, CVE-2022-29901) |
| August 2022 | EntryBleed (CVE-2022-4543) |
| July 2023 | Zenbleed (CVE-2023-20593) |
| August 2023 | Downfall (CVE-2022-40982); Inception (CVE-2023-20569) |
| 2024 | Ghostwrite (CVE-2024-44067); SLAM (linear-address masking) |
| 2025–2026 | Continued research on predictor reuse and "reloaded" variants; the field remains active |

---

## 8. Glossary

| Term | Meaning |
|---|---|
| **Transient execution** | Execution of instructions that are later squashed; leaves microarchitectural traces |
| **Speculative execution** | Executing before dependencies/permissions resolve; a superset of transient execution |
| **ROB** | Reorder buffer; tracks in-flight instructions |
| **PHT** | Pattern History Table; branch-direction predictor |
| **BTB** | Branch Target Buffer; caches branch targets |
| **RSB** | Return Stack Buffer; predicts return addresses |
| **Gadget** | A code sequence that reads a secret and encodes it into microarchitectural state |
| **Mistraining** | Training a predictor to make a specific wrong prediction |
| **Poisoning** | Injecting a specific target into a BTB/RSB entry |
| **Flush+Reload** | Shared-memory cache attack: flush, victim runs, time each line |
| **Prime+Probe** | No-shared-memory cache attack: fill sets, victim evicts, re-time |
| **Evict+Time** | Evict a set, victim runs, measure total time |
| **KPTI / KAISER** | Kernel page-table isolation; separates user and kernel page tables |
| **Retpoline** | `ret`-based trampoline for indirect branches; software Spectre-v2 mitigation |
| **IBRS / eIBRS** | Indirect Branch Restricted Speculation; enhanced hardware version |
| **STIBP** | Single Thread Indirect Branch Predictors |
| **IBPB** | Indirect Branch Prediction Barrier; flushes indirect predictor state |
| **SSBD** | Speculative Store Bypass Disable |
| **MD_CLEAR / VERW** | Buffer-clearing mitigation for MDS |
| **L1D_FLUSH** | L1 data cache flush on VM entry/exit |
| **PTE inversion** | L1TF mitigation; maps non-present PTEs to safe physical addresses |
| **KASLR** | Kernel Address Space Layout Randomization; not a defense against transient execution |
| **CFI** | Control-Flow Integrity |
| **CET / IBT / ENDBR** | Control-flow enforcement; indirect branch tracking and landing pads |
| **CSV2** | ARM Cache Speculation Variant 2; hardware Spectre-v2 mitigation |
| **LAM / TBI / UAI** | Linear Address Masking / Top Byte Ignore / Upper Address Ignore |
| **SRSO** | Speculative Return Stack Overflow; Inception mitigation |
| **GDS** | Gather Data Sampling; Downfall |
| **SRBDS** | Special Register Buffer Data Sampling; CrossTalk |

---

## 9. References

**Core papers**

- Kocher et al., *Spectre Attacks: Exploiting Speculative Execution*, 2018.
- Lipp et al., *Meltdown: Reading Kernel Memory from User Space*, USENIX Security 2018.
- Canella et al., *A Systematic Evaluation of Transient Execution Attacks and Defenses*, USENIX Security 2019.
- Van Bulck et al., *Foreshadow: Breaking the Virtual Memory Abstraction with Transient Out-of-Order Execution*, USENIX Security 2018.
- Koruyeh et al., *Spectre Returns! Speculation Attacks using the Return Stack Buffer*, USENIX WOOT 2018.
- Schwarz et al., *NetSpectre: Read Arbitrary Memory over Network*, USENIX Security 2019.
- Van Bulck et al., *LVI: Hijacking Transient Execution through Microarchitectural Data Injection*, IEEE S&P 2020.
- Moghimi, *Downfall: Exploiting Speculative Data Gathering*, USENIX Security 2023.
- Weber et al., *Retbleed: Arbitrary Speculative Code Execution with Return Instructions*, USENIX Security 2022.
- Tuchecheerer et al., *Inception: Exposing New Attack Surfaces with Transient Execution on AMD CPUs*, 2023.
- Hertogh et al., *SLAM: Spectre based on Linear Address Masking*, IEEE S&P 2024.
- *GhostWrite: Bypassing Access Control in a RISC-V CPU*, 2024.

**Project pages and advisories**

- Meltdown: `meltdownattack.com`
- Spectre: `spectreattack.com`
- Foreshadow/L1TF: `foreshadowattack.eu`
- MDS/RIDL/ZombieLoad: `mdsattacks.com`
- Downfall: `downfall.page`
- Retbleed: `comsec.ethz.ch/retbleed`
- Inception: `comsec.ethz.ch/research/microarch/inception`
- BHI/Spectre-BHB: `vusec.net/projects/bhi-spectre-bhb`
- SLAM: `vusec.net/projects/slam`
- Ghostwrite: `ghostwriteattack.com`

**CVEs mentioned**

CVE-2017-5753, CVE-2017-5715, CVE-2017-5754, CVE-2018-3639, CVE-2018-3640, CVE-2018-3693, CVE-2018-3615, CVE-2018-3620, CVE-2018-3646, CVE-2018-12126, CVE-2018-12127, CVE-2018-12130, CVE-2019-11091, CVE-2019-11135, CVE-2019-1125, CVE-2020-0543, CVE-2020-0548, CVE-2020-0549, CVE-2020-0551, CVE-2022-0001, CVE-2022-0002, CVE-2022-29900, CVE-2022-29901, CVE-2022-40982, CVE-2022-4543, CVE-2023-20569, CVE-2023-20593, CVE-2024-44067.

---

**One-sentence summary for the opening slide:** Spectre and Meltdown are not two bugs but one lesson — modern CPUs speculate, and the microarchitectural state left behind by squashed instructions is observable; every predictor, buffer, and shared resource added since 2018 has extended that lesson rather than ended it.
