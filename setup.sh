#!/usr/bin/env bash
set -euo pipefail

echo "==> Setting up Reels Studio..."

mkdir -p raw-videos style-reference audio music projects styles export models/kokoro

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "Warning: ffmpeg not found. Install it via:"
  echo "  macOS:  brew install ffmpeg espeak-ng"
  echo "  Ubuntu: sudo apt-get install -y ffmpeg espeak-ng"
fi

echo "==> Installing HyperFrames (Node.js)..."
npm install

echo "==> Creating Python virtualenv (.venv) and installing dependencies..."
python3 -m venv .venv
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r requirements.txt

if [[ ! -f models/kokoro/kokoro-v1.0.onnx ]]; then
  echo "==> Downloading Kokoro-82M ONNX voice weights (~338 MB)..."
  curl -L https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx \
    -o models/kokoro/kokoro-v1.0.onnx
  curl -L https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin \
    -o models/kokoro/voices-v1.0.bin
fi

echo "==> Verifying HyperFrames environment..."
npx hyperframes doctor || true

echo ""
echo "Reels Studio is ready!"
echo "Try rendering a test reel:"
echo "  .venv/bin/python scripts/build_reel.py --name hello --title 'My First AI Reel' --text 'This entire vertical reel was generated locally with 100 percent free open source tools.'"
