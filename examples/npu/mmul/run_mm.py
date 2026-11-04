#!/usr/bin/env python3
"""Run a cvimodel with a raw input file and dump the raw output.

    sudo python3 run_mm.py <model.cvimodel> <input.bin> <output.bin> [iters]

Fills input tensor 0 from <input.bin>, runs forward [iters] times, writes
output tensor 0 to <output.bin>, and reports per-inference latency.

Deliberately generic: it does not assume the dtype, it just moves the number of
bytes the tensor asks for, so the same script serves int8 and bf16 tests.
"""
import ctypes
import sys
import time

LIBDIR = "/mnt/system/lib"
FMT = {0: "fp32", 1: "int32", 2: "uint32", 3: "bf16",
       4: "int16", 5: "uint16", 6: "int8", 7: "uint8"}


class CVI_SHAPE(ctypes.Structure):
    _fields_ = [("dim", ctypes.c_int32 * 6), ("dim_size", ctypes.c_size_t)]


class CVI_TENSOR(ctypes.Structure):
    _fields_ = [
        ("name", ctypes.c_char_p), ("shape", CVI_SHAPE), ("fmt", ctypes.c_int),
        ("count", ctypes.c_size_t), ("mem_size", ctypes.c_size_t),
        ("sys_mem", ctypes.c_void_p), ("paddr", ctypes.c_uint64),
        ("mem_type", ctypes.c_int), ("qscale", ctypes.c_float),
        ("zero_point", ctypes.c_int), ("pixel_format", ctypes.c_int),
        ("aligned", ctypes.c_bool), ("mean", ctypes.c_float * 3),
        ("scale", ctypes.c_float * 3), ("owner", ctypes.c_void_p),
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
    return lib


def describe(t):
    dims = list(t.shape.dim[:t.shape.dim_size])
    return (f"{t.name.decode() if t.name else '?'} dims={dims} "
            f"fmt={FMT.get(t.fmt, t.fmt)} bytes={t.mem_size} qscale={t.qscale:.6f}")


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    model_path, in_path, out_path = sys.argv[1:4]
    iters = int(sys.argv[4]) if len(sys.argv) > 4 else 1

    lib = load()
    model = ctypes.c_void_p()
    rc = lib.CVI_NN_RegisterModel(model_path.encode(), ctypes.byref(model))
    if rc != 0:
        print(f"CVI_NN_RegisterModel -> rc={rc}")
        return 1

    try:
        ins, n_in = TP(), ctypes.c_int32()
        outs, n_out = TP(), ctypes.c_int32()
        rc = lib.CVI_NN_GetInputOutputTensors(
            model, ctypes.byref(ins), ctypes.byref(n_in),
            ctypes.byref(outs), ctypes.byref(n_out))
        if rc != 0:
            print(f"GetInputOutputTensors -> rc={rc}")
            return 1
        for i in range(n_in.value):
            print(f"  in[{i}]  {describe(ins[i])}")
        for i in range(n_out.value):
            print(f"  out[{i}] {describe(outs[i])}")

        data = open(in_path, "rb").read()
        t = ins[0]
        if len(data) != t.mem_size:
            print(f"input size {len(data)} != tensor size {t.mem_size}")
            return 1
        ctypes.memmove(t.sys_mem, data, t.mem_size)

        rc = lib.CVI_NN_Forward(model, ins, n_in.value, outs, n_out.value)
        if rc != 0:
            print(f"warm-up forward -> rc={rc}")
            return 1

        if iters > 1:
            t0 = time.perf_counter()
            for _ in range(iters):
                lib.CVI_NN_Forward(model, ins, n_in.value, outs, n_out.value)
            dt = (time.perf_counter() - t0) / iters
            print(f"  {iters} iters: {dt*1000:.2f} ms  ({1.0/dt:.1f} FPS)")

        o = outs[0]
        buf = (ctypes.c_uint8 * o.mem_size).from_address(o.sys_mem)
        open(out_path, "wb").write(bytes(buf))
        print(f"  wrote {o.mem_size} bytes to {out_path}")
        return 0
    finally:
        lib.CVI_NN_CleanupModel(model)


if __name__ == "__main__":
    sys.exit(main())
