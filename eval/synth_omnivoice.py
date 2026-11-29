"""Sinh audio OmniVoice cho bộ câu đánh giá, ở 2 chế độ: có và không chuẩn hoá.

Chạy (trong môi trường .venv của app, sau prepare.bat):
    python eval/synth_omnivoice.py                       # giọng nữ, bộ tts_sentences.tsv
    python eval/synth_omnivoice.py --gender male
Kết quả:
    eval/audio/omnivoice_norm/<id>.wav, eval/audio/omnivoice_raw/<id>.wav
    eval/results/synth_omnivoice.csv  (thời gian xử lý, độ dài âm thanh, RTF từng câu)
"""
import argparse
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tts_engine import TTSEngine, save_wav  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sentences", default=str(HERE / "tts_sentences.tsv"))
    ap.add_argument("--gender", default="female", choices=["female", "male"])
    ap.add_argument("--modes", default="norm,raw", help="norm, raw hoặc cả hai")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.sentences, encoding="utf-8"), delimiter="\t"))
    eng = TTSEngine()
    eng.synthesize("Khởi động mô hình.", "vi", args.gender)        # chạy nháp, không tính giờ
    log = []
    for mode in args.modes.split(","):
        out_dir = HERE / "audio" / f"omnivoice_{mode}"
        for i, r in enumerate(rows, 1):
            audio, info = eng.synthesize(r["dau_vao"], "vi", args.gender, normalize=(mode == "norm"))
            save_wav(out_dir / f"{r['id']}.wav", audio)
            log.append({"he_thong": f"omnivoice_{mode}", "id": r["id"], "loai": r["loai"],
                        "so_ky_tu": len(r["dau_vao"]), "giay_xu_ly": info["proc_seconds"],
                        "giay_am_thanh": info["audio_seconds"], "rtf": info["rtf"],
                        "van_ban_dua_vao_mo_hinh": info["normalized_text"]})
            print(f"[{mode} {i}/{len(rows)}] {r['id']} RTF={info['rtf']}  {info['normalized_text'][:60]}")
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    with (res / "synth_omnivoice.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(log[0]))
        w.writeheader()
        w.writerows(log)
    print("Xong ->", HERE / "audio")


if __name__ == "__main__":
    main()
