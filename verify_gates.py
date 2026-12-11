# -*- coding: utf-8 -*-
"""verify_gates.py — per-gate verification, one mechanical gate per acceptance criterion.

每闸一条 gate(name, ok, detail)；退出码 0=全过。
G1/G2/G3 check the raw evidence logs produced in the docker-compose environment;
G4 re-runs the AC4 comparison script; G5 checks the recorded pytest result.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"

results: list[tuple[str, bool, str]] = []


def gate(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))


def find_log(*keywords: str) -> Path | None:
    for p in sorted(EVIDENCE.glob("*.md")) + sorted(EVIDENCE.glob("*.txt")):
        text = p.read_text(encoding="utf-8", errors="replace")
        if all(k in text for k in keywords):
            return p
    return None


def main() -> None:
    drill = find_log("DRILL PASSED")
    clean = find_log("clean environment ready")
    # AC1: e2e passes in a single run in a clean environment, complete run log attached
    ok1 = (
        drill is not None
        and clean is not None
        and "baseline restored" in drill.read_text(encoding="utf-8", errors="replace")
    )
    gate(
        "G1-AC1 e2e single clean run with full log",
        ok1,
        f"drill_log={drill.name if drill else 'NOT FOUND in evidence/'} clean_env={clean.name if clean else 'NOT FOUND'}",
    )

    # AC2: member-roster rollback rejected with LATER_BATCH_EXISTS, visible in log
    ok2 = False
    detail2 = "NOT FOUND"
    if drill:
        text2 = drill.read_text(encoding="utf-8", errors="replace")
        ok2 = (
            "409" in text2
            and re.search(r'"code":\s*"LATER_BATCH_EXISTS"', text2) is not None
        )
        detail2 = drill.name
    gate("G2-AC2 LATER_BATCH_EXISTS with HTTP 409 in log", ok2, f"log={detail2}")

    # AC3: reverse-order rollback restores baseline (assertion line in the same drill log)
    ok3 = drill is not None and "baseline restored: all business tables match the pre-import counts" in drill.read_text(encoding="utf-8", errors="replace")
    gate("G3-AC3 baseline restored after reverse-order rollback", ok3, f"log={drill.name if drill else 'NOT FOUND'}")

    # AC4: issue-code quick-ref covers all codes (both set differences empty)
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_issue_codes.py")],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60,
    )
    gate("G4-AC4 manual vs code registry, empty set difference", r.returncode == 0, (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr).strip() else "no output")

    # pytest suite recorded in the verification log (real run output pasted there)
    vlog = (ROOT / "verification_log.md").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"(\d+) passed", vlog)
    no_pass_line = 'no "N passed" line in verification_log.md'
    gate(
        "G5 pytest suite against PostgreSQL 16 recorded",
        m is not None and int(m.group(1)) >= 8,
        f"recorded: {m.group(0) if m else no_pass_line}",
    )

    print("=" * 60)
    ok_all = True
    for name, ok, detail in results:
        ok_all = ok_all and ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}\n       {detail}")
    print("=" * 60)
    print("ALL GATES PASS" if ok_all else "GATES FAILED")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
