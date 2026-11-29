r"""Chuẩn hoá văn bản tiếng Việt cho TTS (Text Normalization).

Pipeline 3 bước:
  1. Tách token (tokenize): quét văn bản từ trái sang phải, tại mỗi vị trí thử lần lượt
     các luật theo thứ tự ưu tiên (RULES). Luật nào khớp trước thì lấy.
  2. Phân loại (classify): mỗi luật gắn một nhãn loại token (DATE, TIME, PERCENT, ...).
     Với từ viết tắt nhập nhằng (ĐT, CN, HS, KT, ...), chọn nghĩa theo ngữ cảnh: đếm các
     từ khoá xuất hiện trong cửa sổ ±6 từ quanh token.
  3. Đọc (verbalize): mỗi loại có hàm đọc riêng (đọc số, đọc ngày, đọc chữ số điện thoại...).

Sử dụng:
    from text_norm_vi import normalize_vi
    normalize_vi("Hạn nộp 30/4, tăng 5%")              -> chuỗi đã chuẩn hoá
    normalize_vi(text, return_tokens=True)            -> (chuỗi, danh sách Token)
    python text_norm_vi.py "câu cần thử"               -> in bảng token

Quy ước đọc: 105 = "một trăm lẻ năm"; 21 = "hai mươi mốt"; 24 = "hai mươi tư";
25 = "hai mươi lăm"; tháng 4 = "tháng tư"; số thập phân dùng "phẩy";
dấu chấm + đúng 3 chữ số là phân cách hàng nghìn (1.000 = "một nghìn").

Thêm từ viết tắt: bổ sung vào ABBREVIATIONS (nghĩa cố định) hoặc AMBIGUOUS (nhiều nghĩa).
Mẫu regex luôn viết dạng r"..." và dùng \b cho ranh giới từ.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass

# =====================================================================
# 1. ĐỌC SỐ
# =====================================================================
DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
SCALES = ["", "nghìn", "triệu", "tỷ"]


def _read_three(n: int, full: bool) -> str:
    """Đọc 0..999. full=True khi không phải nhóm đầu (cần 'không trăm', 'lẻ')."""
    h, t, u = n // 100, (n // 10) % 10, n % 10
    words = []
    if h or full:
        words += [DIGITS[h], "trăm"]
    if t == 0:
        if u and (h or full):
            words.append("lẻ")
        if u:
            words.append(DIGITS[u])
    else:
        words.append("mười" if t == 1 else f"{DIGITS[t]} mươi")
        if u == 1 and t > 1:
            words.append("mốt")
        elif u == 5:
            words.append("lăm")
        elif u == 4 and t > 1:
            words.append("tư")
        elif u:
            words.append(DIGITS[u])
    return " ".join(words)


def read_number(n: int) -> str:
    """Đọc số nguyên không âm. Từ 10^12 trở lên đọc từng chữ số."""
    if n == 0:
        return "không"
    if n >= 10**12:
        return read_digits(str(n))
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    parts = []
    for i in range(len(groups) - 1, -1, -1):
        if groups[i] == 0:
            continue
        parts.append(_read_three(groups[i], full=i != len(groups) - 1))
        if SCALES[i]:
            parts.append(SCALES[i])
    return " ".join(parts)


def read_digits(s: str) -> str:
    return " ".join(DIGITS[int(c)] for c in s if c.isdigit())


def _read_int_str(s: str) -> str:
    s = s.replace(".", "").replace(",", "")
    if len(s) > 1 and s.startswith("0"):
        return read_digits(s)          # 007, 05 -> đọc từng chữ số
    return read_number(int(s))


def _read_fraction_part(s: str) -> str:
    if s.startswith("0") or len(s) > 3:
        return read_digits(s)          # 0,05 -> không phẩy không năm
    return read_number(int(s))         # 3,14 -> ba phẩy mười bốn


_THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?$")
_THOUSANDS_COMMA = re.compile(r"\d{1,3}(?:,\d{3}){2,}$")


def read_numeric(s: str) -> str:
    """Đọc một chuỗi số bất kỳ: 15.500.000 | 1.250,5 | 0,3 | 3.5 | 2026 | 1,000,000."""
    if _THOUSANDS.match(s):
        if "," in s:
            i, f = s.split(",")
            return f"{_read_int_str(i)} phẩy {_read_fraction_part(f)}"
        return _read_int_str(s)
    if _THOUSANDS_COMMA.match(s):
        return _read_int_str(s)
    if "," in s:
        i, f = s.split(",", 1)
        return f"{_read_int_str(i)} phẩy {_read_fraction_part(f)}"
    if "." in s:
        i, f = s.split(".", 1)
        return f"{_read_int_str(i)} phẩy {_read_fraction_part(f)}"
    return _read_int_str(s)


ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def roman_to_int(s: str) -> int | None:
    if not s or any(c not in ROMAN_VALUES for c in s):
        return None
    total, prev = 0, 0
    for c in reversed(s):
        v = ROMAN_VALUES[c]
        total = total - v if v < prev else total + v
        prev = max(prev, v)
    return total if 0 < total < 4000 else None


def _month_word(m: int) -> str:
    return "tư" if m == 4 else read_number(m)


def _ordinal(n: int) -> str:
    return {1: "nhất", 4: "tư"}.get(n, read_number(n))


# =====================================================================
# 2. TỪ ĐIỂN VIẾT TẮT
# =====================================================================
# (mẫu regex, cách đọc, bỏ qua hoa/thường?)  -- nghĩa cố định
ABBREVIATIONS = [
    # Địa lý
    (r"\bTP\.?\s*HCM\b", "Thành phố Hồ Chí Minh", True),
    (r"\bTP\.?\s*HN\b", "thành phố Hà Nội", True),
    (r"\bTP\.\s*", "thành phố ", True),
    (r"\bHCM\b", "Hồ Chí Minh", False),
    (r"\bĐBSCL\b", "đồng bằng sông Cửu Long", False),
    (r"\bBR-VT\b", "Bà Rịa - Vũng Tàu", False),
    (r"\bSG\b", "Sài Gòn", False),
    # Tiền tệ đứng riêng
    (r"\bUSD\b", "đô la Mỹ", False),
    (r"\bVN[ĐD]\b", "Việt Nam đồng", True),
    # Học vị, giáo dục
    (r"\bPGS\.\s*TS\.?", "phó giáo sư, tiến sĩ", False),
    (r"\bGS\.\s*TS\.?", "giáo sư, tiến sĩ", False),
    (r"\bPGS\.", "phó giáo sư", False),
    (r"\bGS\.", "giáo sư", False),
    (r"\bTS\.", "tiến sĩ", False),
    (r"\bTh[Ss]\.", "thạc sĩ", False),
    (r"\bKS\.", "kỹ sư", False),
    (r"\bBS\.", "bác sĩ", False),
    (r"\bĐHQG\b", "Đại học Quốc gia", False),
    (r"\bĐHBK\b", "Đại học Bách khoa", False),
    (r"\bĐH\b", "đại học", False),
    (r"\bTHPTQG\b", "trung học phổ thông quốc gia", False),
    (r"\bTHPT\b", "trung học phổ thông", False),
    (r"\bTHCS\b", "trung học cơ sở", False),
    (r"\bGD\s*(?:&|-|và)\s*ĐT\b", "Giáo dục và Đào tạo", False),
    (r"\bKTX\b", "ký túc xá", False),
    (r"\bSV\b", "sinh viên", False),
    (r"\bGV\b", "giáo viên", False),
    (r"\bNXB\b", "nhà xuất bản", False),
    # Nhà nước, hành chính
    (r"\bCHXHCN\b", "Cộng hòa xã hội chủ nghĩa", False),
    (r"\bXHCN\b", "xã hội chủ nghĩa", False),
    (r"\bĐCSVN\b", "Đảng Cộng sản Việt Nam", False),
    (r"\bUBND\b", "Ủy ban nhân dân", False),
    (r"\bHĐND\b", "Hội đồng nhân dân", False),
    (r"\bLHQ\b", "Liên Hợp Quốc", False),
    (r"\bTW\b", "trung ương", False),
    (r"\bQH\b", "Quốc hội", False),
    (r"\bCSGT\b", "cảnh sát giao thông", False),
    (r"\bATGT\b", "an toàn giao thông", False),
    (r"\bGTVT\b", "giao thông vận tải", False),
    (r"\bPCCC\b", "phòng cháy chữa cháy", False),
    (r"\bVN\b", "Việt Nam", False),
    # Giấy tờ, bảo hiểm, thuế
    (r"\bCMND\b", "chứng minh nhân dân", False),
    (r"\bCCCD\b", "căn cước công dân", False),
    (r"\bBHXH\b", "bảo hiểm xã hội", False),
    (r"\bBHYT\b", "bảo hiểm y tế", False),
    (r"\bBHTN\b", "bảo hiểm thất nghiệp", False),
    (r"\bMST\b", "mã số thuế", False),
    (r"\bGTGT\b", "giá trị gia tăng", False),
    (r"\bSĐT\b", "số điện thoại", True),
    # Kinh tế, doanh nghiệp, ngành
    (r"\bTNHH\b", "trách nhiệm hữu hạn", False),
    (r"\bCTCP\b", "công ty cổ phần", False),
    (r"\bDN\b", "doanh nghiệp", False),
    (r"\bHTX\b", "hợp tác xã", False),
    (r"\bKCN\b", "khu công nghiệp", False),
    (r"\bBV\b", "bệnh viện", False),
    (r"\bCNTT\b", "công nghệ thông tin", False),
    (r"\bKHKT\b", "khoa học kỹ thuật", False),
    (r"\bTGĐ\b", "tổng giám đốc", False),
    (r"\bGĐ\b", "giám đốc", False),
    # Viết tắt khi chat
    (r"\bv\.v\b", "vân vân", True),
    (r"\bntn\b(?!\.\w)", "như thế nào", True),
    (r"\b[đd]c\b(?!\.\w)", "được", True),
    (r"\bko\b(?!\.\w)", "không", True),
    (r"\bkh\b(?!\.\w)", "không", True),
    (r"\bcx\b(?!\.\w)", "cũng", True),
    (r"\bvs\b(?!\.\w)", "với", False),
    (r"\bmng?\b(?!\.\w)", "mọi người", True),
    (r"\btrc\b(?!\.\w)", "trước", True),
]

# Viết tắt nhiều nghĩa: chọn theo từ khoá ngữ cảnh. Nghĩa đầu tiên là mặc định.
AMBIGUOUS = {
    "ĐT": [("điện thoại", ["số", "gọi", "liên hệ", "nhắn", "máy", "hotline", "zalo", "cầm"]),
           ("đội tuyển", ["bóng", "trận", "cầu thủ", "hlv", "giải", "vô địch", "thi đấu", "u23", "sân", "thắng", "thua", "hòa", "hoà"]),
           ("đào tạo", ["chương trình", "giáo dục", "ngành", "khóa", "khoá", "tuyển sinh", "chất lượng"])],
    "CN": [("chủ nhật", ["thứ", "sáng", "chiều", "tối", "ngày", "tuần", "hôm", "nghỉ", "t2", "t7"]),
           ("công nghệ", ["khoa học", "thông tin", "kỹ thuật", "ứng dụng", "doanh nghiệp", "sinh học"]),
           ("cử nhân", ["bằng", "tốt nghiệp", "kỹ sư", "học vị", "thạc sĩ", "chương trình"])],
    "HS": [("học sinh", ["lớp", "trường", "giáo viên", "thi", "điểm", "em", "khối"]),
           ("hồ sơ", ["nộp", "xét", "đăng ký", "giấy", "tuyển dụng", "bộ", "thủ tục"])],
    "TP": [("thành phố", ["tại", "ở", "trung tâm", "người dân", "quận", "nội thành"]),
           ("thực phẩm", ["an toàn", "vệ sinh", "chế biến", "ngộ độc", "chức năng", "sạch"])],
    "GD": [("giáo dục", ["bộ", "sở", "ngành", "chương trình", "phổ thông", "học sinh"]),
           ("giám đốc", ["công ty", "ông", "bà", "phó", "tổng", "điều hành"])],
    "TT": [("trung tâm", ["tại", "đến", "y tế", "thương mại", "hội nghị", "tiếng anh"]),
           ("thông tư", ["số", "ban hành", "theo", "nghị định", "quy định", "hướng dẫn"]),
           ("thủ tướng", ["chính phủ", "phó", "ông", "phát biểu"])],
    "QĐ": [("quyết định", ["số", "ban hành", "theo", "ký", "căn cứ"]),
           ("quân đội", ["nhân dân", "bộ đội", "chiến sĩ", "quân khu"])],
    "KT": [("kiểm tra", ["bài", "đề", "thi", "học kỳ", "điểm", "giữa kỳ", "cuối kỳ"]),
           ("kinh tế", ["trường", "đại học", "ngành", "tăng trưởng", "thị trường", "quốc dân"]),
           ("kỹ thuật", ["kỹ sư", "công nghệ", "khoa học", "sư phạm", "viên"])],
    "CT": [("công ty", ["cổ phần", "tnhh", "nhân viên", "giám đốc", "thành lập"]),
           ("chương trình", ["học", "đào tạo", "truyền hình", "phát sóng", "khuyến mãi"]),
           ("chủ tịch", ["ông", "bà", "ubnd", "nước", "hội đồng", "quốc hội", "tỉnh"])],
    "HN": [("Hà Nội", ["tại", "ở", "đến", "thủ đô", "về", "từ", "ra"]),
           ("hội nghị", ["tổ chức", "tham dự", "khai mạc", "bế mạc", "trực tuyến"])],
    "BS": [("bác sĩ", ["bệnh viện", "khám", "bệnh nhân", "phòng khám", "điều trị", "bv"]),
           ("bổ sung", ["cần", "tài liệu", "hồ sơ", "thông tin", "thêm", "nộp"])],
}
AMBIG_WINDOW = 6

# =====================================================================
# 3. LUẬT TÁCH VÀ PHÂN LOẠI TOKEN
# =====================================================================
NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"

UNITS = [  # (mẫu, cách đọc) - phân biệt hoa thường; mẫu dài đặt trước
    (r"km/h", "ki lô mét trên giờ"), (r"m/s", "mét trên giây"),
    (r"km²|km2", "ki lô mét vuông"), (r"m²|m2", "mét vuông"), (r"cm²|cm2", "xen ti mét vuông"),
    (r"m³|m3", "mét khối"), (r"kWh", "ki lô oát giờ"), (r"kW", "ki lô oát"), (r"MW", "mê ga oát"),
    (r"GHz", "gi ga héc"), (r"MHz", "mê ga héc"), (r"Hz", "héc"), (r"GB", "gi ga bai"), (r"MB", "mê ga bai"),
    (r"km", "ki lô mét"), (r"cm", "xen ti mét"), (r"mm", "mi li mét"), (r"kg", "ki lô gam"),
    (r"mg", "mi li gam"), (r"ml", "mi li lít"), (r"ha", "héc ta"), (r"°C", "độ C"), (r"°F", "độ F"),
    (r"m", "mét"), (r"g", "gam"), (r"l", "lít"), (r"h", "giờ"), (r"p", "phút"), (r"W", "oát"), (r"V", "vôn"),
]
UNIT_RE = "|".join(u for u, _ in UNITS)
UNIT_WORDS = [(re.compile(u + r"$"), w) for u, w in UNITS]

CURRENCY_SUFFIX = {"đ": "đồng", "vnđ": "Việt Nam đồng", "vnd": "Việt Nam đồng", "usd": "đô la Mỹ",
                   "$": "đô la Mỹ", "€": "ơ rô", "k": "nghìn", "tr": "triệu"}
FRACTION_CONTEXT = {"chiếm", "khoảng", "bằng", "gần", "hơn", "tỷ", "tỉ", "được", "còn", "mất", "lệ"}
SCORE_CONTEXT = {"số", "thắng", "thua", "hòa", "hoà", "cách", "biệt"}
ROMAN_PREFIX = r"thế kỷ|thế kỉ|chương|phần|khóa|khoá|đại hội|quý|kỳ|lần thứ|thứ|tập|hội nghị|bài"


@dataclass
class Token:
    kind: str      # loại token
    text: str      # chữ gốc
    spoken: str    # cách đọc
    start: int
    end: int


def _words(s: str) -> list[str]:
    return re.findall(r"[\wÀ-ỹ]+", s.lower())


def _prev_words(text: str, pos: int, n: int) -> list[str]:
    return _words(text[max(0, pos - 80):pos])[-n:]


def _next_words(text: str, pos: int, n: int) -> list[str]:
    return _words(text[pos:pos + 80])[:n]


# ---- Hàm đọc cho từng luật. Trả về (loại, cách đọc) hoặc None để nhường luật sau. ----

def _phone(m, text):
    raw = m.group(0)
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+84"):
        if len(digits) != 11:
            return None
        return "PHONE", "cộng tám tư " + read_digits(digits[2:])
    if len(digits) not in (10, 11):
        return None
    return "PHONE", read_digits(digits)


def _valid_date(d, mo, y=None):
    return 1 <= d <= 31 and 1 <= mo <= 12 and (y is None or 1000 <= y <= 2999)


def _date_full(m, text):
    d, mo, y = int(m.group("d")), int(m.group("mo")), int(m.group("y"))
    if not _valid_date(d, mo, y):
        return None
    return "DATE", f"ngày {read_number(d)} tháng {_month_word(mo)} năm {read_number(y)}"


def _month_year(m, text):
    mo, y = int(m.group("mo")), int(m.group("y"))
    if not (1 <= mo <= 12 and 1000 <= y <= 2999):
        return None
    return "DATE", f"tháng {_month_word(mo)} năm {read_number(y)}"


def _date_or_fraction(m, text):
    a, b = int(m.group("a")), int(m.group("b"))
    has_ngay = bool(m.group("ngay"))
    prev = _prev_words(text, m.start(), 2)
    if has_ngay or (_valid_date(a, b) and not (set(prev) & FRACTION_CONTEXT)):
        if not _valid_date(a, b):
            return None
        return "DATE", f"ngày {read_number(a)} tháng {_month_word(b)}"
    if b == 0:
        return None
    return "FRACTION", f"{read_number(a)} phần {read_number(b)}"


def _time(m, text):
    h, mi = int(m.group("h")), int(m.group("mi"))
    s = m.group("s")
    out = f"{read_number(h)} giờ"
    if mi:
        out += f" {read_number(mi)} phút"
    if s and int(s):
        out += f" {read_number(int(s))} giây"
    return "TIME", out


def _suffix_words(suffix: str | None) -> str:
    if not suffix:
        return ""
    suffix = suffix.strip()
    if suffix == "%":
        return " phần trăm"
    if suffix.lower() in CURRENCY_SUFFIX:
        return " " + CURRENCY_SUFFIX[suffix.lower()]
    for rx, w in UNIT_WORDS:
        if rx.match(suffix):
            return " " + w
    return ""


def _range(m, text):
    a, b, suf = m.group("a"), m.group("b"), m.group("suf")
    prev = _prev_words(text, m.start(), 2)
    if set(prev) & SCORE_CONTEXT and not suf:
        return "SCORE", f"{read_numeric(a)} {read_numeric(b)}"
    return "RANGE", f"{read_numeric(a)} đến {read_numeric(b)}{_suffix_words(suf)}"


def _currency_prefix(m, text):
    return "CURRENCY", f"{read_numeric(m.group('n'))} {CURRENCY_SUFFIX[m.group('sym')]}"


def _currency(m, text):
    return "CURRENCY", f"{read_numeric(m.group('n'))}{_suffix_words(m.group('c'))}"


def _percent(m, text):
    return "PERCENT", f"{read_numeric(m.group('n'))} phần trăm"


def _measure(m, text):
    return "MEASURE", f"{read_numeric(m.group('n'))}{_suffix_words(m.group('u'))}"


def _roman(m, text):
    v = roman_to_int(m.group("r"))
    if v is None:
        return None
    p = m.group("p")
    word = _ordinal(v) if p.lower().endswith("thứ") else read_number(v)
    return "ROMAN", f"{p} {word}"


def _ordinal_rule(m, text):
    return "ORDINAL", f"{m.group('p')} {_ordinal(int(m.group('n')))}"


def _negative(m, text):
    return "NUMBER", f"âm {read_numeric(m.group('n'))}"


def _decimal(m, text):
    s = m.group(0)
    kind = "NUMBER" if _THOUSANDS.match(s) and "," not in s else "DECIMAL"
    if "." in s and not _THOUSANDS.match(s):
        kind = "DECIMAL"
    return kind, read_numeric(s)


def _number(m, text):
    return "NUMBER", read_numeric(m.group(0))


def _make_abbr(full):
    def handler(m, text):
        # "TP." chỉ là "thành phố" khi theo sau là tên riêng viết hoa (TP. Huế); "an toàn TP." thì không
        if full == "thành phố " and not text[m.end():].lstrip()[:1].isupper():
            return None
        return "ABBR", full
    return handler


def _ambiguous(m, text):
    key = m.group(0).upper().replace("D", "Đ") if m.group(0).upper() == "DT" else m.group(0).upper()
    senses = AMBIGUOUS[key]
    window = " " + " ".join(_prev_words(text, m.start(), AMBIG_WINDOW) +
                            _next_words(text, m.end(), AMBIG_WINDOW)) + " "
    if key == "ĐT" and re.match(r"\s*:?\s*(\+84|0)\d", text[m.end():]):
        return "ABBR_AMBIG", "điện thoại"
    best, best_score = senses[0][0], 0
    for sense, keys in senses:
        score = sum(1 for k in keys if f" {k} " in window)
        if score > best_score:
            best, best_score = sense, score
    return "ABBR_AMBIG", best


def _build_rules():
    rules = [
        ("phone", r"(?<![\w.,])(?:\+84[ .]?|0)\d{2,3}(?:[ .]?\d{3}){2}\d?(?!\w|[.,]\d)", _phone),
        ("date_full", r"(?:\b[Nn]gày\s+)?(?<![\w/.-])(?P<d>\d{1,2})(?P<sep>[/.-])(?P<mo>\d{1,2})(?P=sep)(?P<y>\d{4})(?![\w/])",
         _date_full),
        ("month_year", r"(?:\b[Tt]háng\s+)?(?<![\w/])(?P<mo>\d{1,2})/(?P<y>\d{4})(?![\w/])", _month_year),
        ("date_dm", r"(?:(?P<ngay>\b[Nn]gày)\s+)?(?<![\w/])(?P<a>\d{1,2})/(?P<b>\d{1,2})(?![\w/])",
         _date_or_fraction),
        ("time", r"(?<![\w:])(?P<h>[01]?\d|2[0-3])(?::|h|g)(?P<mi>[0-5]\d)(?::(?P<s>[0-5]\d))?(?:'|p\b|ph\b)?(?![\w:])",
         _time),
        ("range", rf"(?<![\w.,])(?P<a>{NUM})\s*[–-]\s*(?P<b>{NUM})(?P<suf>\s?%|\s?(?:VNĐ|VND|USD|đ|k|K|tr|{UNIT_RE})(?![\wÀ-ỹ]))?(?![\w.,]?\d)",
         _range),
        ("currency_prefix", rf"(?P<sym>[$€])\s?(?P<n>{NUM})", _currency_prefix),
        ("currency", rf"(?<![\w.,])(?P<n>{NUM})\s?(?P<c>VNĐ|VND|vnđ|vnd|USD|usd|đ|\$|€|k|K|tr|TR)(?![\wÀ-ỹ])",
         _currency),
        ("percent", rf"(?<![\w.,])(?P<n>{NUM})\s?%", _percent),
        ("measure", rf"(?<![\w.,])(?P<n>{NUM})\s?(?P<u>{UNIT_RE})(?![\wÀ-ỹ])", _measure),
        ("roman", rf"(?i:(?P<p>\b(?:{ROMAN_PREFIX})))\s+(?P<r>[IVXLCDM]+)\b", _roman),
        ("ordinal", r"(?P<p>\b[Tt]hứ)\s+(?P<n>\d{1,2})\b(?![.,]\d)", _ordinal_rule),
        ("negative", rf"(?:(?<=^)|(?<=[\s(]))-(?P<n>{NUM})(?![\w])", _negative),
    ]
    compiled = [(name, re.compile(rx), fn) for name, rx, fn in rules]
    # Bảng nghĩa cố định đứng TRƯỚC luật nhập nhằng (để "GD&ĐT", "BS." không bị tách sai)
    for i, (rx, full, ic) in enumerate(ABBREVIATIONS):
        compiled.append((f"abbr{i}", re.compile(rx, re.IGNORECASE if ic else 0), _make_abbr(full)))
    amb = "|".join(sorted(AMBIGUOUS, key=len, reverse=True)) + "|DT"
    # (?!\.\w): cho phép viết tắt đứng cuối câu ("ở HN."), chặn trường hợp dính tên miền ("ht.vn")
    compiled.append(("ambiguous", re.compile(rf"\b(?:{amb})\b(?!\.\w)"), _ambiguous))
    compiled += [
        ("decimal", re.compile(r"(?<![\w.,])(?:\d{1,3}(?:\.\d{3})+,\d+|\d+,\d+|\d+\.(?:\d{1,2}|\d{4,}))(?![\w]|[.,]\d)"),
         _decimal),
        ("number", re.compile(r"(?<![\w])(?:\d{1,3}(?:\.\d{3})+|\d{1,3}(?:,\d{3}){2,}|\d+)(?![\w])"), _number),
    ]
    return compiled


RULES = _build_rules()
_INTERESTING = re.compile(r"[\w$€+\-]")


def tokenize(text: str) -> list[Token]:
    """Bước 1 + 2: tìm và phân loại các token cần đọc lại."""
    tokens, pos, n = [], 0, len(text)
    while pos < n:
        m0 = _INTERESTING.search(text, pos)
        if not m0:
            break
        pos = m0.start()
        found = None
        for _name, rx, fn in RULES:
            m = rx.match(text, pos)
            if not m or m.end() == pos:
                continue
            res = fn(m, text)
            if res:
                found = (m, res)
                break
        if found:
            m, (kind, spoken) = found
            tokens.append(Token(kind, m.group(0), spoken, m.start(), m.end()))
            pos = m.end()
        else:
            # nhảy qua hết từ hiện tại để không bắt đầu khớp ở giữa từ
            mw = re.compile(r"[\wÀ-ỹ]+").match(text, pos)
            pos = mw.end() if mw else pos + 1
    return tokens


def _sentence_start(text: str, pos: int) -> bool:
    before = text[:pos].rstrip()
    return before == "" or before[-1] in ".!?\n"


def normalize_vi(text: str, return_tokens: bool = False):
    """Bước 3: ghép lại văn bản với cách đọc của từng token."""
    tokens = tokenize(text)
    out, last = [], 0
    for t in tokens:
        out.append(text[last:t.start])
        spoken = t.spoken
        if _sentence_start(text, t.start) and spoken[:1].islower():
            spoken = spoken[0].upper() + spoken[1:]
        # giữ khoảng trắng khi token dính liền chữ phía sau (vd "TP. Huế")
        out.append(spoken)
        last = t.end
    out.append(text[last:])
    result = re.sub(r"[ \t]{2,}", " ", "".join(out))
    return (result, tokens) if return_tokens else result


# Tương thích tên hàm cũ
def expand_abbreviations(text: str) -> str:
    return normalize_vi(text)


if __name__ == "__main__":
    sample = " ".join(sys.argv[1:]) or ("Sáng 15/11/2026, UBND TP.HCM họp lúc 8:30. Giá tăng 5%, "
                                        "từ 1,5tr lên 2.000.000đ; gọi 0912.345.678. ĐT Việt Nam thắng 2-1.")
    res, toks = normalize_vi(sample, return_tokens=True)
    print(res)
    print()
    for t in toks:
        print(f"{t.kind:<11} {t.text!r:<22} -> {t.spoken}")
