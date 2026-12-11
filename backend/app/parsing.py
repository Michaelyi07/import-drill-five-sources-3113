# -*- coding: utf-8 -*-
"""CSV parsing + per-category validation. Single place where every issue code is raised."""
from __future__ import annotations

import csv
import datetime
import os
import re
from pathlib import Path

from .issues import CATEGORY_ORDER

# fictional org/site the sample data belongs to (fixed UUIDs from the generator)
DEFAULT_ORG_ID = "11111111-1111-4111-8111-111111111111"
DEFAULT_SITE_ID = "22222222-2222-4222-8222-222222222222"

PHONE_RE = re.compile(r"^1[3-9]\d{9}$")

CATEGORIES: dict[str, dict] = {
    "member_roster": {
        "file": "members.csv",
        "table": "member_roster",
        "natural_key": "member_no",
        "required": ["member_no", "name", "phone"],
        "optional": ["email"],
        "date_cols": ["joined_date"],
        "money_cols": [],
        "int_cols": [],
        "member_ref": None,
        "contract_ref": None,
        "range_pair": None,
    },
    "contract_ledger": {
        "file": "contracts.csv",
        "table": "contract_ledger",
        "natural_key": "contract_no",
        "required": ["contract_no", "member_no", "enterprise_name", "contract_type", "amount_cents", "signed_date", "expire_date"],
        "optional": [],
        "date_cols": ["signed_date", "expire_date"],
        "money_cols": ["amount_cents"],
        "int_cols": [],
        "member_ref": "member_no",
        "contract_ref": None,
        "range_pair": None,
    },
    "lease_ledger": {
        "file": "leases.csv",
        "table": "lease_ledger",
        "natural_key": "lease_no",
        "required": ["lease_no", "contract_no", "space_code", "monthly_rent_cents", "start_date", "end_date"],
        "optional": [],
        "date_cols": ["start_date", "end_date"],
        "money_cols": ["monthly_rent_cents"],
        "int_cols": [],
        "member_ref": None,
        "contract_ref": "contract_no",
        "range_pair": ("start_date", "end_date"),
    },
    "activity_record": {
        "file": "activities.csv",
        "table": "activity_record",
        "natural_key": "activity_no",
        "required": ["activity_no", "member_no", "activity_type", "held_date", "points_delta"],
        "optional": [],
        "date_cols": ["held_date"],
        "money_cols": [],
        "int_cols": ["points_delta"],
        "member_ref": "member_no",
        "contract_ref": None,
        "range_pair": None,
    },
    "interaction_record": {
        "file": "interactions.csv",
        "table": "interaction_record",
        "natural_key": "interaction_no",
        "required": ["interaction_no", "member_no", "channel"],
        "optional": ["summary"],
        "date_cols": [],
        "datetime_cols": ["interacted_at"],
        "money_cols": [],
        "int_cols": [],
        "member_ref": "member_no",
        "contract_ref": None,
        "range_pair": None,
    },
}

FUTURE_GRACE_DAYS = 1  # W_FUTURE_DATE threshold: business date more than 1 day ahead


def data_dir() -> Path:
    from . import config

    return Path(config.IMPORT_DATA_DIR)


def read_rows(source_file: str) -> list[dict]:
    """Read a CSV file, attach 1-based row_number (header excluded)."""
    path = data_dir() / source_file
    if not path.is_file():
        raise FileNotFoundError(f"source file not found: {source_file}")
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        out = []
        for i, row in enumerate(reader, start=1):
            row["row_number"] = i
            out.append({k: (v.strip() if isinstance(v, str) else v) for k, v in row.items()})
    return out


def _parse_date(value: str):
    return datetime.date.fromisoformat(value)


def _parse_datetime(value: str):
    return datetime.datetime.fromisoformat(value)


