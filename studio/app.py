#!/usr/bin/env python3
"""Sinh Vật Studio: web app tạo video sinh vật huyền bí.

Chạy:  ./run.sh   rồi mở http://127.0.0.1:7860
"""
import asyncio
import json
import shutil

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from pipeline import config, images, library, llm, tts
from pipeline.jobs import Manager

app = FastAPI(title="Sinh Vật Studio")
manager = Manager()


@app.get("/")
def index():
    return FileResponse(config.STUDIO / "static" / "index.html")


@app.get("/api/status")
def status():
    return {
        "openrouter_key": bool(config.OPENROUTER_KEY),
        "script_model": config.SCRIPT_MODEL,
        "image_model": config.IMAGE_MODEL,
        "vieneu": tts.server_ok(config.VIENEU_URL, "/v1/voices"),
        "vieneu_url": config.VIENEU_URL,
        "kokoro": tts.server_ok(config.KOKORO_URL, "/v1/models"),
        "kokoro_url": config.KOKORO_URL,
        "ffmpeg": bool(shutil.which(config.FFMPEG)),
        "images": images.available(),
    }


@app.get("/api/creatures")
def creatures():
    return library.creatures()


@app.get("/api/script")
def get_script(channel: str, slug: str, kind: str = "full"):
    try:
        return library.load_script(channel, slug, kind)
    except ValueError as e:
        raise HTTPException(404, str(e))


class AIScriptReq(BaseModel):
    channel: str
    slug: str
    kind: str = "full"
    lang: str = "vi"
    note: str = ""


@app.post("/api/script/ai")
def ai_script(req: AIScriptReq):
    try:
        sb = library.storyboard(req.channel, req.slug) or {}
        return llm.write_script(library.profile(req.channel, req.slug), req.channel, req.kind, req.lang,
                                req.note, sb.get("creature_design", ""))
    except (ValueError, llm.LLMError) as e:
        raise HTTPException(400, str(e))


@app.get("/api/voices")
def voices():
    return tts.list_voices()


@app.post("/api/voices/clone")
async def clone_voice(name: str = Form(...), file: UploadFile = File(...)):
    try:
        return {"id": tts.save_clone(name, await file.read(), file.filename)}
    except tts.TTSError as e:
        raise HTTPException(400, str(e))


class PreviewReq(BaseModel):
    engine: str
    voice: str
    text: str = ""
    speed: float = 1.0


@app.post("/api/tts/preview")
def tts_preview(req: PreviewReq):
    import hashlib
    lang = tts.engine_lang(req.engine, req.voice)
    text = (req.text or ("Chào mừng các bạn đến với thế giới sinh vật huyền bí. Hôm nay, chúng ta sẽ đi tìm sự thật."
                         if lang == "vi" else "Welcome to the world of mysterious creatures. Today, we hunt for the truth."))[:400]
    key = hashlib.sha1(json.dumps([req.engine, req.voice, text, req.speed]).encode()).hexdigest()[:16]
    out = config.CACHE / "preview" / f"{key}.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        try:
            tts.synth(req.engine, req.voice, text, out, req.speed)
        except tts.TTSError as e:
            raise HTTPException(400, str(e))
    return FileResponse(out, media_type="audio/wav")


@app.get("/api/options")
def options():
    return {
        "styles": images.styles(),
        "providers": [{"id": k, "name": v} for k, v in images.PROVIDERS.items()],
        "music": sorted(p.name for p in config.MUSIC.iterdir()
                        if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg", ".flac")),
    }


class JobReq(BaseModel):
    channel: str
    slug: str
    script_source: str = "full"          # full | reel | ai
    ai_kind: str = "full"
    ai_note: str = ""
    script_override: dict | None = None
    tts_engine: str = "vieneu"
    voice: str = "Hải Đăng"
    speed: float = 1.0
    image_provider: str = "openrouter"
    style: str = "storybook"
    consistent: bool = True
    effects: bool = True
    titles: bool = True
    music: str = ""
    music_volume: float = 0.12
    seed: int = 0


@app.post("/api/jobs")
def create_job(req: JobReq):
    try:
        library.profile(req.channel, req.slug)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"id": manager.submit(req.model_dump()).id}


@app.get("/api/jobs")
def list_jobs():
    return manager.list()


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    j = manager.jobs.get(jid)
    if not j:
        raise HTTPException(404, "Không có job này")
    return j.snapshot()


@app.post("/api/jobs/{jid}/cancel")
def cancel_job(jid: str):
    manager.cancel(jid)
    return {"ok": True}


@app.get("/api/jobs/{jid}/events")
async def job_events(jid: str):
    j = manager.jobs.get(jid)
    if not j:
        raise HTTPException(404, "Không có job này")

    async def gen():
        last, idle = -1, 0
        while True:
            if j.version != last:
                last, idle = j.version, 0
                yield f"data: {json.dumps(j.snapshot(), ensure_ascii=False)}\n\n"
                if j.status in ("done", "error", "cancelled"):
                    break
            else:
                idle += 1
                if idle % 25 == 0:
                    yield ": ping\n\n"
            await asyncio.sleep(0.4)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


app.mount("/output", StaticFiles(directory=config.OUTPUT), name="output")
app.mount("/static", StaticFiles(directory=config.STUDIO / "static"), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=config.env("HOST", "127.0.0.1"), port=int(config.env("PORT", "7860")))
