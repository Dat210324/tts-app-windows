"""Tạo 2 bộ câu dùng cho đánh giá giọng nói, lấy từ bộ test chuẩn hoá (có sẵn đáp án dạng đọc):
  - tts_sentences.tsv : 42 câu (3 câu mỗi loại token) để đo độ dễ hiểu CER/WER
  - mos_sentences.tsv : 20 câu trong số đó để chấm MOS
"""
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader((HERE / "norm_testset.tsv").open(encoding="utf-8"), delimiter="\t"))
by = defaultdict(list)
for r in rows:
    by[r["loai"]].append(r)
picked = [r for loai in by for r in by[loai][:3]]
mos = [r for loai in by for r in by[loai][:2]][:20]

for name, data in (("tts_sentences.tsv", picked), ("mos_sentences.tsv", mos)):
    with (HERE / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["id", "loai", "dau_vao", "dap_an"])
        for r in data:
            w.writerow([r["id"], r["loai"], r["dau_vao"], r["dap_an"]])
    print(name, len(data), "câu")
