# TTS web app

A browser form on the board: type text, get audio back. Standard-library
Python, so there is nothing to install on the board.

```sh
# on the board
cd ~ && sudo python3 server.py --port 8080
# then, from anywhere on the LAN
open http://duos-frog-9f7f:8080/
```

| route | |
|---|---|
| `GET /` | the form |
| `POST /tts` | form field `text` → `audio/wav`, with `X-Synth-Ms` and `X-Synth-Info` headers |
| `GET /health` | JSON status |

## The backend is a stub, deliberately

`synth.py` emits a beep pattern: one tone per word, pitch from the word's hash,
length from its letter count. It is audibly not speech, and that is the point —
nobody should mistake this for a working TTS. What it proves is the whole path:
form → HTTP → WAV generation → playback, with latency visible in a response
header.

The web layer only knows one function:

```python
synthesize(text) -> (wav_bytes, info)
```

Replacing the stub with the NPU pipeline does not touch `server.py`.

## What the real backend needs

From `kubuds/cviruntime`'s `samples_inner/`, the vendor pipeline is:

```
text → [front end] → token ids (uint16)
     → T2SEncoder  → hiddens (bf16, 256/token) + durations (bf16/token)
     → expand by duration
     → T2SDecoder  → mel, fixed 200 frames
     → vocoder     → waveform
```

Three models, all with static shapes, which suits the TPU. Two gaps:

- **The models are `cv1829`** (cv182x family) in the SDK samples, not cv181x.
  We would need the source ONNX and to compile with TPU-MLIR ourselves.
- **The text front end is not provided.** The sample takes an `.npz` of
  already-tokenised tensors. Phonemisation plus the model's exact vocabulary is
  a separate problem, and the ids are meaningless without the matching vocab.

Memory is the other constraint: three models resident against a 64 MiB ION
carveout, so they may have to be loaded and freed sequentially.

## Measured

The stub, end to end over the LAN:

```
POST /tts  "the frog board is speaking through a web browser"
  -> 96 KB WAV, 2.18 s of audio, 336 ms server time
```

336 ms on the board versus 5.6 ms on a laptop for the same work. That is a
useful calibration: the C906 at 1 GHz is roughly 60× slower than a modern x86
core for this kind of scalar Python, and the real backend will be doing
considerably more per character.

## Stopping it

```sh
sudo pkill -f server.py
```
