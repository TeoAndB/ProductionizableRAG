# 01_login - who you are decides what you see

One job: in `APP_ENV=hosted` the assistant asks for a login, and the account (never a header) decides which
documents the caller may read. Dev mode is unchanged.

## Inputs
- Working (this run): `pipelines/core-ai-service/stages/05_api-swagger/output/report.md`
- Reference (every run): `../plans/secure_hosting_icm_plan.md` (stage 01), `../project_governance.md` (D29)
- Reference (every run): `_shared/access-model.md` (groups, the five accounts), `src/rag/service/auth.py`
- Reference (every run): `src/rag/service/main.py`, `src/rag/common/settings.py`

Do NOT load: the ingestion stages, the graph prompts, the eval sets.

## Process
1. If an input is missing or empty, stop and say which.
2. Take from the draft (`git checkout secure-hosting-draft -- <files>`), review and fix: `src/rag/service/login.py`,
   `src/rag/service/web.py`, `src/rag/service/web/*`, the hosted settings in `src/rag/common/settings.py`, the
   wiring in `src/rag/service/main.py`, `tests/unit/test_login.py`, `tests/api/test_hosted.py`.
3. `login.py`: scrypt hashes; an HMAC-signed session cookie (HttpOnly, Secure, SameSite=Strict, 12 h) carrying a
   fingerprint of the password hash; lockout after 5 failures (15 min); failed logins slowed down.
4. `web.py`: a guard on every route in hosted mode (only the login page, its 3 assets and the liveness probe are
   public; Swagger hidden; cross-site POST refused; strict CSP and security headers); `/login`, `/logout`,
   `/api/v1/me`; a phone-first chat page that shows answers as text only. No start in hosted mode without accounts
   or a 32+ character secret.
5. The live check needs the `api` in hosted mode: `infra/compose.hosted.yml` with the hosted environment only
   (stage 02 adds the hardening), and `_tools/hosting.py` for the session secret and the five accounts.

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
`.venv/bin/python _tools/check_hosting.py --stage login`: ruff, the login and hosted tests; the `api` rebuilt and
restarted in hosted mode; live: every route without a session (303 or 401), Swagger 404, headers; a session per
account gives the right groups and `/topics` counts (2/4/3/6/6) with `X-User-Groups` ignored; `/ask` answers
`trading` from the document and gives `employee` the labelled general answer; wrong password 401, lockout 429,
tampered cookie 401, cross-site POST 403. **Person:** logs in on the laptop browser and reviews the page.
