#!/usr/bin/env python3
"""
XTTS-Voice-Cloner Server
========================
Loads XTTS-v2 with a reference WAV and serves a REST API for voice cloning.
Designed to run as a background service on port 8765.

Usage:
  python3 samuel_server.py

API:
  POST /speak   body: text=<your text>   → HTTP 200, audio plays to speakers
  GET  /health                           → HTTP 200, returns "OK"
"""

import os
import sys
import torch
import torchaudio
import subprocess
import http.server
import socketserver
import threading
import argparse
from urllib.parse import parse_qs

# ─── Configuration (edit these) ───────────────────────────────────────────────
REFERENCE_WAV = os.path.join(os.path.dirname(__file__), "reference.wav")
HOST = "127.0.0.1"
PORT = 8765
SAMPLE_RATE = 24000
COMPUTE_EMBEDDING = True   # Set False after first run to skip recomputing
# ─────────────────────────────────────────────────────────────────────────────

# Model handles (set at startup)
xtts_model = None
gpt_cond_latent = None
speaker_embedding = None


def load():
    """Load XTTS-v2 model and compute speaker embedding from reference WAV."""
    global xtts_model, gpt_cond_latent, speaker_embedding

    os.environ["COQUI_TOS_AGREED"] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = os.environ.get("CUDA_VISIBLE_DEVICES", "0")

    if not os.path.exists(REFERENCE_WAV):
        raise FileNotFoundError(
            f"Reference WAV not found at: {REFERENCE_WAV}\n"
            "  → Copy your reference audio to: " + REFERENCE_WAV + "\n"
            "  → Or update REFERENCE_WAV at the top of this script."
        )

    from TTS.api import TTS

    print(f"[XTTS] Loading model (this may take a minute on first run)...")
    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2", gpu=True)
    xtts = tts.synthesizer.tts_model
    print("[XTTS] Model loaded. Computing speaker embedding...")

    gpt_cond_latent, speaker_embedding = xtts.get_conditioning_latents(
        audio_path=REFERENCE_WAV,
        gpt_cond_len=xtts.config.gpt_cond_len,
        max_ref_length=xtts.config.max_ref_len,
        sound_norm_refs=xtts.config.sound_norm_refs,
    )
    xtts_model = xtts
    print(f"[XTTS] Speaker embedding ready (from: {REFERENCE_WAV})")
    print("[XTTS] Server ready.")
    return xtts


def speak(text):
    """Generate audio and pipe to speakers via aplay."""
    if xtts_model is None:
        raise RuntimeError("Model not loaded.")

    out = xtts_model.inference(
        text=text,
        language="en",
        gpt_cond_latent=gpt_cond_latent,
        speaker_embedding=speaker_embedding,
        temperature=xtts_model.config.temperature,
        length_penalty=xtts_model.config.length_penalty,
        repetition_penalty=xtts_model.config.repetition_penalty,
        top_k=xtts_model.config.top_k,
        top_p=xtts_model.config.top_p,
    )

    wav = torch.tensor(out["wav"]).unsqueeze(0)

    out_path = f"/tmp/xtts_out_{os.getpid()}.wav"
    torchaudio.save(out_path, wav, SAMPLE_RATE, format="wav")

    # Try aplay first, fall back to paplay
    for player in ["aplay", "paplay"]:
        result = subprocess.run(
            [player, "-q", "-f", "S16_LE", "-r", str(SAMPLE_RATE), "-c", "1", out_path],
            capture_output=True,
        )
        if result.returncode == 0:
            break

    try:
        os.remove(out_path)
    except OSError:
        pass


def speak_async(text):
    """Non-blocking version — runs synthesis + playback in background thread."""
    t = threading.Thread(target=speak, args=(text,), daemon=True)
    t.start()
    return t


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(b"OK")
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path.startswith("/speak"):
            content_len = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_len).decode("utf-8")

            text = None
            if "text=" in body:
                text = parse_qs(body).get("text", [None])[0]
            else:
                text = body.strip()

            if not text:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Missing 'text'")
                return

            try:
                speak_async(text)  # non-blocking
                self.send_response(200)
                self.send_header("Content-type", "text/plain")
                self.end_headers()
                self.wfile.write(b"Spoken!")
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *args):
        print(f"[HTTP] {fmt % args}")


class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="XTTS-Voice-Cloner Server")
    parser.add_argument("--host", default=HOST, help=f"Bind host (default: {HOST})")
    parser.add_argument("--port", type=int, default=PORT, help=f"Bind port (default: {PORT})")
    parser.add_argument("--ref", default=REFERENCE_WAV, help="Path to reference WAV")
    args = parser.parse_args()

    if args.ref != REFERENCE_WAV:
        globals()["REFERENCE_WAV"] = args.ref

    load()

    print(f"\n🎙️  XTTS-Voice-Cloner API on http://{HOST}:{PORT}")
    print("  POST /speak   body: text=Your message")
    print("  GET  /health")
    print()
    print(f"  curl -X POST -d 'text=Hello world' http://{HOST}:{PORT}/speak")
    print("\nCtrl+C to stop.\n")

    server = ThreadedTCPServer((args.host, args.port), Handler)
    server.serve_forever()