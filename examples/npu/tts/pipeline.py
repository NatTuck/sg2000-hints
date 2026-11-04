"""End-to-end text to speech on the SG2000.

    text -> espeak-ng (IPA) -> token ids -> encoder (CPU) -> vocoder (NPU) -> WAV

The split is deliberate. The encoder's output length is data-dependent, so it
cannot be a static TPU graph — but it is small (3.6 MB) and runs in ~370 ms on
the C906. The vocoder is the compute-heavy stage and needs static shapes, which
is exactly what bucketing gives us, so it runs on the NPU at ~5.5x real-time.

Requirements on the board:
    sudo apt install -y python3-numpy python3-onnxruntime espeak-ng
    duration.onnx, voc_{128,256,512}.cvimodel, run_npz.py, symbols.py
"""
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from symbols import symbols                    # noqa: E402
import vocoder                                 # noqa: E402

SAMPLE_RATE = 24000
SYMBOL_TO_ID = {s: i for i, s in enumerate(symbols)}
MAX_MEL = 512                                  # largest compiled vocoder bucket


def phonemize(text, voice="en-us"):
    """IPA phonemes from espeak-ng. Stands in for the `phonemizer` package,
    which is not packaged for Debian; espeak-ng is the same engine underneath."""
    r = subprocess.run(["espeak-ng", "-q", "--ipa", "-v", voice, text],
                       capture_output=True, text=True, timeout=20)
    if r.returncode != 0:
        raise RuntimeError(f"espeak-ng failed: {r.stderr[:200]}")
    return " ".join(r.stdout.split())


def to_tokens(phoneme_text):
    """IPA string -> blank-doubled int64 token ids, as the export expects."""
    ids = [SYMBOL_TO_ID[c] for c in phoneme_text if c in SYMBOL_TO_ID]
    if not ids:
        raise ValueError(f"no speakable symbols in {phoneme_text!r}")
    out = np.zeros(len(ids) * 2 + 1, dtype=np.int64)
    out[1::2] = ids
    return out[None, :], len(ids)


class TTS:
    def __init__(self, model_dir=HERE):
        import onnxruntime as ort
        self.dur = ort.InferenceSession(
            os.path.join(model_dir, "duration.onnx"),
            providers=["CPUExecutionProvider"])
        self.voc = vocoder

    def encode(self, tokens):
        m, l, y = self.dur.run(
            ["m_p_exp", "logs_p_exp", "y_mask"],
            {"tokens": tokens,
             "lengths": np.asarray([tokens.shape[1]], dtype=np.int64),
             "length_scale": np.asarray([1.0], dtype=np.float32)})
        return m, l, y

    def say(self, text, noise_scale=0.0):
        import time
        t0 = time.perf_counter()
        ph = phonemize(text)
        t1 = time.perf_counter()
        tokens, n_sym = to_tokens(ph)
        m, l, y = self.encode(tokens)
        t2 = time.perf_counter()
        if m.shape[2] > MAX_MEL:
            raise ValueError(
                f"{m.shape[2]} mel frames exceeds the largest bucket ({MAX_MEL}); "
                "split the text into sentences")
        wav = self.voc.synthesize(m, l, y, noise_scale=noise_scale)
        t3 = time.perf_counter()
        info = {
            "phonemes": ph,
            "n_symbols": n_sym,
            "mel_len": int(m.shape[2]),
            "audio_s": round(len(wav) / SAMPLE_RATE, 2),
            "phonemize_ms": round((t1 - t0) * 1000, 1),
            "encoder_ms": round((t2 - t1) * 1000, 1),
            "vocoder_ms": round((t3 - t2) * 1000, 1),
            "total_ms": round((t3 - t0) * 1000, 1),
        }
        return wav, info


if __name__ == "__main__":
    text = " ".join(sys.argv[1:]) or "hello from the neural processor"
    tts = TTS()
    wav, info = tts.say(text)
    out = os.path.join(HERE, "out.wav")
    open(out, "wb").write(tts.voc.to_wav_bytes(wav))
    for k, v in info.items():
        print(f"  {k}: {v}")
    print(f"  wrote {out}")
