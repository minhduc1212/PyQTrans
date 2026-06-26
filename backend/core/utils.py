#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from .constants import FULLWIDTH_PUNCT_MAP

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

def tokenize_latin_chinese(text: str, is_chinese_fn) -> list[str]:
    """
    Tách chuỗi đầu vào thành các đoạn xen kẽ Latin / Chữ Hán.
    Ví dụ: "Hello 你好 world" → ["Hello ", "你好", " world"]
    """
    tokens: list[str] = []
    buf: list[str] = []
    in_chinese = False

    for ch in text:
        now_chinese = is_chinese_fn(ch)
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
