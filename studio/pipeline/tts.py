"""Lồng tiếng: VieNeu-TTS v3 Turbo (tiếng Việt), Kokoro-82M qua mlx-audio (tiếng Anh),
giọng có sẵn của macOS (thử nhanh) và chế độ im lặng (chạy thử không cần TTS).

Mọi file ra đều là WAV 48 kHz mono 16-bit để ghép cho dễ.
"""
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import httpx

from . import config

SR = 48000

VIENEU_PRESETS = [
    "Hải Đăng", "Adam bựa", "Trúc Ly", "Thiện Minh", "Mai Anh", "Thùy Dung", "Thiền Tâm Đức",
    "Ngọc Huyền", "Quang Sơn", "Ngọc Trân", "Minh Đức", "Phạm Tuyên", "Xuân Vĩnh", "Thanh Bình",
    "Ngọc Linh", "Đoan Trang", "Quỳnh Anh", "Quốc Tuấn", "Adam", "Thái Sơn", "Thục Đoan",
    "Minh Triết", "Mỹ Duyên", "Đức Trí", "Kim Thanh",
]
KOKORO_VOICES = [
    ("am_adam", "Adam (Mỹ, nam)"), ("am_michael", "Michael (Mỹ, nam)"), ("am_onyx", "Onyx (Mỹ, nam trầm)"),
    ("am_echo", "Echo (Mỹ, nam)"), ("am_fenrir", "Fenrir (Mỹ, nam)"), ("af_heart", "Heart (Mỹ, nữ)"),
    ("af_bella", "Bella (Mỹ, nữ)"), ("af_nova", "Nova (Mỹ, nữ)"), ("af_sky", "Sky (Mỹ, nữ)"),
    ("bm_george", "George (Anh, nam)"), ("bm_daniel", "Daniel (Anh, nam)"), ("bm_lewis", "Lewis (Anh, nam)"),
    ("bf_emma", "Emma (Anh, nữ)"), ("bf_alice", "Alice (Anh, nữ)"),
]
ENGINES = {
    "vieneu": {"name": "VieNeu-TTS v3 Turbo (tiếng Việt, offline)", "lang": "vi"},
    "kokoro": {"name": "Kokoro-82M (tiếng Anh, offline qua mlx-audio)", "lang": "en"},
    "say": {"name": "Giọng macOS (thử nhanh, chất lượng thấp)", "lang": "vi"},
    "silent": {"name": "Không lồng tiếng (chạy thử hình)", "lang": "vi"},
}


class TTSError(RuntimeError):
    pass


def _ffmpeg_to_wav(args_in, out_path, input_bytes=None):
    cmd = [config.FFMPEG, "-y", "-loglevel", "error", *args_in, "-ac", "1", "-ar", str(SR),
           "-sample_fmt", "s16", str(out_path)]
    p = subprocess.run(cmd, input=input_bytes, capture_output=True)
    if p.returncode != 0:
        raise TTSError("ffmpeg không đọc được âm thanh: " + p.stderr.decode(errors="ignore")[-300:])


