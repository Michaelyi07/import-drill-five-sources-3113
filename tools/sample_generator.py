# -*- coding: utf-8 -*-
"""Fictional sample data generator (S2 dependency stub).

This ticket depends on the S2 sample-data generator; per the unified technical
conventions the dependency is stubbed locally and the integration point is
documented in the README. Running this script with no arguments writes the
generator's DEFAULT output to data/samples/*.csv + data/answer_key.json.

All data is fictional; no real person or enterprise information; no client name.
Row numbers in answer_key.json are 1-based data-row indexes (CSV header excluded).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "samples"

MEMBERS_HEADER = ["member_no", "name", "phone", "email", "member_level", "joined_date"]
CONTRACTS_HEADER = ["contract_no", "member_no", "enterprise_name", "contract_type", "amount_cents", "signed_date", "expire_date"]
LEASES_HEADER = ["lease_no", "contract_no", "space_code", "monthly_rent_cents", "start_date", "end_date"]
ACTIVITIES_HEADER = ["activity_no", "member_no", "activity_type", "held_date", "points_delta"]
INTERACTIONS_HEADER = ["interaction_no", "member_no", "channel", "interacted_at", "summary"]


def members_rows() -> list[list]:
    rows = []
    for i in range(1, 31):
        member_no = f"M-{i:04d}"
        if i == 7:
            # planted defect E_MISSING_REQUIRED: empty name
            rows.append([member_no, "", "13800000007", f"member{i}@example.test", "gold", "2025-03-1%d" % (i % 10)])
        elif i == 12:
            # planted defect E_DUP_NATURAL_KEY: duplicates row 3's member_no
            rows.append(["M-0003", f"成员{i:02d}", "13800000012", f"member{i}@example.test", "silver", "2025-06-12"])
        elif i == 18:
            # planted defect E_INVALID_PHONE: warn only
            rows.append([member_no, f"成员{i:02d}", "13X-0000-0018", f"member{i}@example.test", "bronze", "2025-09-18"])
        else:
            level = ["gold", "silver", "bronze"][i % 3]
            rows.append([member_no, f"成员{i:02d}", f"138{i:08d}", f"member{i}@example.test", level, "2025-%02d-%02d" % ((i % 12) + 1, (i % 28) + 1)])
    return rows


def contracts_rows() -> list[list]:
    rows = []
    for i in range(1, 25):
        contract_no = f"CT-{i:04d}"
        # member_no ref: rows 7/12 reference members that the member_roster file
        # rejects (planted defects), so remap to the next existing member
        mem = i + 1 if i in (7, 12) else i
        if i == 5:
            # planted defect E_UNKNOWN_MEMBER_REF
            rows.append([contract_no, "M-9999", f"企业{i:02d}号", "venue_service", "1980000", "2025-04-05", "2026-04-04"])
        elif i == 11:
            # planted defect E_AMOUNT_NOT_INTEGER_CENTS: decimal amount
            rows.append([contract_no, f"M-{mem:04d}", f"企业{i:02d}号", "venue_service", "1280.50", "2025-07-11", "2026-07-10"])
        elif i == 16:
            # planted defect W_AMOUNT_NEGATIVE: warn only (refund-style entry)
            rows.append([contract_no, f"M-{mem:04d}", f"企业{i:02d}号", "refund_adjustment", "-5000", "2025-10-16", "2026-10-15"])
        else:
            rows.append([contract_no, f"M-{mem:04d}", f"企业{i:02d}号", "venue_service", str(120000 + i * 1000), "2025-%02d-%02d" % ((i % 10) + 1, (i % 20) + 1), "2026-%02d-%02d" % ((i % 10) + 1, (i % 20) + 1)])
    return rows


def leases_rows() -> list[list]:
    rows = []
    for i in range(1, 21):
        lease_no = f"LS-{i:04d}"
        # contract_no ref: rows 5/11 reference contracts that the contracts file
        # rejects (planted defects), so remap to the next existing contract
        ct = i + 1 if i in (5, 11) else i
        if i == 6:
            # planted defect E_UNKNOWN_CONTRACT_REF
            rows.append([lease_no, "CT-9999", f"SP-{i:03d}", "1500000", "2025-05-06", "2026-05-05"])
        elif i == 14:
            # planted defect E_DATE_RANGE_INVALID: end before start
            rows.append([lease_no, f"CT-{ct:04d}", f"SP-{i:03d}", "980000", "2025-09-14", "2025-01-13"])
        else:
            rows.append([lease_no, f"CT-{ct:04d}", f"SP-{i:03d}", str(88000 + i * 500), "2025-%02d-%02d" % ((i % 10) + 1, (i % 20) + 1), "2026-%02d-%02d" % ((i % 10) + 1, (i % 20) + 1)])
    return rows


def activities_rows() -> list[list]:
    rows = []
    for i in range(1, 19):
        activity_no = f"AC-{i:04d}"
        mem = i + 1 if i in (7, 12) else i  # remap around the rejected member rows
        if i == 9:
            # planted defect W_FUTURE_DATE: warn only (2099: stays future for the
            # whole acceptance window, so the default-output profile is stable)
            rows.append([activity_no, f"M-{mem:04d}", "roadshow", "2099-06-01", "200"])
        elif i == 13:
            # planted defect E_UNKNOWN_MEMBER_REF
            rows.append([activity_no, "M-8888", "salon", "2025-08-13", "100"])
        else:
            rows.append([activity_no, f"M-{mem:04d}", ["roadshow", "salon", "training"][i % 3], "2025-%02d-%02d" % ((i % 12) + 1, (i % 28) + 1), str(50 + i)])
    return rows


def interactions_rows() -> list[list]:
    rows = []
    for i in range(1, 23):
        interaction_no = f"IT-{i:04d}"
        mem = i + 1 if i in (7, 12) else i  # remap around the rejected member rows
        if i == 4:
            # planted defect E_MISSING_REQUIRED: empty channel
            rows.append([interaction_no, f"M-{mem:04d}", "", "2025-11-04T10:30:00", "电话回访"])
        elif i == 20:
            # planted defect E_UNKNOWN_MEMBER_REF
            rows.append([interaction_no, "M-7777", "wechat", "2025-11-20T15:00:00", "微信群答疑"])
        else:
            rows.append([interaction_no, f"M-{mem:04d}", ["phone", "wechat", "visit"][i % 3], "2025-%02d-%02dT09:30:00" % ((i % 12) + 1, (i % 28) + 1), f"互动记录{i:02d}"])
    return rows


ANSWER_KEY = {
    "members.csv": {
        "planted_defects": [
            {"row": 7, "code": "E_MISSING_REQUIRED", "severity": "fail"},
            {"row": 12, "code": "E_DUP_NATURAL_KEY", "severity": "fail"},
            {"row": 18, "code": "E_INVALID_PHONE", "severity": "warn"},
        ]
    },
    "contracts.csv": {
        "planted_defects": [
            {"row": 5, "code": "E_UNKNOWN_MEMBER_REF", "severity": "fail"},
            {"row": 11, "code": "E_AMOUNT_NOT_INTEGER_CENTS", "severity": "fail"},
            {"row": 16, "code": "W_AMOUNT_NEGATIVE", "severity": "warn"},
        ]
    },
    "leases.csv": {
        "planted_defects": [
            {"row": 6, "code": "E_UNKNOWN_CONTRACT_REF", "severity": "fail"},
            {"row": 14, "code": "E_DATE_RANGE_INVALID", "severity": "fail"},
        ]
    },
    "activities.csv": {
        "planted_defects": [
            {"row": 9, "code": "W_FUTURE_DATE", "severity": "warn"},
            {"row": 13, "code": "E_UNKNOWN_MEMBER_REF", "severity": "fail"},
        ]
    },
    "interactions.csv": {
        "planted_defects": [
            {"row": 4, "code": "E_MISSING_REQUIRED", "severity": "fail"},
            {"row": 20, "code": "E_UNKNOWN_MEMBER_REF", "severity": "fail"},
        ]
    },
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    files = [
        ("members.csv", MEMBERS_HEADER, members_rows()),
        ("contracts.csv", CONTRACTS_HEADER, contracts_rows()),
        ("leases.csv", LEASES_HEADER, leases_rows()),
        ("activities.csv", ACTIVITIES_HEADER, activities_rows()),
        ("interactions.csv", INTERACTIONS_HEADER, interactions_rows()),
    ]
    for name, header, rows in files:
        with (OUT_DIR / name).open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(header)
            writer.writerows(rows)
        print(f"wrote {name}: {len(rows)} data rows")
    (OUT_DIR / "answer_key.json").write_text(
        json.dumps(ANSWER_KEY, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote answer_key.json")
    # answer_key rows must point at real rows; fail loudly if the fixture drifts
    for name, _, rows in files:
        for d in ANSWER_KEY[name]["planted_defects"]:
            assert 1 <= d["row"] <= len(rows), f"answer_key row out of range for {name}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
