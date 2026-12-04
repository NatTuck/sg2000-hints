Below are summaries and references for each section of the deck, organized to match the proposed structure. Each entry pairs a concise summary with the key paper or survey to cite on the slide.

---

## 1. Taxonomy: where Rowhammer sits

**Summary.** Hardware security is best framed as a stack of interacting threat models rather than a single bug class. The four-class model distinguishes **logical** attacks (exploiting intended digital behavior), **physical observative** attacks (extracting secrets through power, EM, timing, or photonic side effects), **physical fault-injection** attacks (inducing faults via voltage, clock, EM, or laser), and **physical manipulative** attacks (tampering, probing, desoldering, supply-chain modification). Rowhammer is a hybrid: software access patterns (logical) induce physical disturbance errors in DRAM cells, and the resulting bit flips can be used for integrity or confidentiality attacks.

**References.**
- Kim et al., “Rowhammer attacks in dynamic random-access memory and defense methods,” *Sensors*, 2024 — comprehensive overview of Rowhammer as a DRAM-level vulnerability and the defense landscape.
- Recent Rowhammer survey (IEEE, 2026) — explicitly organizes attacks by **exploitation surface** (CPU-DRAM, heterogeneous platforms, application-specific) and defenses by **interposition stage**, which is useful for showing Rowhammer’s place in a broader taxonomy.

---

## 2. Rowhammer as the anchor

**Summary.** Rowhammer exploits the physical coupling between adjacent DRAM rows: repeatedly activating an aggressor row leaks charge from victim cells in neighboring rows, flipping bits before the next refresh. The vulnerability has moved well beyond the original DDR3 demonstration. Modern work shows it on **DDR5**, **GPU memory (GDDR)**, **trusted execution environments**, and **machine-learning workloads**, and defenses such as per-row activation counters and refresh management still struggle to balance security, performance, and deployability.

**References.**
- Kim et al., *Sensors* 2024 — introductory mechanism and defense overview.
- “Recent Advances in Rowhammer Attacks and Defenses: A Survey,” IEEE, 2026 — documents the shift to DDR5, GPU memory, TEEs, and ML workloads, and categorizes defenses into aggressor tracking, victim identification, aggressor isolation, and mitigation of defense-induced secondary risks.

---

## 3. Memory-centric extensions

### RAMBleed — turning Rowhammer into a read channel

**Summary.** RAMBleed shows that Rowhammer is not only an integrity attack. Because the probability of a bit flip can depend on the **value of neighboring bits**, an attacker can use Rowhammer as a **read side channel**: by observing whether a victim bit flips under controlled hammering, the attacker deduces that bit, including values belonging to other processes and the kernel. The attack demonstrated reading at roughly 3–4 bits per second on DDR3, and the authors argued DDR4 was not a fundamental limitation.

**References.**
- Kwong, Genkin, Gruss, and Yarom, “RAMBleed: Reading Bits in Memory Without Accessing Them,” *IEEE S&P* 2020 — the original read-side-channel paper.
- IEEE version — notes the modest read rate and the data-dependent flip property that makes the attack possible.

### Throwhammer — Rowhammer over the network

**Summary.** Throwhammer removes the assumption that the attacker must already execute code on the victim. Using **RDMA-enabled networks**, a remote client can send network packets that generate memory traffic in the victim’s DRAM buffers fast enough to trigger Rowhammer bit flips, and then exploit those flips for code execution on a remote key-value server. The paper also proposes a buffer allocator that isolates untrusted network-facing buffers in the DRAM address space as a defense.

**References.**
- Tatar, Konoth, Athanasopoulos, Giuffrida, Bos, and Razavi, “Throwhammer: Rowhammer Attacks over the Network and Defenses,” *USENIX ATC* 2018 — abstract states that the attacker triggers and exploits Rowhammer “directly from a remote machine by only sending network packets.”

### DDR5, GPU, TEE, and ML expansion

**Summary.** Rowhammer is no longer confined to Intel/AMD CPUs with DDR/LPDDR. Recent surveys document attacks on **DDR5 platforms**, **GPU GDDR memories** (e.g., GPUHammer), **trusted execution environments**, and **ML inference** (including accuracy degradation from induced faults). This expansion is important because it shows that the **attack surface is growing**, not shrinking, and that defenses designed for one platform may not transfer.

