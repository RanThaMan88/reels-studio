#!/usr/bin/env python3
"""
Quantitative Style Analyzer for Reels Studio.
Inspects reference videos in style-reference/ using HyperFrames measure + FFmpeg + Pillow + faster-whisper,
then writes a structured style-report.json, extracted keyframes, and a reusable Markdown style sheet.
"""

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

STUDIO_ROOT = Path(__file__).resolve().parent.parent


def run_json_cmd(cmd: list[str], cwd: Path = STUDIO_ROOT) -> Any:
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    if proc.returncode != 0:
        return {"error": proc.stderr.strip() or proc.stdout.strip()}
    # HyperFrames sometimes prints npm notices before JSON; find first '{' or '['
    out = proc.stdout.strip()
    start = min((i for i in (out.find("{"), out.find("[")) if i != -1), default=-1)
    if start == -1:
        return {"raw": out}
    try:
        return json.loads(out[start:])
    except json.JSONDecodeError:
        return {"raw": out}


def extract_palette(frame_paths: list[Path], top_n: int = 6) -> list[str]:
    from PIL import Image

    counts: Counter[tuple[int, int, int]] = Counter()
    for fp in frame_paths:
        if not fp.exists():
            continue
        with Image.open(fp) as img:
            small = img.convert("RGB").resize((96, 170))
            quantized = small.quantize(colors=12, method=Image.Quantize.MEDIANCUT).convert("RGB")
            for r, g, b in quantized.getdata():
                # Bucket to nearest 16 to merge near-identical tones
                counts[(r // 16 * 16, g // 16 * 16, b // 16 * 16)] += 1

    return [f"#{r:02x}{g:02x}{b:02x}" for (r, g, b), _ in counts.most_common(top_n)]


def extract_keyframes(video: Path, out_dir: Path, max_frames: int = 8) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    probe = run_json_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(video),
        ]
    )
    duration = float(probe.get("format", {}).get("duration", 10.0))
    fps_rate = max(0.2, min(1.0, max_frames / max(duration, 1.0)))
    pattern = out_dir / f"{video.stem}_frame_%02d.jpg"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video),
            "-vf",
            f"fps={fps_rate:.4f},scale=540:-1",
            "-frames:v",
            str(max_frames),
            str(pattern),
        ],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return sorted(out_dir.glob(f"{video.stem}_frame_*.jpg"))


def analyze_video(video: Path, frames_dir: Path, skip_transcribe: bool) -> dict[str, Any]:
    print(f"[analyze] Probing {video.name}...")
    hf_probe = run_json_cmd(["npx", "--no-install", "hyperframes", "measure", "probe", str(video)])
    hf_cuts = run_json_cmd(["npx", "--no-install", "hyperframes", "measure", "cuts", str(video)])
    hf_look = run_json_cmd(["npx", "--no-install", "hyperframes", "measure", "look", str(video)])

    keyframes = extract_keyframes(video, frames_dir)
    palette = extract_palette(keyframes)

    transcript = None
    if not skip_transcribe:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from transcribe import transcribe as run_transcribe

            transcript = run_transcribe(video, model_size="base.en", max_words_per_chunk=3)
        except Exception as exc:
            transcript = {"error": str(exc)}

    shots = hf_cuts.get("shots", []) if isinstance(hf_cuts, dict) else []
    shot_durations = [
        round(float(s.get("end", 0)) - float(s.get("start", 0)), 2)
        for s in shots
        if isinstance(s, dict) and "start" in s and "end" in s
    ]
    avg_shot = round(sum(shot_durations) / len(shot_durations), 2) if shot_durations else None

    return {
        "file": str(video),
        "probe": hf_probe,
        "cut_count": max(0, len(shots) - 1) if shots else None,
        "avg_shot_seconds": avg_shot,
        "shot_durations": shot_durations[:25],
        "look": hf_look,
        "dominant_palette": palette,
        "keyframes": [str(p) for p in keyframes],
        "transcript_summary": {
            "duration": transcript.get("duration") if isinstance(transcript, dict) else None,
            "words_per_second": transcript.get("words_per_second") if isinstance(transcript, dict) else None,
            "hook_first_15_words": " ".join(
                (transcript.get("text") or "").split()[:15]
            )
            if isinstance(transcript, dict)
            else None,
        },
    }


