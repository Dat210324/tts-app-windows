r"""Chuẩn hoá văn bản tiếng Việt cho TTS.

Thứ tự xử lý (trong normalize_vi):
1. Ngày tháng:   12/3/2026  -> ngày mười hai tháng ba năm hai nghìn ...
2. Phần trăm:    5%         -> 5 phần trăm
3. Đơn vị đo:    5km, 30°C  -> 5 ki lô mét, 30 độ C
4. Từ viết tắt:  TP.HCM, VNĐ, PGS.TS, ...
5. Số thập phân: 0,3 / 3.5  -> không phẩy ba / ba phẩy năm
6. Số nguyên:    15.500.000 -> mười lăm triệu năm trăm nghìn

Thêm từ viết tắt hoặc đơn vị mới: bổ sung vào bảng ABBREVIATIONS hoặc UNITS_MAP.
LƯU Ý khi thêm mẫu: luôn viết chuỗi dạng r"..." và dùng \b cho ranh giới từ,
ví dụ r"\bcm\b". Các ký hiệu như \c, \k không hợp lệ và sẽ làm app không chạy.
"""
import re

# ---------------- Đọc số ----------------
DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
UNITS = ["", "nghìn", "triệu", "tỷ"]


def _read_three(n: int, full: bool) -> str:
    """Đọc số 0..999. full=True khi không phải nhóm đầu (cần 'không trăm', 'lẻ')."""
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
    if n == 0:
        return "không"
    if n >= 10**12:  # số quá lớn: đọc từng chữ số
        return " ".join(DIGITS[int(c)] for c in str(n))
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    parts = []
    for i in range(len(groups) - 1, -1, -1):
        if groups[i] == 0:
            continue
        parts.append(_read_three(groups[i], full=i != len(groups) - 1))
        if UNITS[i]:
            parts.append(UNITS[i])
    return " ".join(parts)


def _read_int_str(s: str) -> str:
    """Đọc chuỗi số nguyên, cho phép dấu chấm phân cách hàng nghìn."""
    return read_number(int(s.replace(".", "")))


def _read_fraction(s: str) -> str:
    """Phần sau dấu phẩy: 3 -> ba, 14 -> mười bốn, 05 -> không năm."""
    if s.startswith("0") or len(s) > 3:
        return " ".join(DIGITS[int(c)] for c in s)
    return read_number(int(s))


# ---------------- 1. Ngày tháng ----------------
_DATE = re.compile(r"(?:\bngày\s+)?\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", re.IGNORECASE)


def _month_word(m: int) -> str:
    return "tư" if m == 4 else read_number(m)


def _date_sub(m: re.Match) -> str:
    d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
    if not (1 <= d <= 31 and 1 <= mo <= 12):
        return m.group(0)  # không phải ngày: giữ nguyên
    word = "Ngày" if m.group(0)[:1] == "N" else "ngày"
    out = f"{word} {read_number(d)} tháng {_month_word(mo)}"
    if y:
        out += f" năm {read_number(int(y))}"
    return out


# ---------------- 2-3. Phần trăm và đơn vị đo ----------------
# (mẫu ngay sau chữ số, cách đọc). Mẫu dài đặt trước mẫu ngắn.
UNITS_MAP = [
    (r"km/h",    "ki lô mét trên giờ"),
    (r"km²|km2", "ki lô mét vuông"),
    (r"m²|m2",   "mét vuông"),
    (r"km",      "ki lô mét"),
    (r"cm",      "xen ti mét"),
    (r"mm",      "mi li mét"),
    (r"kg",      "ki lô gam"),
    (r"mg",      "mi li gam"),
    (r"ml",      "mi li lít"),
    (r"°C",      "độ C"),
    (r"m",       "mét"),
    (r"g",       "gam"),
    (r"l",       "lít"),
    (r"h",       "giờ"),
]
_PERCENT = re.compile(r"(?<=\d)\s*%")
_UNITS = [(re.compile(r"(?<=\d)\s*(?:" + p + r")(?!\w)"), " " + w) for p, w in UNITS_MAP]

