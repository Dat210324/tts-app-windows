"""Đo tốc độ: thời gian xử lý và RTF theo độ dài văn bản (đo tự động, không bấm giờ tay).

    python eval/eval_speed.py                 # 3 lần mỗi độ dài, có 1 lần chạy nháp
    python eval/eval_speed.py --repeats 5
RTF = thời gian xử lý / độ dài âm thanh (RTF < 1: sinh nhanh hơn thời gian nghe).
Kết quả: eval/results/speed.csv, speed_table.md, speed_chart.png
"""
import argparse
import csv
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tts_engine import TTSEngine  # noqa: E402

BASE_VI = ("Hệ thống chuyển văn bản thành giọng nói giúp người khiếm thị tiếp cận thông tin dễ dàng hơn. "
           "Chỉ cần nhập nội dung, chọn giọng đọc phù hợp và bấm nút, máy tính sẽ đọc to văn bản bằng giọng "
           "nói tự nhiên. Công nghệ này còn hỗ trợ học sinh luyện nghe, giúp người lái xe nghe tin tức và "
           "giúp các nhà sáng tạo nội dung lồng tiếng cho video một cách nhanh chóng. ")
EN = ("Text-to-speech technology turns words into natural spoken audio. It helps people listen to articles "
      "while driving, supports learners practicing a new language, and makes digital content more accessible.")
ZH = "文本转语音技术可以把文字变成自然流畅的声音，帮助视力不好的人获取信息，也让学生在路上收听课文。"


def cut(text, n):
    s = (text * (n // len(text) + 2))[:n]
    return s.rsplit(" ", 1)[0] + "." if " " in s else s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--lengths", default="50,100,200,400,800")
    ap.add_argument("--gender", default="female")
    args = ap.parse_args()

    eng = TTSEngine()
    eng.synthesize("Khởi động mô hình.", "vi", args.gender)
    cases = [("vi", int(n), cut(BASE_VI, int(n))) for n in args.lengths.split(",")]
    cases += [("en", len(EN), EN), ("zh", len(ZH), ZH)]
    rows = []
    for lang, n, text in cases:
        procs, durs = [], []
        for k in range(args.repeats):
            _, info = eng.synthesize(text, lang, args.gender)
            procs.append(info["proc_seconds"])
            durs.append(info["audio_seconds"])
            print(f"{lang} {n} ký tự, lần {k + 1}: {info['proc_seconds']} s xử lý, "
                  f"{info['audio_seconds']} s âm thanh")
        p, d = statistics.mean(procs), statistics.mean(durs)
        rows.append({"ngon_ngu": lang, "so_ky_tu": len(text), "so_lan": args.repeats,
                     "xu_ly_tb_giay": round(p, 2), "xu_ly_do_lech_chuan": round(statistics.pstdev(procs), 2),
                     "am_thanh_tb_giay": round(d, 2), "rtf": round(p / d, 2) if d else None,
                     "thiet_bi": eng.device_desc, "num_step": eng.num_step or "mặc định"})
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    with (out / "speed.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    lines = [f"Thiết bị: {eng.device_desc} · num_step: {rows[0]['num_step']} · {args.repeats} lần/độ dài", "",
             "| Ngôn ngữ | Số ký tự | Thời gian xử lý (s) | Độ dài âm thanh (s) | RTF |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['ngon_ngu']} | {r['so_ky_tu']} | {r['xu_ly_tb_giay']} ± {r['xu_ly_do_lech_chuan']} | "
                     f"{r['am_thanh_tb_giay']} | {r['rtf']} |")
    (out / "speed_table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        vi = [r for r in rows if r["ngon_ngu"] == "vi"]
        fig, ax = plt.subplots(figsize=(6, 3.6), dpi=150)
        ax.errorbar([r["so_ky_tu"] for r in vi], [r["xu_ly_tb_giay"] for r in vi],
                    yerr=[r["xu_ly_do_lech_chuan"] for r in vi], marker="o", capsize=3, color="#1E5AA8")
        ax.set_xlabel("Số ký tự văn bản tiếng Việt")
        ax.set_ylabel("Thời gian xử lý (giây)")
        ax.set_title("Thời gian sinh giọng theo độ dài văn bản")
        ax.grid(alpha=.3)
        fig.tight_layout()
        fig.savefig(out / "speed_chart.png")
        print("Biểu đồ ->", out / "speed_chart.png")
    except ImportError:
        print("(Chưa cài matplotlib nên bỏ qua biểu đồ)")


if __name__ == "__main__":
    main()
