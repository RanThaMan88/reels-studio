#!/usr/bin/env python3
"""
Local-first Text-to-Speech generator for Reels Studio.
Uses Kokoro-82M (Apache 2.0, local ONNX) by default, with Edge TTS as an optional fallback.
"""

import argparse
import asyncio
import os
import subprocess
import sys
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = STUDIO_ROOT / "models" / "kokoro" / "kokoro-v1.0.onnx"
DEFAULT_VOICES = STUDIO_ROOT / "models" / "kokoro" / "voices-v1.0.bin"


def synth_kokoro(text: str, out_path: Path, voice: str, speed: float, lang: str) -> None:
    import soundfile as sf
    from kokoro_onnx import Kokoro

    if not DEFAULT_MODEL.exists() or not DEFAULT_VOICES.exists():
        raise FileNotFoundError(
            f"Kokoro model files not found in {DEFAULT_MODEL.parent}. "
            "Run ./setup.sh or use --engine edge."
        )

    kokoro = Kokoro(str(DEFAULT_MODEL), str(DEFAULT_VOICES))
    samples, sample_rate = kokoro.create(text, voice=voice, speed=speed, lang=lang)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() == ".wav":
        sf.write(str(out_path), samples, sample_rate)
    else:
        tmp_wav = out_path.with_suffix(".tmp.wav")
        sf.write(str(tmp_wav), samples, sample_rate)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp_wav), "-c:a", "libmp3lame", "-q:a", "2", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        tmp_wav.unlink(missing_ok=True)


async def _edge_save(text: str, out_path: Path, voice: str, rate: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(str(out_path))


def synth_edge(text: str, out_path: Path, voice: str, speed: float) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pct = int(round((speed - 1.0) * 100))
    rate = f"{pct:+d}%"
    if out_path.suffix.lower() == ".mp3":
        asyncio.run(_edge_save(text, out_path, voice, rate))
    else:
        tmp_mp3 = out_path.with_suffix(".tmp.mp3")
        asyncio.run(_edge_save(text, tmp_mp3, voice, rate))
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp_mp3), "-ar", "44100", "-ac", "1", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        tmp_mp3.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate voiceover audio with Kokoro-82M or Edge TTS.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--text", help="Inline script text to narrate")
    group.add_argument("--text-file", type=Path, help="Path to a UTF-8 text file to narrate")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output audio path (.wav or .mp3)")
    parser.add_argument("--engine", choices=["kokoro", "edge", "auto"], default="auto", help="TTS engine (default: auto)")
    parser.add_argument("--voice", default=None, help="Voice ID (Kokoro default: af_heart; Edge default: en-US-AndrewNeural)")
    parser.add_argument("--speed", type=float, default=1.05, help="Speech speed multiplier (default: 1.05)")
    parser.add_argument("--lang", default="en-us", help="Kokoro language code (default: en-us)")
    args = parser.parse_args()

    text = args.text if args.text is not None else args.text_file.read_text(encoding="utf-8").strip()
    if not text:
        sys.exit("Error: empty script text.")

    engine = args.engine
    if engine == "auto":
        engine = "kokoro" if (DEFAULT_MODEL.exists() and DEFAULT_VOICES.exists()) else "edge"

    if engine == "kokoro":
        voice = args.voice or "af_heart"
        print(f"[tts] Synthesizing with local Kokoro-82M (voice={voice}, speed={args.speed})...")
        synth_kokoro(text, args.output, voice=voice, speed=args.speed, lang=args.lang)
    else:
        voice = args.voice or "en-US-AndrewNeural"
        print(f"[tts] Synthesizing with Edge TTS fallback (voice={voice}, speed={args.speed})...")
        synth_edge(text, args.output, voice=voice, speed=args.speed)

    print(f"[tts] Saved narration to {args.output}")


if __name__ == "__main__":
    main()