# ---------------- 4. Từ viết tắt ----------------
# (mẫu regex, dạng đầy đủ, có bỏ qua hoa thường hay không)
# Thứ tự quan trọng: mẫu dài / cụ thể đặt trước mẫu ngắn / chung.
ABBREVIATIONS = [
    # Cột thứ ba: True = bỏ qua hoa/thường (viết kiểu nào cũng nhận)
    #             False = chỉ nhận đúng kiểu chữ trong mẫu (tránh đổi nhầm chữ thường)
    # Thứ tự quan trọng: mẫu dài / cụ thể đặt trước mẫu ngắn / chung.

    # --- Địa lý ---
    (r"\bTP\.?\s*HCM\b",     "Thành phố Hồ Chí Minh",   True),   # TP.HCM, Tp. HCM, TPHCM
    (r"\bTP\.?\s*HN\b",      "thành phố Hà Nội",        True),   # TP.HN, TP. HN
    (r"\bTP\.\s*",           "thành phố ",              True),   # TP. Đà Nẵng, Tp.Huế
    (r"\bHCM\b",             "Hồ Chí Minh",             False),
    (r"\bĐBSCL\b",           "đồng bằng sông Cửu Long", False),
    (r"\bBR-VT\b",           "Bà Rịa - Vũng Tàu",       False),
    (r"\bSG\b",              "Sài Gòn",                 False),

    # --- Tiền tệ, số lượng ---
    (r"\bVN[ĐD]\b",          "Việt Nam đồng",           True),   # VNĐ, VND, vnđ
    (r"(?<=\d)\s*đ\b",       " đồng",                   False),  # 50.000đ
    (r"(?<=\d)\s*k\b",       " nghìn",                  True),   # 50k, 50K
    (r"(?<=\d)\s*tr\b",      " triệu",                  True),   # 5tr
    (r"\bUSD\b",             "đô la Mỹ",                False),

    # --- Học thuật / học vị / giáo dục ---
    (r"\bPGS\.\s*TS\.?",     "phó giáo sư, tiến sĩ",    False),
    (r"\bGS\.\s*TS\.?",      "giáo sư, tiến sĩ",        False),
    (r"\bPGS\.",             "phó giáo sư",             False),
    (r"\bGS\.",              "giáo sư",                 False),
    (r"\bTS\.",              "tiến sĩ",                 False),
    (r"\bTh[Ss]\.",          "thạc sĩ",                 False),  # ThS., Ths.
    (r"\bKS\.",              "kỹ sư",                   False),
    (r"\bBS\.",              "bác sĩ",                  False),
    (r"\bĐHQG\b",            "Đại học Quốc gia",        False),
    (r"\bĐHBK\b",            "Đại học Bách khoa",       False),
    (r"\bĐH\b",              "đại học",                 False),
    (r"\bTHPTQG\b",          "trung học phổ thông quốc gia", False),
    (r"\bTHPT\b",            "trung học phổ thông",     False),
    (r"\bTHCS\b",            "trung học cơ sở",         False),
    (r"\bGD\s*(?:&|-|và)?\s*ĐT\b", "Giáo dục và Đào tạo", False),  # GD&ĐT, GD-ĐT
    (r"\bKTX\b",             "ký túc xá",               False),
    (r"\bSV\b",              "sinh viên",               False),
    (r"\bNXB\b",             "nhà xuất bản",            False),

    # --- Hành chính / nhà nước ---
    (r"\bCHXHCN\b",          "Cộng hòa xã hội chủ nghĩa", False),
    (r"\bXHCN\b",            "xã hội chủ nghĩa",        False),
    (r"\bĐCSVN\b",           "Đảng Cộng sản Việt Nam",  False),
    (r"\bUBND\b",            "Ủy ban nhân dân",         False),
    (r"\bLHQ\b",             "Liên Hợp Quốc",           False),
    (r"\bTW\b",              "trung ương",              False),
    (r"\bQH\b",              "Quốc hội",                False),
    (r"\bCSGT\b",            "cảnh sát giao thông",     False),
    (r"\bATGT\b",            "an toàn giao thông",      False),
    (r"\bGTVT\b",            "giao thông vận tải",      False),
    (r"\bPCCC\b",            "phòng cháy chữa cháy",    False),
    (r"\bVN\b",              "Việt Nam",                False),  # đặt sau mọi mẫu chứa "VN"

    # --- Giấy tờ / bảo hiểm / thuế ---
    (r"\bCMND\b",            "chứng minh nhân dân",     False),
    (r"\bCCCD\b",            "căn cước công dân",       False),
    (r"\bBHXH\b",            "bảo hiểm xã hội",         False),
    (r"\bBHYT\b",            "bảo hiểm y tế",           False),
    (r"\bBHTN\b",            "bảo hiểm thất nghiệp",    False),
    (r"\bMST\b",             "mã số thuế",              False),
    (r"\bGTGT\b",            "giá trị gia tăng",        False),
    (r"\bSĐT\b",             "số điện thoại",           True),   # SĐT, sđt

    # --- Kinh tế / doanh nghiệp / ngành ---
    (r"\bTNHH\b",            "trách nhiệm hữu hạn",     False),
    (r"\bCTCP\b",            "công ty cổ phần",         False),
    (r"\bDN\b",              "doanh nghiệp",            False),
    (r"\bHTX\b",             "hợp tác xã",              False),
    (r"\bKCN\b",             "khu công nghiệp",         False),
    (r"\bBV\b",              "bệnh viện",               False),
    (r"\bCNTT\b",            "công nghệ thông tin",     False),
    (r"\bKHKT\b",            "khoa học kỹ thuật",       False),

    # --- Viết tắt khi chat (người ta viết lẫn hoa thường nên để True) ---
    (r"\bv\.v\b",            "vân vân",                 True),
    (r"\bntn\b(?!\.\w)",             "như thế nào",             True),
    (r"\bđc\b(?!\.\w)",              "được",                    True),
    (r"\bdc\b(?!\.\w)",              "được",                    True),
    (r"\bko\b(?!\.\w)",              "không",                   True),
    (r"\bkh\b(?!\.\w)",              "không",                   True),
    (r"\bcx\b(?!\.\w)",              "cũng",                    True),
    (r"\bvs\b(?!\.\w)",              "với",                     True),
    (r"\bmng?\b(?!\.\w)",            "mọi người",               True),   # mn, mng
    (r"\btrc\b(?!\.\w)",             "trước",                   True),
]
_ABBR = [(re.compile(p, re.IGNORECASE if ic else 0), full) for p, full, ic in ABBREVIATIONS]


