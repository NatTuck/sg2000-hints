# Bringing up the NPU

Notes for the slides. What it actually took to execute one instruction on the
SG2000's neural accelerator — the diagnosis, the fix, and the parts that
generalise to any accelerator bring-up.

The short version: the hardware was fine the whole time, the driver was fine,
the runtime was fine. **One integer in a memory map was zero**, and everything
downstream of it was unreachable.

## Starting point

A Milk-V Duo S running the `scpcom` Debian image already looks like a working
NPU platform:

```
$ ls /dev/cvi-tpu0          crw------- root root 245, 0
$ lsmod | grep soph_tpu     soph_tpu  28822  0
$ ls /mnt/system/lib/       libcviruntime.so  libcvikernel.so  libcvimath.so
$ ls /mnt/system/usr/bin/ai/ ~60 sample binaries
```

`libcviruntime` exports the whole `CVI_NN_*` model API and `CVI_RT_*` context
API. `libcvikernel` exports 313 symbols — the actual instruction set
(`cvikernel_init_1822`, `bmk1822_tiu_convolution`,
`bmk1822_tiu_matrix_multiplication`, `bmk1822_tdma_g2l_tensor_copy`, …).

What is *not* there: any `.cvimodel` at all. Every sample binary exits with a
usage message.

## The failure, and how far down it went

The first attempt to run a sample:

```
$ sudo sample_img_object_detection YOLOV5_DET_COCO80 . bus.jpg
ioctl SYS_ION_ALLOC failed
allocate ion failed
[base_image.cpp:163] [E] allocate memory failed
```

`dmesg` gave the useful line:

```
[0] carveout heap size:0 bytes, used:0 bytes
```

So the media path was asking the ION allocator for memory and the carveout heap
had zero capacity. A probe that bypasses the media layer entirely and calls the
TPU runtime directly showed this was not a media problem:

```
CVI_RT_Init -> rc=0                      # the runtime initialises fine
CVI_RT_MemAlloc(4096) ...                # the smallest thing it can ask for
reopen ion dev
reopen ion dev success                   # x3, it retries
ion ioctl fail:: Cannot allocate memory  # x3
python3: cvi_device_mem.cpp:451: mem_alloc_raw: Assertion `0' failed.
Aborted (core dumped)                    # exit 134
```

Three things here are worth a slide of their own:

1. **It dies on 4 KiB.** Not weights, not tensors, not a command buffer — the
   very first allocation.
2. **It `assert`s instead of returning an error.** A recoverable `ENOMEM`
   becomes `SIGABRT`. That means `CVI_NN_RegisterModel` *cannot* report
   out-of-memory to its caller; the library will not return. Everything above
   it is defenceless.
3. **Init succeeding tells you nothing.** The driver opened, the device node
   existed, the runtime was healthy. All of that was true and none of it
   mattered.

## Where the zero came from

Going around the vendor library and talking to `/dev/ion` directly:

```
3 heap(s) registered:
  id= 2  ion_system_heap   -> mmap+write ok, paddr=0x0
  id= 1  (unnamed)         -> mmap+write ok, paddr=0x0
  id= 0  (unnamed)         -> Cannot allocate memory (errno 12)
```

Two lessons in one table. **ION was not broken — one heap was empty.** And a
working heap is not a usable one: ids 1 and 2 hand back mappable memory but
with `paddr=0`, i.e. not physically contiguous, which is useless to a bus
master that has no IOMMU and addresses memory by physical address.

> Detour worth knowing: Cvitek's ION is *not* the upstream ION uapi.
> `ion_allocation_data` has no `align` field and carries `fd`/`paddr`/`name`,
> and `ION_IOC_HEAP_QUERY` does not implement the "ask for zero to learn the
> count" convention. Guessing the struct gets you `ENOTTY`.

The heap size comes from the device tree, and only from there — `cvitek_ion.c`
reads it out of `reserved-memory/ion` at probe time. There is no module
parameter, no sysfs knob, no runtime override:

```dts
reserved-memory {
    ion { compatible = "ion-region"; size = <0x0 0x0>; };
};
```

`size = 0`. The carveout heap therefore exists, is registered, and has no
memory.

## The real cause: one knob, two meanings

The zero was not an accident. It was a build-time decision:

```make
# configs/duos/settings.mk
SECOND_CPU ?= camera
ifeq ($(SECOND_CPU),arduino)
ION_SIZE=0
```

The SG2000 has a single small C906L core that can *either* run the vendor
camera stack *or* be handed to a user FreeRTOS/Arduino image through
remoteproc — not both. And `S00kmod`, the boot script that loads kernel
modules, decided which by asking how big the ION carveout was:

```sh
if [ $ion_size != 0 ]; then
    insmod soph_vi.ko; insmod soph_vpss.ko; insmod soph_vo.ko; ...
fi
insmod soph_tpu.ko        # unconditional
```

So:

```
ION_SIZE > 0  ⇒  carveout exists  ⇒  camera stack loads
                                  ⇒  vendor RTOS takes the C906L
                                  ⇒  Arduino personality is dead