**References.**
- Recent Rowhammer survey, IEEE 2026 — explicitly states that attacks “have extended to DDR5 platforms, GPU memory, trusted execution environments (TEEs), and machine-learning workloads.”
- The same survey notes that DDR5-native protection, heterogeneous memory systems, and **defense-induced side channels** remain open challenges.

---

## 4. Microarchitectural side channels beyond transient execution

### Cache side-channel attacks (Prime+Probe, Flush+Reload)

**Summary.** Cache hierarchies are vulnerable to **timing-based** side channels that exploit differences between cache hits and misses. **Prime+Probe** lets an attacker infer which cache sets a victim accesses by observing contention; **Flush+Reload** gives finer granularity by flushing a shared cache line and measuring whether the victim reloads it. These attacks are especially effective in **shared environments** such as cloud systems, where tenants share cache resources, and they are foundational primitives for many microarchitectural attacks.

**References.**
- “Memory under siege: A comprehensive survey of side-channel attacks on memory,” *Computers & Security*, 2025 — describes Prime+Probe and Flush+Reload as the canonical cache attacks and emphasizes their effectiveness in shared cloud environments.
- A 2024 ACM Computing Surveys article on hardware improvements for secure execution also treats cache-based timing channels as a central class of microarchitectural side channels.

### Microarchitectural Data Sampling (MDS): RIDL, Fallout, ZombieLoad, Skyfall

**Summary.** MDS attacks leak data from **internal CPU buffers** — fill buffers, load ports, and store buffers — without relying on speculative control flow in the same way Spectre does. **RIDL**, **Fallout**, and **ZombieLoad** demonstrated that an attacker can sample privileged data as it transits these buffers, bypassing account permissions, virtualization boundaries, and protected memory regions. **Skyfall** is a later AMD-specific MDS-style family that further shows the leakage is not confined to one vendor. MDS is a distinct design-time leakage class: the buffers are **competitively shared**, and microcode mitigations that overwrite buffers on privilege changes have been necessary.

**References.**
- NSA Cybersecurity Advisory, “Guidance for Vulnerabilities Affecting Modern Processors (Update 2)” — defines MDS as a generic term encompassing Fallout, RIDL, and ZombieLoad, and notes that Spectre/Meltdown patches are not sufficient.
- IEEE model-checking paper on MDS — explains that the attacker steals information from **store buffers, line fill buffers, and load ports**, and that mitigations use microcode to overwrite internal buffers on privilege changes.

### Port contention and execution-unit contention (PortSmash)

**Summary.** Port contention exploits a **non-persistent** shared resource: the execution ports and functional units in an SMT core. **PortSmash** measures how long the spy’s own instructions are delayed when the victim issues instructions that compete for the same port. Because the delay depends on the victim’s instruction mix, this leaks secret-dependent execution behavior; the original work recovered an ECDSA private key from a TLS server and demonstrated leakage from SGX enclaves.

**References.**
- “Port Contention for Fun and Profit,” *IEEE S&P* 2019 — introduces **PORTSMASH**, describes port contention as a side channel on a non-persistent shared hardware resource, and presents an end-to-end key-recovery attack on OpenSSL’s ECDSA P-384.

### Power/EM side channels from unprivileged software (HOMARD)

**Summary.** HOMARD shows that **unprivileged millisecond- and milliampere-resolution power sensors** on modern Arm SoCs are sufficient to recover DRAM mapping functions and reveal data-dependent memory activity **without timers**. It reverse-engineers DRAM addressing from power alone and recovers Hamming weights and secret byte values by correlating rail current with data-dependent bit toggling. This blurs the line between “physical” and “microarchitectural” attacks: the sensor is benign telemetry, but it becomes an independent side channel when timing is unavailable or defeated.

**References.**
- Quéré et al., “HOMARD: Hammering Off-chip Memory via Aggregate Power Rail Disclosure,” arXiv 2026 (prepared for IEEE S&P 2027) — abstract states the attack recovers DRAM mapping and data dependence from unprivileged power sensors on Arm SoCs.

---

