Here's a complete slide deck outline for your course, built around the core trade-off your students need to internalize: **as chips get faster and add high-speed interfaces like Ethernet and PCIe, GPIO becomes simultaneously more abundant in count but less directly useful for bit-banging and real-time control**. The examples span the full $0.10 → ~$100 range you requested, with RAM scaling from 2 KB to multiple gigabytes.

---

### Slide 1: Title & The Core Selection Problem

**Title:** Selecting a Chipset / Dev Board: From $0.10 to $100 (and KB to GB)

**Subtitle:** Why the “best” chip depends entirely on what you need it to do — and how GPIO stops being your Swiss Army knife.

**Key framing for the lecture:** Every chip below can blink an LED. The differences live in three axes:
1. **Memory** (KB → GB) — determines what software stack you can run.
2. **Hard-wired high-speed interfaces** (Ethernet, PCIe) — determines system-level connectivity.
3. **GPIO quantity vs. GPIO utility** — a trade-off that surprises many students.

---

### Slide 2: The $0.10 Tier — “Barely a Computer”

**Chip example:** WCH CH570 / CH572 (RISC-V)

- **Unit cost:** ~$0.10 (literally “a dime”)
- **RAM:** 12 KB SRAM (plus 256 KB flash) — the CH32V003 sibling goes as low as 2 KB SRAM / 16 KB flash
- **Interfaces:** Up to 12 GPIO, 6 PWM, **I2C**, UART, SPI, USB 2.0, 2.4 GHz wireless, BLE 5.0

**What the GPIO does here:** *Everything.* With only 12 GPIO, every pin is precious. You may bit-bang protocols, drive LEDs directly, read buttons, and implement custom timing loops in firmware. The GPIO *is* the system.

**Selection signal:** Choose this tier when you need a single function — a sensor node, a wireless tag, a USB dongle — and every cent of BOM cost matters. There is no Linux here; you write bare-metal C.

---

### Slide 3: The $1–$5 Tier — The Modern Workhorse MCU

**Chip example:** Raspberry Pi RP2040

- **Unit cost:** ~$1 (dev boards from ~$6)
- **RAM:** 264 KB SRAM (plus external flash)
- **Interfaces:** 30 multifunction GPIO (4 with 12-bit ADC), 2× I2C, 2× SPI, 2× UART, 16× PWM

**What the GPIO does here:** Still highly capable. The RP2040’s programmable I/O (PIO) blocks let students implement custom high-speed protocols on GPIO — DVI video, WS2812 LED chains, logic analyzers — without dedicated hardware. GPIO remains a *creative* resource.

**Selection signal:** This is the “default” choice for projects that need flexibility, dual-core headroom, and a gentle learning curve. No Ethernet, no PCIe — but you can add them externally via SPI.

**Alternative example at this tier:** ESP32-C3 (~$2–$4 chip, ~$5 dev board) with 400 KB SRAM, 13 usable GPIO, 1× I2C, 1× SPI, 1× UART, and integrated Wi-Fi/BLE. GPIO count starts dropping as the radio takes over silicon area.

---

### Slide 4: The $5–$15 Tier — MCU with Hard-Wired Ethernet

**Chip example:** STM32F407 (ARM Cortex-M4)

- **Unit cost:** ~$9–$12 single-unit, ~$6–$7 at volume
- **RAM:** 192 KB SRAM (some variants 196 KB)
- **Interfaces:** **Ethernet MAC**, 3× I2C, 3× SPI, 4× USART, 2× UART, USB OTG, CAN

**What the GPIO does here:** The pin count is higher (100-pin packages are common), but many pins are now consumed by the Ethernet RMII/MDIO bus, USB PHY, and alternate functions. The **pin-mux table** becomes your daily reference — a pin is rarely “just a GPIO”. You can still bit-bang, but the chip *expects* you to use its dedicated peripherals.

**Selection signal:** Choose this when you need deterministic, real-time Ethernet (industrial control, motor drives, data acquisition) but do not need an MMU or an operating system. The Ethernet is hard-wired, not an external SPI chip.

---

### Slide 5: The $2–$10 Tier — The Linux-Capable Anomaly

**Chip example:** Allwinner V3s (ARM Cortex-A7)

- **Unit cost:** ~$2.90–$4.30 in volume (dev boards ~$22–$45)
- **RAM:** 64 MB DDR2 **integrated in-package** (SIP) — no external RAM chip required
- **Interfaces:** 10/100 Ethernet, I2C, SPI, UART, camera interface

**Why this chip belongs in the lecture:** The V3s breaks the mental model. It has **megabytes of RAM** and runs Linux, yet costs less than many high-end MCUs. GPIO here is managed by Linux — you interact with `/sys/class/gpio` or use a kernel driver. Real-time bit-banging becomes unreliable because the OS scheduler owns the pins.

**Selection signal:** When you need a full Linux userland (networking stack, filesystem, Python) at the lowest possible BOM cost, and your GPIO needs are low-speed and non-critical.

---

### Slide 6: The ~$20–$50 Tier — The SG2000 (Your Course Board) as a Case Study

**Chip / Board:** SOPHGO SG2000 (Milk-V Duo S / DuoModule 01)

- **Board cost:** ~$41 (DuoModule 01 evaluation board); Duo S module pricing is in the same range
- **RAM:** 512 MB DDR3 (SIP)
- **Interfaces:** 6× I2C, 5× UART, 4× SPI, 16× PWM, 6× ADC, up to 128 GPIO, **100 Mbps Ethernet**, USB 2.0, dual MIPI-CSI, Wi-Fi 6 / BLE 5.2

