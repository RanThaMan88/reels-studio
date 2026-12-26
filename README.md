# Reels Studio (Free & Open-Source AI Video Pipeline)

A local-first, 100% free and open-source studio for creating animated 9:16 Reels, YouTube Shorts, and TikToks using AI coding agents.

## Upgraded Open-Source Stack

| Layer | Tool | License | Role |
| :--- | :--- | :--- | :--- |
| **Motion Graphics & Rendering** | [HyperFrames](https://github.com/heygen-com/hyperframes) | Apache 2.0 | Deterministic HTML/CSS/GSAP/Lottie → MP4 renderer + `measure` analyzer |
| **Voiceover (TTS)** | [Kokoro-82M ONNX](https://github.com/thewh1teagle/kokoro-onnx) *(+ Edge TTS fallback)* | Apache 2.0 | Fast, natural local CPU narration with zero API costs |
| **Word-Level Captions** | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | 4× faster CPU transcription with millisecond word timestamps |
| **Audio Mastering & Cuts** | [FFmpeg](https://ffmpeg.org/) + [auto-editor](https://github.com/WyattBlue/auto-editor) | LGPL/GPL / Public Domain | `-14 LUFS` loudness normalization, sidechain music ducking, automatic dead-air removal |

## Folder Structure

```text
reels-studio/
├── raw-videos/          # Drop raw talking-head clips or B-roll here
├── style-reference/     # Drop 2-3 viral reference reels to extract a style sheet
├── audio/               # Raw voiceovers
├── music/               # Optional background music tracks
├── projects/            # Editable HyperFrames HTML/CSS/GSAP projects
├── styles/              # Extracted style reports, keyframes, and style sheets
├── export/              # Rendered 1080x1920 MP4s and SRT subtitles
├── scripts/             # Automation CLI scripts
│   ├── build_reel.py    # End-to-end reel builder (TTS → captions → HTML → MP4)
│   ├── analyze_style.py # Quantitative reference-reel analyzer
│   ├── tts.py           # Local Kokoro-82M / Edge TTS generator
│   ├── transcribe.py    # faster-whisper word-level captioner
│   └── audio_master.py  # FFmpeg loudnorm, BGM sidechain ducking, auto-editor
└── .agent/rules/        # Reusable AI agent rules (active style + workflow)
```

## Quick Start (Local Machine)

Requires **Node.js 22.19+**, **Python 3.10+**, **FFmpeg**, and **espeak-ng**.

```bash
git clone https://github.com/RanThaMan88/reels-studio.git
cd reels-studio
chmod +x setup.sh
./setup.sh
```

## Usage

### 1. Generate a 9:16 Animated Reel from a Script
```bash
.venv/bin/python scripts/build_reel.py \
  --name my-first-reel \
  --badge "AI WORKFLOW" \
  --title "Build Reels With 100% Free Open-Source Tools" \
  --accent "#38bdf8" \
  --text "Stop paying monthly subscriptions for short-form video editors. With HyperFrames, Kokoro, faster-whisper, and FFmpeg, your AI agent builds frame-accurate animated reels locally for free."
```
Outputs:
- `export/my-first-reel.mp4`
- `export/my-first-reel.srt`
- `projects/my-first-reel/index.html` *(edit and re-render with `npx hyperframes render projects/my-first-reel -o export/my-first-reel.mp4`)*

### 2. Use Your Own Voice Note + B-Roll + Auto-Ducked Music
```bash
.venv/bin/python scripts/build_reel.py \
  --name custom-voice \
  --audio audio/my-voice.wav \
  --bg-video raw-videos/clip.mp4 \
  --music music/lofi.mp3 \
  --title "My Custom Reel"
```

### 3. Extract a Reusable Style Sheet from Viral Reference Reels
Drop 1–3 MP4s into `style-reference/`, then run:
```bash
.venv/bin/python scripts/analyze_style.py --name viral-tech --activate
```
This probes cut pacing, color palette, visual look, keyframes, and speech cadence, writes `styles/viral-tech.md`, and activates it at `.agent/rules/active-style.md`.

### 4. Auto-Cut Dead Air from Talking-Head Footage
```bash
.venv/bin/python scripts/audio_master.py trim-silence raw-videos/talking.mp4 -o raw-videos/talking_tight.mp4
```
