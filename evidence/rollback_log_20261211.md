== STEP 6: ROLLBACK DRILL - attempt member_roster rollback first (expect LATER_BATCH_EXISTS) ==
HTTP 409 body: {"code":"LATER_BATCH_EXISTS","message":"later committed batch(es) exist; roll them back first (LIFO)","later_batch_ids":["6950ad40-76eb-4827-b237-4e758d2c0ce8","f68f2ecc-6501-408a-ad2b-7042aca4e27b","03d858a7-03b0-46c0-b799-851197499dd4","67acd162-cf5b-4689-af79-4255d35227a7"],"later_categories":["interaction_record","activity_record","lease_ledger","contract_ledger"]}

== STEP 7: reverse-order rollback: interaction -> activity -> lease -> contract -> member roster ==
rollback interaction_record: HTTP 200 body: {"batch_id":"6950ad40-76eb-4827-b237-4e758d2c0ce8","category":"interaction_record","status":"rolled_back","soft_deleted":20,"rolled_back_at":"2026-12-11T06:07:03.924594+00:00"}
rollback activity_record: HTTP 200 body: {"batch_id":"f68f2ecc-6501-408a-ad2b-7042aca4e27b","category":"activity_record","status":"rolled_back","soft_deleted":17,"rolled_back_at":"2026-12-11T06:07:03.959004+00:00"}
rollback lease_ledger: HTTP 200 body: {"batch_id":"03d858a7-03b0-46c0-b799-851197499dd4","category":"lease_ledger","status":"rolled_back","soft_deleted":18,"rolled_back_at":"2026-12-11T06:07:03.990272+00:00"}
rollback contract_ledger: HTTP 200 body: {"batch_id":"67acd162-cf5b-4689-af79-4255d35227a7","category":"contract_ledger","status":"rolled_back","soft_deleted":22,"rolled_back_at":"2026-12-11T06:07:04.026050+00:00"}
rollback member_roster: HTTP 200 body: {"batch_id":"03f064f6-3188-4c4b-9f44-e81dc75dd6cd","category":"member_roster","status":"rolled_back","soft_deleted":28,"rolled_back_at":"2026-12-11T06:07:04.061354+00:00"}

== STEP 8: baseline assertion after full reverse rollback ==
final counts: {"member_roster": 0, "contract_ledger": 0, "lease_ledger": 0, "activity_record": 0, "interaction_record": 0}
baseline restored: all business tables match the pre-import counts (deleted_at IS NULL)

== STEP 9: drill timings ==
{
  "stages": {
    "member_roster_rehearse+commit": 0.114,
    "contract_ledger_rehearse+commit": 0.099,
    "lease_ledger_rehearse+commit": 0.092,
    "activity_record_rehearse+commit": 0.082,
    "interaction_record_rehearse+commit": 0.103
  },
  "total_seconds": 0.765
}

DRILL PASSED in 0.765s
