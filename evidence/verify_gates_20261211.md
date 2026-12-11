 Container import_drill_3113-redis-1  Running
 Container import_drill_3113-pg-1  Running
============================================================
[PASS] G1-AC1 e2e single clean run with full log
       drill_log=drill_log_20261211.md clean_env=clean_env_20261211.md
[PASS] G2-AC2 LATER_BATCH_EXISTS with HTTP 409 in log
       log=drill_log_20261211.md
[PASS] G3-AC3 baseline restored after reverse-order rollback
       log=drill_log_20261211.md
[PASS] G4-AC4 manual vs code registry, empty set difference
       PASS: manual quick-reference covers all codes; set difference empty in both directions
[PASS] G5 pytest suite against PostgreSQL 16 recorded
       recorded: 12 passed
============================================================
ALL GATES PASS
