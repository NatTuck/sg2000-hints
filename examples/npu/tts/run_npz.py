#!/usr/bin/env python3
"""Run a cvimodel with named inputs from an .npz and dump its outputs.

    sudo python3 run_npz.py <model.cvimodel> <inputs.npz> <outputs.npz> [iters]

Inputs are matched to tensors by name. Arrays are converted to the tensor's
own dtype, so you can pass float32 for a bf16 tensor and it will narrow.

This is the general runner for multi-input models -- the TTS vocoder takes
five tensors (m_p_exp, logs_p_exp, y_mask, zp_noise, noise_scale).
"""
import ctypes
import sys
import time

import numpy as np

LIBDIR = "/mnt/system/lib"
FMT = {0: "fp32", 1: "int32", 2: "uint32", 3: "bf16",
       4: "int16", 5: "uint16", 6: "int8", 7: "uint8"}
NP_DTYPE = {0: np.float32, 1: np.int32, 2: np.uint32, 4: np.int16,
            5: np.uint16, 6: np.int8, 7: np.uint8}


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


def f32_to_bf16(a):
    f = np.ascontiguousarray(a, dtype=np.float32)
    i = f.view(np.uint32).copy()
    lsb = (i >> 16) & 1
    return ((i + 0x7FFF + lsb) >> 16).astype(np.uint16)


def as_bytes(arr, fmt):
    """Convert a numpy array into the byte layout the tensor wants."""
    if fmt == 3:
        return f32_to_bf16(arr).tobytes()
    dt = NP_DTYPE.get(fmt)
    if dt is None:
        raise SystemExit(f"unsupported tensor fmt {fmt}")
    return np.ascontiguousarray(arr, dtype=dt).tobytes()


def from_bytes(buf, fmt, shape):
    if fmt == 3:
        u = np.frombuffer(buf, dtype=np.uint16).astype(np.uint32) << 16
        return u.view(np.float32).reshape(shape)
    return np.frombuffer(buf, dtype=NP_DTYPE.get(fmt, np.float32)).reshape(shape)


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    model_path, in_npz, out_npz = sys.argv[1:4]
    iters = int(sys.argv[4]) if len(sys.argv) > 4 else 1

    data = np.load(in_npz)
    lib = load()
    model = ctypes.c_void_p()
    rc = lib.CVI_NN_RegisterModel(model_path.encode(), ctypes.byref(model))
    if rc != 0:
        print(f"RegisterModel -> rc={rc}")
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
            t = ins[i]
            name = t.name.decode()
            dims = list(t.shape.dim[:t.shape.dim_size])
            print(f"  in  {name:14s} {dims} fmt={FMT.get(t.fmt, t.fmt)} bytes={t.mem_size}")
            if name not in data:
                print(f"    !! no array named {name!r} in {in_npz}")
                return 1
            blob = as_bytes(data[name].reshape(-1), t.fmt)
            if len(blob) != t.mem_size:
                print(f"    !! {len(blob)} bytes vs tensor {t.mem_size}")
                return 1
            ctypes.memmove(t.sys_mem, blob, t.mem_size)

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

        out = {}
        for i in range(n_out.value):
            t = outs[i]
            name = t.name.decode()
            dims = list(t.shape.dim[:t.shape.dim_size])
            print(f"  out {name:14s} {dims} fmt={FMT.get(t.fmt, t.fmt)} bytes={t.mem_size}")
            buf = (ctypes.c_uint8 * t.mem_size).from_address(t.sys_mem)
            out[name] = from_bytes(bytes(buf), t.fmt, dims)
        np.savez(out_npz, **out)
        print(f"  wrote {out_npz}")
        return 0
    finally:
        lib.CVI_NN_CleanupModel(model)


if __name__ == "__main__":
    sys.exit(main())
