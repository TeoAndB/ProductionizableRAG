pass

# 03_tailnet-access - check (2026-12-08 18:57 UTC)

Command: `.venv/bin/python _tools/check_hosting.py` (stages: login, hardening, access).

| Check | Result | Detail |
|---|---|---|
| ruff check | ok | All checks passed! |
| login and hosted-mode tests | ok | 38 passed in 6.04s |
| api image rebuilt | ok |  Image knowledge-assistant-api:local Built |
| api restarted in hosted mode and live | ok |  Container knowledge-assistant-api-1 Started |
| no session: / redirects to /login | ok | 303 /login |
| no session: every API route 401 | ok | {"/api/v1/me": 401, "/api/v1/topics": 401, "/api/v1/health": 401, "/api/v1/ask": 401} |
| Swagger and OpenAPI hidden (404) | ok | {"/docs": 404, "/redoc": 404, "/openapi.json": 404} |
| security headers on the login page | ok | default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; c |
| 5 accounts configured | ok | admin, compliance, employee, investment, trading |
| /me groups per account (header ignored) | ok | {"employee": ["all-employees"], "trading": ["all-employees", "trading-desk"], "investment": ["all-employees", "investment-committee"], "compliance": ["all-employees", "compliance"], "admin": ["all-emp |
| /topics per account = section 11 (2/4/3/6/6) | ok | {"employee": 2, "trading": 4, "investment": 3, "compliance": 6, "admin": 6} |
| wrong password -> 401 | ok | 401 |
| 5 failures lock the username (6th -> 429) | ok | [401, 401, 401, 401, 401, 429] |
| tampered cookie -> 401 | ok | 401 |
| cross-site POST with a valid cookie -> 403 | ok | 403 |
| trading asks the VaR question -> documents, cited | ok | 200, documents: The daily VaR limit for the Nordic power desk is EUR 2.4 million [1] |
| employee (+ forged header) -> labelled general answer, no figure | ok | 200, general_knowledge |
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
| shellcheck host.sh | ok | clean |
| host.sh prints its usage | ok |  |
| hosting tool tests | ok | 7 passed in 0.64s |
| firewall: deny incoming, only 443/tcp on tailscale0 | ok | 443/tcp on tailscale0 ALLOW IN Anywhere # knowledge-assistant: tailscale serve / 443/tcp (v6) on tailscale0 ALLOW IN Anywhere (v6) # knowledge-assistant: tailscale serve |
| Tailscale installed | ok | 1.106.4 |
| tailscale serve: 443 -> api only, Funnel off | ok | {"proxies": ["http://127.0.0.1:8000"], "funnel": false} |

Still for a person (the tech lead):
- open http://127.0.0.1:8000 in the laptop browser, sign in as `employee` (password in
  `~/knowledge-assistant-logins.txt`), ask the VaR question (labelled general answer), sign out,
  sign in as `trading`, ask again (answer from trading-desk-limits.md); review the page
- `./host.sh up`: sign the laptop in to Tailscale (same account as the phone); if it asks, turn on
  MagicDNS and HTTPS certificates in the admin console and run it again
- on the phone, with the Tailscale app signed in: open the link, sign in as `employee`, ask the VaR
  question (labelled general answer), sign out, sign in as `trading`, ask again (answer from
  trading-desk-limits.md)
- paste the access rule from `./host.sh policy` at https://login.tailscale.com/admin/acls; turn on
  two-factor sign-in for the Tailscale account
- save the passwords from `~/knowledge-assistant-logins.txt` in a password manager, then delete it
- then re-run `sudo -v && .venv/bin/python _tools/check_hosting.py`: the Tailscale row must say ok

When these are done and the tech lead signs off, the first line becomes `pass`.

Signed off by the tech lead (Teodora Andreea), 2026-12-08, after the phone sign-in over the tailnet. Not done, by the tech lead's choice: the Tailscale access rule (`./host.sh policy`) and two-factor sign-in.
