"""Bucketed vocoder.

The TPU needs static shapes, and a TTS vocoder's output length depends on the
text. The standard answer is to compile a small set of static shapes and pick
the smallest one that fits, padding the input and trimming the output. That is
what this module does.

Measured on the frog board (bf16, cv181x):

    mel_len   ms      audio    real-time
    128       192.6   1.37 s   7.1x
    256       379.3   2.73 s   7.2x
    512       800.2   5.46 s   6.8x

Scaling is linear in mel_len, so the vocoder is compute-bound and the fixed
per-inference overhead is amortised by 128 frames.

Requires the bucket models (`voc_128.cvimodel` etc.) in the same directory as
this file, and `run_npz.py` beside it.
"""
import os
import subprocess
import sys
import tempfile

import numpy as np

BUCKETS = (128, 256, 512)
SAMPLE_RATE = 24000
HOP = 256                      # wav_len = mel_len * HOP

HERE = os.path.dirname(os.path.abspath(__file__))


def pick_bucket(mel_len):
    """Smallest compiled bucket that can hold `mel_len` frames."""
    for b in BUCKETS:
        if mel_len <= b:
            return b
    raise ValueError(
        f"mel_len {mel_len} exceeds the largest bucket ({BUCKETS[-1]}); "
        "compile a bigger one or split the text")


def available():
    """True if every bucket model is present on disk."""
    return all(os.path.exists(os.path.join(HERE, f"voc_{b}.cvimodel"))
               for b in BUCKETS)


_MODELS = {}          # bucket -> (lib, model handle, in tensors, out tensors)


def _load(bucket):
    """Register a bucket model once and keep it resident.

    Registering a model is expensive -- it allocates the weights and the
    command buffer in ION -- so doing it per request costs seconds. Keep them
    loaded.
    """
    if bucket in _MODELS:
        return _MODELS[bucket]
    import ctypes
    import run_npz
    lib = run_npz.load()
    model = ctypes.c_void_p()
    path = os.path.join(HERE, f"voc_{bucket}.cvimodel")
    rc = lib.CVI_NN_RegisterModel(path.encode(), ctypes.byref(model))
    if rc != 0:
        raise RuntimeError(f"RegisterModel({path}) -> rc={rc}")
    ins, n_in = run_npz.TP(), ctypes.c_int32()
    outs, n_out = run_npz.TP(), ctypes.c_int32()
    rc = lib.CVI_NN_GetInputOutputTensors(
        model, ctypes.byref(ins), ctypes.byref(n_in),
        ctypes.byref(outs), ctypes.byref(n_out))
    if rc != 0:
        raise RuntimeError(f"GetInputOutputTensors -> rc={rc}")
    _MODELS[bucket] = (lib, model, ins, n_in.value, outs, n_out.value)
    return _MODELS[bucket]


def synthesize(m_p_exp, logs_p_exp, y_mask, noise_scale=0.0):
    """Run the vocoder on encoder outputs.

    m_p_exp / logs_p_exp: [1, 128, mel_len] float32
    y_mask:               [1, 1, mel_len]   float32
    Returns float32 waveform of length mel_len * HOP, trimmed to the real
    mel_len (the bucket padding is discarded).
    """
    import ctypes
    import run_npz

    if m_p_exp.ndim != 3 or m_p_exp.shape[1] != 128:
        raise ValueError(f"expected [1,128,mel_len], got {m_p_exp.shape}")
    mel_len = m_p_exp.shape[2]
    bucket = pick_bucket(mel_len)

    def pad(a, shape):
        out = np.zeros(shape, dtype=np.float32)
        out[..., :a.shape[-1]] = a
        return out

    m = pad(m_p_exp, (1, 128, bucket))
    l = pad(logs_p_exp, (1, 128, bucket))
    y = pad(y_mask, (1, 1, bucket))
    if mel_len < bucket:
        y[..., mel_len:] = 1.0     # no hard edge in the padded region
    zp = np.zeros((1, 128, bucket), dtype=np.float32)

    lib, model, ins, n_in, outs, n_out = _load(bucket)
    feed = {"m_p_exp": m, "logs_p_exp": l, "y_mask": y, "zp_noise": zp,
            "noise_scale": np.asarray([noise_scale], dtype=np.float32)}
    for i in range(n_in):
        t = ins[i]
        name = t.name.decode()
        blob = run_npz.as_bytes(feed[name].reshape(-1), t.fmt)
        ctypes.memmove(t.sys_mem, blob, t.mem_size)

    rc = lib.CVI_NN_Forward(model, ins, n_in, outs, n_out)
    if rc != 0:
        raise RuntimeError(f"CVI_NN_Forward -> rc={rc}")

    o = outs[0]
    dims = list(o.shape.dim[:o.shape.dim_size])
    buf = (ctypes.c_uint8 * o.mem_size).from_address(o.sys_mem)
    wav = run_npz.from_bytes(bytes(buf), o.fmt, dims).reshape(-1)
    return wav[: mel_len * HOP].astype(np.float32)


def to_wav_bytes(waveform, rate=SAMPLE_RATE):
    """float32 in [-1,1] -> 16-bit mono WAV bytes."""
    import io
    import struct
    import wave
    pcm = np.clip(waveform, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<%dh" % len(pcm), *pcm))
    return buf.getvalue()


if __name__ == "__main__":
    print("buckets:", BUCKETS, "models present:", available())
    for b in BUCKETS:
        print(f"  voc_{b}.cvimodel "
              f"{'ok' if os.path.exists(os.path.join(HERE, f'voc_{b}.cvimodel')) else 'MISSING'}")
    print("pick_bucket(300) =", pick_bucket(300))
