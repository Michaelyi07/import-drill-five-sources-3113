== STEP 6: ROLLBACK DRILL - attempt member_roster rollback first (expect LATER_BATCH_EXISTS) ==
HTTP 409 body: {"code":"LATER_BATCH_EXISTS","message":"later committed batch(es) exist; roll them back first (LIFO)","later_batch_ids":["3bb5109d-9f05-46de-93e9-4b66f6bef803","aed9d185-968a-4f0d-8a5e-23b4d4bcf7bd","188ad8ac-1b8c-4d61-a272-049546e34c46","397bbb62-34ee-4eb3-b584-7b30866da8c9"],"later_categories":["interaction_record","activity_record","lease_ledger","contract_ledger"]}

== STEP 7: reverse-order rollback: interaction -> activity -> lease -> contract -> member roster ==
rollback interaction_record: HTTP 200 body: {"batch_id":"3bb5109d-9f05-46de-93e9-4b66f6bef803","category":"interaction_record","status":"rolled_back","soft_deleted":20,"rolled_back_at":"2026-12-11T05:32:18.835987+00:00"}
rollback activity_record: HTTP 200 body: {"batch_id":"aed9d185-968a-4f0d-8a5e-23b4d4bcf7bd","category":"activity_record","status":"rolled_back","soft_deleted":17,"rolled_back_at":"2026-12-11T05:32:18.869353+00:00"}
rollback lease_ledger: HTTP 200 body: {"batch_id":"188ad8ac-1b8c-4d61-a272-049546e34c46","category":"lease_ledger","status":"rolled_back","soft_deleted":18,"rolled_back_at":"2026-12-11T05:32:18.901495+00:00"}
rollback contract_ledger: HTTP 200 body: {"batch_id":"397bbb62-34ee-4eb3-b584-7b30866da8c9","category":"contract_ledger","status":"rolled_back","soft_deleted":22,"rolled_back_at":"2026-12-11T05:32:18.936012+00:00"}
rollback member_roster: HTTP 200 body: {"batch_id":"cb26295b-88c7-4010-b534-6cac642a0683","category":"member_roster","status":"rolled_back","soft_deleted":28,"rolled_back_at":"2026-12-11T05:32:18.971859+00:00"}

== STEP 8: baseline assertion after full reverse rollback ==
final counts: {"member_roster": 0, "contract_ledger": 0, "lease_ledger": 0, "activity_record": 0, "interaction_record": 0}
baseline restored: all business tables match the pre-import counts (deleted_at IS NULL)

== STEP 9: drill timings ==
{
  "stages": {
    "member_roster_rehearse+commit": 0.114,
    "contract_ledger_rehearse+commit": 0.094,
    "lease_ledger_rehearse+commit": 0.086,
    "activity_record_rehearse+commit": 0.077,
    "interaction_record_rehearse+commit": 0.102
  },
  "total_seconds": 0.743
}

DRILL PASSED in 0.743s