def expand_abbreviations(text: str) -> str:
    for pattern, full in _ABBR:
        text = pattern.sub(full, text)
    return text


# ---------------- 5-6. Số thập phân và số nguyên ----------------
_DEC_COMMA = re.compile(r"\b(\d{1,3}(?:\.\d{3})+|\d+),(\d+)\b")   # 0,3  1.250,5
_DEC_DOT = re.compile(r"\b(\d+)\.(\d{1,2}|\d{4,})\b(?!\.\d)")      # 3.5 (chấm + đúng 3 chữ số = hàng nghìn)
_NUM = re.compile(r"\d{1,3}(?:\.\d{3})+|\d+")                      # 1.000.000 hoặc 2026


def _dec_sub(m: re.Match) -> str:
    return f"{_read_int_str(m.group(1))} phẩy {_read_fraction(m.group(2))}"


def normalize_vi(text: str) -> str:
    text = _DATE.sub(_date_sub, text)
    text = _PERCENT.sub(" phần trăm", text)
    for pattern, word in _UNITS:
        text = pattern.sub(word, text)
    text = expand_abbreviations(text)   # trước bước đọc số: "50.000đ" còn chữ số khi xét "đ"
    text = _DEC_COMMA.sub(_dec_sub, text)
    text = _DEC_DOT.sub(_dec_sub, text)
    text = _NUM.sub(lambda m: _read_int_str(m.group()), text)
    return re.sub(r"[ \t]{2,}", " ", text)
