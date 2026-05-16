# XTTS-Voice-Cloner

A standalone, self-contained voice cloning server using Coqui XTTS-v2.
Loads a reference WAV file and serves a REST API that synthesizes speech
in the cloned voice — no GPU training needed, inference only.

## What it does

1. Takes a **reference WAV** of any voice (you provide it)
2. Computes a **speaker embedding** once at startup
3. Serves `POST /speak` — any text → that voice, streamed to speakers via `aplay`
4. Runs as a background service on port **8765**

## Requirements

- Linux (Ubuntu/Debian)
- Python 3.10–3.12
- NVIDIA GPU with CUDA 11.8+ (6GB+ VRAM recommended)
- `aplay` (ALSA) or `paplay` (PulseAudio) for audio output
- ~6GB disk space for model + venv

## Quick start

```bash
# 1. Clone this repo
git clone https://github.com/YOUR_USER/xtts-voice-cloner.git
cd xtts-voice-cloner

# 2. Run the installer (creates venv, installs Coqui TTS, downloads XTTS-v2 model)
bash install.sh

# 3. Drop your reference voice WAV into the repo (or update the path in samuel_server.py)
#    The default expects:  ./reference.wav

# 4. Start the server
./run.sh
```

## File layout

```
xtts-voice-cloner/
├── install.sh          # One-shot installer — creates venv, installs deps, downloads model
├── samuel_server.py   # Main server — loads XTTS-v2, computes embedding, serves API
├── run.sh              # Start the server (activate venv, run samuel_server.py)
├── requirements.txt    # pip packages (coqui-tts + runtime deps)
├── reference.wav      # Your reference audio (you provide this)
├── .gitignore
└── README.md
```

## API

### `POST /speak`

Form-encoded body: `text=<your text>`

Returns HTTP 200 immediately (synthesis runs async, audio plays to speakers).

```bash
# Test
curl -X POST -d "text=Enough is enough. I have had it with these motherfuckin snakes on this motherfuckin plane." http://127.0.0.1:8765/speak

# Or
echo "You talkin to me?" | curl -X POST --data-binary @- http://127.0.0.1:8765/speak
```

### `GET /health`

Returns `OK` if server is running.

## Configuration

Edit these at the top of `samuel_server.py`:

| Variable | Default | Description |
|---|---|---|
| `REFERENCE_WAV` | `./reference.wav` | Path to your reference audio file |
| `HOST` | `127.0.0.1` | Interface to bind to |
| `PORT` | `8765` | TCP port |
| `SAMPLE_RATE` | `24000` | Audio sample rate (XTTS-v2 native) |

## Using a different voice

1. Replace `reference.wav` with your new audio file
2. Set `COMPUTE_EMBEDDING=True` (or delete `speaker_embedding.pkl` to force recompute)
3. Restart the server

## systemd service (optional)

To run as a system service:

```bash
# Copy the service file (requires editing paths first)
cp xtts-voice-cloner.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now xtts-voice-cloner
```

## Model info

- **Engine:** Coqui XTTS-v2 (`tts_models/multilingual/multi-dataset/xtts_v2`)
- **Download:** Automatic via `coqui-tts` Python package
- **Location:** `~/.cache/tts/` (managed by coqui-tts)
- **License:** [Coqui CPML](https://tts-hub.github.io/cpml) — commercial use requires a license from Coqui (`licensing@coqui.ai`)

## Troubleshooting

**Q: Server hangs on startup**
A: First run computes speaker embedding from reference WAV — can take 30–60s. Be patient.

**Q: `RuntimeError: CUDA out of memory`**
A: Not enough GPU VRAM. Try closing other GPU apps, or set `CUDA_VISIBLE_DEVICES=""` to run on CPU (very slow).

**Q: Audio plays but is garbled**
A: Reference WAV quality is too low. Use a clean 20–30 second mono WAV, spoken clearly, no music or background noise.

**Q: Model download fails**
A: Run manually: `python -c "from TTS.api import TTS; TTS('tts_models/multilingual/multi-dataset/xtts_v2')"` to see the error.