"""Chạy 1 lần: mã hoá audio mẫu trong refs\\ thành giọng trong voices\\.
Tên file: refs\\<lang>_<gender>.wav  (vi|en|zh, male|female), tuỳ chọn kèm .txt lời thoại.
"""
from pathlib import Path
from omnivoice import OmniVoice
from device import describe, pick_device

BASE = Path(__file__).parent
REFS, VOICES = BASE / "refs", BASE / "voices"
VOICES.mkdir(exist_ok=True)

wavs = sorted(REFS.glob("*_*.wav"))
if not wavs:
    print("Không tìm thấy file .wav nào trong refs\\ (vd: vi_female.wav, vi_male.wav).")
    raise SystemExit(1)

device, dtype = pick_device()
print(f"OmniVoice chạy trên: {describe(device, dtype)}")
model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device, dtype=dtype)

for wav in wavs:
    txt = wav.with_suffix(".txt")
    kwargs = {"ref_audio": str(wav)}
    if txt.exists():
        kwargs["ref_text"] = txt.read_text(encoding="utf-8").strip()
    model.create_voice_clone_prompt(**kwargs).save(str(VOICES / f"{wav.stem}.pt"))
    print(f"Đã tạo voices\\{wav.stem}.pt")
