"""Baseline: sinh audio cùng bộ câu bằng VieNeu-TTS (hệ TTS tiếng Việt khác) để so sánh.

VieNeu cần môi trường riêng (khác phiên bản thư viện với OmniVoice). Cài bằng setup_vieneu.bat,
sau đó chạy run_vieneu.bat (hoặc: .venv-vieneu\\Scripts\\python eval\\baseline_vieneu.py).
Mặc định chạy bằng CPU (ONNX, không đụng GPU); thêm --gpu nếu đã cài bản CUDA.

Kết quả:
    eval/audio/vieneu_raw/<id>.wav   (đưa văn bản gốc, để VieNeu tự xử lý)
    eval/audio/vieneu_norm/<id>.wav  (đưa văn bản đã qua module chuẩn hoá của nhóm)
    eval/results/synth_vieneu.csv
"""
import argparse
import csv
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from text_norm_vi import normalize_vi  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sentences", default=str(HERE / "tts_sentences.tsv"))
    ap.add_argument("--voice", default=None, help="mã giọng (vd \"Ngọc Huyền\"); bỏ trống = giọng nữ miền Bắc đầu tiên")
    ap.add_argument("--gpu", action="store_true")
    ap.add_argument("--modes", default="raw,norm")
    args = ap.parse_args()

    from vieneu import Vieneu
    tts = Vieneu() if args.gpu else Vieneu(backend="onnx")
    voices = list(tts.list_preset_voices())          # [(nhãn hiển thị, mã giọng), ...]
    for label, vid in voices:
        print(f"  {vid:<16} {label}")
    if args.voice:
        match = [v for v in voices if args.voice in (v[1], v[0]) or v[0].strip("⭐ ").startswith(args.voice)]
        if not match:
            sys.exit(f"Không thấy giọng '{args.voice}'. Chọn một mã trong danh sách trên.")
        label, voice = match[0]
    else:   # mặc định: giọng nữ miền Bắc cho giống giọng nữ dùng với OmniVoice
        pick = ([v for v in voices if "Nữ" in v[0] and "Bắc" in v[0]] or [v for v in voices if "Nữ" in v[0]] or voices)
        label, voice = pick[0]
    print("Dùng giọng:", label, "| mã:", voice)
    sr = int(getattr(tts, "sample_rate", 0) or getattr(tts, "sr", 0) or 48000)
    print("Tần số lấy mẫu:", sr)

    rows = list(csv.DictReader(open(args.sentences, encoding="utf-8"), delimiter="\t"))
    tts.infer("Khởi động mô hình.", voice=voice)
    log = []
    for mode in args.modes.split(","):
        out_dir = HERE / "audio" / f"vieneu_{mode}"
        out_dir.mkdir(parents=True, exist_ok=True)
        for i, r in enumerate(rows, 1):
            text = normalize_vi(r["dau_vao"]) if mode == "norm" else r["dau_vao"]
            t0 = time.perf_counter()
            audio = np.asarray(tts.infer(text, voice=voice), dtype=np.float32).reshape(-1)
            proc = time.perf_counter() - t0
            sf.write(str(out_dir / f"{r['id']}.wav"), audio, sr)
            dur = audio.size / sr
            log.append({"he_thong": f"vieneu_{mode}", "id": r["id"], "loai": r["loai"],
                        "so_ky_tu": len(r["dau_vao"]), "giay_xu_ly": round(proc, 3),
                        "giay_am_thanh": round(dur, 3), "rtf": round(proc / dur, 3) if dur else None,
                        "van_ban_dua_vao_mo_hinh": text})
            print(f"[{mode} {i}/{len(rows)}] {r['id']} RTF={log[-1]['rtf']}")
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    with (res / "synth_vieneu.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(log[0]))
        w.writeheader()
        w.writerows(log)
    print(f"Xong. Giọng dùng: {label} | thiết bị: {'GPU' if args.gpu else 'CPU (ONNX)'}")


if __name__ == "__main__":
    main()