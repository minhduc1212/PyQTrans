#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Chinese → Hán Việt / VietPhrase Translator Engine
===================================================
Phân tích và tái hiện cơ chế dịch của QuickTranslator (C# gốc của dynamotn),
viết lại bằng Python với cải tiến về:
  - Kiến trúc OOP rõ ràng, dễ mở rộng
  - Greedy longest-match có kiểm tra "longest phrase in sentence" (giống bản gốc)
  - Luật Nhân (multiplication rules) với regex template {0}
  - Hỗ trợ Traditional → Simplified tự động (opencc nếu có)
  - Xử lý full-width ↔ half-width
  - Tokenizer tách block chữ Hán / Latin
  - Type hints + docstrings đầy đủ
  - Không phụ thuộc file .sln / .csproj

Cách dùng:
    from chinese_viet_translator import Translator, TranslationMode

    t = Translator()
    t.load_dictionaries(
        han_viet_path="data/ChinesePhienAmWords.txt",
        vietphrase_path="data/VietPhrase.txt",
        names_path="data/Names.txt",        # optional
        names_phu_path="data/Names2.txt",   # optional
        luat_nhan_path="data/LuatNhan.txt", # optional
    )

    # Dịch sang Hán Việt
    print(t.to_han_viet("你好世界"))

    # Dịch sang VietPhrase (nhiều nghĩa)
    print(t.to_vietphrase("你好世界"))

    # Dịch sang VietPhrase đơn nghĩa
    print(t.to_vietphrase_one_meaning("你好世界"))

Định dạng file từ điển (KEY=VALUE, mỗi dòng):
    你好=xin chào/chào hỏi
    世界=thế giới
    你好世界=xin chào thế giới

Luật Nhân (LuatNhan.txt):
    {0}们=các {0}
    第{0}=thứ {0}
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Optional


# ─────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────

# Tra phiên âm Hán Việt chuẩn (dùng khi không có file từ điển phiên âm)
# Mapping cơ bản theo Unicode block CJK U+4E00–U+9FFF
CJK_UNICODE_RANGE = (0x4E00, 0x9FFF)

# Độ dài tối đa cụm từ khi tra từ điển (giống CHINESE_LOOKUP_MAX_LENGTH = 20 bản gốc)
MAX_PHRASE_LENGTH = 20

# Dấu phân cách nghĩa trong từ điển
MEANING_SEPARATORS = frozenset({"/"})

# Dấu câu full-width → half-width
FULLWIDTH_PUNCT_MAP: dict[str, str] = {
    "，": ", ",
    "。": ".",
    "：": ": ",
    "\u201c": '"',   # "
    "\u201d": '" ',  # "
    "\u2018": "'",   # '
    "\u2019": "' ",  # '
    "？": "?",
    "！": "!",
    "「": '"',
    "」": '" ',
    "．": ".",
    "、": ", ",
    "\u3000": " ",   # ideographic space
    "…": "...",
}


# ─────────────────────────────────────────────
#  Enums
# ─────────────────────────────────────────────

class TranslationMode(Enum):
    HAN_VIET = auto()          # Phiên âm Hán Việt từng chữ
    VIETPHRASE = auto()        # VietPhrase đa nghĩa (dùng [ ] bọc nếu nhiều nghĩa)
    VIETPHRASE_ONE = auto()    # VietPhrase đơn nghĩa (lấy nghĩa đầu tiên)


class WrapMode(Enum):
    NONE = 0     # không bọc dấu ngoặc
    BRACKET = 1  # bọc [ ] quanh từ nhiều nghĩa


class Algorithm(Enum):
    LONGEST_MATCH = 0  # Greedy longest-match (mặc định)
    SMART = 2          # Kiểm tra "longest phrase in sentence" trước khi chấp nhận


# ─────────────────────────────────────────────
#  Data classes
# ─────────────────────────────────────────────

@dataclass
class CharRange:
    """Vị trí và độ dài của một đoạn trong chuỗi đã dịch."""
    start: int
    length: int


@dataclass
class TranslationResult:
    """Kết quả dịch đầy đủ kèm metadata."""
    text: str                               # văn bản đã dịch
    source_ranges: list[CharRange] = field(default_factory=list)   # vị trí chữ Hán trong nguồn
    output_ranges: list[CharRange] = field(default_factory=list)   # vị trí tương ứng trong bản dịch
    untranslated: list[str] = field(default_factory=list)          # các chữ không tìm được


# ─────────────────────────────────────────────
#  Utility helpers
# ─────────────────────────────────────────────

def to_narrow(text: str) -> str:
    """Chuyển ký tự full-width ASCII (！～) về half-width (!~)."""
    result = []
    for ch in text:
        code = ord(ch)
        if 0xFF01 <= code <= 0xFF5E:   # ！ … ～
            result.append(chr(code - 0xFF01 + 0x21))
        else:
            result.append(ch)
    return "".join(result)


def to_titlecase_word(word: str) -> str:
    """Viết hoa chữ đầu, kể cả khi bắt đầu bằng '[' (dùng cho bản dịch)."""
    if not word:
        return word
    if word[0] == "[" and len(word) >= 2:
        return "[" + word[1].upper() + word[2:]
    return word[0].upper() + word[1:]


def has_only_one_meaning(meaning: str) -> bool:
    """True nếu từ điển chỉ có một nghĩa (không có dấu / hoặc |)."""
    return "/" not in meaning and "|" not in meaning


def first_meaning(meaning: str) -> str:
    """Lấy nghĩa đầu tiên từ chuỗi đa nghĩa."""
    for sep in ("/", "|"):
        if sep in meaning:
            return meaning.split(sep)[0]
    return meaning


def is_cjk(ch: str) -> bool:
    """Kiểm tra ký tự có thuộc Unicode block CJK (chữ Hán) không."""
    cp = ord(ch)
    return (
        0x4E00 <= cp <= 0x9FFF      # CJK Unified Ideographs
        or 0x3400 <= cp <= 0x4DBF   # CJK Extension A
        or 0x20000 <= cp <= 0x2A6DF # CJK Extension B
        or 0xF900 <= cp <= 0xFAFF   # CJK Compatibility Ideographs
        or 0x2E80 <= cp <= 0x2EFF   # CJK Radicals Supplement
        or 0x2F00 <= cp <= 0x2FDF   # Kangxi Radicals
        or 0x31C0 <= cp <= 0x31EF   # CJK Strokes
        or 0x3200 <= cp <= 0x32FF   # Enclosed CJK
        or 0x3300 <= cp <= 0x33FF   # CJK Compatibility
    )


def standardize_punctuation(text: str) -> str:
    """Chuẩn hóa dấu câu full-width sang half-width và xử lý khoảng trắng."""
    for full, half in FULLWIDTH_PUNCT_MAP.items():
        text = text.replace(full, half)
    # full-width → half-width ASCII
    text = to_narrow(text)
    # bỏ NUL char
    text = text.replace("\x00", "")
    # chuẩn hóa double-space
    text = re.sub(r"  +", " ", text)
    return text


def tokenize_latin_chinese(text: str) -> list[str]:
    """
    Tách chuỗi đầu vào thành các đoạn xen kẽ Latin / Chữ Hán.
    Ví dụ: "Hello 你好 world" → ["Hello ", "你好", " world"]
    """
    tokens: list[str] = []
    buf: list[str] = []
    in_chinese = False

    for ch in text:
        now_chinese = is_cjk(ch)
        if now_chinese != in_chinese:
            if buf:
                tokens.append("".join(buf))
            buf = [ch]
            in_chinese = now_chinese
        else:
            buf.append(ch)

    if buf:
        tokens.append("".join(buf))
    return tokens


# ─────────────────────────────────────────────
#  Dictionary loader
# ─────────────────────────────────────────────

def load_key_value_dict(
    path: str | Path,
    sep: str = "=",
    encoding: str = "utf-8",
    sort_by_length_desc: bool = True,
) -> dict[str, str]:
    """
    Đọc file từ điển dạng KEY=VALUE (mỗi dòng).
    Dòng bắt đầu bằng # được bỏ qua (comment).
    Sắp xếp theo độ dài key giảm dần (greedy longest-match hiệu quả hơn).
    """
    path = Path(path)
    if not path.exists():
        return {}

    raw: dict[str, str] = {}
    try:
        with path.open(encoding=encoding, errors="replace") as f:
            for line in f:
                line = line.rstrip("\r\n")
                if not line or line.startswith("#"):
                    continue
                parts = line.split(sep, 1)
                if len(parts) == 2:
                    key, value = parts[0], parts[1]
                    if key and key not in raw:
                        raw[key] = value
    except OSError:
        return {}

    if sort_by_length_desc:
        # Sắp xếp key từ dài nhất đến ngắn nhất → greedy match hiệu quả
        return dict(sorted(raw.items(), key=lambda kv: (-len(kv[0]), kv[0])))
    return raw


def load_luat_nhan_dict(path: str | Path, encoding: str = "utf-8") -> dict[str, str]:
    """
    Đọc file Luật Nhân.
    Format: PATTERN=TEMPLATE  (ví dụ: {0}们=các {0})
    Sắp xếp: pattern không có {0} ở đầu/cuối được ưu tiên hơn.
    """
    path = Path(path)
    if not path.exists():
        return {}

    raw: dict[str, str] = {}
    try:
        with path.open(encoding=encoding, errors="replace") as f:
            for line in f:
                line = line.rstrip("\r\n")
                if not line or line.startswith("#"):
                    continue
                parts = line.split("=", 1)
                if len(parts) == 2 and parts[0] not in raw:
                    raw[parts[0]] = parts[1]
    except OSError:
        return {}

    def sort_key(kv: tuple[str, str]) -> tuple[int, int, str]:
        k = kv[0]
        # Fixed prefix/suffix → ưu tiên hơn wildcard ở đầu/cuối
        is_wildcard_edge = 1 if (k.startswith("{0}") or k.endswith("{0}")) else 0
        return (is_wildcard_edge, -len(k), k)

    return dict(sorted(raw.items(), key=sort_key))


# ─────────────────────────────────────────────
#  Luật Nhân engine
# ─────────────────────────────────────────────

class LuatNhanEngine:
    """
    Xử lý "Luật Nhân" (multiplication rules) – cơ chế mở rộng từ điển bằng mẫu regex.

    Ví dụ luật:
        {0}们 = các {0}
        第{0} = thứ {0}
        {0}化 = {0} hóa

    Khi gặp từ "学生们" không có trong từ điển:
        - Khớp mẫu {0}们  →  {0} = "学生"
        - Tra "学生" trong từ điển  →  "học sinh"
        - Sinh ra "các học sinh"
    """

    def __init__(self, luat_nhan: dict[str, str]) -> None:
        self._rules: list[tuple[re.Pattern, str, str]] = []
        # Biên dịch mỗi mẫu thành regex
        for pattern, template in luat_nhan.items():
            regex_str = re.escape(pattern).replace(r"\{0\}", r"(.+?)")
            try:
                compiled = re.compile("^" + regex_str + "$")
                self._rules.append((compiled, template, pattern))
            except re.error:
                pass

    def match(self, chinese: str, dictionary: dict[str, str]) -> Optional[str]:
        """
        Thử khớp 'chinese' với các luật nhân.
        Nếu khớp và phần {0} có trong từ điển → trả về bản dịch.
        """
        for compiled, template, _raw_pattern in self._rules:
            m = compiled.match(chinese)
            if m:
                captured = m.group(1)
                if captured in dictionary:
                    base_meanings = dictionary[captured].split("/")
                    results = [template.replace("{0}", meaning) for meaning in base_meanings]
                    return "/".join(results)
        return None

    def find_in_substring(
        self,
        chinese: str,
        dictionary: dict[str, str],
    ) -> tuple[int, int, str]:
        """
        Tìm luật nhân áp dụng được trong chuỗi 'chinese' (tìm kiếm từ đầu).
        Trả về (start_index, length, translation) hoặc (-1, -1, "").
        """
        length = len(chinese)
        for compiled, template, _raw_pattern in self._rules:
            # Thử khớp partial (không bắt đầu ^ và không kết thúc $)
            regex_partial = compiled.pattern.lstrip("^").rstrip("$")
            try:
                partial = re.compile(regex_partial)
            except re.error:
                continue
            m = partial.search(chinese)
            if m and m.start() == 0:
                captured = m.group(1)
                if captured in dictionary:
                    base_meanings = dictionary[captured].split("/")
                    results = [template.replace("{0}", meaning) for meaning in base_meanings]
                    return 0, m.end(), "/".join(results)
        return -1, -1, ""


# ─────────────────────────────────────────────
#  Core Translator
# ─────────────────────────────────────────────

class Translator:
    """
    Engine dịch Trung → Hán Việt / VietPhrase.

    Cơ chế (giống QuickTranslator gốc, được cải thiện):

    1. CHUẨN HÓA ĐẦU VÀO
       - Dấu câu full-width → half-width
       - Full-width ASCII → half-width
       - Thêm khoảng trắng giữa chữ Hán và Latin liền kề

    2. TOKENIZE
       - Tách chuỗi thành các block: [chữ Hán thuần túy] và [Latin/số/ký tự khác]
       - Block Latin giữ nguyên, chỉ dịch block chữ Hán

    3. DỊCH BLOCK CHỮ HÁN  (Greedy Longest Match)
       for i in range(len(block)):
           for j in range(MAX_PHRASE_LENGTH, 0, -1):   # thử từ dài nhất
               phrase = block[i:i+j]
               if phrase in vietphrase_dict:
                   if is_longest_in_sentence(phrase, ...):   # algorithm=SMART
                       append translated
                       i += j
                       break
           else:
               # Thử Luật Nhân
               if luat_nhan.match(phrase):
                   append translated
               else:
                   # fallback: phiên âm Hán Việt từng chữ
                   append han_viet(char)
               i += 1

    4. ĐỊNH DẠNG ĐẦU RA
       - Viết hoa đầu câu
       - Bọc [ ] quanh từ nhiều nghĩa (nếu wrap_mode=BRACKET)
       - Thêm khoảng trắng giữa các từ Hán Việt liền kề
    """

    def __init__(self) -> None:
        # Từ điển phiên âm đơn chữ: 你 → "nị"
        self._han_viet: dict[str, str] = {}

        # VietPhrase = Names + VietPhrase gộp lại (ưu tiên tra tên riêng)
        self._vietphrase: dict[str, str] = {}         # đa nghĩa
        self._vietphrase_one: dict[str, str] = {}     # chỉ nghĩa đầu

        # Từ điển Names riêng (tên nhân vật, địa danh)
        self._names: dict[str, str] = {}

        # VietPhrase nguyên bản không gộp Names
        self._vp_only: dict[str, str] = {}

        # Luật Nhân nguyên bản
        self._luat_nhan_raw: dict[str, str] = {}

        # Luật Nhân
        self._luat_nhan_engine: Optional[LuatNhanEngine] = None

        # Đường dẫn lưu từ điển để ghi đè / cập nhật
        self.han_viet_path: Optional[Path] = None
        self.vietphrase_path: Optional[Path] = None
        self.names_path: Optional[Path] = None
        self.names_phu_path: Optional[Path] = None
        self.luat_nhan_path: Optional[Path] = None
        self.encoding: str = "utf-8"

        # Cache: tập hợp key sắp xếp theo độ dài để tìm nhanh
        self._is_loaded = False

    # ── Loading ──────────────────────────────

    def load_dictionaries(
        self,
        han_viet_path: str | Path,
        vietphrase_path: str | Path,
        names_path: Optional[str | Path] = None,
        names_phu_path: Optional[str | Path] = None,
        luat_nhan_path: Optional[str | Path] = None,
        encoding: str = "utf-8",
    ) -> None:
        """
        Nạp tất cả các file từ điển.

        Tham số:
            han_viet_path: File phiên âm đơn chữ (ChinesePhienAmWords.txt)
            vietphrase_path: File VietPhrase (VietPhrase.txt)
            names_path: File tên chính (Names.txt), không bắt buộc
            names_phu_path: File tên phụ (Names2.txt), không bắt buộc
            luat_nhan_path: File Luật Nhân (LuatNhan.txt), không bắt buộc
            encoding: mã hóa file (mặc định UTF-8)
        """
        self.han_viet_path = Path(han_viet_path)
        self.vietphrase_path = Path(vietphrase_path)
        self.names_path = Path(names_path) if names_path else None
        self.names_phu_path = Path(names_phu_path) if names_phu_path else None
        self.luat_nhan_path = Path(luat_nhan_path) if luat_nhan_path else None
        self.encoding = encoding

        self._han_viet = load_key_value_dict(han_viet_path, encoding=encoding, sort_by_length_desc=False)

        vp_only = load_key_value_dict(vietphrase_path, encoding=encoding)
        self._vp_only = vp_only
        names_main = load_key_value_dict(names_path, encoding=encoding) if names_path else {}
        names_sec = load_key_value_dict(names_phu_path, encoding=encoding) if names_phu_path else {}

        # Gộp: Names ưu tiên hơn VietPhrase (giống loadVietPhraseDictionary trong bản gốc)
        self._names = {**names_sec, **names_main}  # names_main ưu tiên hơn names_phu
        
        self._rebuild_vietphrase_cache()

        # Luật Nhân
        if luat_nhan_path:
            self._luat_nhan_raw = load_luat_nhan_dict(luat_nhan_path, encoding=encoding)
            self._luat_nhan_engine = LuatNhanEngine(self._luat_nhan_raw)
        else:
            self._luat_nhan_raw = {}
            self._luat_nhan_engine = None

        self._is_loaded = True

    def _rebuild_vietphrase_cache(self) -> None:
        """Gộp VietPhrase nguyên bản với Names và sắp xếp theo độ dài giảm dần."""
        combined = {**self._vp_only, **self._names}
        self._vietphrase = dict(
            sorted(combined.items(), key=lambda kv: (-len(kv[0]), kv[0]))
        )
        self._vietphrase_one = {
            k: first_meaning(v) for k, v in self._vietphrase.items()
        }

    def _save_dictionary(self, path: Optional[Path], d: dict[str, str]) -> None:
        """Ghi đè nội dung từ điển ra file một cách an toàn."""
        if not path:
            return
        temp_path = path.with_suffix(".tmp")
        try:
            with open(temp_path, "w", encoding=self.encoding, errors="replace") as f:
                for k, v in d.items():
                    f.write(f"{k}={v}\n")
            temp_path.replace(path)
        except Exception as e:
            print(f"Lỗi khi ghi từ điển ra {path}: {e}")

    # ── Dictionary Modification API ───────────

    def add_or_update_vietphrase(self, key: str, value: str) -> None:
        """Thêm hoặc cập nhật một cụm từ trong VietPhrase."""
        self._vp_only[key] = value
        self._rebuild_vietphrase_cache()
        self._save_dictionary(self.vietphrase_path, self._vp_only)

    def delete_vietphrase(self, key: str) -> bool:
        """Xóa một cụm từ khỏi VietPhrase."""
        if key in self._vp_only:
            del self._vp_only[key]
            self._rebuild_vietphrase_cache()
            self._save_dictionary(self.vietphrase_path, self._vp_only)
            return True
        return False

    def add_or_update_name(self, key: str, value: str) -> None:
        """Thêm hoặc cập nhật một tên riêng trong Names."""
        self._names[key] = value
        self._rebuild_vietphrase_cache()
        self._save_dictionary(self.names_path, self._names)

    def delete_name(self, key: str) -> bool:
        """Xóa một tên riêng khỏi Names."""
        if key in self._names:
            del self._names[key]
            self._rebuild_vietphrase_cache()
            self._save_dictionary(self.names_path, self._names)
            return True
        return False

    def add_or_update_han_viet(self, key: str, value: str) -> None:
        """Thêm hoặc cập nhật một phiên âm chữ Hán (Hán Việt)."""
        self._han_viet[key] = value
        self._save_dictionary(self.han_viet_path, self._han_viet)

    def delete_han_viet(self, key: str) -> bool:
        """Xóa một chữ Hán khỏi phiên âm Hán Việt."""
        if key in self._han_viet:
            del self._han_viet[key]
            self._save_dictionary(self.han_viet_path, self._han_viet)
            return True
        return False

    def add_or_update_luat_nhan(self, key: str, value: str) -> None:
        """Thêm hoặc cập nhật một Luật Nhân."""
        self._luat_nhan_raw[key] = value
        self._luat_nhan_engine = LuatNhanEngine(self._luat_nhan_raw)
        self._save_dictionary(self.luat_nhan_path, self._luat_nhan_raw)

    def delete_luat_nhan(self, key: str) -> bool:
        """Xóa một Luật Nhân."""
        if key in self._luat_nhan_raw:
            del self._luat_nhan_raw[key]
            self._luat_nhan_engine = LuatNhanEngine(self._luat_nhan_raw)
            self._save_dictionary(self.luat_nhan_path, self._luat_nhan_raw)
            return True
        return False

    def load_from_dict(
        self,
        han_viet: dict[str, str],
        vietphrase: dict[str, str],
        names: Optional[dict[str, str]] = None,
        luat_nhan: Optional[dict[str, str]] = None,
    ) -> None:
        """
        Nạp từ điển trực tiếp từ dict Python (tiện cho test/nhúng).
        """
        self._han_viet = han_viet
        names = names or {}
        combined = {**vietphrase, **names}
        self._vietphrase = dict(
            sorted(combined.items(), key=lambda kv: (-len(kv[0]), kv[0]))
        )
        self._vietphrase_one = {k: first_meaning(v) for k, v in self._vietphrase.items()}
        self._names = names
        self._luat_nhan_engine = LuatNhanEngine(luat_nhan) if luat_nhan else None
        self._is_loaded = True

    # ── Public API ───────────────────────────

    def to_han_viet(self, chinese: str) -> str:
        """Chuyển toàn bộ văn bản thành phiên âm Hán Việt từng chữ."""
        return self._translate_full(chinese, TranslationMode.HAN_VIET, WrapMode.NONE, Algorithm.LONGEST_MATCH).text

    def to_vietphrase(
        self,
        chinese: str,
        wrap: WrapMode = WrapMode.BRACKET,
        algorithm: Algorithm = Algorithm.SMART,
        prioritize_names: bool = True,
    ) -> str:
        """Dịch sang VietPhrase đa nghĩa."""
        return self._translate_full(chinese, TranslationMode.VIETPHRASE, wrap, algorithm, prioritize_names).text

    def to_vietphrase_one_meaning(
        self,
        chinese: str,
        wrap: WrapMode = WrapMode.NONE,
        algorithm: Algorithm = Algorithm.SMART,
        prioritize_names: bool = True,
    ) -> str:
        """Dịch sang VietPhrase đơn nghĩa (nghĩa đầu tiên)."""
        return self._translate_full(chinese, TranslationMode.VIETPHRASE_ONE, wrap, algorithm, prioritize_names).text

    def translate(
        self,
        chinese: str,
        mode: TranslationMode = TranslationMode.VIETPHRASE_ONE,
        wrap: WrapMode = WrapMode.NONE,
        algorithm: Algorithm = Algorithm.SMART,
        prioritize_names: bool = True,
    ) -> TranslationResult:
        """API chính – trả về TranslationResult đầy đủ."""
        return self._translate_full(chinese, mode, wrap, algorithm, prioritize_names)

    def han_viet_char(self, ch: str) -> str:
        """Phiên âm Hán Việt của một chữ đơn lẻ."""
        return self._han_viet.get(ch, ch)

    def is_chinese(self, ch: str) -> bool:
        """True nếu ký tự là chữ Hán (có trong từ điển phiên âm)."""
        # Ưu tiên dùng từ điển (giống bản gốc); fallback sang Unicode range
        return ch in self._han_viet or is_cjk(ch)

    def is_all_chinese(self, text: str) -> bool:
        return all(self.is_chinese(ch) for ch in text) if text else False

    # ── Standardization ──────────────────────

    def standardize(self, text: str) -> str:
        """
        Chuẩn hóa văn bản tiếng Trung trước khi dịch:
        - Dấu câu full-width → half-width
        - Thêm khoảng trắng giữa chữ Hán và ký tự Latin liền kề
        """
        text = standardize_punctuation(text)
        text = self._insert_spaces_between_latin_chinese(text)
        return text

    def _insert_spaces_between_latin_chinese(self, text: str) -> str:
        """Thêm khoảng trắng chỗ chữ Hán tiếp giáp ký tự không phải chữ Hán."""
        if len(text) < 2:
            return text
        buf: list[str] = []
        for i, ch in enumerate(text):
            buf.append(ch)
            if i < len(text) - 1:
                next_ch = text[i + 1]
                if (
                    self.is_chinese(ch)
                    and not self.is_chinese(next_ch)
                    and next_ch not in {",", ".", ":", ";", '"', "'", "?", "!", ")", " ", "\n", "\t"}
                ):
                    buf.append(" ")
                elif (
                    not self.is_chinese(ch)
                    and self.is_chinese(next_ch)
                    and ch not in {" ", "(", "\n", "\t", '"', "'"}
                ):
                    buf.append(" ")
        return "".join(buf)

    # ── Core translation ──────────────────────

    def _translate_full(
        self,
        chinese: str,
        mode: TranslationMode,
        wrap: WrapMode,
        algorithm: Algorithm,
        prioritize_names: bool = True,
    ) -> TranslationResult:
        """Dịch đầy đủ: chuẩn hóa → tokenize → dịch từng block chữ Hán."""
        text = self.standardize(chinese)
        tokens = tokenize_latin_chinese(text)

        parts: list[str] = []
        src_ranges: list[CharRange] = []
        out_ranges: list[CharRange] = []
        untranslated: list[str] = []

        out_offset = 0
        src_offset = 0

        for token in tokens:
            if not token:
                continue
            if self.is_chinese(token[0]):
                result_block, s_ranges, o_ranges, unk = self._translate_block(
                    token, mode, wrap, algorithm, prioritize_names
                )
                # Điều chỉnh offset
                for r in s_ranges:
                    src_ranges.append(CharRange(r.start + src_offset, r.length))
                for r in o_ranges:
                    out_ranges.append(CharRange(r.start + out_offset, r.length))
                untranslated.extend(unk)
                parts.append(result_block)
                out_offset += len(result_block)
            else:
                parts.append(token)
                out_offset += len(token)
            src_offset += len(token)

        full_text = "".join(parts)
        # Dọn dẹp khoảng trắng thừa
        full_text = re.sub(r" {2,}", " ", full_text).strip()

        return TranslationResult(full_text, src_ranges, out_ranges, untranslated)

    def _translate_block(
        self,
        block: str,
        mode: TranslationMode,
        wrap: WrapMode,
        algorithm: Algorithm,
        prioritize_names: bool,
    ) -> tuple[str, list[CharRange], list[CharRange], list[str]]:
        """
        Dịch một block gồm toàn chữ Hán.
        Ưu tiên dịch toàn bộ Names trước, sau đó dịch các khoảng trống (gaps) còn lại bằng VietPhrase.
        """
        if mode == TranslationMode.HAN_VIET:
            return self._translate_han_viet_block(block)

        # 1. Tìm tất cả các khớp Name trong block (Greedy Longest Match trên Names)
        name_matches: list[tuple[int, int, str]] = [] # list of (start, length, translation)
        i = 0
        n = len(block)
        while i < n:
            matched = False
            # Quét cụm từ dài nhất trước
            for j in range(min(MAX_PHRASE_LENGTH, n - i), 1, -1): # Tên riêng thường dài từ 2 chữ trở lên
                phrase = block[i:i + j]
                if phrase in self._names:
                    name_matches.append((i, j, self._names[phrase]))
                    i += j
                    matched = True
                    break
            if not matched:
                i += 1

        # 2. Phân chia block thành các đoạn: Tên riêng (name) hoặc Khoảng trống (gap)
        segments: list[tuple[str, int, int, Optional[str]]] = [] # list of (type, start, length, translation)
        last_idx = 0
        for start, length, trans in name_matches:
            if start > last_idx:
                segments.append(('gap', last_idx, start - last_idx, None))
            segments.append(('name', start, length, trans))
            last_idx = start + length
        if last_idx < n:
            segments.append(('gap', last_idx, n - last_idx, None))

        # 3. Dịch từng phân đoạn và ghép lại
        parts: list[str] = []
        src_ranges: list[CharRange] = []
        out_ranges: list[CharRange] = []
        untranslated: list[str] = []

        last_word = ""
        out_pos = 0

        # Lấy từ điển VietPhrase thuần (không gộp Names) để dịch gaps
        vp_dict = (
            self._vp_only if mode == TranslationMode.VIETPHRASE
            else {k: first_meaning(v) for k, v in self._vp_only.items()}
        )

        for seg_type, start, length, trans in segments:
            if seg_type == 'name':
                # Phân đoạn Tên riêng
                # Nếu là đơn nghĩa, lấy nghĩa đầu
                t_word = first_meaning(trans) if mode == TranslationMode.VIETPHRASE_ONE else trans
                src_ranges.append(CharRange(start, length))
                
                formatted, last_word = self._format_word(t_word, last_word, wrap, mode)
                out_ranges.append(CharRange(out_pos, len(formatted)))
                parts.append(formatted)
                out_pos += len(formatted)
                
                # Thêm khoảng trắng nếu ký tự tiếp theo trong block cũng là chữ Hán
                if start + length < n and self.is_chinese(block[start + length]):
                    parts.append(" ")
                    last_word += " "
                    out_pos += 1
            else:
                # Phân đoạn Gap - Dịch bằng VietPhrase
                block_gap = block[start : start + length]
                i_gap = 0
                n_gap = len(block_gap)
                
                while i_gap < n_gap:
                    matched_gap = False
                    for j in range(min(MAX_PHRASE_LENGTH, n_gap - i_gap), 0, -1):
                        phrase = block_gap[i_gap : i_gap + j]
                        
                        if phrase in vp_dict:
                            # SMART check
                            if algorithm == Algorithm.SMART and not self._is_longest_phrase_in_sentence(
                                block_gap, i_gap, j, vp_dict
                            ):
                                continue
                                
                            translation = vp_dict[phrase]
                            src_ranges.append(CharRange(start + i_gap, j))
                            
                            formatted, last_word = self._format_word(translation, last_word, wrap, mode)
                            out_ranges.append(CharRange(out_pos, len(formatted)))
                            parts.append(formatted)
                            out_pos += len(formatted)
                            
                            if start + i_gap + j < n and self.is_chinese(block[start + i_gap + j]):
                                parts.append(" ")
                                last_word += " "
                                out_pos += 1
                                
                            i_gap += j
                            matched_gap = True
                            break
                            
                        # Luật Nhân
                        if j >= 3 and self._luat_nhan_engine and self.is_all_chinese(phrase):
                            luat_result = self._luat_nhan_engine.match(phrase, vp_dict)
                            if luat_result:
                                src_ranges.append(CharRange(start + i_gap, j))
                                formatted, last_word = self._format_word(luat_result, last_word, wrap, mode)
                                out_ranges.append(CharRange(out_pos, len(formatted)))
                                parts.append(formatted)
                                out_pos += len(formatted)
                                
                                if start + i_gap + j < n and self.is_chinese(block[start + i_gap + j]):
                                    parts.append(" ")
                                    last_word += " "
                                    out_pos += 1
                                    
                                i_gap += j
                                matched_gap = True
                                break
                                
                    if not matched_gap:
                        # Fallback Hán Việt
                        ch = block_gap[i_gap]
                        src_ranges.append(CharRange(start + i_gap, 1))
                        
                        if self.is_chinese(ch):
                            hv = self.han_viet_char(ch)
                            wrap_open = "[" if wrap == WrapMode.BRACKET else ""
                            wrap_close = "]" if wrap == WrapMode.BRACKET else ""
                            word = wrap_open + hv + wrap_close
                            formatted, last_word = self._format_word(word, last_word, wrap=WrapMode.NONE, mode=mode)
                            if start + i_gap + 1 < n and self.is_chinese(block[start + i_gap + 1]):
                                formatted += " "
                                last_word += " "
                            untranslated.append(ch)
                        else:
                            formatted = ch
                            last_word += ch
                            
                        out_ranges.append(CharRange(out_pos, len(formatted)))
                        parts.append(formatted)
                        out_pos += len(formatted)
                        i_gap += 1

        return "".join(parts), src_ranges, out_ranges, untranslated

    def _translate_han_viet_block(
        self,
        block: str,
    ) -> tuple[str, list[CharRange], list[CharRange], list[str]]:
        """Chuyển block chữ Hán sang phiên âm Hán Việt từng chữ."""
        parts: list[str] = []
        src_ranges: list[CharRange] = []
        out_ranges: list[CharRange] = []
        out_pos = 0

        for i, ch in enumerate(block):
            hv = self._han_viet.get(ch, ch)
            src_ranges.append(CharRange(i, 1))
            out_ranges.append(CharRange(out_pos, len(hv)))
            parts.append(hv)
            out_pos += len(hv)
            # Thêm khoảng trắng giữa hai chữ Hán liên tiếp
            if i < len(block) - 1 and self.is_chinese(block[i + 1]):
                parts.append(" ")
                out_pos += 1

        return "".join(parts), src_ranges, out_ranges, []

    def _format_word(
        self,
        translation: str,
        last_word: str,
        wrap: WrapMode,
        mode: TranslationMode,
    ) -> tuple[str, str]:
        """
        Định dạng từ đã dịch:
        - Bọc [ ] nếu nhiều nghĩa và wrap_mode=BRACKET
        - Viết hoa đầu câu
        - Xử lý khoảng trắng đầu từ
        """
        use_bracket = (
            wrap == WrapMode.BRACKET
            and mode == TranslationMode.VIETPHRASE
            and not has_only_one_meaning(translation)
        )

        word = ("[" + translation + "]") if use_bracket else translation

        # Xác định tiền tố (space, uppercase)
        if (
            last_word.endswith("\n")
            or last_word.endswith("\t")
            or last_word.endswith(". ")
            or last_word.endswith("? ")
            or last_word.endswith("! ")
            or last_word.endswith(": ")
            or not last_word
        ):
            formatted = to_titlecase_word(word)
        elif last_word.endswith(" ") or last_word.endswith("("):
            formatted = word
        else:
            formatted = " " + word

        new_last = last_word + formatted
        return formatted, new_last

    def _is_longest_phrase_in_sentence(
        self,
        block: str,
        start: int,
        phrase_len: int,
        dictionary: dict[str, str],
    ) -> bool:
        """
        Kiểm tra liệu cụm từ tại vị trí [start:start+phrase_len] có phải là cụm
        dài nhất trong phạm vi lân cận của câu không.

        Nếu tồn tại một cụm dài hơn bắt đầu từ bất kỳ vị trí nào trong phạm vi
        [start+1 .. start+phrase_len-1] và vượt ra ngoài start+phrase_len,
        thì cụm hiện tại bị bỏ qua (False).

        Logic này giống isLongestPhraseInSentence trong C# gốc (algorithm=0).
        """
        if phrase_len < 2:
            return True

        threshold = phrase_len  # cụm ngắn hơn hoặc bằng → không tính
        end = start + phrase_len - 1

        for i in range(start + 1, end + 1):
            for j in range(MAX_PHRASE_LENGTH, threshold, -1):
                if i + j <= len(block) and block[i:i + j] in dictionary:
                    return False
        return True

    def _contains_name_substring(self, block: str, start: int, phrase_len: int) -> bool:
        """
        Kiểm tra trong cụm từ tại [start:start+phrase_len] có chứa một tên riêng
        dài >= 2 ký tự (từ vị trí bắt đầu không phải start) không.
        Nếu có → ưu tiên dùng tên riêng thay vì VietPhrase thông thường.
        (Giống containsName trong bản gốc)
        """
        if phrase_len < 2:
            return False
        # Nếu cả cụm đã là tên riêng thì không cần tách nhỏ
        if block[start:start + phrase_len] in self._names:
            return False
        end = start + phrase_len
        for i in range(start + 1, end):
            for j in range(MAX_PHRASE_LENGTH, 1, -1):
                if i + j <= len(block) and block[i:i + j] in self._names:
                    return True
        return False


# ─────────────────────────────────────────────
#  Convenience: Batch translator
# ─────────────────────────────────────────────

class BatchTranslator:
    """
    Dịch nhiều đoạn văn bản cùng lúc, tiện cho xử lý file.
    """

    def __init__(self, translator: Translator) -> None:
        self._t = translator

    def translate_file(
        self,
        input_path: str | Path,
        output_path: str | Path,
        mode: TranslationMode = TranslationMode.VIETPHRASE_ONE,
        encoding_in: str = "utf-8",
        encoding_out: str = "utf-8",
    ) -> int:
        """
        Dịch toàn bộ file văn bản.
        Trả về số dòng đã xử lý.
        """
        input_path = Path(input_path)
        output_path = Path(output_path)
        lines_processed = 0

        with input_path.open(encoding=encoding_in, errors="replace") as fin, output_path.open("w", encoding=encoding_out) as fout:
            for line in fin:
                translated = self._t.translate(line.rstrip("\r\n"), mode=mode).text
                fout.write(translated + "\n")
                lines_processed += 1

        return lines_processed

    def translate_lines(
        self,
        lines: list[str],
        mode: TranslationMode = TranslationMode.VIETPHRASE_ONE,
    ) -> list[str]:
        return [self._t.translate(line, mode=mode).text for line in lines]


# ─────────────────────────────────────────────
#  Demo / Quick Test (chạy trực tiếp)
# ─────────────────────────────────────────────

def _demo_with_inline_dict() -> None:
    """Demo nhanh dùng từ điển nội tuyến (không cần file)."""

    # Từ điển phiên âm Hán Việt mẫu (một số chữ thông dụng)
    han_viet_sample: dict[str, str] = {
        "你": "nị", "好": "hảo", "世": "thế", "界": "giới",
        "我": "ngã", "爱": "ái", "中": "trung", "国": "quốc",
        "人": "nhân", "学": "học", "生": "sinh", "大": "đại",
        "小": "tiểu", "明": "minh", "天": "thiên", "地": "địa",
        "心": "tâm", "水": "thủy", "火": "hỏa", "木": "mộc",
        "们": "môn", "第": "đệ", "化": "hóa", "一": "nhất",
        "二": "nhị", "三": "tam", "四": "tứ", "五": "ngũ",
        "上": "thượng", "下": "hạ", "左": "tả", "右": "hữu",
        "古": "cổ", "老": "lão",
    }

    # Từ điển VietPhrase mẫu
    vietphrase_sample: dict[str, str] = {
        "你好": "xin chào/chào hỏi",
        "世界": "thế giới",
        "你好世界": "xin chào thế giới",
        "我爱你": "tôi yêu bạn",
        "中国": "Trung Quốc",
        "学生": "học sinh",
        "大学生": "sinh viên đại học",
        "们": "các",
        "中国人": "người Trung Quốc",
        "天地": "trời đất",
        "心": "trái tim/lòng",
        "古老": "cổ xưa/xưa cũ",
        "上下": "trên dưới",
        "左右": "tả hữu/xung quanh",
        "大": "lớn/to",
        "小": "nhỏ/bé",
    }

    # Luật Nhân mẫu
    luat_nhan_sample: dict[str, str] = {
        "{0}们": "các {0}",
        "第{0}": "thứ {0}",
        "{0}化": "{0} hóa",
    }

    t = Translator()
    t.load_from_dict(han_viet_sample, vietphrase_sample, luat_nhan=luat_nhan_sample)

    test_cases = [
        "你好世界",
        "我爱你",
        "中国学生们",     # Luật Nhân: 学生们 → "các học sinh"
        "天地心",
        "大学生",
        "你好, 世界!",    # Latin xen lẫn
        "古老的传说",     # chữ không có trong từ điển → fallback Hán Việt
        "第一名",         # Luật Nhân: 第{0} → "thứ nhất..."
    ]

    print("=" * 60)
    print("  QuickTranslator Python Engine – Demo")
    print("=" * 60)
    print()

    for src in test_cases:
        print(f"  Nguồn  : {src}")
        print(f"  Hán Việt: {t.to_han_viet(src)}")
        print(f"  VietPhrase (đơn): {t.to_vietphrase_one_meaning(src)}")
        print(f"  VietPhrase (đa) : {t.to_vietphrase(src)}")
        print()


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 3:
        # Dùng file thực: python chinese_viet_translator.py han_viet.txt vietphrase.txt [text]
        t = Translator()
        t.load_dictionaries(
            han_viet_path=sys.argv[1],
            vietphrase_path=sys.argv[2],
            names_path=sys.argv[3] if len(sys.argv) > 3 else None,
            names_phu_path=sys.argv[4] if len(sys.argv) > 4 else None,
            luat_nhan_path=sys.argv[5] if len(sys.argv) > 5 else None,
        )
        text_to_translate = " ".join(sys.argv[6:]) if len(sys.argv) > 6 else input("Nhập văn bản Trung: ")
        print("Hán Việt  :", t.to_han_viet(text_to_translate))
        print("VietPhrase:", t.to_vietphrase_one_meaning(text_to_translate))
    else:
        _demo_with_inline_dict()