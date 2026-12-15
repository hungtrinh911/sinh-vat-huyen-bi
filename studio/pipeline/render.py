"""Dựng video dọc 9:16 từ ảnh + giọng đọc.

Mỗi cảnh: ảnh tĩnh có chuyển động máy (zoom, lia) mượt tới từng phần pixel, chuyển cảnh mờ chéo,
hiệu ứng vignette + hạt phim + bụi bay, phụ đề chữ to và chữ tiêu đề cảnh. Khung hình được đẩy thẳng
vào ffmpeg qua stdin nên không cần file tạm.
"""
import math
import random
import re
import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config

SR = 48000
OVERSCAN = 1.25       # ảnh nền to hơn khung 25% để có chỗ chuyển động
TRANS = 0.45          # thời gian mờ chéo giữa 2 cảnh (giây)
LEAD = 0.25           # im lặng đầu video
GAP = 0.35            # nghỉ sau mỗi cảnh
TAIL = 0.9            # nghỉ sau cảnh cuối

# (zoom đầu, zoom cuối, tâm đầu, tâm cuối) - zoom 1.0 là thấy toàn ảnh nền
MOTIONS = [
    (1.00, 1.16, (0.50, 0.50), (0.50, 0.46)),   # đẩy vào
    (1.14, 1.14, (0.38, 0.50), (0.62, 0.50)),   # lia trái sang phải
    (1.18, 1.00, (0.50, 0.42), (0.50, 0.50)),   # kéo ra
    (1.14, 1.14, (0.50, 0.62), (0.50, 0.38)),   # ngước lên
    (1.14, 1.14, (0.62, 0.48), (0.38, 0.52)),   # lia phải sang trái
    (1.02, 1.20, (0.50, 0.55), (0.50, 0.38)),   # đẩy vào phía trên
]


class RenderCancelled(RuntimeError):
    pass


