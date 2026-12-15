#!/bin/bash
# Cài đặt một lần trên MacBook Apple Silicon (M1/M2/M3...).
# Cài: ffmpeg, uv, môi trường Python cho web app, VieNeu-TTS v3 Turbo, mlx-audio (Kokoro).
set -e
cd "$(dirname "$0")"
STUDIO="$(pwd)"
TTS_DIR="${TTS_DIR:-$HOME/sinh-vat-tts}"

if ! command -v brew >/dev/null; then
  echo "Cần Homebrew trước: https://brew.sh"; exit 1
fi
command -v ffmpeg >/dev/null || brew install ffmpeg
command -v uv >/dev/null || brew install uv

echo "==> Web app"
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
[ -f .env ] || cp .env.example .env

echo "==> VieNeu-TTS (tiếng Việt) vào $TTS_DIR/VieNeu-TTS"
mkdir -p "$TTS_DIR"
if [ ! -d "$TTS_DIR/VieNeu-TTS" ]; then
  git clone https://github.com/pnnbao97/VieNeu-TTS.git "$TTS_DIR/VieNeu-TTS"
fi
(cd "$TTS_DIR/VieNeu-TTS" && git pull --ff-only || true; uv sync)

echo "==> mlx-audio + Kokoro (tiếng Anh) vào $TTS_DIR/mlx"
uv venv --python 3.12 "$TTS_DIR/mlx"
uv pip install --python "$TTS_DIR/mlx/bin/python" "mlx-audio[server]" misaki

echo
echo "Xong. Việc còn lại:"
echo "  1. Mở studio/.env và điền OPENROUTER_API_KEY"
echo "  2. ./start-tts.sh   (mở 2 server giọng đọc, lần đầu sẽ tải model)"
echo "  3. ./run.sh         rồi mở http://127.0.0.1:7860"
