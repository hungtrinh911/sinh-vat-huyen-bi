#!/bin/bash
# Mở 2 server giọng đọc chạy nền: VieNeu (cổng 8001) và Kokoro qua mlx-audio (cổng 8002).
# Log nằm ở studio/cache/*.log. Dừng bằng: ./start-tts.sh stop
cd "$(dirname "$0")"
TTS_DIR="${TTS_DIR:-$HOME/sinh-vat-tts}"
mkdir -p cache
if [ "$1" = "stop" ]; then
  pkill -f "apps.openai_speech" && echo "Đã dừng VieNeu"
  pkill -f "mlx_audio.server" && echo "Đã dừng Kokoro"
  exit 0
fi
if ! pgrep -f "apps.openai_speech" >/dev/null; then
  (cd "$TTS_DIR/VieNeu-TTS" && PORT=8001 nohup uv run python -m apps.openai_speech > "$OLDPWD/cache/vieneu.log" 2>&1 &)
  echo "Đang mở VieNeu ở http://127.0.0.1:8001 (log: cache/vieneu.log)"
fi
if ! pgrep -f "mlx_audio.server" >/dev/null; then
  nohup "$TTS_DIR/mlx/bin/python" -m mlx_audio.server --host 127.0.0.1 --port 8002 > cache/kokoro.log 2>&1 &
  echo "Đang mở Kokoro ở http://127.0.0.1:8002 (log: cache/kokoro.log)"
fi
echo "Lần đầu chạy sẽ tải model (vài trăm MB), chờ 1-2 phút rồi xem chấm xanh trên web app."
