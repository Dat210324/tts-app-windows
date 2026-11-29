"""Chọn thiết bị + kiểu số thực phù hợp.

GTX 10xx (Pascal, compute capability 6.x) tính FP16 rất chậm nên mặc định dùng FP32.
RTX 20xx trở lên (>= 7.0) dùng FP16 cho nhanh và tiết kiệm VRAM.
Ghi đè: OMNI_FP16=1 (ép FP16, tiết kiệm VRAM nếu bị tràn) hoặc OMNI_FP32=1.
"""
import os
import torch


def pick_device():
    if torch.cuda.is_available():
        major, _ = torch.cuda.get_device_capability(0)
        dtype = torch.float16 if major >= 7 else torch.float32
        if os.getenv("OMNI_FP16") == "1":
            dtype = torch.float16
        if os.getenv("OMNI_FP32") == "1":
            dtype = torch.float32
        return "cuda:0", dtype
    return "cpu", torch.float32


def describe(device: str, dtype) -> str:
    if device.startswith("cuda"):
        p = torch.cuda.get_device_properties(0)
        return f"{p.name} ({p.total_memory / 1024**3:.1f} GB VRAM), {dtype}"
    return f"CPU, {dtype}"
