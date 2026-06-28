#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from .constants import (
    CJK_UNICODE_RANGE,
    MAX_PHRASE_LENGTH,
    FULLWIDTH_PUNCT_MAP,
    TranslationMode,
    WrapMode,
    Algorithm,
    CharRange,
    TranslationResult
)
from .utils import (
    to_narrow,
    to_titlecase_word,
    has_only_one_meaning,
    first_meaning,
    is_cjk,
    tokenize_latin_chinese
)
from .dict_loader import (
    load_key_value_dict,
    load_luat_nhan_dict
)
from .luat_nhan import LuatNhanEngine


class Translator:
    """
    Engine dịch Trung → Hán Việt / VietPhrase với cơ chế sửa lỗi lệch index qua dấu câu.
    """

    def __init__(self) -> None:
        # Từ điển phiên âm đơn chữ: 你 → "nị"
        self._han_viet: dict[str, str] = {}

        # VietPhrase = Names + VietPhrase gộp lại
        self._vietphrase: dict[str, str] = {}         # đa nghĩa
        self._vietphrase_one: dict[str, str] = {}     # chỉ nghĩa đầu

        # Từ điển Names riêng (tên nhân vật, địa danh)
        self._names: dict[str, str] = {}

        # VietPhrase nguyên bản không gộp Names
        self._vp_only: dict[str, str] = {}

        # Luật Nhân nguyên bản
        self._luat_nhan_raw: dict[str, str] = {}

        # Luật Nhân engine
        self._luat_nhan_engine: Optional[LuatNhanEngine] = None

        # Từ điển bổ sung CC-CEDICT và Thiều Chửu
        self._cedict: dict[str, list[dict]] = {}
        self._thieuchuu: dict[str, dict] = {}

        # Đường dẫn lưu từ điển để ghi đè / cập nhật
        self.han_viet_path: Optional[Path] = None
        self.vietphrase_path: Optional[Path] = None
        self.names_path: Optional[Path] = None
        self.names_phu_path: Optional[Path] = None
        self.luat_nhan_path: Optional[Path] = None
        self.encoding: str = "utf-8"

        self._is_loaded = False

    # ── Loading ──────────────────────────────

    def load_dictionaries(
        self,
        han_viet_path: str | Path,
        vietphrase_path: str | Path,
        names_path: Optional[str | Path] = None,
        names_phu_path: Optional[str | Path] = None,
        luat_nhan_path: Optional[str | Path] = None,
        cedict_path: Optional[str | Path] = None,
        thieuchuu_path: Optional[str | Path] = None,
        encoding: str = "utf-8",
    ) -> None:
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

        self._names = {**names_sec, **names_main}  # names_main ưu tiên hơn names_phu
        
        self._rebuild_vietphrase_cache()

        # Luật Nhân
        if luat_nhan_path:
            self._luat_nhan_raw = load_luat_nhan_dict(luat_nhan_path, encoding=encoding)
            self._luat_nhan_engine = LuatNhanEngine(self._luat_nhan_raw)
        else:
            self._luat_nhan_raw = {}
            self._luat_nhan_engine = None

        # Load CC-CEDICT & Thiều Chửu
        if cedict_path:
            self._load_cedict(cedict_path)
        if thieuchuu_path:
            self._load_thieuchuu(thieuchuu_path)

        self._is_loaded = True

    def _rebuild_vietphrase_cache(self) -> None:
        combined = {**self._vp_only, **self._names}
        self._vietphrase = dict(
            sorted(combined.items(), key=lambda kv: (-len(kv[0]), kv[0]))
        )
        self._vietphrase_one = {
            k: first_meaning(v) for k, v in self._vietphrase.items()
        }

    def _load_cedict(self, path: str | Path) -> None:
        path = Path(path)
        if not path.exists():
            return
        pattern = re.compile(r'^(\S+)\s+(\S+)\s+\[([^\]]+)\]\s+/(.+)/$')
        cedict = {}
        try:
            with path.open(encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    match = pattern.match(line)
                    if match:
                        trad, simp, pinyin, english = match.groups()
                        meanings = [m.strip() for m in english.split('/') if m.strip()]
                        entry = {
                            "traditional": trad,
                            "simplified": simp,
                            "pinyin": pinyin,
                            "meanings": meanings
                        }
                        if simp not in cedict:
                            cedict[simp] = []
                        cedict[simp].append(entry)
                        if trad != simp:
                            if trad not in cedict:
                                cedict[trad] = []
                            cedict[trad].append(entry)
            self._cedict = cedict
        except Exception as e:
            print(f"Error loading CC-CEDICT: {e}")

    def _load_thieuchuu(self, path: str | Path) -> None:
        path = Path(path)
        if not path.exists():
            return
        thieuchuu = {}
        try:
            with path.open(encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split("=", 1)
                    if len(parts) == 2:
                        char, content = parts[0], parts[1]
                        sub_parts = content.split(r"\n\t", 1)
                        header = sub_parts[0]
                        meanings_raw = sub_parts[1] if len(sub_parts) > 1 else ""
                        
                        pinyin = ""
                        pronunciation = header
                        pinyin_match = re.search(r'\[([^\]]+)\]', header)
                        if pinyin_match:
                            pinyin = pinyin_match.group(1)
                            pronunciation = header[:pinyin_match.start()].strip()
                            
                        meanings = meanings_raw.replace(r"\n\t", "\n").replace(r"\n", "\n")
                        
                        thieuchuu[char] = {
                            "char": char,
                            "pronunciation": pronunciation,
                            "pinyin": pinyin,
                            "explanation": meanings
                        }
            self._thieuchuu = thieuchuu
        except Exception as e:
            print(f"Error loading ThieuChuu: {e}")

    def _save_dictionary(self, path: Optional[Path], d: dict[str, str]) -> None:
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
        self._vp_only[key] = value
        self._rebuild_vietphrase_cache()
        self._save_dictionary(self.vietphrase_path, self._vp_only)

    def delete_vietphrase(self, key: str) -> bool:
        if key in self._vp_only:
            del self._vp_only[key]
            self._rebuild_vietphrase_cache()
            self._save_dictionary(self.vietphrase_path, self._vp_only)
            return True
        return False

    def add_or_update_name(self, key: str, value: str) -> None:
        self._names[key] = value
        self._rebuild_vietphrase_cache()
        self._save_dictionary(self.names_path, self._names)

    def delete_name(self, key: str) -> bool:
        if key in self._names:
            del self._names[key]
            self._rebuild_vietphrase_cache()
            self._save_dictionary(self.names_path, self._names)
            return True
        return False

    def add_or_update_han_viet(self, key: str, value: str) -> None:
        self._han_viet[key] = value
        self._save_dictionary(self.han_viet_path, self._han_viet)

    def delete_han_viet(self, key: str) -> bool:
        if key in self._han_viet:
            del self._han_viet[key]
            self._save_dictionary(self.han_viet_path, self._han_viet)
            return True
        return False

    def add_or_update_luat_nhan(self, key: str, value: str) -> None:
        self._luat_nhan_raw[key] = value
        self._luat_nhan_engine = LuatNhanEngine(self._luat_nhan_raw)
        self._save_dictionary(self.luat_nhan_path, self._luat_nhan_raw)

    def delete_luat_nhan(self, key: str) -> bool:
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
        return self._translate_full(chinese, TranslationMode.HAN_VIET, WrapMode.NONE, Algorithm.LONGEST_MATCH).text

    def to_vietphrase(
        self,
        chinese: str,
        wrap: WrapMode = WrapMode.BRACKET,
        algorithm: Algorithm = Algorithm.SMART,
        prioritize_names: bool = True,
    ) -> str:
        return self._translate_full(chinese, TranslationMode.VIETPHRASE, wrap, algorithm, prioritize_names).text

    def to_vietphrase_one_meaning(
        self,
        chinese: str,
        wrap: WrapMode = WrapMode.NONE,
        algorithm: Algorithm = Algorithm.SMART,
        prioritize_names: bool = True,
    ) -> str:
        return self._translate_full(chinese, TranslationMode.VIETPHRASE_ONE, wrap, algorithm, prioritize_names).text

    def translate(
        self,
        chinese: str,
        mode: TranslationMode = TranslationMode.VIETPHRASE_ONE,
        wrap: WrapMode = WrapMode.NONE,
        algorithm: Algorithm = Algorithm.SMART,
        prioritize_names: bool = True,
    ) -> TranslationResult:
        return self._translate_full(chinese, mode, wrap, algorithm, prioritize_names)

    def han_viet_char(self, ch: str) -> str:
        return self._han_viet.get(ch, ch)

    def is_chinese(self, ch: str) -> bool:
        return ch in self._han_viet or is_cjk(ch)

    def is_all_chinese(self, text: str) -> bool:
        return all(self.is_chinese(ch) for ch in text) if text else False

    # ── Standardization with index mapping ──────────────

    def standardize(self, text: str) -> str:
        return self.standardize_with_mapping(text)[0]

    def standardize_with_mapping(self, text: str) -> tuple[str, list[int]]:
        """
        Chuẩn hóa văn bản tiếng Trung và tạo bản đồ chỉ mục từ chuỗi chuẩn hóa về chuỗi gốc.
        """
        curr = [(ch, i) for i, ch in enumerate(text)]
        
        # 1. Áp dụng FULLWIDTH_PUNCT_MAP
        next_curr = []
        for ch, orig_idx in curr:
            if ch in FULLWIDTH_PUNCT_MAP:
                replacement = FULLWIDTH_PUNCT_MAP[ch]
                for rep_ch in replacement:
                    next_curr.append((rep_ch, orig_idx))
            else:
                next_curr.append((ch, orig_idx))
        curr = next_curr
        
        # 2. Áp dụng to_narrow (full-width ASCII -> half-width)
        next_curr = []
        for ch, orig_idx in curr:
            code = ord(ch)
            if 0xFF01 <= code <= 0xFF5E:
                narrow_ch = chr(code - 0xFF01 + 0x21)
                next_curr.append((narrow_ch, orig_idx))
            else:
                next_curr.append((ch, orig_idx))
        curr = next_curr
        
        # 3. Loại bỏ ký tự NUL (\x00)
        curr = [(ch, orig_idx) for ch, orig_idx in curr if ch != "\x00"]
        
        # 4. Chuẩn hóa double-space (collapsing consecutive spaces)
        next_curr = []
        for i, (ch, orig_idx) in enumerate(curr):
            if ch == " ":
                if i > 0 and next_curr[-1][0] == " ":
                    continue
            next_curr.append((ch, orig_idx))
        curr = next_curr
        
        # 5. Chèn khoảng trắng giữa Latin và Chinese
        if len(curr) >= 2:
            next_curr = []
            for i, (ch, orig_idx) in enumerate(curr):
                next_curr.append((ch, orig_idx))
                if i < len(curr) - 1:
                    next_ch, next_orig_idx = curr[i + 1]
                    is_ch_chinese = self.is_chinese(ch)
                    is_next_chinese = self.is_chinese(next_ch)
                    if (
                        is_ch_chinese
                        and not is_next_chinese
                        and next_ch not in {",", ".", ":", ";", '"', "'", "?", "!", ")", " ", "\n", "\t"}
                    ):
                        next_curr.append((" ", orig_idx))
                    elif (
                        not is_ch_chinese
                        and is_next_chinese
                        and ch not in {" ", "(", "\n", "\t", '"', "'"}
                    ):
                        next_curr.append((" ", orig_idx))
            curr = next_curr
            
        std_text = "".join(ch for ch, _ in curr)
        std_to_orig = [orig_idx for _, orig_idx in curr]
        
        return std_text, std_to_orig

    def _map_range_to_original(self, start: int, length: int, mapping: list[int], original_len: int) -> CharRange:
        if length <= 0:
            orig_start = mapping[start] if start < len(mapping) else original_len
            return CharRange(orig_start, 0)
        
        orig_start = mapping[start] if start < len(mapping) else original_len
        end_idx = start + length - 1
        orig_end = mapping[end_idx] if end_idx < len(mapping) else (original_len - 1)
        
        orig_start = max(0, min(orig_start, original_len))
        orig_end = max(0, min(orig_end, original_len - 1))
        
        if orig_end < orig_start:
            orig_end = orig_start
            
        return CharRange(orig_start, orig_end - orig_start + 1)

    def _collapse_spaces_and_strip_mapping(self, text: str) -> tuple[str, list[int]]:
        n = len(text)
        kept = [True] * n
        
        # 1. Identify leading spaces to strip
        for i in range(n):
            if text[i] == ' ':
                kept[i] = False
            else:
                break
                
        # 2. Identify trailing spaces to strip
        for i in range(n - 1, -1, -1):
            if not kept[i]:
                continue
            if text[i] == ' ':
                kept[i] = False
            else:
                break
                
        # 3. Identify double spaces to collapse
        last_was_space = False
        for i in range(n):
            if not kept[i]:
                continue
            if text[i] == ' ':
                if last_was_space:
                    kept[i] = False
                else:
                    last_was_space = True
            else:
                last_was_space = False
                
        cleaned_chars = []
        raw_to_clean = []
        current_clean_idx = 0
        
        for i in range(n):
            if kept[i]:
                cleaned_chars.append(text[i])
                raw_to_clean.append(current_clean_idx)
                current_clean_idx += 1
            else:
                raw_to_clean.append(current_clean_idx)
                
        cleaned_text = "".join(cleaned_chars)
        return cleaned_text, raw_to_clean

    def _map_output_range(self, r: CharRange, raw_to_clean: list[int], cleaned_len: int) -> CharRange:
        if r.length <= 0:
            new_start = raw_to_clean[r.start] if r.start < len(raw_to_clean) else cleaned_len
            return CharRange(new_start, 0)
            
        new_start = raw_to_clean[r.start] if r.start < len(raw_to_clean) else cleaned_len
        end_idx = r.start + r.length - 1
        new_end = raw_to_clean[end_idx] if end_idx < len(raw_to_clean) else (cleaned_len - 1)
        
        new_start = max(0, min(new_start, cleaned_len))
        new_end = max(0, min(new_end, cleaned_len - 1))
        
        if new_end < new_start:
            new_end = new_start
            
        return CharRange(new_start, new_end - new_start + 1)

    # ── Core translation ──────────────────────

    def _translate_full(
        self,
        chinese: str,
        mode: TranslationMode,
        wrap: WrapMode,
        algorithm: Algorithm,
        prioritize_names: bool = True,
    ) -> TranslationResult:
        std_text, std_to_orig = self.standardize_with_mapping(chinese)
        tokens = tokenize_latin_chinese(std_text, self.is_chinese)

        parts: list[str] = []
        src_ranges: list[CharRange] = []
        out_ranges: list[CharRange] = []
        untranslated: list[str] = []

        out_offset = 0
        src_offset = 0
        last_word = ""

        for token in tokens:
            if not token:
                continue
            if self.is_chinese(token[0]):
                result_block, s_ranges, o_ranges, unk, last_word = self._translate_block(
                    token, mode, wrap, algorithm, prioritize_names, last_word
                )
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
                last_word += token
            src_offset += len(token)

        full_text = "".join(parts)
        cleaned_text, raw_to_clean = self._collapse_spaces_and_strip_mapping(full_text)

        # Map src_ranges back to the original text indices
        mapped_src_ranges = []
        for r in src_ranges:
            mapped_src_ranges.append(self._map_range_to_original(r.start, r.length, std_to_orig, len(chinese)))

        # Map out_ranges to match the cleaned space-collapsed text
        mapped_out_ranges = []
        for r in out_ranges:
            mapped_out_ranges.append(self._map_output_range(r, raw_to_clean, len(cleaned_text)))

        return TranslationResult(cleaned_text, mapped_src_ranges, mapped_out_ranges, untranslated)

    def _translate_block(
        self,
        block: str,
        mode: TranslationMode,
        wrap: WrapMode,
        algorithm: Algorithm,
        prioritize_names: bool,
        last_word: str = "",
    ) -> tuple[str, list[CharRange], list[CharRange], list[str], str]:
        if mode == TranslationMode.HAN_VIET:
            text, src_ranges, out_ranges, untranslated = self._translate_han_viet_block(block)
            return text, src_ranges, out_ranges, untranslated, last_word + text

        # 1. Tìm tất cả các khớp Name trong block
        name_matches: list[tuple[int, int, str]] = []
        i = 0
        n = len(block)
        while i < n:
            matched = False
            for j in range(min(MAX_PHRASE_LENGTH, n - i), 1, -1):
                phrase = block[i:i + j]
                if phrase in self._names:
                    name_matches.append((i, j, self._names[phrase]))
                    i += j
                    matched = True
                    break
            if not matched:
                i += 1

        # 2. Phân chia block thành các đoạn: Tên riêng (name) hoặc Khoảng trống (gap)
        segments: list[tuple[str, int, int, Optional[str]]] = []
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

        out_pos = 0

        vp_dict = (
            self._vp_only if mode == TranslationMode.VIETPHRASE
            else {k: first_meaning(v) for k, v in self._vp_only.items()}
        )

        for seg_type, start, length, trans in segments:
            if seg_type == 'name':
                t_word = first_meaning(trans) if mode == TranslationMode.VIETPHRASE_ONE else trans
                src_ranges.append(CharRange(start, length))
                
                formatted, last_word = self._format_word(t_word, last_word, wrap, mode)
                out_ranges.append(CharRange(out_pos, len(formatted)))
                parts.append(formatted)
                out_pos += len(formatted)
                
                if start + length < n and self.is_chinese(block[start + length]):
                    parts.append(" ")
                    last_word += " "
                    out_pos += 1
            else:
                block_gap = block[start : start + length]
                i_gap = 0
                n_gap = len(block_gap)
                
                while i_gap < n_gap:
                    matched_gap = False
                    for j in range(min(MAX_PHRASE_LENGTH, n_gap - i_gap), 0, -1):
                        phrase = block_gap[i_gap : i_gap + j]
                        
                        if phrase in vp_dict:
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

        return "".join(parts), src_ranges, out_ranges, untranslated, last_word

    def _translate_han_viet_block(
        self,
        block: str,
    ) -> tuple[str, list[CharRange], list[CharRange], list[str]]:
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
        use_bracket = (
            wrap == WrapMode.BRACKET
            and mode == TranslationMode.VIETPHRASE
            and not has_only_one_meaning(translation)
        )

        word = ("[" + translation + "]") if use_bracket else translation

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
        if phrase_len < 2:
            return True

        threshold = phrase_len
        end = start + phrase_len - 1

        for i in range(start + 1, end + 1):
            for j in range(MAX_PHRASE_LENGTH, threshold, -1):
                if i + j <= len(block) and block[i:i + j] in dictionary:
                    return False
        return True


class BatchTranslator:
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
