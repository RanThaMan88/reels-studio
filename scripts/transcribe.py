#!/usr/bin/env python3
"""
Word-level caption & transcript generator using faster-whisper.
Outputs JSON (word timestamps + grouped caption phrases) and SRT.
"""

import argparse
import json
from pathlib import Path
from typing import Any


def format_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def group_words(words: list[dict[str, Any]], max_words: int = 3) -> list[dict[str, Any]]:
    """Group word timestamps into punchy short-form caption chunks (2-4 words)."""
    chunks: list[dict[str, Any]] = []
    buf: list[dict[str, Any]] = []

    for w in words:
        buf.append(w)
        ends_clause = any(w["word"].rstrip().endswith(p) for p in (".", "!", "?", ",", ";", ":"))
        if len(buf) >= max_words or ends_clause:
            chunks.append(
                {
                    "text": " ".join(item["word"] for item in buf),
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                    "words": buf,
                }
            )
            buf = []

    if buf:
        chunks.append(
            {
                "text": " ".join(item["word"] for item in buf),
                "start": buf[0]["start"],
                "end": buf[-1]["end"],
                "words": buf,
            }
        )
    return chunks


import subprocess


def load_audio_16k(audio_path: Path):
    import numpy as np

    proc = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-threads",
            "0",
            "-i",
            str(audio_path),
            "-f",
            "s16le",
            "-ac",
            "1",
            "-acodec",
            "pcm_s16le",
            "-ar",
            "16000",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(proc.stdout, np.int16).astype(np.float32) / 32768.0


def transcribe(
    audio_path: Path,
    model_size: str = "base.en",
    max_words_per_chunk: int = 3,
    compute_type: str = "int8",
) -> dict[str, Any]:
    from faster_whisper import WhisperModel

    print(f"[transcribe] Loading faster-whisper '{model_size}' ({compute_type})...")
    model = WhisperModel(model_size, device="cpu", compute_type=compute_type)
    audio_np = load_audio_16k(audio_path)
    segments_gen, info = model.transcribe(
        audio_np,
        word_timestamps=True,
        vad_filter=True,
    )

    words: list[dict[str, Any]] = []
    full_text_parts: list[str] = []

    for seg in segments_gen:
        full_text_parts.append(seg.text.strip())
        if seg.words:
            for w in seg.words:
                token = w.word.strip()
                if not token:
                    continue
                words.append(
                    {
                        "word": token,
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                    }
                )

    chunks = group_words(words, max_words=max_words_per_chunk)
    duration = round(float(info.duration), 3) if info.duration else (words[-1]["end"] if words else 0.0)
    wps = round(len(words) / duration, 2) if duration > 0 else 0.0

    return {
        "language": info.language,
        "duration": duration,
        "word_count": len(words),
        "words_per_second": wps,
        "text": " ".join(full_text_parts).strip(),
        "words": words,
        "chunks": chunks,
    }


def write_srt(chunks: list[dict[str, Any]], srt_path: Path) -> None:
    lines: list[str] = []
    for idx, ch in enumerate(chunks, start=1):
        lines.append(str(idx))
        lines.append(f"{format_srt_time(ch['start'])} --> {format_srt_time(ch['end'])}")
        lines.append(ch["text"])
        lines.append("")
    srt_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate word-level captions via faster-whisper.")
    parser.add_argument("input", type=Path, help="Input audio or video file")
    parser.add_argument("-o", "--output-json", type=Path, required=True, help="Output JSON path")
    parser.add_argument("--srt", type=Path, default=None, help="Optional output SRT path")
    parser.add_argument("--model", default="base.en", help="Whisper model size (default: base.en)")
    parser.add_argument("--max-words", type=int, default=3, help="Max words per caption chunk (default: 3)")
    args = parser.parse_args()

    result = transcribe(args.input, model_size=args.model, max_words_per_chunk=args.max_words)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[transcribe] Wrote {result['word_count']} words ({result['words_per_second']} wps) -> {args.output_json}")

    if args.srt:
        args.srt.parent.mkdir(parents=True, exist_ok=True)
        write_srt(result["chunks"], args.srt)
        print(f"[transcribe] Wrote SRT -> {args.srt}")


if __name__ == "__main__":
    main()