def validate_category(
    category: str,
    rows: list[dict],
    member_exists=None,
    contract_exists=None,
    today: datetime.date | None = None,
) -> dict:
    """Validate parsed rows. Returns {"issues": [...], "applied": [...], "skipped": n,
    "warned": n, "total": n}. Rows with any fail-severity issue are excluded from applied.

    member_exists/contract_exists: callables str -> bool checking non-soft-deleted refs
    in the DB (None = skip the ref check, used by unit tests).
    """
    spec = CATEGORIES[category]
    today = today or datetime.date.today()
    issues: list[dict] = []

    def add(row, code, message):
        from .issues import ISSUE_CODES

        issues.append(
            {
                "row_number": row["row_number"],
                "issue_code": code,
                "severity": ISSUE_CODES[code]["severity"],
                "message": message,
            }
        )

    seen_keys: set[str] = set()
    applied: list[dict] = []
    warned_rows: set[int] = set()

    for row in rows:
        row_fail = False
        # required fields
        for col in spec["required"]:
            if not row.get(col):
                add(row, "E_MISSING_REQUIRED", f"required column '{col}' is empty")
                row_fail = True
        # natural key duplication within the file
        key = row.get(spec["natural_key"], "")
        if key:
            if key in seen_keys:
                add(row, "E_DUP_NATURAL_KEY", f"{spec['natural_key']} '{key}' duplicates an earlier row in the file")
                row_fail = True
            seen_keys.add(key)
        # phone format (warn, row still imported)
        if category == "member_roster" and row.get("phone"):
            if not PHONE_RE.match(row["phone"]):
                add(row, "E_INVALID_PHONE", f"phone '{row['phone']}' does not match 1[3-9]xxxxxxxxx")
                warned_rows.add(row["row_number"])
        # money: integer cents
        for col in spec["money_cols"]:
            raw = row.get(col, "")
            if raw:
                try:
                    val = int(raw)
                except ValueError:
                    add(row, "E_AMOUNT_NOT_INTEGER_CENTS", f"{col}='{raw}' is not an integer number of cents")
                    row_fail = True
                    continue
                if val < 0:
                    add(row, "W_AMOUNT_NEGATIVE", f"{col}={val} is negative")
                    warned_rows.add(row["row_number"])
        # plain int columns
        for col in spec.get("int_cols", []):
            raw = row.get(col, "")
            if raw:
                try:
                    int(raw)
                except ValueError:
                    add(row, "E_MISSING_REQUIRED", f"{col}='{raw}' is not an integer")
                    row_fail = True
        # dates
        parsed_dates: dict[str, datetime.date] = {}
        for col in spec["date_cols"]:
            raw = row.get(col, "")
            if raw:
                try:
                    d = _parse_date(raw)
                except ValueError:
                    add(row, "E_MISSING_REQUIRED", f"{col}='{raw}' is not an ISO date")
                    row_fail = True
                    continue
                parsed_dates[col] = d
                if (d - today).days > FUTURE_GRACE_DAYS:
                    add(row, "W_FUTURE_DATE", f"{col}={raw} is in the future")
                    warned_rows.add(row["row_number"])
        if spec.get("range_pair"):
            a, b = spec["range_pair"]
            if a in parsed_dates and b in parsed_dates and parsed_dates[b] < parsed_dates[a]:
                add(row, "E_DATE_RANGE_INVALID", f"{b}={row.get(b)} is before {a}={row.get(a)}")
                row_fail = True
        # datetime columns
        for col in spec.get("datetime_cols", []):
            raw = row.get(col, "")
            if raw:
                try:
                    dt = _parse_datetime(raw)
                except ValueError:
                    add(row, "E_MISSING_REQUIRED", f"{col}='{raw}' is not an ISO datetime")
                    row_fail = True
                    continue
                if (dt.date() - today).days > FUTURE_GRACE_DAYS:
                    add(row, "W_FUTURE_DATE", f"{col}={raw} is in the future")
                    warned_rows.add(row["row_number"])
        # cross references (against non-soft-deleted rows)
        if spec["member_ref"] and member_exists is not None:
            ref = row.get(spec["member_ref"], "")
            if ref and not member_exists(ref):
                add(row, "E_UNKNOWN_MEMBER_REF", f"member_no '{ref}' not found in non-soft-deleted member roster")
                row_fail = True
        if spec["contract_ref"] and contract_exists is not None:
            ref = row.get(spec["contract_ref"], "")
            if ref and not contract_exists(ref):
                add(row, "E_UNKNOWN_CONTRACT_REF", f"contract_no '{ref}' not found in non-soft-deleted contract ledger")
                row_fail = True

        if not row_fail:
            applied.append(row)

    skipped = len(rows) - len(applied)
    return {
        "issues": issues,
        "applied": applied,
        "skipped": skipped,
        "warned": len(warned_rows),
        "total": len(rows),
    }
