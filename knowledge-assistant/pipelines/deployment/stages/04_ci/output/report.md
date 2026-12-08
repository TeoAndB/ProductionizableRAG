---
stage: deployment/04_ci
status: checked
check: "provisional: awaiting human review"
date: 2026-12-07
---
# 04_ci - report

## Plan
- `.github/workflows/ci.yml` with 4 jobs (`lint`, `test`, `secrets`, `image`) on PRs to `main` and pushes to `main`;
  GitHub-hosted runners, read-only token, no secrets, actions pinned by SHA, images by digest.
- `.github/dependabot.yml`.
- `_tools/check_ci.py`: actionlint, the safety rules read from the YAML, then the same 4 jobs locally on a clean
  copy of what git would commit. A mutation drill to prove the rules catch unsafe workflows.

## What was built
| File | Purpose |
|---|---|
| `../.github/workflows/ci.yml` | the CI workflow (4 jobs, `concurrency` cancels superseded PR runs, timeouts 10-20 min) |
| `../.github/dependabot.yml` | weekly updates: github-actions (grouped), pip (Poetry lock), docker (the Dockerfile's base image) |
| `_tools/check_ci.py` | the stage check |
| `_tools/locked_version.py` | prints a package's version from `poetry.lock` (CI's ruff = the pre-commit ruff) |
| `_tools/dummy_env.py` | an env file from `.env.example` with dummy values, for `docker compose config` in CI |
| `HOSTING.md` section 8 | what CI runs, and the tech lead's one-time GitHub settings |

Pinned (resolved 2026-12-07 with `git ls-remote` and `docker pull`): `actions/checkout` v7.0.1
`3d3c42e5…`, `actions/setup-python` v7.1.0 `6d4fd22b…`, gitleaks v8.30.1 `sha256:c00b6bd0…`; actionlint 1.7.12
`sha256:b1934ee5…` (used only by the local check).

## Results
`.venv/bin/python _tools/check_ci.py`: **22/22 ok**.
- actionlint clean. Rules: triggers `pull_request`, `push` (both `main`), `workflow_dispatch`; `contents: read`, no
  job widens it; runners `ubuntu-24.04`; 6 action uses, all SHA-pinned; 1 image, digest-pinned; no `secrets.`;
  4 checkouts with `persist-credentials: false`.
- Jobs on a clean copy (no `.env`, no `.venv`): ruff 0.17.6 = lock; ruff and format clean; shellcheck clean;
  links 0 broken; **pytest 141 passed, 7 deselected (integration), coverage 90 %** (floor 85); mypy clean;
  gitleaks: no leaks in 37+ commits nor in the uncommitted files; compose config ok (dev; gpu + hosted);
  `docker build` ok (tag removed afterwards).
- Mutation drill (each a copy of the workflow with one unsafe change): self-hosted runner, tag instead of SHA,
  `pull_request_target`, `contents: write`, a `secrets.` reference, `persist-credentials: true`, an image without
  a digest: **7/7 caught**. The drill also found a crash in the check (a list-valued `runs-on`), fixed.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| gitleaks over the whole history, not just the PR diff | stricter than the plan, still under a second (37 commits); a secret deleted later is still leaked | D30 |
| gitleaks and actionlint as Docker images pinned by digest | no third-party action with a token, no binary installed on the laptop | D30 |
| CI's `links.py` skips `pipelines/core-ai-service` | the signed core contracts list `../production-agentic-rag-course`, a gitignored local reference clone that cannot exist on GitHub; signed contracts are not edited | none |
| `mypy` runs in the `test` job | the pre-commit hook already gates on it (core 07); the same rule on GitHub | D30 (one home per job: core 07 owns the rule, 04 runs it on GitHub) |
| Dependabot also watches the Dockerfile's base image | `python:3.12-slim` security updates | none |

## Check
Command: `.venv/bin/python _tools/check_ci.py` -> `check.md` first line: `provisional: awaiting human review`
(attempt 3; attempts 1-2 failed on the check itself: the text rules matched the workflow's own header comment,
and the links job tripped on the gitignored reference clone). **Person:** push `secure-hosting`, open a PR to
`main` and see 4 green checks; the ruleset and the fork-approval setting (`HOSTING.md` section 8); a throw-away PR
with a failing test shows red and cannot be merged.

## For the next stage
- The deployer asks GitHub whether workflow `ci.yml` passed on a commit of `main` (`event=push`). The workflow's
  file name and the job names are now part of the contract: renaming them breaks deploys and the ruleset.

## After the first GitHub run (2026-12-08)
The first run on PR #3 failed in all 4 jobs at `actions/checkout`: `.claude/skills/icm-architect` (a local clone of
the icm-architect skill for Claude Code) had been recorded as a submodule without a `.gitmodules` entry in the
repository's first commit (`02981fd`), so `git` on the runner could not resolve it. The local check missed it because
it copies files instead of checking the repository out. Fix: the link is removed from git and the folder ignored
(the local folder is untouched); `check_ci.py` now also runs `git submodule status` (23 checks). Proven: the old tree
fails that check (exit 128), the fixed index passes.

