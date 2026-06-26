#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from enum import Enum, auto
from dataclasses import dataclass, field

CJK_UNICODE_RANGE = (0x4E00, 0x9FFF)
MAX_PHRASE_LENGTH = 20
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

class TranslationMode(Enum):
    HAN_VIET = auto()          # Phiên âm Hán Việt từng chữ
    VIETPHRASE = auto()        # VietPhrase đa nghĩa
    VIETPHRASE_ONE = auto()    # VietPhrase đơn nghĩa (lấy nghĩa đầu)

class WrapMode(Enum):
    NONE = 0     # không bọc dấu ngoặc
    BRACKET = 1  # bọc [ ] quanh từ nhiều nghĩa

class Algorithm(Enum):
    LONGEST_MATCH = 0  # Greedy longest-match
    SMART = 2          # Kiểm tra "longest phrase in sentence" trước khi chấp nhận

@dataclass
class CharRange:
    """Vị trí và độ dài của một đoạn trong chuỗi."""
    start: int
    length: int

    def to_dict(self) -> dict:
        return {"start": self.start, "length": self.length}

@dataclass
class TranslationResult:
    """Kết quả dịch đầy đủ kèm metadata."""
    text: str                               # văn bản đã dịch
    source_ranges: list[CharRange] = field(default_factory=list)   # vị trí chữ Hán trong nguồn
    output_ranges: list[CharRange] = field(default_factory=list)   # vị trí tương ứng trong bản dịch
    untranslated: list[str] = field(default_factory=list)          # các chữ không tìm được
