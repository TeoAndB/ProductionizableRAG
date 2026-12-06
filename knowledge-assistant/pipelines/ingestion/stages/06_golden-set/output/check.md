provisional: awaiting human review

# 06_golden-set - check

Person check: the tech lead confirms each expected answer is actually in the cited document and page
(`report.md`, Questions table, or `eval/golden_set.yaml`). The reviewer was away during the autonomous run
on 2026-12-06, so this is NOT a pass (decision D13). To sign: replace the first line with
`pass, approved by <name> <date>`, or `fail: <why>` and edit `eval/golden_set.yaml`.

Script pre-check (2026-12-06): `.venv/bin/python _tools/check_golden.py` -> `pass`, 0 problems
(details in `script_check.md`).
