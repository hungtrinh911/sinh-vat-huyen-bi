"""Hàng đợi tạo video: chạy lần lượt từng job trong một luồng nền, ghi tiến độ từng bước
để giao diện web theo dõi trực tiếp (Server-Sent Events)."""
import json
import queue
import re
import threading
import time
import traceback
import uuid
import zlib
from datetime import datetime
from pathlib import Path

from . import config, images, library, llm, render, tts

STEPS = [
    ("script", "Chuẩn bị kịch bản"),
    ("tts", "Lồng tiếng"),
    ("images", "Vẽ tranh từng cảnh"),
    ("render", "Dựng chuyển động, phụ đề, nhạc"),
    ("finish", "Xuất video và mô tả"),
]


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, params, jid=None):
        self.id = jid or datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        self.params = params
        self.status = "queued"
        self.error = None
        self.created = time.time()
        self.steps = [{"key": k, "name": n, "status": "pending", "progress": 0, "detail": ""} for k, n in STEPS]
        self.logs = []
        self.scenes = []          # [{text, image, audio, duration}]
        self.result = {}
        self.cost = 0.0
        self.version = 0
        self.cancel_flag = False
        self.lock = threading.RLock()
        self.dir = config.OUTPUT / self.id
        self.dir.mkdir(parents=True, exist_ok=True)

    # ---- trạng thái ----
    def bump(self):
        self.version += 1
        if self.version % 5 == 0 or self.status in ("done", "error", "cancelled"):
            self.save()

    def step(self, key, **kw):
        with self.lock:
            s = next(s for s in self.steps if s["key"] == key)
            s.update(kw)
            self.bump()

    def log(self, msg):
        with self.lock:
            self.logs.append(f"{datetime.now():%H:%M:%S}  {msg}")
            self.logs = self.logs[-300:]
            self.bump()

    def check(self):
        if self.cancel_flag:
            raise Cancelled()

    def url(self, path):
        return f"/output/{self.id}/{Path(path).relative_to(self.dir).as_posix()}"

    def snapshot(self):
        with self.lock:
            return {"id": self.id, "status": self.status, "error": self.error, "params": self.params,
                    "created": self.created, "steps": self.steps, "logs": self.logs[-80:], "scenes": self.scenes,
                    "result": self.result, "cost": round(self.cost, 4), "version": self.version}

    def save(self):
        snap = {k: v for k, v in self.snapshot().items()}
        (self.dir / "job.json").write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")


