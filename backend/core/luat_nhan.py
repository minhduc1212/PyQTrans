#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
from typing import Optional

class LuatNhanEngine:
    """
    Xử lý "Luật Nhân" (multiplication rules).
    """

    def __init__(self, luat_nhan: dict[str, str]) -> None:
        self._rules: list[tuple[re.Pattern, str, str]] = []
        for pattern, template in luat_nhan.items():
            regex_str = re.escape(pattern).replace(r"\{0\}", r"(.+?)")
            try:
                compiled = re.compile("^" + regex_str + "$")
                self._rules.append((compiled, template, pattern))
            except re.error:
                pass

    def match(self, chinese: str, dictionary: dict[str, str]) -> Optional[str]:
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
        for compiled, template, _raw_pattern in self._rules:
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
