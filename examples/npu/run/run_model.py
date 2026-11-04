#!/usr/bin/env python3
"""Run a .cvimodel on the NPU via CVI_NN, with no camera/VPSS anywhere.

    sudo python3 run_model.py <model.cvimodel> [iterations]

Fills the input tensor with a constant, runs forward N times, and reports
per-inference latency plus a few output values. This is the bare runtime API:
CVI_NN_RegisterModel -> GetInputOutputTensors -> Forward -> CleanupModel.
"""
import ctypes
import sys
import time

LIBDIR = "/mnt/system/lib"


class CVI_SHAPE(ctypes.Structure):
    _fields_ = [("dim", ctypes.c_int32 * 6), ("dim_size", ctypes.c_size_t)]


class CVI_TENSOR(ctypes.Structure):
    _fields_ = [
        ("name", ctypes.c_char_p),
        ("shape", CVI_SHAPE),
        ("fmt", ctypes.c_int),
        ("count", ctypes.c_size_t),
        ("mem_size", ctypes.c_size_t),
        ("sys_mem", ctypes.c_void_p),
        ("paddr", ctypes.c_uint64),
        ("mem_type", ctypes.c_int),
        ("qscale", ctypes.c_float),
        ("zero_point", ctypes.c_int),
        ("pixel_format", ctypes.c_int),
        ("aligned", ctypes.c_bool),
        ("mean", ctypes.c_float * 3),
        ("scale", ctypes.c_float * 3),
        ("owner", ctypes.c_void_p),
        ("reserved", ctypes.c_char * 32),
    ]


TP = ctypes.POINTER(CVI_TENSOR)


def load():
    ctypes.CDLL(f"{LIBDIR}/libcvikernel.so", mode=ctypes.RTLD_GLOBAL)
    lib = ctypes.CDLL(f"{LIBDIR}/libcviruntime.so", mode=ctypes.RTLD_GLOBAL)

    lib.CVI_NN_RegisterModel.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.CVI_NN_RegisterModel.restype = ctypes.c_int
    lib.CVI_NN_GetInputOutputTensors.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(TP), ctypes.POINTER(ctypes.c_int32),
        ctypes.POINTER(TP), ctypes.POINTER(ctypes.c_int32)]
    lib.CVI_NN_GetInputOutputTensors.restype = ctypes.c_int
    lib.CVI_NN_Forward.argtypes = [ctypes.c_void_p, TP, ctypes.c_int32, TP, ctypes.c_int32]
    lib.CVI_NN_Forward.restype = ctypes.c_int
    lib.CVI_NN_CleanupModel.argtypes = [ctypes.c_void_p]
    lib.CVI_NN_CleanupModel.restype = ctypes.c_int
    lib.CVI_NN_GetModelVersion.argtypes = [ctypes.c_void_p,
                                           ctypes.POINTER(ctypes.c_int32),
                                           ctypes.POINTER(ctypes.c_int32)]
    lib.CVI_NN_GetModelVersion.restype = ctypes.c_int
    lib.CVI_NN_GetModelTarget.argtypes = [ctypes.c_void_p]
    lib.CVI_NN_GetModelTarget.restype = ctypes.c_char_p
    return lib


def describe(t):
    dims = list(t.shape.dim[:t.shape.dim_size])
    return (f"name={t.name.decode() if t.name else '?'} dims={dims} "
            f"fmt={t.fmt} count={t.count} bytes={t.mem_size} "
            f"qscale={t.qscale:.6f} zp={t.zero_point}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    path = sys.argv[1]
    iters = int(sys.argv[2]) if len(sys.argv) > 2 else 5

    lib = load()
    model = ctypes.c_void_p()
    rc = lib.CVI_NN_RegisterModel(path.encode(), ctypes.byref(model))
    print(f"CVI_NN_RegisterModel -> rc={rc}")
    if rc != 0:
        return 1

    try:
        maj, mnr = ctypes.c_int32(), ctypes.c_int32()
        if lib.CVI_NN_GetModelVersion(model, ctypes.byref(maj), ctypes.byref(mnr)) == 0:
            print(f"model version {maj.value}.{mnr.value}")
        print(f"target: {lib.CVI_NN_GetModelTarget(model)}")

        ins, n_in = TP(), ctypes.c_int32()
        outs, n_out = TP(), ctypes.c_int32()
        rc = lib.CVI_NN_GetInputOutputTensors(
            model, ctypes.byref(ins), ctypes.byref(n_in),
            ctypes.byref(outs), ctypes.byref(n_out))
        print(f"CVI_NN_GetInputOutputTensors -> rc={rc} "
              f"inputs={n_in.value} outputs={n_out.value}")
        if rc != 0:
            return 1

        for i in range(n_in.value):
            t = ins[i]
            print(f"  in[{i}]  {describe(t)}")
            # constant fill; enough to prove the datapath moves bytes
            ctypes.memset(t.sys_mem, 128, t.mem_size)
        for i in range(n_out.value):
            print(f"  out[{i}] {describe(outs[i])}")

        rc = lib.CVI_NN_Forward(model, ins, n_in.value, outs, n_out.value)
        print(f"CVI_NN_Forward (warm-up) -> rc={rc}")
        if rc != 0:
            return 1

        t0 = time.perf_counter()
        for _ in range(iters):
            rc = lib.CVI_NN_Forward(model, ins, n_in.value, outs, n_out.value)
            if rc != 0:
                print(f"CVI_NN_Forward -> rc={rc}")
                return 1
        dt = (time.perf_counter() - t0) / iters
        print(f"\n{iters} iterations: {dt*1000:.2f} ms/inference, {1.0/dt:.2f} FPS")

        for i in range(min(n_out.value, 3)):
            t = outs[i]
            buf = (ctypes.c_uint8 * t.mem_size).from_address(t.sys_mem)
            vals = list(buf[:16])
            print(f"  out[{i}] first 16 bytes: {vals}")
        return 0
    finally:
        print(f"CVI_NN_CleanupModel -> rc={lib.CVI_NN_CleanupModel(model)}")


if __name__ == "__main__":
    sys.exit(main())
