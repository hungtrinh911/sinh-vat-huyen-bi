"""Sinh ảnh cho từng cảnh.

Nguồn ảnh:
  openrouter   API OpenRouter (POST /api/v1/images), mặc định FLUX.2 Klein 4B (~1,4 cent/ảnh)
  mflux        vẽ offline trên Mac bằng mflux (FLUX.2 Klein), miễn phí nhưng chậm
  placeholder  ảnh giả để chạy thử luồng, không tốn tiền

Ảnh được cache theo (nguồn, model, prompt, seed) trong studio/cache/images để chạy lại không mất tiền.
"""
import base64
import hashlib
import json
import shlex
import shutil
import subprocess
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config

PROVIDERS = {
    "openrouter": "OpenRouter API (nhanh, ~1-2 cent/ảnh)",
    "mflux": "Vẽ offline trên Mac (mflux, miễn phí, vài phút/ảnh)",
    "placeholder": "Ảnh giả (chạy thử, miễn phí)",
}


class ImageError(RuntimeError):
    pass


def styles():
    return json.loads((config.STUDIO / "styles.json").read_text(encoding="utf-8"))


def style_for(style_id, channel_info, script):
    st = next((s for s in styles() if s["id"] == style_id), styles()[0])
    if st["id"] == "channel":
        prompt = script.get("style_override") or channel_info.get("visual_style", "")
        neg = channel_info.get("negative_prompt", "")
    else:
        prompt, neg = st["prompt"], st["negative"]
    return prompt, neg


def build_prompt(scene_prompt, style_prompt, creature_design="", negative=""):
    parts = [scene_prompt.strip().rstrip(".")]
    if creature_design:
        parts.append(f"the creature looks like: {creature_design}")
    if style_prompt:
        parts.append(style_prompt)
    parts.append("vertical 9:16 composition")
    p = ", ".join(x for x in parts if x)
    if negative:
        p += f". Avoid: {negative}"
    return p


def available():
    return {"openrouter": bool(config.OPENROUTER_KEY), "mflux": bool(shutil.which(config.MFLUX_CMD)),
            "placeholder": True}


def _cache_path(provider, prompt, seed, ref):
    model = config.IMAGE_MODEL if provider == "openrouter" else config.MFLUX_MODEL if provider == "mflux" else "ph"
    h = hashlib.sha1(json.dumps([provider, model, prompt, seed, ref or ""]).encode()).hexdigest()[:20]
    return config.CACHE / "images" / f"{h}.png"


def generate(provider, prompt, out_path, seed=0, reference=None, label=""):
    """Sinh một ảnh dọc, chép ra out_path. Trả về (đường dẫn, lấy từ cache?, chi phí USD nếu biết)."""
    out_path = Path(out_path)
    ref_key = hashlib.sha1(Path(reference).read_bytes()).hexdigest() if reference else None
    cached = _cache_path(provider, prompt, seed, ref_key)
    cached.parent.mkdir(parents=True, exist_ok=True)
    cost = 0.0
    hit = cached.exists()
    if not hit:
        if provider == "openrouter":
            cost = _openrouter(prompt, cached, seed, reference)
        elif provider == "mflux":
            _mflux(prompt, cached, seed)
        elif provider == "placeholder":
            _placeholder(label or prompt, cached, seed)
        else:
            raise ImageError(f"Không biết nguồn ảnh: {provider}")
    shutil.copyfile(cached, out_path)
    return out_path, hit, cost


def _openrouter(prompt, dest, seed, reference):
    if not config.OPENROUTER_KEY:
        raise ImageError("Chưa có OPENROUTER_API_KEY trong studio/.env")
    body = {"model": config.IMAGE_MODEL, "prompt": prompt, "aspect_ratio": "9:16",
            "resolution": config.IMAGE_RESOLUTION, "n": 1, "seed": int(seed), "response_format": "b64_json"}
    if reference:
        data = base64.b64encode(Path(reference).read_bytes()).decode()
        body["input_references"] = [{"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}}]
    headers = {"Authorization": f"Bearer {config.OPENROUTER_KEY}", "X-Title": "Sinh Vat Studio"}
    r = httpx.post(f"{config.OPENROUTER_BASE}/images", json=body, headers=headers, timeout=300)
    if r.status_code >= 400 and reference:
        body.pop("input_references")          # model không nhận ảnh mẫu: vẽ không cần mẫu
        r = httpx.post(f"{config.OPENROUTER_BASE}/images", json=body, headers=headers, timeout=300)
    if r.status_code >= 400:
        raise ImageError(f"OpenRouter ảnh lỗi {r.status_code}: {r.text[:300]}")
    js = r.json()
    items = js.get("data") or []
    if not items:
        raise ImageError("OpenRouter không trả về ảnh: " + json.dumps(js)[:300])
    it = items[0]
    if it.get("b64_json"):
        raw = base64.b64decode(it["b64_json"])
    elif it.get("url"):
        raw = httpx.get(it["url"], timeout=120).content
    else:
        raise ImageError("Ảnh trả về không có dữ liệu")
    tmp = dest.with_suffix(".tmp")
    tmp.write_bytes(raw)
    Image.open(tmp).convert("RGB").save(dest)
    tmp.unlink(missing_ok=True)
    return float((js.get("usage") or {}).get("cost") or 0)


def _mflux(prompt, dest, seed):
    if not shutil.which(config.MFLUX_CMD):
        raise ImageError(f"Chưa cài mflux (không thấy lệnh {config.MFLUX_CMD}). Xem README phần vẽ offline.")
    cmd = [config.MFLUX_CMD, "--model", config.MFLUX_MODEL, "--prompt", prompt, "--width", "768",
           "--height", "1344", "--seed", str(int(seed)), "--output", str(dest), *shlex.split(config.MFLUX_EXTRA)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0 or not dest.exists():
        raise ImageError("mflux lỗi: " + (p.stderr or p.stdout)[-400:])


def _font(size):
    f = config.ASSETS / "fonts" / "BeVietnamPro-Bold.ttf"
    return ImageFont.truetype(str(f), size) if f.exists() else ImageFont.load_default()


def _placeholder(text, dest, seed):
    import random
    rnd = random.Random(seed)
    w, h = 768, 1344
    c1 = tuple(rnd.randint(20, 90) for _ in range(3))
    c2 = tuple(rnd.randint(100, 200) for _ in range(3))
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(c1, c2)))
    for _ in range(14):
        x, y, r = rnd.randint(0, w), rnd.randint(0, h), rnd.randint(40, 220)
        d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(rnd.randint(40, 230) for _ in range(3)))
    img = img.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(img)
    font = _font(34)
    words, lines, line = text.split(), [], ""
    for wd in words:
        if len(line) + len(wd) > 28:
            lines.append(line)
            line = wd
        else:
            line = (line + " " + wd).strip()
    lines.append(line)
    y = h // 2 - len(lines[:10]) * 22
    for ln in lines[:10]:
        d.text((w // 2, y), ln, font=font, fill="white", anchor="mm", stroke_width=3, stroke_fill="black")
        y += 44
    img.save(dest)
