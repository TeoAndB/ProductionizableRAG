pass

# 04_ci - check (2026-12-08 18:22 UTC)

Command: `.venv/bin/python _tools/check_ci.py` (the workflow's rules, then its 4 jobs run locally).

| Check | Result | Detail |
|---|---|---|
| actionlint | ok | clean |
| the repository checks out on GitHub (submodules valid) | ok | 0 submodules |
| triggers: pull_request and push to main only (+ manual) | ok | pull_request, push, workflow_dispatch |
| no pull_request_target / workflow_run | ok |  |
| token read-only: permissions contents: read, no job widens it | ok | workflow {'contents': 'read'}, jobs inherit |
| GitHub-hosted ubuntu runners only, never self-hosted | ok | ['ubuntu-24.04'] |
| the 4 jobs: lint, test, secrets, image | ok | lint, test, secrets, image |
| every action pinned to a full commit SHA | ok | 6 uses; all pinned |
| every container image pinned to a digest | ok | 1 images; all pinned |
| no secrets used | ok |  |
| checkout never keeps the token | ok | 4 checkouts |
| dependabot: github-actions and pip | ok | docker, github-actions, pip |
| clean copy has no .env and no .venv | ok | /tmp/ka-ci-x4csb0z2 |
| lint: ruff is the poetry.lock version | ok | ruff 0.17.6 / lock 0.17.6 |
| lint: ruff check + format --check | ok | All checks passed! / 68 files already formatted |
| lint: shellcheck host.sh | ok | clean |
| lint: links.py (signed core contracts skipped, as in CI) | ok | 52 files, 87 links and inputs checked, 0 broken |
| test: offline pytest, coverage floor | ok | 141 passed, 7 deselected in 19.40s / TOTAL 1370 125 236 17 90% |
| test: mypy | ok | Success: no issues found in 31 source files |
| secrets: gitleaks, whole git history | ok | [90m6:22PM[0m [32mINF[0m [1mno leaks found[0m |
| secrets: gitleaks, files about to be committed | ok | [90m6:22PM[0m [32mINF[0m [1mno leaks found[0m |
| image: compose config (dev; gpu + hosted) with a dummy env | ok | clean / clean |
| image: docker build of the api | ok | sha256:a58867eab5c17588a50175cc98eaeab98dd46ec8e119eab26077e119579d2d6a |

Still for a person (the tech lead), on GitHub:
- push `secure-hosting` and open a pull request to `main`: 4 green checks
  (lint, test, secrets, image)
- one-time settings (see `HOSTING.md` section 8): a ruleset on `main` (pull request required,
  the 4 checks must pass, no force-push, no deletion); Actions > fork pull request workflows:
  require approval for all outside collaborators
- a throw-away PR with a deliberately failing test shows red and cannot be merged; close it

When these are done and the tech lead signs off, the first line becomes `pass`.

Signed off by the tech lead (Teodora Andreea), 2026-12-08: 4 green checks on PR #3 (run on `24f34aa`), ruleset `main protection` active on `main`.
