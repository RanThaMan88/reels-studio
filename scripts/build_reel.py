#!/usr/bin/env python3
"""
End-to-end Reels Studio builder.
Pipeline:
  1. Voiceover (local Kokoro-82M TTS or Edge TTS, or user-supplied audio)
  2. Audio mastering (EBU R128 -14 LUFS normalization + optional sidechain-ducked BGM)
  3. Word-level caption transcription (faster-whisper)
  4. 9:16 (1080x1920) HyperFrames HTML/CSS/GSAP composition generation
  5. HyperFrames render -> export/<name>.mp4
"""

import argparse
import html
import json
import math
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STUDIO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
PYTHON = sys.executable


def run(cmd: list[str], cwd: Path = STUDIO_ROOT) -> None:
    print(f"[build] $ {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(cwd), check=True)


def get_audio_duration(audio_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        text=True,
    ).strip()
    return float(out)


def build_html(
    project_name: str,
    title: str,
    badge: str,
    duration: float,
    transcript: dict[str, Any],
    audio_rel: str,
    accent: str,
    bg_video_rel: str | None,
) -> str:
    safe_title = html.escape(title)
    safe_badge = html.escape(badge)
    chunks_json = json.dumps(transcript.get("chunks", []), ensure_ascii=False)
    total_dur = round(duration + 0.6, 2)

    bg_video_markup = ""
    if bg_video_rel:
        bg_video_markup = (
            f'<video id="bg-video" class="clip" src="{html.escape(bg_video_rel)}" '
            f'data-start="0" data-duration="{total_dur}" data-track-index="0" '
            f'muted playsinline></video>'
            f'<div class="bg-scrim"></div>'
        )

    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      :root {{
        --ground: #070b14;
        --surface: rgba(15, 23, 42, 0.72);
        --ink: #f8fafc;
        --muted: #94a3b8;
        --accent: {accent};
        --accent-soft: {accent}33;
        --font-display: "Inter", "DejaVu Sans", system-ui, -apple-system, sans-serif;
      }}
      * {{
        margin: 0;
        padding: 0;
        box-sizing: border-box;
      }}
      html,
      body {{
        width: 1080px;
        height: 1920px;
        overflow: hidden;
        background: var(--ground);
        font-family: var(--font-display);
        color: var(--ink);
      }}
      #root {{
        position: relative;
        width: 1080px;
        height: 1920px;
        overflow: hidden;
        background:
          radial-gradient(circle at 20% 18%, var(--accent-soft), transparent 46%),
          radial-gradient(circle at 85% 78%, rgba(99, 102, 241, 0.28), transparent 50%),
          linear-gradient(160deg, #050811 0%, #0b1224 55%, #070b14 100%);
      }}
      #bg-video {{
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        object-fit: cover;
        z-index: 0;
      }}
      .bg-scrim {{
        position: absolute;
        inset: 0;
        background: linear-gradient(180deg, rgba(5, 8, 17, 0.55) 0%, rgba(5, 8, 17, 0.78) 100%);
        z-index: 1;
      }}
      .grid-overlay {{
        position: absolute;
        inset: 0;
        background-image:
          linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),
          linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
        background-size: 72px 72px;
        z-index: 2;
      }}
      .orb {{
        position: absolute;
        width: 560px;
        height: 560px;
        border-radius: 50%;
        background: radial-gradient(circle, var(--accent-soft) 0%, transparent 70%);
        filter: blur(28px);
        top: 260px;
        left: 260px;
        z-index: 2;
      }}
      .safe-zone {{
        position: relative;
        z-index: 10;
        width: 100%;
        height: 100%;
        padding: 150px 84px 280px 84px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
      }}
      .top-bar {{
        display: flex;
        align-items: center;
        justify-content: space-between;
      }}
      .badge {{
        display: inline-flex;
        align-items: center;
        gap: 12px;
        padding: 14px 28px;
        border-radius: 999px;
        background: var(--surface);
        border: 2px solid var(--accent);
        font-size: 28px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: var(--ink);
      }}
      .badge-dot {{
        width: 14px;
        height: 14px;
        border-radius: 50%;
        background: var(--accent);
        box-shadow: 0 0 18px var(--accent);
      }}
      .hero-card {{
        margin-top: 72px;
        padding: 48px;
        border-radius: 36px;
        background: var(--surface);
        border: 1px solid rgba(255, 255, 255, 0.12);
        box-shadow: 0 32px 80px rgba(0, 0, 0, 0.45);
      }}
      .hero-kicker {{
        font-size: 26px;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--accent);
        margin-bottom: 20px;
      }}
      .hero-title {{
        font-size: 74px;
        line-height: 1.08;
        font-weight: 800;
        letter-spacing: -0.03em;
        color: var(--ink);
      }}
      .waveform {{
        margin-top: 44px;
        display: flex;
        align-items: flex-end;
        gap: 12px;
        height: 64px;
      }}
      .bar {{
        flex: 1;
        border-radius: 999px;
        background: linear-gradient(180deg, var(--accent), rgba(255, 255, 255, 0.25));
        height: 18px;
      }}
      .caption-stage {{
        min-height: 280px;
        display: flex;
        align-items: center;
        justify-content: center;
        text-align: center;
        position: relative;
      }}
      .caption-chunk {{
        position: absolute;
        inset: 0;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: center;
        align-content: center;
        gap: 18px;
        opacity: 0;
        transform: translateY(24px) scale(0.92);
      }}
      .caption-word {{
        font-size: 76px;
        font-weight: 900;
        line-height: 1.15;
        letter-spacing: -0.02em;
        text-transform: uppercase;
        color: #ffffff;
        text-shadow: 0 8px 28px rgba(0, 0, 0, 0.75);
        padding: 6px 14px;
        border-radius: 16px;
        transition: none;
      }}
      .caption-word.active {{
        color: #070b14;
        background: var(--accent);
        text-shadow: none;
      }}
      .progress-wrap {{
        width: 100%;
        height: 10px;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.14);
        overflow: hidden;
      }}
      .progress-fill {{
        width: 100%;
        height: 100%;
        background: var(--accent);
        transform-origin: left center;
        transform: scaleX(0);
      }}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="{total_dur}"
      data-width="1080"
      data-height="1920"
    >
      {bg_video_markup}
      <div class="grid-overlay"></div>
      <div id="orb" class="orb"></div>

      <audio
        id="narration"
        class="clip"
        src="{html.escape(audio_rel)}"
        data-start="0"
        data-duration="{round(duration, 3)}"
        data-track-index="1"
      ></audio>

      <div class="safe-zone">
        <div>
          <div class="top-bar">
            <div id="badge" class="badge">
              <span class="badge-dot"></span>
              <span>{safe_badge}</span>
            </div>
          </div>

          <div id="hero" class="hero-card">
            <div class="hero-kicker">OPEN-SOURCE REELS STUDIO</div>
            <h1 class="hero-title">{safe_title}</h1>
            <div id="waveform" class="waveform"></div>
          </div>
        </div>

        <div id="captions" class="caption-stage"></div>

        <div class="progress-wrap">
          <div id="progress" class="progress-fill"></div>
        </div>
      </div>
    </div>

    <script>
      const CHUNKS = {chunks_json};
      const TOTAL_DURATION = {total_dur};

      // Build decorative audio bars
      const wf = document.getElementById("waveform");
      const bars = [];
      for (let i = 0; i < 20; i++) {{
        const b = document.createElement("div");
        b.className = "bar";
        wf.appendChild(b);
        bars.push(b);
      }}

      // Build word-level caption DOM nodes
      const stage = document.getElementById("captions");
      const chunkEls = CHUNKS.map((chunk, cIdx) => {{
        const wrap = document.createElement("div");
        wrap.className = "caption-chunk";
        wrap.id = `chunk-${{cIdx}}`;
        const wordEls = chunk.words.map((w, wIdx) => {{
          const span = document.createElement("span");
          span.className = "caption-word";
          span.id = `word-${{cIdx}}-${{wIdx}}`;
          span.textContent = w.word;
          wrap.appendChild(span);
          return {{ el: span, ...w }};
        }});
        stage.appendChild(wrap);
        return {{ el: wrap, chunk, wordEls }};
      }});

      const tl = gsap.timeline({{ paused: true }});

      // Opening entrance
      tl.fromTo(
        "#badge",
        {{ opacity: 0, y: -30 }},
        {{ opacity: 1, y: 0, duration: 0.45, ease: "power3.out" }},
        0
      );
      tl.fromTo(
        "#hero",
        {{ opacity: 0, y: 48, scale: 0.96 }},
        {{ opacity: 1, y: 0, scale: 1, duration: 0.55, ease: "power3.out" }},
        0.12
      );

      // Ambient orb drift + progress bar
      tl.to("#orb", {{ x: 90, y: 140, scale: 1.18, duration: TOTAL_DURATION, ease: "sine.inOut" }}, 0);
      tl.to("#progress", {{ scaleX: 1, duration: TOTAL_DURATION, ease: "none" }}, 0);

      // Deterministic waveform pulse across timeline
      bars.forEach((bar, i) => {{
        const beats = Math.max(4, Math.floor(TOTAL_DURATION * 3));
        for (let b = 0; b < beats; b++) {{
          const t = (b / beats) * TOTAL_DURATION;
          const h = 16 + Math.round((Math.sin(b * 1.4 + i * 0.7) * 0.5 + 0.5) * 46);
          tl.to(bar, {{ height: h, duration: TOTAL_DURATION / beats, ease: "sine.inOut" }}, t);
        }}
      }});

      // Synchronized caption chunks + karaoke active-word highlight
      chunkEls.forEach(({{ el, chunk, wordEls }}, idx) => {{
        const start = Math.max(0, chunk.start);
        const nextStart = idx + 1 < chunkEls.length ? chunkEls[idx + 1].chunk.start : TOTAL_DURATION;
        const end = Math.min(nextStart, Math.max(chunk.end + 0.12, start + 0.25));

        tl.to(
          el,
          {{ opacity: 1, y: 0, scale: 1, duration: 0.14, ease: "back.out(1.8)" }},
          start
        );
        tl.to(
          el,
          {{ opacity: 0, y: -18, scale: 0.95, duration: 0.1, ease: "power2.in" }},
          Math.max(start + 0.15, end - 0.08)
        );

        wordEls.forEach((wObj) => {{
          const wStart = Math.max(start, wObj.start);
          const wEnd = Math.max(wStart + 0.08, wObj.end);
          tl.set(wObj.el, {{ className: "caption-word active" }}, wStart);
          tl.to(wObj.el, {{ scale: 1.08, duration: 0.08, ease: "power2.out" }}, wStart);
          tl.set(wObj.el, {{ className: "caption-word" }}, wEnd);
          tl.to(wObj.el, {{ scale: 1.0, duration: 0.08, ease: "power2.in" }}, wEnd);
        }});
      }});

      // Keep timeline spanning full duration
      tl.set({{}}, {{}}, TOTAL_DURATION);

      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and render a 9:16 animated reel end-to-end.")
    parser.add_argument("--name", required=True, help="Project/output slug (e.g. demo-reel)")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="Script text to narrate")
    src.add_argument("--text-file", type=Path, help="Path to script text file")
    src.add_argument("--audio", type=Path, help="Existing voiceover audio file (.wav/.mp3)")

    parser.add_argument("--title", default="AI Reels Studio", help="Hook headline displayed on screen")
    parser.add_argument("--badge", default="REELS STUDIO", help="Top pill badge text")
    parser.add_argument("--accent", default="#38bdf8", help="Accent hex color (default: #38bdf8)")
    parser.add_argument("--engine", choices=["auto", "kokoro", "edge"], default="auto", help="TTS engine")
    parser.add_argument("--voice", default=None, help="Voice ID for Kokoro or Edge TTS")
    parser.add_argument("--speed", type=float, default=1.05, help="TTS speech speed")
    parser.add_argument("--music", type=Path, default=None, help="Optional background music track")
    parser.add_argument("--bg-video", type=Path, default=None, help="Optional background video from raw-videos/")
    parser.add_argument("--fps", type=int, default=30, help="Render FPS (default: 30)")
    parser.add_argument("--whisper-model", default="base.en", help="faster-whisper model (default: base.en)")
    args = parser.parse_args()

    project_dir = STUDIO_ROOT / "projects" / args.name
    assets_dir = project_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    raw_voice = STUDIO_ROOT / "audio" / f"{args.name}_raw.wav"
    mastered_audio = assets_dir / "narration.wav"
    transcript_json = project_dir / "transcript.json"
    transcript_srt = STUDIO_ROOT / "export" / f"{args.name}.srt"
    export_mp4 = STUDIO_ROOT / "export" / f"{args.name}.mp4"

    # 1. Generate or copy voiceover
    if args.audio:
        shutil.copy2(args.audio, raw_voice)
    else:
        tts_cmd = [PYTHON, str(SCRIPTS_DIR / "tts.py"), "-o", str(raw_voice), "--engine", args.engine, "--speed", str(args.speed)]
        if args.voice:
            tts_cmd += ["--voice", args.voice]
        if args.text:
            tts_cmd += ["--text", args.text]
        else:
            tts_cmd += ["--text-file", str(args.text_file)]
        run(tts_cmd)

    # 2. Master audio (-14 LUFS + optional sidechain-ducked BGM)
    if args.music:
        run(
            [
                PYTHON,
                str(SCRIPTS_DIR / "audio_master.py"),
                "mix",
                "--voice",
                str(raw_voice),
                "--music",
                str(args.music),
                "-o",
                str(mastered_audio),
            ]
        )
    else:
        run(
            [
                PYTHON,
                str(SCRIPTS_DIR / "audio_master.py"),
                "normalize",
                str(raw_voice),
                "-o",
                str(mastered_audio),
            ]
        )

    # 3. Transcribe word-level timestamps
    run(
        [
            PYTHON,
            str(SCRIPTS_DIR / "transcribe.py"),
            str(raw_voice),
            "-o",
            str(transcript_json),
            "--srt",
            str(transcript_srt),
            "--model",
            args.whisper_model,
        ]
    )

    transcript = json.loads(transcript_json.read_text(encoding="utf-8"))
    duration = get_audio_duration(mastered_audio)

    # Optional background video copy
    bg_video_rel = None
    if args.bg_video:
        bg_dst = assets_dir / args.bg_video.name
        shutil.copy2(args.bg_video, bg_dst)
        bg_video_rel = f"assets/{args.bg_video.name}"

    # 4. Write HyperFrames project files
    (project_dir / "hyperframes.json").write_text(
        json.dumps(
            {
                "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
                "paths": {
                    "blocks": "compositions",
                    "components": "compositions/components",
                    "assets": "assets",
                },
                "media": {"autoProxy": True},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (project_dir / "meta.json").write_text(
        json.dumps(
            {
                "id": args.name,
                "name": args.name,
                "createdAt": datetime.now(timezone.utc).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (project_dir / "index.html").write_text(
        build_html(
            project_name=args.name,
            title=args.title,
            badge=args.badge,
            duration=duration,
            transcript=transcript,
            audio_rel="assets/narration.wav",
            accent=args.accent,
            bg_video_rel=bg_video_rel,
        ),
        encoding="utf-8",
    )

    # 5. Render via HyperFrames CLI
    export_mp4.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "npx",
            "--no-install",
            "hyperframes",
            "render",
            str(project_dir),
            "--fps",
            str(args.fps),
            "--output",
            str(export_mp4),
        ]
    )
    print(f"\n[build] DONE! Exported reel -> {export_mp4}")
    print(f"[build] Subtitles -> {transcript_srt}")
    print(f"[build] Editable HyperFrames project -> {project_dir}")


if __name__ == "__main__":
    main()
