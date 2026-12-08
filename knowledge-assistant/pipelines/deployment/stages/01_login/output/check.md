pass

# 01_login - check (2026-12-07 16:26 UTC)

Command: `.venv/bin/python _tools/check_hosting.py` (stages: login).

| Check | Result | Detail |
|---|---|---|
| ruff check | ok | All checks passed! |
| login and hosted-mode tests | ok | 38 passed in 6.14s |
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

Still for a person (the tech lead):
- open http://127.0.0.1:8000 in the laptop browser, sign in as `employee` (password in
  `~/knowledge-assistant-logins.txt`), ask the VaR question (labelled general answer), sign out,
  sign in as `trading`, ask again (answer from trading-desk-limits.md); review the page

When these are done and the tech lead signs off, the first line becomes `pass`.

Signed off by the tech lead (Teodora Andreea), 2026-12-08, after signing in as `employee` and `trading` on the laptop.
