# Reels Studio Agent Rule

When creating, analyzing, or editing short-form vertical videos (Reels / Shorts / TikTok) in this workspace:

## Workspace Layout
- `raw-videos/` — User's raw talking-head clips, screen recordings, or B-roll.
- `style-reference/` — 2–3 viral reference reels to study.
- `audio/` — Generated or user-provided voiceovers.
- `music/` — Optional background music tracks.
- `projects/<slug>/` — Editable HyperFrames HTML/CSS/GSAP projects.
- `styles/` — Extracted quantitative style reports and style sheets.
- `export/` — Final rendered 1080×1920 MP4 reels and `.srt` files.

## Workflow
1. **Style Extraction (when reference reels are added to `style-reference/`):**
   - Run `.venv/bin/python scripts/analyze_style.py --name <style-name> --activate`
   - Inspect the generated keyframes in `styles/<style-name>/keyframes/` and `styles/<style-name>/style-report.json`.
   - Refine `.agent/rules/active-style.md` with exact typography, transition curves, and layout rules.
2. **Dead-Air Removal (for raw talking-head clips):**
   - Run `.venv/bin/python scripts/audio_master.py trim-silence raw-videos/<clip>.mp4 -o raw-videos/<clip>_tight.mp4`
3. **Generating a New Reel:**
   - Use `.venv/bin/python scripts/build_reel.py --name <slug> --text "..." --title "..."` (or pass `--audio` for a user voice note, `--bg-video` for B-roll, `--music` for auto-ducked BGM).
   - Always honor `.agent/rules/active-style.md` if present.
   - To customize animations, edit `projects/<slug>/index.html` and re-render with `npx hyperframes render projects/<slug> --output export/<slug>.mp4`.
   - Validate compositions with `npx hyperframes check projects/<slug>` before final export.