## 5. Fault injection: the physical counterpart to Rowhammer

### Voltage and clock glitching

**Summary.** Voltage and clock glitching inject short voltage drops/spikes or clock anomalies to disrupt logic for one or more cycles. These faults can cause **secure-boot bypass**, cryptographic key extraction, memory-protection circumvention, and firmware-integrity compromise. They are relatively low-cost and accessible (e.g., ChipWhisperer-class equipment) and have been demonstrated on real devices, including the SpaceX Starlink secure boot.

**References.**
- “A Survey of Hardware Fault Injection Attacks on Microcontrollers and SoCs” — classifies FI by physical mechanism (voltage glitches, clock glitches, EM interference, laser), establishes a five-step workflow, and lists **secure-boot bypass** and key extraction as realistic scenarios on ESP32, RISC-V, STM32, and PIC platforms.
- CWE-1247, “Improper Protection Against Voltage and Clock Glitches” — describes the attack pattern of launching a fault during signature verification to bypass secure boot.

### Electromagnetic fault injection (EMFI)

**Summary.** EMFI uses pulsed electromagnetic fields to induce faults in nearby circuitry without direct electrical contact. Recent work demonstrates practical EMFI on **commercial edge ML accelerators**: single pulses can produce reproducible outcome classes including silent data corruption, persistent state corruption, and loss of functionality, and can cause **misclassification during inference**. This extends fault injection from cryptographic devices to the ML inference integrity domain.

**References.**
- “Characterizing the Fault Response of the Intel Neural Compute Stick 2 Under Single-Pulse Electromagnetic Fault Injection,” arXiv 2026 — documents reproducible outcome classes and discusses persistent-state mechanisms on an edge NPU.
- “Late Breaking Results: Practical Electromagnetic Fault Injection on Intel Neural Compute Stick 2,” IEEE 2025 — provides empirical evidence of **misclassification during inference** on a commercial edge ML device.

### Laser fault injection (LFI)

**Summary.** Laser fault injection uses focused light to flip bits or corrupt control flow with high spatial precision. LFI is increasingly practical on secure elements and SoCs: a 2023 study extracted protected EEPROM pages from the DS28C36 secure authenticator with **99% success** using double laser pulses, and the attack was reproducible within a day. LFI can also permanently corrupt firmware by targeting flash memory during read operations.

**References.**
- “DeepCover DS28C36: A Hardware Vulnerability Identification and Exploitation Using T-Test and Double Laser Fault Injection,” IEEE 2023/2024 — reports extraction of protected EEPROM pages with 99% success using double laser fault injection.
- Journal of Cryptographic Engineering, 2023 — discusses **permanent fault injection** into microcontroller flash memory via laser illumination during read operations.

### Clock freezing and undervolting for static side channels: Chypothermia and Chypnosis

**Summary.** Static side-channel attacks require halting the clock so that secrets remain in registers and SRAM long enough to be probed or imaged. **Chypothermia** uses cryogenic cooling to interfere with on-chip mixed-signal components, disabling clock sensors and voltage sensors **without electrical tampering**, while preserving secret data. Combined with **Chypnosis** (undervolting-based clock halting), it can evade temperature sensors, defeat zeroization logic, and prevent key zeroization even in the **OpenTitan root of trust**.

**References.**
- Khojasteh Dana et al., “Chypothermia: Clock Freezing for Static Side-channel Attacks,” arXiv 2026 — demonstrates disabling clock and voltage sensors via cryogenic cooling and bypassing the OpenTitan alert handler’s key zeroization.

---

## 6. Code reuse and control-flow attacks

### ROP/JOP and hardware-assisted CFI

**Summary.** Code-reuse attacks such as **Return-Oriented Programming (ROP)** and **Jump-Oriented Programming (JOP)** hijack control flow by chaining existing code gadgets, bypassing DEP/NX. Hardware-based **Control Flow Integrity (CFI)** monitors indirect branches and returns to ensure they follow a legitimate control-flow graph. Forward CFI validates indirect jump targets; backward CFI protects return addresses. Hardware CFI implementations can achieve strong gadget reduction (e.g., 99.38% in one basic-block CFI evaluation), but coarse-grained schemes can often be bypassed by more complex code-reuse attacks.

