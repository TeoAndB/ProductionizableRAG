pass

# 02_hardening - check (2026-12-07 16:30 UTC)

Command: `.venv/bin/python _tools/check_hosting.py --stage hardening` (stages: hardening).

| Check | Result | Detail |
|---|---|---|
| .env: hosted secrets set, mode 600 | ok | mode 0o600 |
| rag_reader account applied (idempotent) | ok | rag_reader: SELECT on documents and chunks only |
| api image rebuilt | ok |  Image knowledge-assistant-api:local Built |
| api restarted in hosted mode and live | ok |  Container knowledge-assistant-litellm-1 Healthy |
| api container: non-root, read-only, no caps, no mounts | ok | {"user": "app", "read_only": true, "cap_drop": ["ALL"], "cap_add": null, "no_new_privs": true, "pids": 128, "mounts": [], "privileged": false, "app_env": "hosted", "db_user": "rag_reader"} |
| cannot write the app files or run files from /tmp | ok | app: rc=1 / tmp: rc=126 |
| API database account reads, cannot write/create/escalate | ok | {"user": "rag_reader", "read_chunks": 20, "role": [false, false, false], "update": "InsufficientPrivilege", "delete": "InsufficientPrivilege", "create": "InsufficientPrivilege", "update_default": "ReadOnlySqlTransaction", "insert": "Insuffi |
| the same probes as the owner are allowed (probe is real) | ok | {"user": "rag", "read_chunks": 20, "role": [true, true, true], "update": "ALLOWED", "delete": "ALLOWED", "create": "ALLOWED"} |
| every published port on 127.0.0.1 only | ok | 127.0.0.1:8000->8000/tcp; 127.0.0.1:4000->4000/tcp; 127.0.0.1:5432->5432/tcp; 127.0.0.1:11434->11434/tcp |
| no-new-privileges on every running service | ok | all |
| the api still answers as rag_reader (/topics for admin = 6) | ok | 6 |

Signed off by the tech lead (Teodora Andreea), 2026-12-08.
