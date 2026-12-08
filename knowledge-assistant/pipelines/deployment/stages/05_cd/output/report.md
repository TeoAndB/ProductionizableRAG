---
stage: deployment/05_cd
status: checked
check: "provisional: awaiting human review"
date: 2026-12-07
---
# 05_cd - report

## Plan
- The deployer in Python (`_tools/deploy.py`, testable), called by `./host.sh deploy`; systemd user units every
  5 minutes; pause and resume.
- `/api/v1/health/live` reports the image's commit, so a deploy is "done" only when the new commit answers.
- `check_hosting.py --smoke` for after a deploy.
- `_tools/check_cd.py`: a drill with a local bare repository and a fake CI status, on the real containers, that
  restores the api afterwards.

## What was built
| File | Purpose |
|---|---|
| `_tools/deploy.py` | `run`, `init`, `install`, `uninstall`, `pause`, `resume`, `status`; one pass = lock, fetch, CI status from GitHub's API, tag `previous`, build with `GIT_SHA`, reader SQL, restart the api, wait for the release, smoke, roll back on failure, `deployed.json` and `deploy.log` |
| `host.sh` | `deploy [--install|--uninstall|--pause|--resume|--status]`; `status` shows the deployer |
| `src/rag/service/health.py` | `/health/live` returns `{"status": "ok", "release": "<GIT_SHA>"}` (test updated) |
| `_tools/check_hosting.py` | `--smoke` (16 checks, no rebuild, no tests, no sudo, one `/ask`, no file written) |
| `_tools/check_cd.py` | the drill |
| `HOSTING.md` section 9 | how deploys work, the commands, what is not deployed automatically |

## Results
`.venv/bin/python _tools/check_cd.py`: **10/10 ok** (attempt 1).
| Case | Result |
|---|---|
| A: CI passed | deployed and smoke-tested in **21 s**; `/health/live` reports the commit |
| B: CI failed | skipped; A keeps running |
| C: CI passed, app cannot start | failed at the health step; **rolled back to A in 70 s** (limit 180 s, health timeout 60 s); not retried on the next pass |
| D: paused, then resumed | nothing while paused; after resume deployed in 19 s, on top of the failed C |
| E: nothing new | 0.1 s, nothing done |
Afterwards the api was rebuilt from the working copy in hosted mode (`3ca231d-dirty`) and the drill's
`previous` tag removed. The smoke test alone: 16/16 on the running api.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| The deployer restarts only the `api` (`--no-deps`); other `infra/` changes are reported, applied by `./host.sh up` | compose run from the deploy clone would recreate litellm with its config file mounted from the clone's folder, and flip back on every dev start; a model-service restart also costs ~1 GB RAM and minutes | D30 |
| A deploy counts only when `/health/live` reports the new commit | a container that is "up" may still be the old image or a crash loop | D30 |
| A commit that failed (CI or deploy) is never retried; the next commit on `main` is | no deploy loop on a broken commit; a fix is a new merge | D30 |
| The deploy clone links to the working copy's `.env` and `.venv` | one set of secrets; no second 1 GB venv. A merge that changes `poetry.lock` needs `poetry install` in the working copy (the image itself is built from the lock, so the app is unaffected; only the deployer's own tools use the venv) | D30 |
| GitHub's API is asked with a generic `User-Agent` and no token | public repository; nothing about the user leaves the laptop | D30 |
| The agent did not install the timer | `main` on GitHub does not have the deployer yet; installing before the merge would deploy the old `main` | D13 |

## Check
Command: `.venv/bin/python _tools/check_cd.py` -> `check.md` first line: `provisional: awaiting human review`.
**Person:** after the stage-04 PR is merged, `./host.sh deploy --install` and `loginctl enable-linger "$USER"`;
merge a small PR and see it on the phone within 10 minutes (`./host.sh deploy --status`).

## For later stages
- 06_operate: back up `~/.local/state/knowledge-assistant/` with the database; alert when `deployed.json` says
  `down` or `rolled back`.
- If the repository becomes private, the API call needs a token (a fine-grained read-only one, in `.env`).
