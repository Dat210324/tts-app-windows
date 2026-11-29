"""Đo độ dễ hiểu: đưa audio qua mô hình nhận dạng tiếng nói PhoWhisper rồi tính CER/WER
so với đáp án dạng đọc (cột dap_an). Chạy cho mọi thư mục con trong eval/audio/.

    python eval/eval_intelligibility.py                         # PhoWhisper-small
    python eval/eval_intelligibility.py --asr vinai/PhoWhisper-base   # nhẹ hơn nếu thiếu VRAM

Quy ước so sánh: cả đáp án và kết quả nhận dạng đều đưa về chữ thường, bỏ dấu câu; nếu ASR
viết số bằng chữ số (vd "5%"), kết quả ASR được đổi sang dạng đọc bằng cùng module chuẩn hoá
trước khi so (để không phạt ASR vì cách viết, chỉ phạt nội dung nghe sai).

Kết quả: eval/results/intelligibility_detail.csv, intelligibility_table.md
"""
import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from metrics import canon, corpus_rate  # noqa: E402
from text_norm_vi import normalize_vi  # noqa: E402

LABELS = {"omnivoice_norm": "OmniVoice + chuẩn hoá (hệ thống)", "omnivoice_raw": "OmniVoice, không chuẩn hoá",
          "vieneu_raw": "VieNeu-TTS, văn bản gốc", "vieneu_norm": "VieNeu-TTS + chuẩn hoá của nhóm"}


def load_asr(name):
    if name == "fake":   # chỉ để kiểm thử script: "nhận dạng" = văn bản đã đưa vào mô hình
        log = {}
        for p in (HERE / "results").glob("synth_*.csv"):
            for r in csv.DictReader(p.open(encoding="utf-8-sig")):
                log[(r["he_thong"], r["id"])] = r["van_ban_dua_vao_mo_hinh"]
        return lambda wav, sysname, sid: log.get((sysname, sid), "")
    import librosa
    import torch
    from transformers import pipeline
    dev = 0 if torch.cuda.is_available() else -1
    asr = pipeline("automatic-speech-recognition", model=name, device=dev)
    print(f"ASR: {name} trên {'GPU' if dev == 0 else 'CPU'}")

    def run(wav, sysname, sid):
        audio, _ = librosa.load(str(wav), sr=16000, mono=True)
        out = asr({"raw": audio.astype(np.float32), "sampling_rate": 16000}, chunk_length_s=30)
        return out["text"]
    return run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asr", default="vinai/PhoWhisper-small")
    ap.add_argument("--sentences", default=str(HERE / "tts_sentences.tsv"))
    ap.add_argument("--no-hyp-norm", action="store_true",
                    help="không đổi chữ số trong kết quả ASR sang chữ (so sánh khắt khe hơn)")
    args = ap.parse_args()

    refs = {r["id"]: r for r in csv.DictReader(open(args.sentences, encoding="utf-8"), delimiter="\t")}
    systems = sorted(p.name for p in (HERE / "audio").iterdir() if p.is_dir())
    if not systems:
        sys.exit("Chưa có audio trong eval/audio/. Chạy synth_omnivoice.py (và baseline_vieneu.py) trước.")
    asr = load_asr(args.asr)

    detail, pairs = [], defaultdict(lambda: defaultdict(list))
    for sname in systems:
        for sid, r in refs.items():
            wav = HERE / "audio" / sname / f"{sid}.wav"
            if not wav.exists():
                continue
            raw_hyp = asr(wav, sname, sid)
            hyp = raw_hyp if args.no_hyp_norm else normalize_vi(raw_hyp)
            for key in (r["loai"], "TONG"):
                pairs[sname][key].append((r["dap_an"], hyp))
            detail.append({"he_thong": sname, "id": sid, "loai": r["loai"], "dap_an": r["dap_an"],
                           "asr_goc": raw_hyp, "asr_chuan_hoa": hyp,
                           "dung_hoan_toan": int(canon(hyp) == canon(r["dap_an"]))})
            print(f"{sname} {sid}: {raw_hyp[:70]}")

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    with (out / "intelligibility_detail.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(detail[0]))
        w.writeheader()
        w.writerows(detail)

    lines = [f"ASR: {args.asr} · {len(refs)} câu · chuẩn hoá kết quả ASR: {'không' if args.no_hyp_norm else 'có'}", "",
             "| Hệ thống | Số câu | CER | WER |", "|---|---|---|---|"]
    for s in systems:
        p = pairs[s]["TONG"]
        lines.append(f"| {LABELS.get(s, s)} | {len(p)} | {100 * corpus_rate(p):.1f}% | "
                     f"{100 * corpus_rate(p, 'word'):.1f}% |")
    lines += ["", "CER theo loại token:", "",
              "| Loại | " + " | ".join(LABELS.get(s, s) for s in systems) + " |",
              "|---|" + "---|" * len(systems)]
    for loai in sorted({k for s in systems for k in pairs[s] if k != "TONG"}):
        cells = [f"{100 * corpus_rate(pairs[s][loai]):.1f}%" if pairs[s][loai] else "–" for s in systems]
        lines.append(f"| {loai} | " + " | ".join(cells) + " |")
    table = "\n".join(lines)
    (out / "intelligibility_table.md").write_text(table + "\n", encoding="utf-8")
    print("\n" + table)


if __name__ == "__main__":
    main()
