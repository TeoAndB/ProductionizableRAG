# RUN_SUMMARY - secure hosting and CI/CD, built while the tech lead was away (2026-12-07)

Run: `../plans/secure_hosting_icm_plan.md`, stages 01-05, on branch `secure-hosting`. **Not pushed.** 6 commits on
top of `main` (`0773b9d`). The draft is kept as tag `secure-hosting-draft` (`038ee12`).
Result: **every script check passes; nothing is signed.** Stage 02 has no person check, so its verdict is `pass`.
Stages 01, 03, 04 and 05 are `provisional: awaiting human review` (D13). Each commit says "awaiting sign-off".

## Per stage

| Stage | Verdict | Commit | Key numbers |
|---|---|---|---|
| plan + scaffold | - | `44e3967` | plan marked accepted; pipeline map, 5 contracts; governance instruction logged |
| 01_login | provisional (17/17 script) | `d325f8a` | 27 login/hosted tests; groups 2/4/3/6/6 with the header ignored; lockout `[401x5, 429]`; VaR: `trading` cited, `employee` labelled general |
| 02_hardening | **pass** 11/11 (attempt 2) | `f2c8e5f` | read-only root, caps dropped, pids 128, no mounts; `/tmp` exec -> 126; reader refused 8/8 writes, owner allowed the same 3 harmless probes |
| 03_tailnet-access | provisional (33/33 script + 1 pending) | `5957e43` | shellcheck clean; firewall: only 443/tcp on `tailscale0`; Tailscale 1.106.4 **NeedsLogin** |
| 04_ci | provisional (22/22 script) | `3ca231d` | 4 jobs pass locally on a clean copy: 141 tests, coverage 90 %, mypy, gitleaks 0 leaks, image builds; **7/7 unsafe workflow mutations caught** |
| 05_cd | provisional (10/10 drill) | `3bc3724` | deploy 21 s; CI-failed commit skipped; broken release **rolled back in 70 s**; pause/resume; no-op 0.1 s |

Final regression on `3bc3724`: `check_hosting.py` (all stages) 33/33 + 1 pending, `check_ci.py` 22/22.

## What you need to do (in this order)

1. **Review and sign the stages** (or tell me what to change). Then I record them in `project_governance.md` and
   reword the commits' "awaiting sign-off" to "signed off".
2. **Stage 01, laptop browser:** http://127.0.0.1:8000 (running now, hosted mode). Sign in as `employee` (passwords
   in `~/knowledge-assistant-logins.txt`, unchanged since yesterday), ask "What is the daily VaR limit for the
   Nordic power desk?" (labelled general answer), sign out, sign in as `trading`, ask again (EUR 2.4 million [1]).
3. **Stage 03, the phone:** `cd knowledge-assistant && ./host.sh up`. It asks you to sign the laptop in to
   Tailscale (a browser link). On the phone, open the printed link and repeat step 2. Paste the rule from
   `./host.sh policy` at https://login.tailscale.com/admin/acls, turn on two-factor sign-in, move the passwords to a
   password manager and delete the file. Re-run `.venv/bin/python _tools/check_hosting.py`: the Tailscale row
   must be ok.
4. **Stage 04, GitHub:** push `secure-hosting`, open a PR to `main`, wait for 4 green checks (`lint`, `test`,
   `secrets`, `image`). Set the ruleset and the fork-approval setting (`HOSTING.md` section 8). Optionally, a
   throw-away PR with a failing test shows red and cannot be merged.
5. **Merge the PR** (merge commit, as for PR #1 and #2).
6. **Stage 05:** `./host.sh deploy --install`, then `loginctl enable-linger "$USER"`. Merge a small PR (for
   example a wording change on the login page) and see it on the phone within 10 minutes
   (`./host.sh deploy --status`).

## State left behind

- Containers: all 4 running; the `api` in **hosted mode** at `3bc3724` (177 MiB of 512 MiB). Swagger is off.
  Back to dev mode: `docker compose -f infra/compose.yml -f infra/compose.gpu.yml --env-file .env up -d api`.
- RAM: 1.6 GB available (Ollama 1.9 GiB, LiteLLM 418 MiB).
- `.env`: byte-for-byte unchanged (the session secret, reader password and the five logins were already there
  from the draft run; no password was changed). `rag_reader` re-applied (idempotent).
- Firewall unchanged (set up on 2026-12-06). Tailscale installed, signed out. `./host.sh up` was **not** run.
- The deploy timer is **not** installed, and `~/knowledge-assistant-deploy` does not exist (the drill used
  temporary folders, now deleted).
- Docker images pulled for the checks: `rhysd/actionlint:1.7.12`, `ghcr.io/gitleaks/gitleaks:v8.30.1`.
- Nothing pushed, no GitHub setting changed. `plans/langfuse_dashboard_icm_plan.md` is still untracked (it belongs
  to the `langfuse-dashboard` branch).
- The pre-reset governance edits are also in `git stash` ("secure-hosting: governance edits before rebuild");
  they are already in the committed file, so the stash can be dropped.

## Decisions made without you

| # | Decision | Where |
|---|---|---|
| 1 | Your instruction "implement it while I'm away" was taken as accepting the plan; D29 and D30 stay *proposed* until stages 03 and 05 are signed | governance section 1, plan status |
| 2 | Stage commits are made before sign-off, marked "awaiting sign-off" (as in the ingestion run), so each stage stays a separate reviewable commit | commit messages |
| 3 | The hosted environment and the account tool moved from stage 02 to stage 01 (01's live check needs hosted mode) | 01 report |
| 4 | `Origin` may match `X-Forwarded-Host` (so the phone login works however `tailscale serve` sets `Host`) | 01 report |
| 5 | Passwords are never printed: `host.sh up` / `users` write `~/knowledge-assistant-logins.txt` (mode 600); `--reset` appends | 03 report |
| 6 | gitleaks scans the whole history (stricter than "the diff"); actionlint and gitleaks run as digest-pinned images | 04 report |
| 7 | CI's links check skips the signed core-ai-service contracts (they name a gitignored local clone) | 04 report |
| 8 | Action versions: checkout v7.0.1, setup-python v7.1.0 (latest on 2026-12-07), pinned by SHA | 04 report |
| 9 | The deployer restarts only the api; other infra changes are reported for `./host.sh up` | 05 report |
| 10 | A failed commit is never retried; the deploy clone shares `.env` and `.venv` through links | 05 report |
| 11 | `/api/v1/health/live` now returns the release (commit), public like the liveness probe itself | 05 report |

## Review fixes to the draft

Origin check behind a proxy; cookie expiry parsed inside its `try`; `users --reset` without a name; database
name in `GRANT CONNECT`; `no-new-privileges` on `ollama-init`; sequences revoked; the owner probe that proves the
reader probe is real; stricter exit codes for the `/app` and `/tmp` probes; passwords never on a terminal; the
reader SQL moved from bash to Python. Details: each stage's `output/report.md`.

## Failures during the run

- 02, attempt 1: the check read the `/tmp` probe's stderr after its stdout, so it could not see the exit code
  (the container was correct). Fixed in the check.
- 04, attempts 1-2: the text rules matched the workflow's own header comment, and links tripped on the
  gitignored reference clone. The mutation drill also found a crash on a list-valued `runs-on`. All fixed in the
  check.
- No failure in 01, 03 or 05.
