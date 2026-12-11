# -*- coding: utf-8 -*-
"""All issue codes defined in this codebase.

tools/check_issue_codes.py parses ISSUE_CODES from this file (AST) and requires the
operations manual quick-reference table to cover exactly this set (both directions
of the set difference must be empty). Do not define issue codes anywhere else.
"""
from __future__ import annotations

# category commit order (end-to-end drill order)
CATEGORY_ORDER: list[str] = [
    "member_roster",
    "contract_ledger",
    "lease_ledger",
    "activity_record",
    "interaction_record",
]

# severity semantics for row-level codes: "fail" = row skipped, "warn" = row imported with warning
ISSUE_CODES: dict[str, dict] = {
    "E_MISSING_REQUIRED": {
        "severity": "fail",
        "http": 422,
        "meaning": "a required column value is empty in the source row",
        "handling": "fix the source file and re-run rehearsal; the failed row is not imported",
    },
    "E_DUP_NATURAL_KEY": {
        "severity": "fail",
        "http": 422,
        "meaning": "the row's natural key (member_no/contract_no/lease_no/activity_no/interaction_no) duplicates an earlier row in the same file",
        "handling": "keep one row, deduplicate the source file; the later duplicate is not imported",
    },
    "E_INVALID_PHONE": {
        "severity": "warn",
        "http": 200,
        "meaning": "the member phone number does not match the mainland-China mobile format 1[3-9]xxxxxxxxx",
        "handling": "row is imported with a warning; correct the number in the platform afterwards",
    },
    "E_AMOUNT_NOT_INTEGER_CENTS": {
        "severity": "fail",
        "http": 422,
        "meaning": "a monetary column is not an integer number of cents (unified convention: amounts are stored as integer cents)",
        "handling": "convert the amount to integer cents in the source file; the row is not imported",
    },
    "E_UNKNOWN_MEMBER_REF": {
        "severity": "fail",
        "http": 422,
        "meaning": "the row references a member_no that does not exist in the non-soft-deleted member roster",
        "handling": "import the referenced member first or fix the member_no; the row is not imported",
    },
    "E_UNKNOWN_CONTRACT_REF": {
        "severity": "fail",
        "http": 422,
        "meaning": "the row references a contract_no that does not exist in the non-soft-deleted contract ledger",
        "handling": "import the referenced contract first or fix the contract_no; the row is not imported",
    },
    "E_DATE_RANGE_INVALID": {
        "severity": "fail",
        "http": 422,
        "meaning": "a date range is invalid (end before start)",
        "handling": "fix the dates in the source file; the row is not imported",
    },
    "W_FUTURE_DATE": {
        "severity": "warn",
        "http": 200,
        "meaning": "a business date is in the future (more than 1 day ahead of the import run date)",
        "handling": "row is imported with a warning; confirm the date is intentional",
    },
    "W_AMOUNT_NEGATIVE": {
        "severity": "warn",
        "http": 200,
        "meaning": "a monetary amount is negative (e.g. a refund-style contract amount)",
        "handling": "row is imported with a warning; confirm the sign is intentional",
    },
    # ---- batch / process level codes (returned by import & rollback endpoints) ----
    "E_BATCH_ORDER": {
        "severity": "fail",
        "http": 409,
        "meaning": "a category was committed out of the canonical order (member roster -> contract -> lease -> activity -> interaction)",
        "handling": "commit earlier categories first; the commit is rejected",
    },
    "E_UNKNOWN_BATCH": {
        "severity": "fail",
        "http": 404,
        "meaning": "the referenced import batch id does not exist",
        "handling": "check the batch id (GET /api/v1/imports/batches)",
    },
    "E_NOT_COMMITTED": {
        "severity": "fail",
        "http": 409,
        "meaning": "rollback was requested for a batch that is not in committed status",
        "handling": "only committed batches can be rolled back",
    },
    "ROLLBACK_EXPIRED": {
        "severity": "fail",
        "http": 409,
        "meaning": "the batch is outside the rollback window (IMPORT_ROLLBACK_DAYS, default 7 days after import)",
        "handling": "rollback is no longer allowed; use a manual correction batch instead",
    },
    "LATER_BATCH_EXISTS": {
        "severity": "fail",
        "http": 409,
        "meaning": "a later committed batch has not been rolled back, so rolling back this (earlier) batch is rejected (LIFO guard)",
        "handling": "roll back later batches first, in reverse commit order, then retry",
    },
}
