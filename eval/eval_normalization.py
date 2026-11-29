"""Đánh giá module chuẩn hoá văn bản trên bộ test có đáp án (norm_testset.tsv).

So sánh 3 cấu hình:
  - khong_chuan_hoa : giữ nguyên văn bản (baseline)
  - v1_bang_tra     : bản cũ (bảng viết tắt + đọc số bằng regex nối tiếp)
  - v2_pipeline     : bản mới (tách token -> phân loại -> đọc, có giải nhập nhằng)

Chỉ số:
  - Độ chính xác câu (Acc): % câu đầu ra trùng khớp đáp án (không tính hoa/thường, dấu câu)
  - CER: tỉ lệ lỗi ký tự so với đáp án

Chạy:  python eval/eval_normalization.py
Kết quả: eval/results/normalization_*.csv và in bảng Markdown để dán vào báo cáo.
"""
import csv
import importlib.util
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from metrics import canon, cer, corpus_rate  # noqa: E402

LABELS = {
    "so": "Số nguyên", "ngay_thang": "Ngày tháng", "gio": "Giờ", "phan_tram": "Phần trăm",
    "thap_phan": "Số thập phân", "don_vi": "Đơn vị đo", "tien_te": "Tiền tệ",
    "so_dien_thoai": "Số điện thoại", "khoang_so": "Khoảng số / tỉ số", "la_ma_thu_tu": "La Mã / thứ tự",
    "phan_so": "Phân số", "viet_tat": "Viết tắt", "viet_tat_nhap_nhang": "Viết tắt nhập nhằng",
    "tong_hop": "Câu tổng hợp",
}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default=str(HERE / "norm_testset.tsv"),
                    help="vd eval/norm_testset_heldout.tsv (bộ câu độc lập do người khác viết)")
    args = ap.parse_args()
    tag = "" if Path(args.testset).name == "norm_testset.tsv" else "_" + Path(args.testset).stem.replace("norm_testset_", "")
    rows = [r for r in csv.DictReader(open(args.testset, encoding="utf-8"), delimiter="\t") if r.get("dap_an", "").strip()]
    if not rows:
        sys.exit("Bộ test chưa có câu nào có đáp án (cột dap_an).")
    v1 = load_module("norm_v1", HERE / "baselines" / "text_norm_vi_v1.py")
    v2 = load_module("norm_v2", ROOT / "text_norm_vi.py")
    systems = {
        "khong_chuan_hoa": lambda s: s,
        "v1_bang_tra": v1.normalize_vi,
        "v2_pipeline": v2.normalize_vi,
    }
    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)

    detail = []
    stats = {s: defaultdict(lambda: [0, 0, []]) for s in systems}   # loai -> [đúng, tổng, cặp]
    for r in rows:
        for sname, fn in systems.items():
            hyp = fn(r["dau_vao"])
            ok = canon(hyp) == canon(r["dap_an"])
            for key in (r["loai"], "TONG"):
                st = stats[sname][key]
                st[0] += ok
                st[1] += 1
                st[2].append((r["dap_an"], hyp))
            detail.append({"id": r["id"], "loai": r["loai"], "he_thong": sname, "dung": int(ok),
                           "cer": round(cer(r["dap_an"], hyp), 4), "dau_vao": r["dau_vao"],
                           "dap_an": r["dap_an"], "dau_ra": hyp})

    with (out_dir / f"normalization_detail{tag}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(detail[0]))
        w.writeheader()
        w.writerows(detail)

    order = list(LABELS) + ["TONG"]
    lines = ["| Loại token | Số câu | Không chuẩn hoá | Bản v1 (bảng tra) | Bản v2 (pipeline) | CER v2 |",
             "|---|---|---|---|---|---|"]
    summary = []
    for loai in order:
        if loai not in stats["v2_pipeline"]:
            continue
        cells = []
        for s in systems:
            ok, tot, _ = stats[s][loai]
            cells.append(f"{100 * ok / tot:.1f}%")
        ok, tot, pairs = stats["v2_pipeline"][loai]
        c = corpus_rate(pairs)
        name = "**Tổng**" if loai == "TONG" else LABELS[loai]
        lines.append(f"| {name} | {tot} | " + " | ".join(cells) + f" | {100 * c:.1f}% |")
        summary.append({"loai": loai, "so_cau": tot,
                        **{f"acc_{s}": round(100 * stats[s][loai][0] / tot, 1) for s in systems},
                        **{f"cer_{s}": round(100 * corpus_rate(stats[s][loai][2]), 2) for s in systems}})
    with (out_dir / f"normalization_summary{tag}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    table = "\n".join(lines)
    (out_dir / f"normalization_table{tag}.md").write_text(table + "\n", encoding="utf-8")
    print(table)

    errors = [d for d in detail if d["he_thong"] == "v2_pipeline" and not d["dung"]]
    with (out_dir / f"normalization_errors_v2{tag}.txt").open("w", encoding="utf-8") as f:
        for d in errors:
            f.write(f"[{d['id']}] {LABELS[d['loai']]}\n  vào : {d['dau_vao']}\n"
                    f"  đúng: {d['dap_an']}\n  ra  : {d['dau_ra']}\n\n")
    print(f"\n{len(errors)} câu sai của v2 -> {out_dir / f'normalization_errors_v2{tag}.txt'}")


if __name__ == "__main__":
    main()
