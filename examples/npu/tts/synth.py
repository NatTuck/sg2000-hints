"""Synthesis backend.

The web layer only knows this contract:

    synthesize(text) -> (wav_bytes, info)

`info` is a dict of diagnostics that the server logs and echoes back in a
header, so latency can be tracked from the browser side.

Right now the only backend is a stub that emits a beep pattern derived from the
text. That is deliberate: it proves the whole path -- form, HTTP, WAV
generation, playback -- without depending on a model that we do not yet have.
The real backend will replace `_stub` and keep the same signature.
"""
import hashlib
import io
import math
import struct
import time
import wave

RATE = 22050          # sample rate, Hz
MAX_SECONDS = 20.0    # hard ceiling, matching the "no run over 20 s" rule


def _tone(freq, seconds, amp=0.25):
    """A single sine tone with a short fade in/out, as raw 16-bit samples."""
    n = int(RATE * seconds)
    fade = max(1, int(RATE * 0.008))
    out = []
    for i in range(n):
        env = 1.0
        if i < fade:
            env = i / fade
        elif i > n - fade:
            env = max(0.0, (n - i) / fade)
        out.append(int(amp * env * 32767 * math.sin(2 * math.pi * freq * i / RATE)))
    return out


def _silence(seconds):
    return [0] * int(RATE * seconds)


def _stub(text):
    """Beep pattern: one tone per word, pitch from the word, length from letters.

    Not speech. It is audibly obvious that this is a stub, which is what we
    want -- nobody should mistake it for a working TTS.
    """
    words = text.split()[:40]
    samples = []
    detail = []
    for w in words:
        if not w:
            continue
        # stable pitch per word, 180-420 Hz
        h = int(hashlib.md5(w.encode()).hexdigest()[:8], 16)
        freq = 180.0 + (h % 240)
        dur = min(0.30, 0.05 + 0.035 * len(w))
        samples.extend(_tone(freq, dur))
        samples.extend(_silence(0.04))
        detail.append((w, round(freq, 1), round(dur, 3)))

    if not samples:
        samples = _tone(220.0, 0.2)

    # hard ceiling
    limit = int(RATE * MAX_SECONDS)
    if len(samples) > limit:
        samples = samples[:limit]

    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack("<%dh" % len(samples), *samples))
    return buf.getvalue(), {
        "backend": "stub",
        "words": len(detail),
        "seconds": round(len(samples) / RATE, 3),
        "detail": detail,
    }


_PIPELINE = None
_PIPELINE_ERR = None


def _try_pipeline():
    """Load the real NPU pipeline once. Returns None if it is not available."""
    global _PIPELINE, _PIPELINE_ERR
    if _PIPELINE is not None or _PIPELINE_ERR is not None:
        return _PIPELINE
    try:
        import pipeline
        if not pipeline.vocoder.available():
            raise RuntimeError("vocoder bucket models not present")
        _PIPELINE = pipeline.TTS()
    except Exception as e:                      # keep the stub as a fallback
        _PIPELINE_ERR = f"{type(e).__name__}: {e}"
    return _PIPELINE


def synthesize(text):
    """Return (wav_bytes, info). Uses the NPU pipeline when it is available,
    and falls back to the beep stub so the web app never dies."""
    t0 = time.perf_counter()
    tts = _try_pipeline()
    if tts is None:
        wav, info = _stub(text)
        info["backend"] = "stub"
        info["reason"] = _PIPELINE_ERR
    else:
        waveform, info = tts.say(text)
        wav = tts.voc.to_wav_bytes(waveform)
        info["backend"] = "npu"
        info.pop("phonemes", None)              # keep the header small
    info["ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return wav, info
