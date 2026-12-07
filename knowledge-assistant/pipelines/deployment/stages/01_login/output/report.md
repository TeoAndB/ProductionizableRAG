---
stage: deployment/01_login
status: checked
check: "provisional: awaiting human review"
date: 2026-12-07
---
# 01_login - report

## Plan
- Bring the login files over from the draft (tag `secure-hosting-draft`), review them, fix what the review finds.
- Hosted mode stays switched by `APP_ENV=hosted`; dev mode (Swagger, `X-User-Groups`) is unchanged.
- The live check needs the `api` in hosted mode, so this stage also takes the environment part of
  `infra/compose.hosted.yml` and the secret/account part of `_tools/hosting.py` (the plan listed both under stage 02;
  stage 02 adds the hardening to them).
- Check with `_tools/check_hosting.py --stage login` (the stage-01 part of the split script).

## What was built
| File | Purpose |
|---|---|
| `src/rag/service/login.py` | scrypt hashes (n=2^14, r=8, p=1, 16-byte salt), HMAC-SHA256 session token `user|expiry|fingerprint`, `LoginGuard` lockout (5 failures, 15 min, bounded to 1,000 names), constant-time `authenticate` (a dummy hash for unknown names) |
| `src/rag/service/web.py` | `hosted_guard` middleware (session on every route except `/login`, 3 assets, liveness; Swagger 404; cross-site POST 403; CSP and 6 more headers), `/login`, `/logout`, `/api/v1/me`, the chat page; start refused without accounts or a 32+ character secret |
| `src/rag/service/web/` | `login.html/js`, `chat.html/js`, `app.css`: phone-first, no inline script, answers inserted with `textContent` only |
| `src/rag/common/settings.py`, `src/rag/service/main.py` | 5 hosted settings; router and middleware wired, `setup_hosted` at startup |
| `infra/compose.hosted.yml` | hosted environment for the `api` (`APP_ENV`, `SESSION_SECRET`, `HOSTED_USERS`) |
| `_tools/hosting.py` | `ensure-secrets` (session secret), `users [--reset NAME] [--to-file PATH]`, `has-users`, `get` |
| `_tools/check_hosting.py` | the stage check, split by `--stage` |
| `tests/unit/test_login.py`, `tests/api/test_hosted.py` | 27 tests (12 unit, 15 API) |
| `.env.example` | `SESSION_SECRET`, `HOSTED_USERS` names |

## Review fixes (against the draft)
| Finding | Fix |
|---|---|
| The cross-site check compared `Origin` with `Host` only. If `tailscale serve` passes the browser's host as `X-Forwarded-Host` instead, every login from the phone would be refused with 403 | `Origin` may match `Host` or `X-Forwarded-Host` (a cross-site page cannot set that header without a CORS preflight, which the app never answers); `Origin: null` stays refused. New test |
| `SessionSigner.verify` parsed the expiry outside its `try` | parsed inside it (a cookie with a valid MAC is needed to reach it, so it was not exploitable) |
| `hosting.py users --reset` without a name crashed with `IndexError` | prints the usage, exit 2 |

## Results
- `.venv/bin/python _tools/check_hosting.py --stage login`: **17/17 script checks ok** (2026-12-07).
- Tests: 38 pass in 6.1 s (login, hosted, ask). Offline suite and mypy pass in the pre-commit hook.
- Live, hosted mode: no session -> `/` 303 to `/login`, `/me`, `/topics`, `/health`, `/ask` all 401; `/docs`,
  `/redoc`, `/openapi.json` 404; `/topics` per account 2/4/3/6/6 with a header asking for every group;
  VaR question: `trading` "EUR 2.4 million [1]" cited from `trading-desk-limits.md`; `employee` with a forged
  `X-User-Groups: trading-desk` gets the labelled general answer without the figure; lockout `[401 x5, 429]`;
  tampered cookie 401; cross-site POST 403.
- `api` in hosted mode: 181 MiB of 512 MiB.
- The five accounts already in `.env` (from the draft run on 2026-12-06) were kept: no password was changed, so
  `~/knowledge-assistant-logins.txt` still holds the right ones.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| The hosted environment and the account tool move to stage 01 (hardening stays in 02) | the stage-01 live check needs hosted mode; this keeps 01 testable on its own | none (plan order) |
| `X-Forwarded-Host` accepted as the page's host | `tailscale serve` is a reverse proxy; the phone login must not depend on how it sets `Host` | D29 |
| Lockout per username, not per client address | behind `tailscale serve` every request comes from 127.0.0.1; a per-address limit would lock everyone | D29 |

## Check
Command: `.venv/bin/python _tools/check_hosting.py --stage login` -> `check.md` first line:
`provisional: awaiting human review` (attempt 1; all script checks ok). Person check: the tech lead signs in on the
laptop browser at http://127.0.0.1:8000 and reviews the page.

## For the next stage
- The `api` container now runs in hosted mode (owner database account, no hardening yet).
- Sessions are stateless: logging out deletes the cookie; to end every session of an account, change its password.
