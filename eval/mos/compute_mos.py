"""Tính MOS ± khoảng tin cậy 95% cho từng hệ thống từ các phiếu trong eval/mos/ratings/*.csv.

    python eval/mos/compute_mos.py
Kết quả: eval/results/mos_table.md, mos_detail.csv
CI 95% = t(0.975, n-1) · s / sqrt(n), tính trên tất cả điểm (người chấm × câu) của hệ thống.
"""
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "results"
LABELS = {"omnivoice_norm": "OmniVoice + chuẩn hoá (hệ thống)", "omnivoice_raw": "OmniVoice, không chuẩn hoá",
          "vieneu_raw": "VieNeu-TTS, văn bản gốc", "vieneu_norm": "VieNeu-TTS + chuẩn hoá của nhóm"}
# t(0.975, df) cho df nhỏ; df >= 30 dùng ~1.96–2.04
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
        10: 2.228, 12: 2.179, 15: 2.131, 20: 2.086, 25: 2.060, 30: 2.042, 60: 2.000, 120: 1.980}


def t975(df):
    if df <= 0:
        return float("nan")
    keys = sorted(T975)
    for k in keys:
        if df <= k:
            return T975[k]
    return 1.96


def main():
    key = {r["ma"]: r for r in csv.DictReader((HERE / "key.csv").open(encoding="utf-8-sig"))}
    files = sorted((HERE / "ratings").glob("*.csv"))
    if not files:
        raise SystemExit("Chưa có phiếu nào trong eval/mos/ratings/")
    by_sys, by_rater_sys, detail = defaultdict(list), defaultdict(lambda: defaultdict(list)), []
    raters = set()
    for f in files:
        for r in csv.DictReader(f.open(encoding="utf-8-sig")):
            if not r.get("diem") or r["ma"] not in key:
                continue
            s = key[r["ma"]]["he_thong"]
            v = int(r["diem"])
            by_sys[s].append(v)
            by_rater_sys[r["nguoi_cham"]][s].append(v)
            raters.add(r["nguoi_cham"])
            detail.append({"nguoi_cham": r["nguoi_cham"], "ma": r["ma"], "he_thong": s,
                           "id_cau": key[r["ma"]]["id_cau"], "diem": v})
    RES.mkdir(exist_ok=True)
    with (RES / "mos_detail.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(detail[0]))
        w.writeheader()
        w.writerows(detail)
    lines = [f"{len(raters)} người chấm · {len(files)} phiếu", "",
             "| Hệ thống | Số điểm | MOS | CI 95% | Độ lệch chuẩn |", "|---|---|---|---|---|"]
    for s in sorted(by_sys, key=lambda k: -statistics.mean(by_sys[k])):
        v = by_sys[s]
        m = statistics.mean(v)
        sd = statistics.stdev(v) if len(v) > 1 else 0.0
        ci = t975(len(v) - 1) * sd / math.sqrt(len(v)) if len(v) > 1 else float("nan")
        lines.append(f"| {LABELS.get(s, s)} | {len(v)} | {m:.2f} | ± {ci:.2f} | {sd:.2f} |")
    lines += ["", "MOS theo từng người chấm (kiểm tra người chấm bất thường):", "",
              "| Người chấm | " + " | ".join(LABELS.get(s, s) for s in sorted(by_sys)) + " |",
              "|---|" + "---|" * len(by_sys)]
    for rt in sorted(by_rater_sys):
        cells = [f"{statistics.mean(by_rater_sys[rt][s]):.2f}" if by_rater_sys[rt][s] else "–" for s in sorted(by_sys)]
        lines.append(f"| {rt} | " + " | ".join(cells) + " |")
    table = "\n".join(lines)
    (RES / "mos_table.md").write_text(table + "\n", encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()