class Manager:
    def __init__(self):
        self.jobs = {}
        self.q = queue.Queue()
        self._load_history()
        threading.Thread(target=self._worker, daemon=True).start()

    def _load_history(self):
        for p in sorted(config.OUTPUT.glob("*/job.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                j = Job(d["params"], d["id"])
                for k in ("status", "error", "created", "steps", "logs", "scenes", "result", "cost"):
                    setattr(j, k, d.get(k, getattr(j, k)))
                if j.status in ("queued", "running"):
                    j.status, j.error = "error", "Bị dừng do tắt app giữa chừng"
                self.jobs[j.id] = j
            except Exception:
                pass

    def submit(self, params):
        j = Job(params)
        j.save()
        self.jobs[j.id] = j
        self.q.put(j.id)
        return j

    def cancel(self, jid):
        j = self.jobs.get(jid)
        if j and j.status in ("queued", "running"):
            j.cancel_flag = True
            j.log("Đã yêu cầu dừng...")
            if j.status == "queued":
                j.status = "cancelled"
                j.bump()

    def list(self):
        return sorted((self._summary(j) for j in self.jobs.values()), key=lambda x: -x["created"])

    @staticmethod
    def _summary(j):
        return {"id": j.id, "status": j.status, "created": j.created, "title": j.result.get("title") or
                f"{j.params.get('channel')}/{j.params.get('slug')}", "video": j.result.get("video"),
                "thumb": next((s.get("image") for s in j.scenes if s.get("image")), None)}

    def _worker(self):
        while True:
            jid = self.q.get()
            j = self.jobs.get(jid)
            if not j or j.status == "cancelled":
                continue
            j.status = "running"
            j.bump()
            try:
                run(j)
                j.status = "done"
                j.log("Xong!")
            except (Cancelled, render.RenderCancelled):
                j.status = "cancelled"
                j.log("Đã dừng.")
                for s in j.steps:
                    if s["status"] == "running":
                        s.update(status="error", detail="Đã dừng")
            except Exception as e:  # noqa: BLE001
                j.status, j.error = "error", str(e)
                j.log("LỖI: " + str(e))
                (j.dir / "error.log").write_text(traceback.format_exc(), encoding="utf-8")
                for s in j.steps:
                    if s["status"] == "running":
                        s["status"] = "error"
            j.bump()
            j.save()


# ------------------------------------------------------------------ pipeline

def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def prepare_script(j):
    p = j.params
    lang = tts.engine_lang(p["tts_engine"], p.get("voice", ""))
    ch_info = library.channel_info(p["channel"])
    if p.get("script_override"):
        script = p["script_override"]
        j.log("Dùng kịch bản đã chỉnh sửa trên giao diện")
    elif p["script_source"] == "ai":
        j.step("script", detail="DeepSeek đang viết kịch bản mới...")
        j.log(f"Gọi {config.SCRIPT_MODEL} viết kịch bản ({p.get('ai_kind', 'full')}, {lang})")
        sb = library.storyboard(p["channel"], p["slug"]) or {}
        script = llm.write_script(library.profile(p["channel"], p["slug"]), p["channel"], p.get("ai_kind", "full"),
                                  lang, p.get("ai_note", ""), sb.get("creature_design", ""))
    else:
        script = library.load_script(p["channel"], p["slug"], p["script_source"])
        j.log(f"Dùng kịch bản có sẵn trong repo ({p['script_source']}, {len(script['scenes'])} cảnh)")
    if script.get("lang", "vi") != lang:
        j.step("script", detail="Dịch kịch bản cho giọng đọc...")
        j.log(f"Giọng đọc là {'tiếng Anh' if lang == 'en' else 'tiếng Việt'}: dịch kịch bản")
        script = llm.translate_script(script, lang)
    (j.dir / "kich-ban.json").write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
    return script, ch_info


def run(j):
    p = j.params
    # 1. Kịch bản
    j.step("script", status="running")
    script, ch_info = prepare_script(j)
    scenes = script["scenes"]
    n = len(scenes)
    with j.lock:
        j.scenes = [{"text": s["voiceover"], "section": s.get("section", ""), "image": None, "audio": None,
                     "duration": None} for s in scenes]
        j.result["title"] = script.get("title")
    j.step("script", status="done", progress=1, detail=f"{n} cảnh · {script.get('title', '')}")
    j.check()

    # 2. Lồng tiếng
    j.step("tts", status="running")
    (j.dir / "audio").mkdir(exist_ok=True)
    audio_paths = []
    for i, s in enumerate(scenes):
        j.check()
        j.step("tts", detail=f"Cảnh {i + 1}/{n}", progress=i / n)
        out = j.dir / "audio" / f"canh-{i + 1:02}.wav"
        t0 = time.time()
        dur = tts.synth(p["tts_engine"], p.get("voice", ""), s["voiceover"], out, float(p.get("speed", 1.0)))
        audio_paths.append(out)
        with j.lock:
            j.scenes[i].update(audio=j.url(out), duration=round(dur, 2))
        j.log(f"Lồng tiếng cảnh {i + 1}: {dur:.1f}s (mất {time.time() - t0:.1f}s)")
    total = sum(sc["duration"] for sc in j.scenes)
    j.step("tts", status="done", progress=1, detail=f"Tổng lời đọc {total:.0f}s")

    # 3. Ảnh
    j.step("images", status="running")
    (j.dir / "images").mkdir(exist_ok=True)
    provider = p.get("image_provider", "openrouter")
    style_prompt, negative = images.style_for(p.get("style", "storybook"), ch_info, script)
    design = script.get("creature_design", "")
    seed = int(p.get("seed", 0)) or (zlib.crc32(p["slug"].encode()) % 100000)
    reference = None
    if p.get("consistent", True) and provider == "openrouter" and design:
        j.step("images", detail="Vẽ ảnh mẫu sinh vật để giữ nhất quán...")
        ref_prompt = images.build_prompt(f"character reference of the creature, full body, plain background, {design}",
                                         style_prompt, "", negative)
        reference, hit, cost = images.generate(provider, ref_prompt, j.dir / "images" / "mau-sinh-vat.png", seed,
                                               label="Ảnh mẫu sinh vật")
        j.cost += cost
        j.result["reference"] = j.url(reference)
        j.log("Ảnh mẫu sinh vật" + (" (lấy từ cache)" if hit else ""))
    image_paths = []
    for i, s in enumerate(scenes):
        j.check()
        j.step("images", detail=f"Cảnh {i + 1}/{n}", progress=i / n)
        prompt = images.build_prompt(s.get("image_prompt") or s["voiceover"], style_prompt,
                                     design if not reference else "", negative)
        out = j.dir / "images" / f"canh-{i + 1:02}.png"
        t0 = time.time()
        _, hit, cost = images.generate(provider, prompt, out, seed + i, reference,
                                       label=f"Cảnh {i + 1}: {s.get('section', '')}")
        j.cost += cost
        image_paths.append(out)
        with j.lock:
            j.scenes[i]["image"] = j.url(out)
        j.log(f"Ảnh cảnh {i + 1}" + (" (lấy từ cache)" if hit else f" ({time.time() - t0:.0f}s)"))
    j.step("images", status="done", progress=1, detail=f"{n} ảnh" + (f" · ~${j.cost:.3f}" if j.cost else ""))

    # 4. Dựng
    j.step("render", status="running")
    music = None
    if p.get("music"):
        mp = config.MUSIC / Path(p["music"]).name
        music = mp if mp.exists() else None
    name = f"{p['slug']}-{_slug(p.get('script_source', ''))}-{j.id[-4:]}.mp4"
    out_video = j.dir / name
    t0 = time.time()

    def prog(f, total_frames):
        el = time.time() - t0
        eta = el / f * (total_frames - f) if f else 0
        j.step("render", progress=f / total_frames, detail=f"Khung {f}/{total_frames} · còn ~{eta:.0f}s")

    info = render.render(scenes, image_paths, audio_paths, out_video, music=music,
                         music_volume=float(p.get("music_volume", 0.12)), effects=p.get("effects", True),
                         show_titles=p.get("titles", True), progress=prog, cancelled=lambda: j.cancel_flag)
    j.log(f"Dựng xong {info['duration']:.1f}s video trong {time.time() - t0:.0f}s")
    j.step("render", status="done", progress=1, detail=f"{info['duration']:.0f}s video")

    # 5. Mô tả
    j.step("finish", status="running")
    yt = script.get("youtube") or {}
    desc = [script.get("title", ""), "", yt.get("description", ""), "",
            "Hình minh họa tạo bằng AI. Nội dung có phần truyền thuyết, đã ghi chú rõ trong video.",
            "", "Tags: " + ", ".join(yt.get("tags", []))]
    (j.dir / "mo-ta-youtube.txt").write_text("\n".join(desc), encoding="utf-8")
    with j.lock:
        j.result.update(video=j.url(out_video), srt=j.url(j.dir / "phu-de.srt"),
                        description=j.url(j.dir / "mo-ta-youtube.txt"), duration=info["duration"],
                        folder=str(j.dir))
    j.step("finish", status="done", progress=1, detail=str(out_video.name))