```

The carveout and the camera stack were welded together by a single test, and
we wanted one without the other. **That is the whole bug.** The NPU needs the
carveout; the Arduino work needs the C906L; nothing about those two facts
should have been connected.

## The fix

Four small changes to the *image build* — not to the running board:

| file | change |
|---|---|
| `configs/duos/settings.mk` | new `SECOND_CPU=arduino-tpu` personality, `ION_SIZE=64` |
| `configs/chip/sg200x/chip.mk` | inject the `arduino-rproc.dtsi` fragment for the new personality too, so it keeps `rproc@9fe00000`, `vdev0*`, and the mailbox |
| `scripts/addons/load-systemko/S00kmod` | gate the camera stack on `/boot/arduino` instead of on the carveout size |
| `scripts/addons/preconfigure/addon.mk` | write `/boot/arduino` for both arduino flavours |

The new personality is a *third* `SECOND_CPU` value rather than a command-line
`ION_SIZE=64` override, because `SECOND_CPU` is part of the docker build-volume
key. Overriding `ION_SIZE` alone would reuse the same build tree, and
`$(BUILDDIR)/$(BOARD)-$(VARIANT)/memmap.py` has no prerequisites — so make
would not regenerate it, and you would get a stale memory map compiled into a
fresh-looking image.

Resulting device tree:

```dts
reserved-memory {
    ion { compatible = "ion-region"; size = <0x00 0x4000000>; };   /* 64 MiB */
};
cvitek-ion {
    heap_carveout@0 { compatible = "cvitek,carveout"; memory-region = <&ion_reserved>; };
};
```

## What it took to write code against it

Two obstacles that had nothing to do with the hardware.

**The samples are all camera-shaped.** Every binary in `/mnt/system/usr/bin/ai`
goes through the TDL SDK, which builds a VPSS image to hold the frame before it
ever loads a model. With the camera stack deliberately not loaded, none of them
can run. The bare `CVI_NN` API can, and that is the only path:

```c
CVI_NN_RegisterModel(path, &model);
CVI_NN_GetInputOutputTensors(model, &in, &n_in, &out, &n_out);
memcpy(in[0].sys_mem, data, in[0].mem_size);
CVI_NN_Forward(model, in, n_in, out, n_out);
CVI_NN_CleanupModel(model);
```

No VPSS, no VI, no VO. You allocate an input buffer and copy into the tensor.

**There is no compiler on the board.** No `gcc`, so the probes were written in
Python against `ctypes`, declaring the structs from `cviruntime.h`. That turned
out to be a feature — a `ctypes` probe is a text file you can scp and edit,
where a cross-compiled binary is a build-system problem.

## What running actually looks like

Vendor model, `scrfd_768_432_int8_1x.cvimodel`:

```
CVI_NN_RegisterModel -> rc=0    version 1.4    target cv181x
inputs=1  [1,3,768,432] int8    outputs=9  (score/bbox/kps, 3 scales)
CVI_NN_Forward -> rc=0
9.52 ms/inference, 105 FPS
```

Our own model, the 898-parameter convnet from `examples/npu/smoke/`, compiled
by TPU-MLIR 1.30.2:

```
version 1.4    target cv181x
0.28 ms/inference, 3609 FPS
```

Two numbers to keep. **~0.3 ms is the fixed cost per inference** — that model
has about 900 parameters, so 0.28 ms is essentially all launch overhead.
Anything cheaper than that is free; anything more expensive is measurable.
And the model version matches across a 2026 compiler and the board's 2024.12
runtime, so the format is stable.

## What generalises

- **A device can be fully "present" and completely unusable.** Driver loaded,
  node exists, library exports 300 symbols, and the first 4 KiB of allocation
  aborts the process.
- **Fixed-function accelerators need contiguous physical memory**, and without
  an IOMMU that is a boot-time decision. `reserved-memory` is the API; the
  size is fixed before the kernel's page allocator exists. There is no runtime
  fix, which is why the fix had to be an image rebuild.
- **"Working" and "usable" are different tests.** Two of the three heaps
  allocated happily and returned `paddr=0`. Only the third could feed a DMA
  engine, and only the third was empty.
- **Vendor libraries assert instead of returning errors.** Worth knowing before
  you write error handling that can never run.
- **Coupling is the bug.** Nothing was broken; two independent facts — "does
  the NPU need a carveout" and "does the camera stack get the little core" —
  were expressed as one test. Finding that took longer than fixing it.

## Caution for next time

The first attempt at this edited the `ion` size in the `.dtb` on the running
board and rebooted it. The board never came back and had to be reflashed. A
boot-time memory reservation is not something to patch on a machine you cannot
put a serial console on: get it right in the image build, flash a spare card,
and keep the working one.

## Reproducing

```sh
# image (host, docker)
./build-duos-frog.sh                     # SECOND_CPU=arduino-tpu, ION_SIZE=64

# verify without booting
#   ion { size = <0x0 0x4000000> } in the kernel dtb
#   /boot/arduino present, /boot/camera absent in the rootfs

# on the board
cat /sys/kernel/debug/ion/cvi_carveout_heap_dump/total_mem   # 67108864
lsmod | grep -E 'soph_tpu|soph_vi'                           # tpu only
sudo python3 examples/npu/probe/probe.py                     # CVI_RT_MemAlloc
sudo python3 examples/npu/run/run_model.py scrfd_768_432_int8_1x.cvimodel 5
```
