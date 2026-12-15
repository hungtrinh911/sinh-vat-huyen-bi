"""Đọc danh sách loài và kịch bản có sẵn trong repo.

Kịch bản có sẵn nằm ở <Kênh>/<loài>/video/storyboard.json:
  scenes[]      bản dài (Shorts ~60-75s)
  reel.shots[]  bản reel 30-45s (tùy chọn)
"""
import json
import re

from .config import ROOT

SKIP = {"studio", "tools", "templates", ".git", "sinh-vat", "video"}

DEFAULT_CHANNEL = {
    "visual_style": "cinematic documentary illustration, moody light, ultra detailed",
    "negative_prompt": "text, watermark, logo, deformed, blurry, low quality, gore",
}


def channels():
    out = []
    for d in sorted(ROOT.iterdir()):
        if d.is_dir() and d.name not in SKIP and not d.name.startswith("."):
            if any((c / "README.md").exists() for c in d.iterdir() if c.is_dir()):
                out.append(d.name)
    return out


def channel_info(channel):
    p = ROOT / channel / "channel.json"
    info = dict(DEFAULT_CHANNEL)
    if p.exists():
        info.update(json.loads(p.read_text(encoding="utf-8")))
    info["channel"] = channel
    return info


def _safe(channel, slug):
    if channel not in channels() or not re.fullmatch(r"[a-z0-9\-]+", slug or ""):
        raise ValueError("Loài không hợp lệ")
    d = ROOT / channel / slug
    if not (d / "README.md").exists():
        raise ValueError("Không tìm thấy hồ sơ loài")
    return d


def _readme_title(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.parent.name


def creatures():
    out = []
    for ch in channels():
        for d in sorted((ROOT / ch).iterdir()):
            if not (d / "README.md").exists():
                continue
            sb_path = d / "video" / "storyboard.json"
            sb = json.loads(sb_path.read_text(encoding="utf-8")) if sb_path.exists() else None
            out.append({
                "channel": ch,
                "slug": d.name,
                "name": _readme_title(d / "README.md"),
                "title": sb.get("title_vi") if sb else None,
                "has_full": bool(sb and sb.get("scenes")),
                "has_reel": bool(sb and sb.get("reel", {}).get("shots")),
            })
    return out


def profile(channel, slug):
    """Hồ sơ loài (README.md) dùng làm tư liệu cho AI viết kịch bản."""
    return (_safe(channel, slug) / "README.md").read_text(encoding="utf-8")


def storyboard(channel, slug):
    p = _safe(channel, slug) / "video" / "storyboard.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def load_script(channel, slug, kind="full"):
    """Trả về kịch bản chuẩn hóa: {title, creature_design, lang, kind, scenes:[...]}."""
    sb = storyboard(channel, slug)
    if not sb:
        raise ValueError("Loài này chưa có kịch bản sẵn (storyboard.json). Hãy chọn 'AI viết mới'.")
    if kind == "reel":
        raw = sb.get("reel", {}).get("shots") or []
        if not raw:
            raise ValueError("Loài này chưa có bản reel.")
    else:
        raw = sb.get("scenes") or []
    scenes = []
    for i, s in enumerate(raw, 1):
        scenes.append({
            "id": s.get("id", i),
            "section": s.get("section") or f"Shot {i}",
            "label": s.get("label", ""),
            "voiceover": s["voiceover"],
            "on_screen_text": s.get("on_screen_text", ""),
            "image_prompt": s.get("image_prompt", ""),
        })
    return {
        "title": sb.get("title_vi", slug),
        "creature_design": sb.get("creature_design", ""),
        "style_override": sb.get("style_override", ""),
        "youtube": sb.get("youtube", {}),
        "lang": "vi",
        "kind": kind,
        "source": "repo",
        "scenes": scenes,
    }
