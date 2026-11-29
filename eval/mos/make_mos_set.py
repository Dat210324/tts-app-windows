"""Tạo bộ chấm MOS ẩn danh từ audio đã sinh trong eval/audio/.

    python eval/mos/make_mos_set.py                       # tự lấy mọi hệ thống có đủ audio
    python eval/mos/make_mos_set.py --systems omnivoice_norm,omnivoice_raw,vieneu_raw

Tạo ra:
    eval/mos/mos_cham_diem.html  -> gửi file này cho người chấm (mở bằng Chrome/Edge, không cần mạng)
    eval/mos/key.csv             -> bảng mã mẫu -> hệ thống. GIỮ KÍN, không gửi người chấm.
Người chấm nghe từng mẫu (thứ tự xáo trộn riêng cho từng người), cho điểm 1–5, bấm "Tải kết quả"
và gửi lại file mos_<tên>.csv. Đặt các file đó vào eval/mos/ratings/ rồi chạy compute_mos.py.
"""
import argparse
import base64
import csv
import io
import json
import random
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent


def to_mp3_b64(wav_path):
    audio, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    try:
        import lameenc
        enc = lameenc.Encoder()
        enc.set_bit_rate(96)
        enc.set_in_sample_rate(sr)
        enc.set_channels(1)
        enc.set_quality(2)
        pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
        return "audio/mpeg", base64.b64encode(enc.encode(pcm) + enc.flush()).decode()
    except ImportError:
        buf = io.BytesIO()
        sf.write(buf, audio, sr, format="WAV", subtype="PCM_16")
        return "audio/wav", base64.b64encode(buf.getvalue()).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", default="")
    ap.add_argument("--sentences", default=str(EVAL / "mos_sentences.tsv"))
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.sentences, encoding="utf-8"), delimiter="\t"))
    ids = [r["id"] for r in rows]
    text = {r["id"]: r["dau_vao"] for r in rows}
    audio_root = EVAL / "audio"
    complete = [p.name for p in audio_root.iterdir() if p.is_dir() and all((p / f"{i}.wav").exists() for i in ids)]
    default = [s for s in ("omnivoice_norm", "omnivoice_raw", "vieneu_raw") if s in complete]
    systems = [s for s in args.systems.split(",") if s] or default or sorted(complete)
    if not systems:
        sys.exit("Không có hệ thống nào đủ audio cho bộ câu MOS. Hãy chạy synth_omnivoice.py trước.")
    print("Hệ thống:", systems)

    rng = random.Random(args.seed)
    codes = rng.sample(range(1000, 10000), len(ids) * len(systems))
    samples, key = [], []
    for (sid, sname), code in zip([(i, s) for i in ids for s in systems], codes):
        mime, b64 = to_mp3_b64(audio_root / sname / f"{sid}.wav")
        samples.append({"ma": f"M{code}", "cau": text[sid], "mime": mime, "b64": b64})
        key.append({"ma": f"M{code}", "he_thong": sname, "id_cau": sid})
    with (HERE / "key.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ma", "he_thong", "id_cau"])
        w.writeheader()
        w.writerows(key)
    html = (HERE / "mos_template.html").read_text(encoding="utf-8")
    html = html.replace("/*__SAMPLES__*/[]", json.dumps(samples, ensure_ascii=False))
    out = HERE / "mos_cham_diem.html"
    out.write_text(html, encoding="utf-8")
    (HERE / "ratings").mkdir(exist_ok=True)
    print(f"{len(samples)} mẫu ({len(ids)} câu × {len(systems)} hệ thống) -> {out} "
          f"({out.stat().st_size / 1e6:.1f} MB)")
    print("Giữ kín key.csv. Kết quả người chấm đặt vào", HERE / "ratings")


if __name__ == "__main__":
    main()
