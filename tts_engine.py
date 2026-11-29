"""Lõi sinh giọng nói dùng chung cho giao diện web (app.py) và các script đánh giá (eval/).

    from tts_engine import TTSEngine
    eng = TTSEngine()                       # nạp OmniVoice + giọng mẫu trong voices/
    audio, info = eng.synthesize("Xin chào", "vi", "female", normalize=True)
    info -> {"normalized_text", "chunks", "proc_seconds", "audio_seconds", "rtf", ...}

Biến môi trường:
    TTS_FAKE=1        sinh âm thanh giả (không cần GPU) để kiểm thử pipeline
    OMNI_NUM_STEP=16  số bước sinh của OmniVoice (mặc định của mô hình nếu không đặt)
    OMNI_FP16 / OMNI_FP32 / OMNI_TN   như trước
"""
from __future__ import annotations

import importlib.util
import io
import os
import re
import time
from pathlib import Path

import numpy as np

from text_norm_vi import normalize_vi

SAMPLE_RATE = 24000
CHUNK_CHARS = 250
LANGS, GENDERS = ("vi", "en", "zh"), ("male", "female")
BASE = Path(__file__).resolve().parent


def split_text(text: str, chunk_chars: int = CHUNK_CHARS) -> list[str]:
    """Tách theo dấu câu (có khoảng trắng phía sau) rồi gộp thành đoạn <= chunk_chars ký tự."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?;])\s+|(?<=[。！？；])|\n+", text) if s and s.strip()]
    chunks, cur = [], ""
    for s in sentences:
        if cur and len(cur) + len(s) > chunk_chars:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


class TTSEngine:
    def __init__(self, voices_dir: Path | None = None, fake: bool | None = None):
        self.fake = os.getenv("TTS_FAKE") == "1" if fake is None else fake
        self.voices = {}
        self.device_desc = "giả lập (TTS_FAKE=1)"
        self.use_tn = False
        self.num_step = int(os.environ["OMNI_NUM_STEP"]) if os.getenv("OMNI_NUM_STEP") else None
        if self.fake:
            return
        from omnivoice import OmniVoice, VoiceClonePrompt   # nạp muộn để script giả lập không cần GPU
        from device import describe, pick_device
        device, dtype = pick_device()
        self.device_desc = describe(device, dtype)
        print(f"Đang nạp OmniVoice trên: {self.device_desc}")
        self.model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device, dtype=dtype)
        vdir = voices_dir or BASE / "voices"
        self.voices = {p.stem: VoiceClonePrompt.load(str(p)) for p in vdir.glob("*.pt")}
        print(f"Giọng đã nạp: {sorted(self.voices) or 'chưa có (dùng Voice Design nam/nữ)'}")
        tn_env = os.getenv("OMNI_TN")
        self.use_tn = (tn_env == "1") if tn_env is not None else importlib.util.find_spec("pynini") is not None

    def _generate(self, chunk: str, language: str, gender: str, speed: float) -> np.ndarray:
        if self.fake:   # 0,06 s âm thanh / ký tự, sóng sin nhỏ
            n = int(SAMPLE_RATE * 0.06 * len(chunk))
            return (0.1 * np.sin(np.arange(n) * 2 * np.pi * 220 / SAMPLE_RATE)).astype(np.float32)
        kwargs = {"speed": speed, "normalize_text": self.use_tn and language in ("en", "zh")}
        if self.num_step:
            kwargs["num_step"] = self.num_step
        prompt = self.voices.get(f"{language}_{gender}")
        if prompt is not None:
            kwargs["voice_clone_prompt"] = prompt
        else:
            kwargs["instruct"] = gender
        out = self.model.generate(text=chunk, **kwargs)[0]
        return np.asarray(out, dtype=np.float32).reshape(-1)

    def synthesize(self, text: str, language: str = "vi", gender: str = "female",
                   speed: float = 1.0, normalize: bool = True):
        t0 = time.perf_counter()
        norm = normalize_vi(text) if (language == "vi" and normalize) else text
        chunks = split_text(norm)
        pause = np.zeros(int(0.25 * SAMPLE_RATE), dtype=np.float32)
        parts = []
        for ch in chunks:
            parts.append(self._generate(ch, language, gender, speed))
            parts.append(pause)
        audio = np.concatenate(parts[:-1]) if parts else np.zeros(0, dtype=np.float32)
        if not self.fake:
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.synchronize()
            except Exception:
                pass
        proc = time.perf_counter() - t0
        dur = audio.size / SAMPLE_RATE
        info = {"normalized_text": norm, "chunks": len(chunks), "chars": len(text),
                "proc_seconds": round(proc, 3), "audio_seconds": round(dur, 3),
                "rtf": round(proc / dur, 3) if dur else None, "device": self.device_desc,
                "voice": "nhan_ban" if f"{language}_{gender}" in self.voices else "thiet_ke",
                "normalize": bool(normalize and language == "vi")}
        return audio, info


def to_mp3(audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> bytes:
    import lameenc
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    enc = lameenc.Encoder()
    enc.set_bit_rate(128)
    enc.set_in_sample_rate(sample_rate)
    enc.set_channels(1)
    enc.set_quality(2)
    return enc.encode(pcm.tobytes()) + enc.flush()


def save_wav(path, audio: np.ndarray, sample_rate: int = SAMPLE_RATE):
    import soundfile as sf
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), audio, sample_rate)
