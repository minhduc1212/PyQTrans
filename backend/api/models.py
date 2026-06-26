#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pydantic import BaseModel
from typing import List, Optional

class TranslateRequest(BaseModel):
    text: str
    mode: str = "vietphrase_one"  # vietphrase_one, vietphrase, han_viet
    wrap: str = "none"             # none, bracket
    algorithm: str = "smart"      # smart, longest_match
    prioritize_names: bool = True

class CharRangeModel(BaseModel):
    start: int
    length: int

class InteractiveToken(BaseModel):
    id: int
    chinese: str
    vietphrase: str
    han_viet: str
    is_chinese: bool
    src_start: int
    src_len: int

class TranslateResponse(BaseModel):
    text: str
    source_ranges: List[CharRangeModel]
    output_ranges: List[CharRangeModel]
    untranslated: List[str]
    tokens: List[InteractiveToken]


class DictUpdateRequest(BaseModel):
    key: str
    value: str

class DictDeleteRequest(BaseModel):
    key: str

class DictSearchResponseItem(BaseModel):
    key: str
    value: str
    dict_type: str  # names, vietphrase, han_viet, luat_nhan

class DictStats(BaseModel):
    names_count: int
    vietphrase_count: int
    han_viet_count: int
    luat_nhan_count: int