def wav_duration(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / float(w.getframerate())


def server_ok(url, path):
    try:
        return httpx.get(url + path, timeout=2).status_code < 500
    except Exception:
        return False


def vieneu_voices():
    voices = list(VIENEU_PRESETS)
    try:
        r = httpx.get(config.VIENEU_URL + "/v1/voices", timeout=3)
        if r.status_code == 200:
            voices = [v["id"] for v in r.json().get("data", [])] or voices
    except Exception:
        pass
    clones = [p.stem for p in sorted(config.VOICES.glob("*.wav"))]
    return [{"id": v, "name": v} for v in voices if v not in clones] + \
           [{"id": c, "name": f"{c} (giọng clone)"} for c in clones]


def list_voices():
    say = []
    if shutil.which("say"):
        say = [{"id": "Linh", "name": "Linh (tiếng Việt)"}, {"id": "Samantha", "name": "Samantha (tiếng Anh)"}]
    return {
        "engines": [{"id": k, **v} for k, v in ENGINES.items() if k != "say" or say],
        "voices": {
            "vieneu": vieneu_voices(),
            "kokoro": [{"id": i, "name": n} for i, n in KOKORO_VOICES],
            "say": say,
            "silent": [{"id": "none", "name": "Im lặng"}],
        },
    }


def engine_lang(engine, voice=""):
    if engine == "say":
        return "en" if voice == "Samantha" else "vi"
    return ENGINES.get(engine, {}).get("lang", "vi")


_VOICE_NAME = re.compile(r"[^\W_][\w .\-]{0,63}")


def save_clone(name, data, filename):
    """Lưu đoạn giọng mẫu 3-8s vào studio/voices/<tên>.wav và nạp vào server VieNeu."""
    name = name.strip()
    if not _VOICE_NAME.fullmatch(name):
        raise TTSError("Tên giọng chỉ gồm chữ, số, khoảng trắng, dấu chấm, gạch ngang")
    if name in VIENEU_PRESETS:
        raise TTSError("Trùng tên giọng có sẵn, chọn tên khác")
    suffix = Path(filename or "x.wav").suffix.lower() or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(data)
        tmp = f.name
    out = config.VOICES / f"{name}.wav"
    _ffmpeg_to_wav(["-i", tmp, "-t", "10"], out)
    Path(tmp).unlink(missing_ok=True)
    _enroll(name, force=True)
    return name


def _enroll(name, force=False):
    clip = config.VOICES / f"{name}.wav"
    if not clip.exists():
        return
    if not force:
        try:
            ids = [v["id"] for v in httpx.get(config.VIENEU_URL + "/v1/voices", timeout=3).json().get("data", [])]
            if name in ids:
                return
        except Exception:
            pass
    try:
        with clip.open("rb") as f:
            r = httpx.post(config.VIENEU_URL + "/v1/voices", timeout=120,
                           data={"name": name, "denoise": "true"}, files={"file": (clip.name, f, "audio/wav")})
    except httpx.HTTPError as e:
        raise TTSError(f"Không kết nối được VieNeu ở {config.VIENEU_URL}: {e}")
    if r.status_code >= 400 and r.status_code != 409:
        raise TTSError(f"VieNeu không nạp được giọng clone: {r.text[:200]}")


def synth(engine, voice, text, out_path, speed=1.0):
    """Tạo file WAV cho một đoạn lời thoại, trả về thời lượng (giây)."""
    out_path = Path(out_path)
    text = re.sub(r"\s+", " ", text).strip()
    if engine == "vieneu":
        _enroll(voice)
        try:
            r = httpx.post(config.VIENEU_URL + "/v1/audio/speech", timeout=600, json={
                "model": "vieneu-v3-turbo", "input": text, "voice": voice,
                "response_format": "pcm", "sample_rate": SR})
        except httpx.HTTPError as e:
            raise TTSError(f"Không kết nối được VieNeu ở {config.VIENEU_URL}. Đã chạy ./start-tts.sh chưa? ({e})")
        if r.status_code >= 400:
            raise TTSError(f"VieNeu lỗi {r.status_code}: {r.text[:300]}")
        filt = ["-af", f"atempo={speed}"] if abs(speed - 1.0) > 0.01 else []
        _ffmpeg_to_wav(["-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0", *filt], out_path, r.content)
    elif engine == "kokoro":
        try:
            r = httpx.post(config.KOKORO_URL + "/v1/audio/speech", timeout=600, json={
                "model": config.KOKORO_MODEL, "input": text, "voice": voice, "speed": speed,
                "lang_code": "b" if voice.startswith("b") else "a", "response_format": "wav"})
        except httpx.HTTPError as e:
            raise TTSError(f"Không kết nối được Kokoro (mlx-audio) ở {config.KOKORO_URL}. Đã chạy ./start-tts.sh chưa? ({e})")
        if r.status_code >= 400:
            raise TTSError(f"Kokoro lỗi {r.status_code}: {r.text[:300]}")
        _ffmpeg_to_wav(["-i", "pipe:0"], out_path, r.content)
    elif engine == "say":
        with tempfile.TemporaryDirectory() as td:
            aiff = Path(td) / "a.aiff"
            rate = str(int(175 * speed))
            p = subprocess.run(["say", "-v", voice, "-r", rate, "-o", str(aiff), text], capture_output=True)
            if p.returncode != 0:
                raise TTSError("Lệnh say lỗi: " + p.stderr.decode(errors="ignore"))
            _ffmpeg_to_wav(["-i", str(aiff)], out_path)
    elif engine == "silent":
        words = len(text.split())
        dur = max(2.0, words / 2.6 / max(speed, 0.5))
        _ffmpeg_to_wav(["-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=mono", "-t", f"{dur:.2f}"], out_path)
    else:
        raise TTSError(f"Không biết engine TTS: {engine}")
    return wav_duration(out_path)