**References.**
- Li, Wang, Li, and Zhang, “Hardware-Based Software Control Flow Integrity: Review on the State-of-the-Art Implementation Technology,” IEEE Access, 2024 — surveys ROP/JOP/return-into-libc, defines forward and backward CFI, and categorizes hardware CFI into label verification, instruction encryption, stack-edge detection, instruction tracing, sensitive-data isolation, and basic-block validation.

### Branch-predictor isolation failures: Spectre-BTI and VMSCAPE

**Summary.** Even after hardware mitigations such as IBRS, eIBRS, IBPB, and STIBP, branch-predictor state is not perfectly isolated across virtualization boundaries. **VMSCAPE** systematically analyzes branch-prediction state isolation and builds a **Spectre-BTI exploit that leaks from a host running unmodified software in default configuration**, without requiring attacker-controlled code in the host. This is a stronger cloud threat model than earlier Spectre-BTI attacks and shows that “branch predictor isolation” is an incomplete security property.

**References.**
- “VMSCAPE: Exposing and Exploiting Incomplete Branch Predictor Isolation in Cloud Environments,” IEEE S&P 2026 — states the attack leaks information from a host running unmodified software and identifies novel Spectre-BTI primitives across virtualization boundaries.

---

## 7. Hardware Trojans and supply-chain trust

**Summary.** Rowhammer assumes the hardware is **honest but fragile**. Hardware Trojans assume the hardware itself may be **maliciously modified** at design or fabrication. In chiplet-based 2.5D/3D integration, the supply chain is disaggregated: chiplets come from different vendors, and malicious chiplets, hardware Trojans, and IP theft become threats at multiple stages. Trojans can be inserted by an adversarial IP designer or an untrusted foundry and can compromise confidentiality, integrity, and availability; detection is complicated by process variation, stealth, and the lack of a “gold chip.”

**References.**
- Suzano et al., “On Hardware Security and Trust for Chiplet-Based 2.5D and 3D ICs: Challenges and Innovations,” IEEE Access, 2024 — surveys chiplet production chains and defines malicious chiplets, hardware Trojans, and chiplet IP theft as the central S&T threats in the “chiplet age.”
- The same survey notes that in a system-in-package supply chain, a hardware Trojan can be inserted by **either an adversarial IP designer or an untrusted foundry**.

---

## 8. Physical manipulation and tamper attacks

**Summary.** Physical access often collapses hardware-security assumptions. **Desoldering** a flash or memory chip allows an attacker to read, modify, and reinstall it, bypassing secure boot or extracting keys directly. Real CVEs document this pattern: devices with no storage encryption can have `/etc/passwd`, certificates, cryptographic keys, and PINs modified or read after the flash chip is removed and reprogrammed. Tamper-evident seals and hardware-level encryption are the minimal mitigations, but they are frequently absent in embedded systems.

**References.**
- CVE-2025-59105 (VulDB/MITRE analysis) — describes an attacker desoldering flash memory, modifying it, and reinstalling it to gain SSH root access, and notes the absence of storage encryption as the root cause.
- The analysis explicitly recommends **hardware-based encryption of storage media, secure-element integration, and physical security measures such as tamper-evident seals** as mitigations.

---

## 9. Cross-cutting lessons for the deck

A closing slide can synthesize three themes that recur across all sections:

1. **Defenses create side channels.** Rowhammer mitigations such as per-row activation counters and probabilistic tracking can themselves introduce new leakage; the recent survey identifies **defense-induced side channels** as an open challenge.
2. **Trust assumptions are fragile.** Remote Rowhammer invalidates the “local code execution” assumption; VMSCAPE invalidates “branch predictor isolation”; chiplet supply chains invalidate “the foundry is trusted.”
3. **Hardware security is co-design.** Cache attacks, MDS, port contention, power sensors, and fault injection all exploit **shared physical or microarchitectural resources**, so effective defenses require coordination across architecture, microarchitecture, firmware, and system software.

If you want, I can also turn this into a **slide-by-slide outline with suggested visual diagrams** (e.g., a DRAM subarray diagram for Rowhammer, a buffer-leak diagram for MDS, or a chiplet supply-chain flow for the Trojan section).
