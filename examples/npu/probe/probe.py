#!/usr/bin/env python3
"""Probe whether the TPU runtime can get memory on this board.

The whole Cvitek stack allocates from an ION carveout that this image's device
tree declares with size zero. This asks the one question that decides
everything else: can CVI_RT get a buffer, or not?

Deliberately the least invasive thing that touches the driver: initialise,
allocate, free, shut down. No command buffers, nothing submitted to the TPU.

Run on the board as root (the device node is 0600 root):

    sudo python3 probe.py
"""
import ctypes
import os
import sys

LIB = "/mnt/system/lib/libcviruntime.so"
CVIRUNTIME_DIR = "/mnt/system/lib"

CVI_RC_SUCCESS = 0


def load():
    # libcviruntime needs libcvikernel from the same directory; be explicit
    # rather than relying on the RPATH.
    try:
        ctypes.CDLL(os.path.join(CVIRUNTIME_DIR, "libcvikernel.so"), mode=ctypes.RTLD_GLOBAL)
    except OSError as e:
        print(f"  (could not preload libcvikernel: {e})")
    return ctypes.CDLL(LIB, mode=ctypes.RTLD_GLOBAL)


def bind(lib):
    lib.CVI_RT_Init.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    lib.CVI_RT_Init.restype = ctypes.c_int
    lib.CVI_RT_DeInit.argtypes = [ctypes.c_void_p]
    lib.CVI_RT_DeInit.restype = ctypes.c_int

    lib.CVI_RT_MemAlloc.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
    lib.CVI_RT_MemAlloc.restype = ctypes.c_void_p
    lib.CVI_RT_MemFree.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    lib.CVI_RT_MemFree.restype = None
    lib.CVI_RT_MemGetPAddr.argtypes = [ctypes.c_void_p]
    lib.CVI_RT_MemGetPAddr.restype = ctypes.c_uint64
    lib.CVI_RT_MemGetVAddr.argtypes = [ctypes.c_void_p]
    lib.CVI_RT_MemGetVAddr.restype = ctypes.c_void_p
    lib.CVI_RT_MemGetSize.argtypes = [ctypes.c_void_p]
    lib.CVI_RT_MemGetSize.restype = ctypes.c_uint64


def try_alloc(lib, rt, size):
    print(f"  CVI_RT_MemAlloc({size}) ...")
    mem = lib.CVI_RT_MemAlloc(rt, size)
    if not mem:
        print("    -> NULL   (allocation failed)")
        return None
    paddr = lib.CVI_RT_MemGetPAddr(mem)
    vaddr = lib.CVI_RT_MemGetVAddr(mem)
    got = lib.CVI_RT_MemGetSize(mem)
    print(f"    -> handle=0x{mem:x} paddr=0x{paddr:x} "
          f"vaddr={hex(vaddr) if vaddr else None} size={got}")
    return mem


def main():
    print(f"libcviruntime: {LIB}")
    lib = load()
    bind(lib)

    rt = ctypes.c_void_p()
    rc = lib.CVI_RT_Init(ctypes.byref(rt))
    print(f"CVI_RT_Init -> rc={rc} handle={hex(rt.value) if rt.value else None}")
    if rc != CVI_RC_SUCCESS:
        print("FAILED: the runtime will not even initialise.")
        return 1

    mems = []
    try:
        for size in (4096, 1 << 20, 8 << 20):
            m = try_alloc(lib, rt, size)
            if m:
                mems.append(m)
    finally:
        for m in mems:
            lib.CVI_RT_MemFree(rt, m)
        print(f"freed {len(mems)} buffer(s)")

    rc = lib.CVI_RT_DeInit(rt)
    print(f"CVI_RT_DeInit -> rc={rc}")

    print()
    if mems:
        print("RESULT: the runtime can allocate. The carveout is not the blocker.")
        return 0
    print("RESULT: the runtime cannot allocate at all.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
