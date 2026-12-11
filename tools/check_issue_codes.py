# -*- coding: utf-8 -*-
"""AC4 checker: the operations manual's issue-code quick-reference table must cover
every issue code defined in the code (both directions of the set difference empty).

Codes are parsed from backend/app/issues.py via AST (the single registry); manual
codes are parsed from docs/OPERATIONS_MANUAL.md table rows `| <CODE> | ... |`.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")

TABLE_ROW_RE = re.compile(r"^\|\s*([A-Z][A-Z0-9_]+)\s*\|", re.MULTILINE)


def codes_from_source() -> set[str]:
    tree = ast.parse((ROOT / "backend" / "app" / "issues.py").read_text(encoding="utf-8"))
    codes: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name) and target.id == "ISSUE_CODES" and isinstance(value, ast.Dict):
                for key in value.keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        codes.add(key.value)
    return codes


def codes_from_manual() -> set[str]:
    text = (ROOT / "docs" / "OPERATIONS_MANUAL.md").read_text(encoding="utf-8")
    start = text.find("问题代码速查表")
    if start < 0:
        raise SystemExit("operations manual has no quick-reference table section (问题代码速查表)")
    section = text[start:]
    return set(TABLE_ROW_RE.findall(section))


def main() -> int:
    src = codes_from_source()
    man = codes_from_manual()
    missing_in_manual = sorted(src - man)
    unknown_in_manual = sorted(man - src)
    print(f"codes in source registry : {len(src)}")
    print(f"codes in manual table    : {len(man)}")
    print(f"missing in manual        : {missing_in_manual or '[]'}")
    print(f"unknown in manual        : {unknown_in_manual or '[]'}")
    if missing_in_manual or unknown_in_manual:
        print("FAIL: set difference is not empty in both directions")
        return 1
    print("PASS: manual quick-reference covers all codes; set difference empty in both directions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
