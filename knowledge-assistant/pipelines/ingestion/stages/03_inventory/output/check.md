provisional: awaiting human review

# 03_inventory - check

Person check: the tech lead approves every access label in the docs x groups table of `report.md`.
The reviewer was away during the autonomous run on 2026-12-06, so this is NOT a pass (decision D13).
To sign: replace the first line with `pass, approved by <name> <date>` (or `fail: <why>` and edit
`data/labels.yaml`).

Script pre-check (2026-12-06): `.venv/bin/python _tools/build_manifest.py --verify` ->
`verify: 6 manifest entries, 0 problems` (every raw file listed, hashes match, groups exist in
`_shared/access-model.md`, restricted docs list `compliance`, synthetic docs carry the banner).
