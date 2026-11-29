"""Hàm đo dùng chung: chuẩn hoá chuỗi để so sánh, CER, WER (không cần thư viện ngoài)."""
import re
import unicodedata


def canon(s: str) -> str:
    """Đưa về dạng so sánh: chữ thường, bỏ dấu câu, gộp khoảng trắng."""
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def edit_distance(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def cer(ref: str, hyp: str) -> float:
    r, h = canon(ref), canon(hyp)
    return edit_distance(r, h) / max(1, len(r))


def wer(ref: str, hyp: str) -> float:
    r, h = canon(ref).split(), canon(hyp).split()
    return edit_distance(r, h) / max(1, len(r))


def corpus_rate(pairs, unit="char") -> float:
    """CER/WER gộp cả tập: tổng lỗi / tổng độ dài tham chiếu."""
    err = tot = 0
    for ref, hyp in pairs:
        r, h = canon(ref), canon(hyp)
        if unit == "word":
            r, h = r.split(), h.split()
        err += edit_distance(r, h)
        tot += max(1, len(r))
    return err / tot
