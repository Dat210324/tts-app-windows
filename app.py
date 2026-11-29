"""Máy chủ web: giao diện + API sinh giọng nói. Chạy bằng run.bat."""
import asyncio
import csv
import io
import os
import threading
import webbrowser
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from text_norm_vi import normalize_vi
from tts_engine import GENDERS, LANGS, TTSEngine, to_mp3

MAX_CHARS = 5000
BASE = Path(__file__).resolve().parent
LOG = BASE / "logs" / "requests.csv"

engine = TTSEngine()
gpu_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(_app):
    if os.getenv("OPEN_BROWSER") == "1":
        threading.Timer(1.5, lambda: webbrowser.open("http://localhost:8000")).start()
    yield

app = FastAPI(title="TTS OmniVoice (Windows)", lifespan=lifespan)


class TTSRequest(BaseModel):
    text: str
    language: str              # vi | en | zh
    gender: str                # male | female
    rate: int = 0              # -50..50 (%)
    normalize: bool = True     # bật/tắt chuẩn hoá tiếng Việt (để so sánh baseline)


class NormRequest(BaseModel):
    text: str


def _log(info: dict, req: TTSRequest):
    LOG.parent.mkdir(exist_ok=True)
    new = not LOG.exists()
    with LOG.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["thoi_gian", "ngon_ngu", "giong", "chuan_hoa", "so_ky_tu", "so_doan",
                        "giay_xu_ly", "giay_am_thanh", "rtf", "thiet_bi"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), req.language, req.gender,
                    int(info["normalize"]), info["chars"], info["chunks"], info["proc_seconds"],
                    info["audio_seconds"], info["rtf"], info["device"]])


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


@app.post("/api/normalize")
def api_normalize(req: NormRequest):
    """Trả văn bản sau chuẩn hoá và bảng token đã phân loại (để xem trên giao diện)."""
    text, tokens = normalize_vi(req.text[:MAX_CHARS], return_tokens=True)
    return {"text": text, "tokens": [{"loai": t.kind, "goc": t.text, "doc": t.spoken} for t in tokens]}


@app.post("/api/tts")
async def tts(req: TTSRequest):
    text = req.text.strip()
    if not text:
        raise HTTPException(400, "Văn bản đang trống.")
    if len(text) > MAX_CHARS:
        raise HTTPException(400, f"Văn bản dài quá {MAX_CHARS} ký tự.")
    if req.language not in LANGS or req.gender not in GENDERS:
        raise HTTPException(400, "Ngôn ngữ hoặc giọng đọc không hợp lệ.")

    speed = 1.0 + max(-50, min(50, req.rate)) / 100
    async with gpu_lock:
        try:
            audio, info = await run_in_threadpool(engine.synthesize, text, req.language,
                                                  req.gender, speed, req.normalize)
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                raise HTTPException(507, "GPU hết bộ nhớ: thử văn bản ngắn hơn hoặc chạy với OMNI_FP16=1.")
            raise
    if audio.size == 0:
        raise HTTPException(500, "Không sinh được âm thanh.")

    _log(info, req)
    mp3 = await run_in_threadpool(to_mp3, audio)
    filename = f"giong-doc-{req.language}-{req.gender}.mp3"
    return StreamingResponse(io.BytesIO(mp3), media_type="audio/mpeg", headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "X-Processing-Seconds": str(info["proc_seconds"]),
        "X-Audio-Seconds": str(info["audio_seconds"]),
        "X-RTF": str(info["rtf"]),
    })
