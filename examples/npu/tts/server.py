#!/usr/bin/env python3
"""Text-to-speech web app for the SG2000 board.

    sudo python3 server.py [--port 8080] [--host 0.0.0.0]

GET  /       a form
POST /tts    form field `text` -> audio/wav
GET  /health JSON status

Standard library only, so there is nothing to install on the board. The
synthesis backend lives in synth.py behind a one-function interface; today it
is a stub, and swapping in the NPU pipeline does not touch this file.
"""
import argparse
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import synth

PAGE = """<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SG2000 TTS</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:34rem;margin:3rem auto;padding:0 1rem}
 textarea{width:100%;height:6rem;font-size:1rem;padding:.5rem;box-sizing:border-box}
 button{font-size:1rem;padding:.5rem 1.2rem;margin-top:.5rem}
 #out{margin-top:1.5rem}
 #meta{font-family:ui-monospace,monospace;font-size:.8rem;color:#666;white-space:pre-wrap}
</style></head>
<body>
<h1>SG2000 text to speech</h1>
<form id="f">
  <textarea id="t" placeholder="Type something and press Speak">hello from the neural processor</textarea>
  <button type="submit">Speak</button>
</form>
<div id="out"><audio id="a" controls style="width:100%"></audio></div>
<div id="meta"></div>
<script>
const f=document.getElementById('f'),t=document.getElementById('t'),
      a=document.getElementById('a'),m=document.getElementById('meta');
f.addEventListener('submit',async e=>{
  e.preventDefault();
  m.textContent='synthesising...';
  const r=await fetch('/tts',{method:'POST',
      headers:{'Content-Type':'application/x-www-form-urlencoded'},
      body:new URLSearchParams({text:t.value})});
  if(!r.ok){m.textContent='error '+r.status+': '+await r.text();return;}
  const blob=await r.blob();
  a.src=URL.createObjectURL(blob);
  a.play();
  const info=r.headers.get('X-Synth-Info')||'';
  m.textContent=`${blob.size} bytes  server: ${r.headers.get('X-Synth-Ms')} ms\\n${info}`;
});
</script>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "sg2000-tts/0.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code, ctype, body, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", PAGE.encode())
        elif self.path == "/health":
            body = json.dumps({"ok": True, "backend": "stub"}).encode()
            self._send(200, "application/json", body)
        else:
            self._send(404, "text/plain", b"not found\n")

    def do_POST(self):
        if self.path != "/tts":
            self._send(404, "text/plain", b"not found\n")
            return
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 64 * 1024:
            self._send(400, "text/plain", b"bad request body\n")
            return
        raw = self.rfile.read(n).decode("utf-8", "replace")
        text = (parse_qs(raw).get("text") or [""])[0].strip()
        if not text:
            self._send(400, "text/plain", b"empty text\n")
            return

        t0 = time.perf_counter()
        try:
            wav, info = synth.synthesize(text)
        except Exception as e:                     # keep the server alive
            self._send(500, "text/plain", ("synthesis failed: %s\n" % e).encode())
            return
        total_ms = (time.perf_counter() - t0) * 1000.0

        # keep the header small; the full detail goes to the log
        summary = {k: v for k, v in info.items() if k != "detail"}
        self._send(200, "audio/wav", wav, {
            "X-Synth-Ms": "%.1f" % total_ms,
            "X-Synth-Info": json.dumps(summary),
        })
        sys.stderr.write("  %d chars -> %.1f ms, %d bytes  %s\n"
                         % (len(text), total_ms, len(wav), summary))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="0.0.0.0")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print("serving on http://%s:%d/" % (a.host, a.port))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
