"""Cấu hình chung: đường dẫn và biến môi trường (đọc từ studio/.env nếu có)."""
import os
import shutil
from pathlib import Path

STUDIO = Path(__file__).resolve().parent.parent
ROOT = STUDIO.parent                      # gốc repo: World/, China/, Vietnam/...
OUTPUT = STUDIO / "output"
CACHE = STUDIO / "cache"
MUSIC = STUDIO / "music"
VOICES = STUDIO / "voices"
ASSETS = STUDIO / "assets"


def _load_env_file(path: Path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env_file(STUDIO / ".env")


def env(name, default=""):
    return os.environ.get(name, default)


OPENROUTER_KEY = env("OPENROUTER_API_KEY")
OPENROUTER_BASE = env("OPENROUTER_BASE", "https://openrouter.ai/api/v1")
SCRIPT_MODEL = env("SCRIPT_MODEL", "deepseek/deepseek-v4.1-flash")
IMAGE_MODEL = env("IMAGE_MODEL", "black-forest-labs/flux.2-klein-4b")
IMAGE_RESOLUTION = env("IMAGE_RESOLUTION", "1K")

VIENEU_URL = env("VIENEU_URL", "http://127.0.0.1:8001").rstrip("/")
KOKORO_URL = env("KOKORO_URL", "http://127.0.0.1:8002").rstrip("/")
KOKORO_MODEL = env("KOKORO_MODEL", "mlx-community/Kokoro-82M-bf16")

MFLUX_CMD = env("MFLUX_CMD", "mflux-generate-flux2")
MFLUX_MODEL = env("MFLUX_MODEL", "flux2-klein-4b")
MFLUX_EXTRA = env("MFLUX_EXTRA", "--steps 4")

VIDEO_W = int(env("VIDEO_W", "1080"))
VIDEO_H = int(env("VIDEO_H", "1920"))
FPS = int(env("FPS", "30"))
VIDEO_CODEC = env("VIDEO_CODEC", "libx264")   # trên Mac có thể dùng h264_videotoolbox cho nhanh
FFMPEG = env("FFMPEG", shutil.which("ffmpeg") or "ffmpeg")

for d in (OUTPUT, CACHE, MUSIC, VOICES):
    d.mkdir(parents=True, exist_ok=True)
