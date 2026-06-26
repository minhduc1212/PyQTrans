#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional

from ..core.translator_instance import translator
from ..core.constants import TranslationMode, WrapMode, Algorithm
from .models import (
    TranslateRequest, TranslateResponse, CharRangeModel,
    DictUpdateRequest, DictSearchResponseItem, DictStats
)

router = APIRouter(prefix="/api")

@router.post("/translate", response_model=TranslateResponse)
def api_translate(req: TranslateRequest):
    # Map string mode to Enum
    mode_map = {
        "han_viet": TranslationMode.HAN_VIET,
        "vietphrase": TranslationMode.VIETPHRASE,
        "vietphrase_one": TranslationMode.VIETPHRASE_ONE,
    }
    mode = mode_map.get(req.mode)
    if not mode:
        raise HTTPException(status_code=400, detail=f"Invalid translation mode: {req.mode}")

    # Map wrap mode to Enum
    wrap_map = {
        "none": WrapMode.NONE,
        "bracket": WrapMode.BRACKET,
    }
    wrap = wrap_map.get(req.wrap)
    if wrap is None:
        raise HTTPException(status_code=400, detail=f"Invalid wrap mode: {req.wrap}")

    # Map algorithm to Enum
    algo_map = {
        "smart": Algorithm.SMART,
        "longest_match": Algorithm.LONGEST_MATCH,
    }
    algo = algo_map.get(req.algorithm)
    if algo is None:
        raise HTTPException(status_code=400, detail=f"Invalid algorithm: {req.algorithm}")

    try:
        res = translator.translate(
            req.text,
            mode=mode,
            wrap=wrap,
            algorithm=algo,
            prioritize_names=req.prioritize_names
        )
        
        # Convert CharRange objects to CharRangeModel pydantic models
        src_models = [CharRangeModel(start=r.start, length=r.length) for r in res.source_ranges]
        out_models = [CharRangeModel(start=r.start, length=r.length) for r in res.output_ranges]
        
        # Build interactive tokens by segmenting the output text res.text
        tokens = []
        last_src_idx = 0
        last_out_idx = 0
        token_id = 0
        
        # Sort ranges to ensure they are sequential by output start position
        paired_ranges = sorted(
            zip(res.source_ranges, res.output_ranges),
            key=lambda x: x[1].start
        )
        
        for src_r, out_r in paired_ranges:
            # If there is a gap in the output text
            if out_r.start > last_out_idx:
                gap_out_text = res.text[last_out_idx : out_r.start]
                
                # Corresponding source gap in the Chinese text
                gap_src_start = last_src_idx
                gap_src_len = src_r.start - last_src_idx
                if gap_src_len < 0:
                    gap_src_len = 0
                    
                gap_src_text = req.text[gap_src_start : gap_src_start + gap_src_len]
                
                tokens.append({
                    "id": token_id,
                    "chinese": gap_src_text if gap_src_text else "",
                    "vietphrase": gap_out_text,
                    "han_viet": gap_out_text,
                    "is_chinese": False,
                    "src_start": gap_src_start,
                    "src_len": gap_src_len
                })
                token_id += 1
            
            chinese_word = req.text[src_r.start : src_r.start + src_r.length]
            vp_word = res.text[out_r.start : out_r.start + out_r.length]
            hv_word = translator.to_han_viet(chinese_word)
            
            tokens.append({
                "id": token_id,
                "chinese": chinese_word,
                "vietphrase": vp_word,
                "han_viet": hv_word,
                "is_chinese": True,
                "src_start": src_r.start,
                "src_len": src_r.length
            })
            token_id += 1
            last_src_idx = src_r.start + src_r.length
            last_out_idx = out_r.start + out_r.length
            
        # Add final gap if any
        if last_out_idx < len(res.text):
            gap_out_text = res.text[last_out_idx:]
            gap_src_start = last_src_idx
            gap_src_len = len(req.text) - last_src_idx
            gap_src_text = req.text[gap_src_start:]
            
            tokens.append({
                "id": token_id,
                "chinese": gap_src_text if gap_src_text else "",
                "vietphrase": gap_out_text,
                "han_viet": gap_out_text,
                "is_chinese": False,
                "src_start": gap_src_start,
                "src_len": gap_src_len
            })
        
        return TranslateResponse(
            text=res.text,
            source_ranges=src_models,
            output_ranges=out_models,
            untranslated=res.untranslated,
            tokens=tokens
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Translation error: {str(e)}")


@router.get("/dict/stats", response_model=DictStats)
def get_dict_stats():
    return DictStats(
        names_count=len(translator._names),
        vietphrase_count=len(translator._vp_only),
        han_viet_count=len(translator._han_viet),
        luat_nhan_count=len(translator._luat_nhan_raw)
    )


@router.get("/dict/search", response_model=List[DictSearchResponseItem])
def search_dict(
    q: Optional[str] = Query(None),
    dict_type: Optional[str] = Query(None, description="names, vietphrase, han_viet, luat_nhan"),
    limit: int = Query(100, ge=1, le=500)
):
    results: List[DictSearchResponseItem] = []
    q_lower = q.lower().strip() if q else ""

    # Dictionaries to search
    dicts_to_search = {}
    if dict_type:
        if dict_type == "names":
            dicts_to_search["names"] = translator._names
        elif dict_type == "vietphrase":
            dicts_to_search["vietphrase"] = translator._vp_only
        elif dict_type == "han_viet":
            dicts_to_search["han_viet"] = translator._han_viet
        elif dict_type == "luat_nhan":
            dicts_to_search["luat_nhan"] = translator._luat_nhan_raw
        else:
            raise HTTPException(status_code=400, detail=f"Invalid dict type: {dict_type}")
    else:
        dicts_to_search = {
            "names": translator._names,
            "vietphrase": translator._vp_only,
            "han_viet": translator._han_viet,
            "luat_nhan": translator._luat_nhan_raw
        }

    for d_type, d_dict in dicts_to_search.items():
        for k, v in d_dict.items():
            if len(results) >= limit:
                break
            
            # If query is empty, match everything (for browsing)
            if not q_lower or q_lower in k.lower() or q_lower in v.lower():
                results.append(DictSearchResponseItem(key=k, value=v, dict_type=d_type))

        if len(results) >= limit:
            break

    return results


@router.post("/dict/{dict_type}")
def update_dict_entry(dict_type: str, entry: DictUpdateRequest):
    key = entry.key.strip()
    value = entry.value.strip()

    if not key or not value:
        raise HTTPException(status_code=400, detail="Key and value cannot be empty")

    try:
        if dict_type == "names":
            translator.add_or_update_name(key, value)
        elif dict_type == "vietphrase":
            translator.add_or_update_vietphrase(key, value)
        elif dict_type == "han_viet":
            translator.add_or_update_han_viet(key, value)
        elif dict_type == "luat_nhan":
            translator.add_or_update_luat_nhan(key, value)
        else:
            raise HTTPException(status_code=400, detail=f"Invalid dict type: {dict_type}")
            
        return {"status": "success", "message": f"Updated entry in {dict_type}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update entry: {str(e)}")


@router.delete("/dict/{dict_type}")
def delete_dict_entry(dict_type: str, key: str = Query(...)):
    key = key.strip()
    if not key:
        raise HTTPException(status_code=400, detail="Key cannot be empty")

    try:
        deleted = False
        if dict_type == "names":
            deleted = translator.delete_name(key)
        elif dict_type == "vietphrase":
            deleted = translator.delete_vietphrase(key)
        elif dict_type == "han_viet":
            deleted = translator.delete_han_viet(key)
        elif dict_type == "luat_nhan":
            deleted = translator.delete_luat_nhan(key)
        else:
            raise HTTPException(status_code=400, detail=f"Invalid dict type: {dict_type}")

        if not deleted:
            raise HTTPException(status_code=404, detail=f"Key '{key}' not found in {dict_type}")

        return {"status": "success", "message": f"Deleted key '{key}' from {dict_type}"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete entry: {str(e)}")