def font(size):
    f = config.ASSETS / "fonts" / "BeVietnamPro-Bold.ttf"
    for p in (f, Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
              Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


# ---------- âm thanh ----------

def read_wav(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)


def build_narration(audio_paths, out_path):
    """Ghép lời từng cảnh, trả về list (bắt đầu cảnh, bắt đầu lời, độ dài lời, kết thúc cảnh)."""
    pieces, timeline, t = [np.zeros(int(LEAD * SR), np.int16)], [], LEAD
    for i, p in enumerate(audio_paths):
        a = read_wav(p)
        dur = len(a) / SR
        gap = TAIL if i == len(audio_paths) - 1 else GAP
        start = 0.0 if i == 0 else t
        timeline.append({"start": start, "speech": t, "speech_dur": dur, "end": t + dur + gap})
        pieces += [a, np.zeros(int(gap * SR), np.int16)]
        t += dur + gap
    data = np.concatenate(pieces)
    with wave.open(str(out_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    return timeline


# ---------- phụ đề ----------

def split_caption(text, max_words=9):
    parts = [p.strip() for p in re.split(r"(?<=[\.\?\!;:…])\s+", text.strip()) if p.strip()]
    out = []
    for p in parts:
        words = p.split()
        if len(words) <= max_words:
            out.append(p)
            continue
        # tách ở dấu phẩy trước, còn dài thì chia đều
        sub = [s.strip() for s in re.split(r"(?<=,)\s+", p) if s.strip()]
        buf = []
        for s in sub:
            sw = s.split()
            if buf and len(buf) + len(sw) > max_words:
                out.append(" ".join(buf))
                buf = []
            buf += sw
            while len(buf) > max_words:
                n = math.ceil(len(buf) / math.ceil(len(buf) / max_words))
                out.append(" ".join(buf[:n]))
                buf = buf[n:]
        if buf:
            out.append(" ".join(buf))
    return out


def caption_timeline(scenes, timeline):
    caps = []
    for sc, tl in zip(scenes, timeline):
        chunks = split_caption(sc["voiceover"])
        weights = [len(c) + 6 for c in chunks]
        total = sum(weights)
        t = tl["speech"]
        for c, wgt in zip(chunks, weights):
            d = tl["speech_dur"] * wgt / total
            caps.append({"start": t, "end": t + d, "text": c})
            t += d
    return caps


def srt(caps):
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    return "\n".join(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{c['text']}\n" for i, c in enumerate(caps, 1))


def _wrap(draw, text, fnt, width):
    lines, line = [], ""
    for wd in text.split():
        test = (line + " " + wd).strip()
        if draw.textlength(test, font=fnt) <= width or not line:
            line = test
        else:
            lines.append(line)
            line = wd
    if line:
        lines.append(line)
    return lines


def text_sprite(text, size, fill, max_width, stroke=6, upper=False):
    """Vẽ chữ có viền + bóng thành ảnh BGRA nhỏ để dán lên khung hình."""
    text = text.upper() if upper else text
    fnt = font(size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    lines = _wrap(tmp, text, fnt, max_width)
    lh = int(size * 1.22)
    w = int(max(tmp.textlength(l, font=fnt) for l in lines)) + stroke * 2 + 24
    h = lh * len(lines) + stroke * 2 + 24
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ds, d = ImageDraw.Draw(shadow), ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        y = 12 + stroke + i * lh
        ds.text((w // 2 + 3, y + 5), l, font=fnt, fill=(0, 0, 0, 170), anchor="ma",
                stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        d.text((w // 2, y), l, font=fnt, fill=fill, anchor="ma", stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    shadow = shadow.filter(ImageFilter.GaussianBlur(5))
    shadow.alpha_composite(img)
    arr = np.array(shadow)
    return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGRA)


def paste(frame, sprite, cx, cy, opacity=1.0):
    h, w = sprite.shape[:2]
    H, W = frame.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    x1, y1 = max(0, x0), max(0, y0)
    x2, y2 = min(W, x0 + w), min(H, y0 + h)
    if x2 <= x1 or y2 <= y1:
        return
    sp = sprite[y1 - y0:y2 - y0, x1 - x0:x2 - x0]
    a = sp[:, :, 3:4].astype(np.uint16)
    if opacity < 1:
        a = (a * opacity).astype(np.uint16)
    roi = frame[y1:y2, x1:x2].astype(np.uint16)
    frame[y1:y2, x1:x2] = ((roi * (255 - a) + sp[:, :, :3].astype(np.uint16) * a) // 255).astype(np.uint8)


# ---------- hình ----------

def prepare_base(img_path, W, H):
    bw, bh = int(W * OVERSCAN), int(H * OVERSCAN)
    img = Image.open(img_path).convert("RGB")
    s = max(bw / img.width, bh / img.height)
    img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    l, t = (img.width - bw) // 2, (img.height - bh) // 2
    img = img.crop((l, t, l + bw, t + bh)).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def ease(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


def camera_frame(base, motion, p, W, H):
    z0, z1, c0, c1 = motion
    e = ease(p)
    z = z0 + (z1 - z0) * e
    bh, bw = base.shape[:2]
    cw, ch = bw / z, bh / z
    cx = (c0[0] + (c1[0] - c0[0]) * e) * bw
    cy = (c0[1] + (c1[1] - c0[1]) * e) * bh
    cx = min(max(cx, cw / 2), bw - cw / 2)
    cy = min(max(cy, ch / 2), bh - ch / 2)
    k = W / cw
    M = np.array([[k, 0, -k * (cx - cw / 2)], [0, k, -k * (cy - ch / 2)]], dtype=np.float32)
    return cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


class Effects:
    def __init__(self, W, H, seed=7):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        v = np.clip(1.0 - 0.55 * np.clip(d - 0.45, 0, None) ** 1.6, 0.35, 1.0)
        self.vignette = np.repeat((v * 255).astype(np.uint8)[:, :, None], 3, axis=2)
        rng = np.random.default_rng(seed)
        self.grain = []
        for _ in range(4):
            n = rng.normal(0, 5, (H // 2, W // 2)).astype(np.float32)
            n = cv2.resize(n, (W, H), interpolation=cv2.INTER_LINEAR)
            n3 = np.repeat(n[:, :, None], 3, axis=2)
            self.grain.append((np.clip(n3, 0, 255).astype(np.uint8), np.clip(-n3, 0, 255).astype(np.uint8)))
        r = random.Random(seed)
        self.dust = [(r.random() * W, r.random() * H, r.uniform(1, 2.6), r.uniform(8, 30), r.uniform(0, 6.28),
                      r.randint(120, 210)) for _ in range(45)]
        self.W, self.H = W, H

    def apply(self, frame, t, idx):
        frame = cv2.multiply(frame, self.vignette, scale=1 / 255)
        pos, neg = self.grain[idx % len(self.grain)]
        frame = cv2.subtract(cv2.add(frame, pos), neg)
        for x, y, rad, speed, ph, b in self.dust:
            px = (x + 14 * math.sin(t * 0.6 + ph)) % self.W
            py = (y - speed * t) % self.H
            c = int(b * (0.6 + 0.4 * math.sin(t * 1.3 + ph)))
            cv2.circle(frame, (int(px), int(py)), int(round(rad)), (c, c, c), -1, lineType=cv2.LINE_AA)
        return frame


def render(scenes, image_paths, audio_paths, out_path, music=None, music_volume=0.12, effects=True,
           show_titles=True, progress=None, cancelled=lambda: False):
    W, H, fps = config.VIDEO_W, config.VIDEO_H, config.FPS
    out_path = Path(out_path)
    work = out_path.parent
    narration = work / "narration.wav"
    timeline = build_narration(audio_paths, narration)
    total = timeline[-1]["end"]
    caps = caption_timeline(scenes, timeline)
    (work / "phu-de.srt").write_text(srt(caps), encoding="utf-8")

    bases = [prepare_base(p, W, H) for p in image_paths]
    motions = [MOTIONS[i % len(MOTIONS)] for i in range(len(scenes))]
    cap_sprites = [text_sprite(c["text"], 64, (255, 255, 255, 255), int(W * 0.84)) for c in caps]
    title_sprites = [text_sprite(s["on_screen_text"], 84, (255, 214, 64, 255), int(W * 0.86), stroke=7, upper=True)
                     if show_titles and s.get("on_screen_text") else None for s in scenes]
    fx = Effects(W, H) if effects else None

    cmd = [config.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "pipe:0", "-i", str(narration)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music), "-filter_complex",
                f"[2:a]volume={music_volume},afade=t=in:d=1.5,afade=t=out:st={max(total - 2.5, 0):.2f}:d=2.5[m];"
                f"[1:a][m]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    vcodec = ["-c:v", config.VIDEO_CODEC]
    vcodec += ["-b:v", "8M"] if "videotoolbox" in config.VIDEO_CODEC else ["-preset", "medium", "-crf", "20"]
    cmd += [*vcodec, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}",
            "-movflags", "+faststart", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    def scene_frame(i, t):
        tl = timeline[i]
        a, b = tl["start"] - TRANS / 2, tl["end"] + TRANS / 2
        return camera_frame(bases[i], motions[i], (t - a) / (b - a), W, H)

    n_frames = int(math.ceil(total * fps))
    bounds = [tl["end"] for tl in timeline[:-1]]
    ci = 0
    try:
        for f in range(n_frames):
            if f % 15 == 0 and cancelled():
                raise RenderCancelled()
            t = f / fps
            i = next((k for k, tl in enumerate(timeline) if t < tl["end"]), len(timeline) - 1)
            frame = scene_frame(i, t)
            # mờ chéo quanh ranh giới cảnh
            for k, bnd in enumerate(bounds):
                if bnd - TRANS / 2 <= t < bnd + TRANS / 2:
                    al = ease((t - (bnd - TRANS / 2)) / TRANS)
                    fa = frame if i == k else scene_frame(k, t)
                    fb = frame if i == k + 1 else scene_frame(k + 1, t)
                    frame = cv2.addWeighted(fa, 1 - al, fb, al, 0)
            if fx:
                frame = fx.apply(frame, t, f // 2)
            # chữ tiêu đề cảnh (hiện 2,6 giây đầu mỗi cảnh)
            sp = title_sprites[i]
            if sp is not None:
                lt = t - timeline[i]["start"]
                if lt < 2.6:
                    op = min(1.0, lt / 0.25, (2.6 - lt) / 0.3)
                    paste(frame, sp, W / 2, H * 0.2, opacity=max(op, 0))
            while ci < len(caps) - 1 and t >= caps[ci]["end"]:
                ci += 1
            if caps and caps[ci]["start"] - 0.05 <= t < caps[ci]["end"] + 0.05:
                paste(frame, cap_sprites[ci], W / 2, H * 0.74)
            # mở đầu từ đen, kết thúc về đen
            fade = min(1.0, t / 0.35, (total - t) / 0.7)
            if fade < 1:
                frame = cv2.convertScaleAbs(frame, alpha=max(fade, 0))
            proc.stdin.write(frame.tobytes())
            if progress and f % 10 == 0:
                progress(f, n_frames)
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="ignore")
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg lỗi khi xuất video: " + err[-500:])
    except (BrokenPipeError, RenderCancelled):
        proc.kill()
        if cancelled():
            raise RenderCancelled()
        raise RuntimeError("ffmpeg dừng giữa chừng: " + proc.stderr.read().decode(errors="ignore")[-500:])
    if progress:
        progress(n_frames, n_frames)
    return {"duration": total, "captions": len(caps)}