**What the GPIO does here:** 128 GPIO sounds enormous, but look at the pin-mux reality. The MIPI camera lanes, Ethernet RMII, USB, and SDIO consume large blocks of pins. The GPIOs that *remain* are excellent for headers, LEDs, sensors, and low-speed control — but they are no longer the primary compute path. The SG2000 also contains an **8051 core** specifically to offload real-time I/O tasks from the Linux/RISC-V core — an explicit admission that general-purpose GPIO under Linux is not always enough.

**Selection signal:** This is the “embedded Linux + vision + connectivity” sweet spot for a university lab. You get Ethernet, camera inputs, and a full OS without paying for PCIe.

---

### Slide 7: The ~$70–$100+ Tier — PCIe Enters the Chat

**Chip / Module example:** Raspberry Pi Compute Module 4 (BCM2711) or Rockchip RK3399

- **Unit cost:** CM4 modules start around $50 (1 GB RAM) and scale to $155+ (8 GB RAM) depending on RAM/eMMC configuration. RK3399-based SOMs are available around $75.
- **RAM:** **1 GB → 8 GB LPDDR4** (CM4); RK3399 boards commonly 2 GB → 4 GB LPDDR3/4.
- **Interfaces:** **PCIe Gen 2 ×1** (CM4), Gigabit Ethernet, USB 2.0, 28–40 GPIO, dual camera interfaces. RK3399 adds **PCIe 2.1 ×4** and multiple display outputs.

**What the GPIO does here:** GPIO is now a *management* interface, not a data path. You use it for enable signals, reset lines, status LEDs, and power sequencing — not for moving data. If you need to move data, you use PCIe (NVMe SSD, discrete GPU, FPGA accelerator) or Gigabit Ethernet. The 40-pin header on a CM4 carrier board is a convenience, not the chip’s reason for existing. **Pin-mux conflicts are severe**; a single pin may offer five alternate functions, and choosing the wrong one silently breaks a peripheral.

**Selection signal:** Choose this tier when the project needs an SSD, an AI accelerator, multi-camera capture, or a full desktop-class Linux environment. GPIO is no longer the star of the show — the high-speed serial lanes are.

---

### Slide 8: The Big Picture — A Visual Summary Table

| Tier | Example Chip | Unit Cost | RAM | Key Hard Interfaces | GPIO Reality |
|---|---|---|---|---|---|
| **Dime** | WCH CH570 | ~$0.10 | 12 KB SRAM | I2C, SPI, UART, USB, BLE | 12 GPIO — **every pin is a resource** |
| **Workhorse** | RP2040 | ~$1 | 264 KB SRAM | 2× I2C, 2× SPI, 2× UART, PIO | 30 GPIO — **creatively programmable** |
| **Ethernet MCU** | STM32F407 | ~$9–12 | 192 KB SRAM | **Ethernet MAC**, I2C, SPI, CAN | Pins shared with Ethernet/USB; **mux table required** |
| **Linux Anomaly** | Allwinner V3s | ~$3–5 (chip) | 64 MB DDR2 | 100M Ethernet, I2C, SPI | GPIO under Linux — **not for bit-banging** |
| **Course Board** | **SG2000** | ~$41 (board) | **512 MB DDR3** | 100M Ethernet, 6× I2C, MIPI-CSI | 128 GPIO but muxed; **8051 offloads real-time I/O** |
| **PCIe Class** | CM4 / RK3399 | ~$50–155 | **1–8 GB** | **PCIe**, GbE, USB, MIPI | GPIO is **management, not data path** |

---

### Slide 9: The Central Lesson — GPIO Utility vs. Chip Capability

**The paradox to leave students with:**

> **GPIO pin count generally rises** as chips get larger packages — but **GPIO utility per pin falls** as high-speed interfaces claim silicon and pin-mux resources.

- **At the $0.10 tier:** A GPIO pin can be a UART, a PWM, a button input, and a bit-banged I2C bus — all at once, in firmware.
- **At the $10 tier:** A pin is *either* RMII_TXD0 *or* a GPIO *or* a timer output. You must read the datasheet’s alternate-function table before writing a single line of code.
- **At the $100 tier:** The GPIO header is for board management (fan enable, reset, LED). If you need bandwidth, you route it through PCIe or Ethernet. Trying to bit-bang high-speed data on a Linux-managed GPIO pin is an exercise in frustration.

**Slide prompt for discussion:** “If your project needs to toggle a pin within 100 ns of an external event, which tier can you use? If it needs to store 1 TB of data and serve it over a network, which tier?”

---

### Slide 10: A Decision Checklist for Student Projects

Give students this checklist to tape to their monitor:

1. **Memory budget:** Does your software stack fit in KB (bare-metal), MB (RTOS/Linux-lite), or GB (full Linux + applications)? That alone eliminates most tiers.
2. **Hard real-time?** If yes, stay at the MCU tiers (RP2040, STM32) or use the SG2000’s 8051 core. Linux GPIO is not deterministic.
3. **Hard-wired Ethernet needed?** If the project must *serve* data over the network, start at the STM32F407 tier or above. An SPI Ethernet chip adds cost and CPU overhead.
4. **PCIe needed?** Only if you need NVMe storage, an FPGA accelerator, or a discrete GPU. PCIe is a >$50-class feature.
5. **Count the pin-mux conflicts before committing to a part number.** A chip with 100 GPIO may only give you 20 usable pins after Ethernet, USB, camera, and debug are assigned.

**Closing thought:** The SG2000 board your course uses sits deliberately in the middle of this landscape — it gives you Linux, Ethernet, and camera interfaces at a price that still feels like an MCU board, while teaching you that GPIO is a *scarce, muxed resource* the moment you leave the dime-tier world.
