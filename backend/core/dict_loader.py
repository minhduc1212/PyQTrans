#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path

def load_key_value_dict(
    path: str | Path,
    sep: str = "=",
    encoding: str = "utf-8",
    sort_by_length_desc: bool = True,
) -> dict[str, str]:
    """
    Đọc file từ điển dạng KEY=VALUE (mỗi dòng).
    Dòng bắt đầu bằng # được bỏ qua (comment).
    Sắp xếp theo độ dài key giảm dần.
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
        return dict(sorted(raw.items(), key=lambda kv: (-len(kv[0]), kv[0])))
    return raw

def load_luat_nhan_dict(path: str | Path, encoding: str = "utf-8") -> dict[str, str]:
    """
    Đọc file Luật Nhân.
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
        is_wildcard_edge = 1 if (k.startswith("{0}") or k.endswith("{0}")) else 0
        return (is_wildcard_edge, -len(k), k)

    return dict(sorted(raw.items(), key=sort_key))
