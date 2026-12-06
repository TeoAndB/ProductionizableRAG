pass, approved by Teodora Andreea 2026-12-06; re-signed after D27 on 2026-12-06

# 06_golden-set - check

Person check: the tech lead confirms each expected answer is actually in the cited document and page
(`report.md`, Questions table, or `eval/golden_set.yaml`). Provisional during the autonomous run (D13).
**Signed by the tech lead on 2026-12-06**: all 20 items approved as drafted. Kept as is: 2 out-of-scope
items, and no item whose answer spans two documents.

**Re-signed by the tech lead on 2026-12-06** after D27: `should_refuse` became `expected_source`; the 6
deny/oos items now expect a labelled general-knowledge answer, and the 4 deny items name the restricted fact
in `must_not_contain`. Script pre-check re-run: `pass`, 0 problems.

Script pre-check (2026-12-06): `.venv/bin/python _tools/check_golden.py` -> `pass`, 0 problems
(details in `script_check.md`).