def render_style_markdown(name: str, reports: list[dict[str, Any]]) -> str:
    palettes = [c for r in reports for c in r.get("dominant_palette", [])]
    top_colors = [c for c, _ in Counter(palettes).most_common(6)]
    shot_avgs = [r["avg_shot_seconds"] for r in reports if r.get("avg_shot_seconds")]
    wps_vals = [
        r["transcript_summary"]["words_per_second"]
        for r in reports
        if r.get("transcript_summary", {}).get("words_per_second")
    ]

    avg_cut = f"{sum(shot_avgs)/len(shot_avgs):.2f}s" if shot_avgs else "1.8s - 2.5s (default)"
    avg_wps = f"{sum(wps_vals)/len(wps_vals):.2f} words/sec" if wps_vals else "2.8 - 3.2 words/sec (default)"
    palette_md = ", ".join(f"`{c}`" for c in top_colors) if top_colors else "`#0b0f19`, `#ffffff`, `#38bdf8`, `#facc15`"

    lines = [
        f"# Reels Studio Style Sheet: {name}",
        "",
        "## Quantitative Reference Metrics",
        f"- **Reference videos analyzed:** {len(reports)}",
        f"- **Target shot / visual beat duration:** {avg_cut}",
        f"- **Narration pacing:** {avg_wps}",
        f"- **Dominant color palette:** {palette_md}",
        "",
        "## Motion & Layout Rules",
        "- **Format:** 1080×1920 (9:16 vertical), 30fps, safe-zone padding (`120px` top, `260px` bottom for Reels/Shorts UI).",
        "- **Hook (0.0s–2.5s):** Immediate high-contrast kinetic headline + visual state change within the first 0.4s.",
        "- **Visual Beats:** Trigger a layout shift, card reveal, stat counter, or camera punch-in every cut interval.",
        "- **Captions:** 2–3 words per chunk, centered in the lower-middle safe zone, active word highlighted in accent color with snappy scale-in (`power3.out`).",
        "- **Audio:** -14 LUFS integrated loudness, background music ducked under speech via FFmpeg sidechain compression.",
        "",
        "## Reference Breakdown",
    ]
    for r in reports:
        lines.append(f"### `{Path(r['file']).name}`")
        lines.append(f"- Avg shot duration: `{r.get('avg_shot_seconds')}`s | Cuts: `{r.get('cut_count')}`")
        lines.append(f"- Palette: {', '.join(f'`{c}`' for c in r.get('dominant_palette', []))}")
        hook = r.get("transcript_summary", {}).get("hook_first_15_words")
        if hook:
            lines.append(f"- Opening hook: \"{hook}...\"")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze reference reels and generate a style sheet.")
    parser.add_argument(
        "inputs",
        nargs="*",
        type=Path,
        help="Reference MP4/MOV files (defaults to all videos in style-reference/)",
    )
    parser.add_argument("--name", default="custom-style", help="Style sheet name (default: custom-style)")
    parser.add_argument("--skip-transcribe", action="store_true", help="Skip Whisper transcription")
    parser.add_argument("--activate", action="store_true", help="Copy generated style sheet to .agent/rules/active-style.md")
    args = parser.parse_args()

    videos = args.inputs
    if not videos:
        ref_dir = STUDIO_ROOT / "style-reference"
        videos = sorted(
            p for p in ref_dir.iterdir() if p.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm"}
        )

    if not videos:
        sys.exit("No reference videos found. Drop 1-3 MP4s into style-reference/ or pass file paths.")

    out_dir = STUDIO_ROOT / "styles" / args.name
    frames_dir = out_dir / "keyframes"
    out_dir.mkdir(parents=True, exist_ok=True)

    reports = [analyze_video(v, frames_dir, args.skip_transcribe) for v in videos]
    report_path = out_dir / "style-report.json"
    report_path.write_text(json.dumps(reports, indent=2), encoding="utf-8")

    md = render_style_markdown(args.name, reports)
    style_md_path = STUDIO_ROOT / "styles" / f"{args.name}.md"
    style_md_path.write_text(md, encoding="utf-8")

    print(f"[analyze] Wrote JSON report -> {report_path}")
    print(f"[analyze] Wrote style sheet -> {style_md_path}")

    if args.activate:
        active_path = STUDIO_ROOT / ".agent" / "rules" / "active-style.md"
        active_path.parent.mkdir(parents=True, exist_ok=True)
        active_path.write_text(md, encoding="utf-8")
        print(f"[analyze] Activated style rule -> {active_path}")


if __name__ == "__main__":
    main()
