#!/usr/bin/env python3
"""Ask /dev/ion directly which heaps exist and which will give us memory.

Independent of the vendor runtime: this is the kernel allocator CVI_RT sits on
top of. It answers "is there any usable memory on this board at all?", which is
a different question from "will libcviruntime use it".

Struct layouts and ioctl numbers come from the Cvitek kernel's
drivers/staging/android/uapi/ion.h -- *not* the upstream ION uapi:
ion_allocation_data has no `align` field and carries fd/paddr/name.

Each allocation is verified (fstat the fd, mmap it, touch a page) so that a
"success" means real memory and not just an ioctl that returned zero.

Run as root on the board:

    sudo python3 ion_probe.py
"""
import ctypes
import fcntl
import mmap
import os
import struct
import sys

DEV = "/dev/ion"


def iowr(nr, size):
    return 0xC0000000 | (size << 16) | (ord("I") << 8) | nr


ALLOC_SIZE = struct.calcsize("<QIIIIQ32s")   # 64
QUERY_SIZE = struct.calcsize("<IIQII")       # 24
HEAP_SIZE = struct.calcsize("<32sIIII")      # 48

ION_IOC_ALLOC = iowr(0, ALLOC_SIZE)
ION_IOC_HEAP_QUERY = iowr(8, QUERY_SIZE)

TYPES = {0: "system", 1: "system_contig", 2: "carveout", 3: "chunk",
         4: "dma", 5: "cma"}


def query_heaps(fd):
    # This fork's ION_IOC_HEAP_QUERY does not implement the "ask for 0 to learn
    # the count" convention: it copies up to `cnt` entries and leaves cnt
    # alone, padding the rest. So ask for a fixed batch and keep the plausible
    # prefix.
    n = 16
    buf = ctypes.create_string_buffer(n * HEAP_SIZE)
    q = struct.pack("<IIQII", n, 0, ctypes.addressof(buf), 0, 0)
    fcntl.ioctl(fd, ION_IOC_HEAP_QUERY, q, True)
    heaps, seen = [], set()
    for i in range(n):
        name, typ, hid, _, _ = struct.unpack_from("<32sIIII", buf.raw, i * HEAP_SIZE)
        if hid in seen or typ > 5:
            break
        seen.add(hid)
        heaps.append((name.split(b"\0")[0].decode(errors="replace"), typ, hid))
    return heaps


def alloc(fd, size, heap_mask, name="probe"):
    # must be a *mutable* buffer: ioctl(mutate=True) writes the result back
    arg = bytearray(struct.pack("<QIIIIQ32s", size, heap_mask, 0, 0, 0, 0,
                                name.encode()[:31]))
    fcntl.ioctl(fd, ION_IOC_ALLOC, arg, True)
    _, _, _, cfd, _, paddr, _ = struct.unpack("<QIIIIQ32s", bytes(arg))
    return cfd, paddr


def verify(cfd, paddr, size):
    """Prove the buffer is real: stat the fd, map it, write to it."""
    notes = []
    try:
        st = os.fstat(cfd)
        notes.append(f"fstat ok (mode={oct(st.st_mode)})")
    except OSError as e:
        notes.append(f"fstat FAILED: {e.strerror}")
        return "; ".join(notes)
    try:
        m = mmap.mmap(cfd, size, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)
        m[0] = 0x5A
        m[size - 1] = 0xA5
        notes.append("mmap+write ok")
        m.close()
    except Exception as e:
        notes.append(f"mmap FAILED: {e}")
    notes.append(f"paddr=0x{paddr:x}")
    return "; ".join(notes)


def main():
    print(f"opening {DEV}")
    fd = os.open(DEV, os.O_RDWR | os.O_CLOEXEC)

    heaps = query_heaps(fd)
    print(f"\n{len(heaps)} heap(s) registered:")
    for name, typ, hid in heaps:
        print(f"  id={hid:2d}  type={typ} ({TYPES.get(typ, '?')})  name={name!r}")

    print("\n4 KiB allocations, one heap at a time:")
    ok = []
    for name, typ, hid in heaps:
        mask = 1 << hid
        label = f"id={hid} {name or '(unnamed)'}"
        try:
            cfd, paddr = alloc(fd, 4096, mask)
            detail = verify(cfd, paddr, 4096)
            print(f"  {label:28s} -> {detail}")
            if "mmap+write ok" in detail:
                ok.append(hid)
        except OSError as e:
            print(f"  {label:28s} -> {e.strerror} (errno {e.errno})")

    os.close(fd)
    print()
    if ok:
        print(f"RESULT: heaps {ok} will give us real, mappable memory.")
    else:
        print("RESULT: no heap gave us usable memory.")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
