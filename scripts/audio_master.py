#!/usr/bin/env python3
"""
Audio mastering & auto-cut utilities for Reels Studio.
- normalize: EBU R128 loudness normalization (-14 LUFS for Reels/Shorts)
- mix: Sidechain-duck background music under narration
- trim-silence: Remove dead air from raw talking-head footage using auto-editor
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def normalize_audio(src: Path, dst: Path, target_lufs: float = -14.0) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-af",
            f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
            "-ar",
            "44100",
            str(dst),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"[audio] Normalized ({target_lufs} LUFS) -> {dst}")


def mix_with_ducking(
    voice: Path,
    music: Path,
    dst: Path,
    music_volume: float = 0.22,
    target_lufs: float = -14.0,
) -> None:
    """Loop/trim background music to voice length and sidechain-duck it whenever narration speaks."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    filter_complex = (
        f"[1:a]volume={music_volume},aloop=loop=-1:size=2e+09[bgm];"
        f"[0:a]asplit=2[voice_sc][voice_mix];"
        f"[bgm][voice_sc]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=350[bgm_ducked];"
        f"[voice_mix][bgm_ducked]amix=inputs=2:duration=first:dropout_transition=2,"
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11[out]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(voice),
            "-i",
            str(music),
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-ar",
            "44100",
            str(dst),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"[audio] Mixed voice + ducked BGM -> {dst}")


def trim_silence(src: Path, dst: Path, margin: str = "0.15sec") -> None:
    auto_editor = shutil.which("auto-editor") or str(Path(sys.executable).parent / "auto-editor")
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [auto_editor, str(src), "--margin", margin, "-o", str(dst)],
        check=True,
    )
    print(f"[audio] Trimmed dead air -> {dst}")


def main() -> None:
    parser = argparse.ArgumentParser(description="FFmpeg audio mastering & auto-editor silence trimmer.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_norm = sub.add_parser("normalize", help="Normalize audio to -14 LUFS")
    p_norm.add_argument("src", type=Path)
    p_norm.add_argument("-o", "--output", type=Path, required=True)
    p_norm.add_argument("--lufs", type=float, default=-14.0)

    p_mix = sub.add_parser("mix", help="Mix voiceover with sidechain-ducked background music")
    p_mix.add_argument("--voice", type=Path, required=True)
    p_mix.add_argument("--music", type=Path, required=True)
    p_mix.add_argument("-o", "--output", type=Path, required=True)
    p_mix.add_argument("--music-volume", type=float, default=0.22)
    p_mix.add_argument("--lufs", type=float, default=-14.0)

    p_trim = sub.add_parser("trim-silence", help="Auto-cut dead air from a raw video using auto-editor")
    p_trim.add_argument("src", type=Path)
    p_trim.add_argument("-o", "--output", type=Path, required=True)
    p_trim.add_argument("--margin", default="0.15sec")

    args = parser.parse_args()
    if args.cmd == "normalize":
        normalize_audio(args.src, args.output, args.lufs)
    elif args.cmd == "mix":
        mix_with_ducking(args.voice, args.music, args.output, args.music_volume, args.lufs)
    elif args.cmd == "trim-silence":
        trim_silence(args.src, args.output, args.margin)


if __name__ == "__main__":
    main()
