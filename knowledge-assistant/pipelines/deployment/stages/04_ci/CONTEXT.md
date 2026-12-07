# 04_ci - tests on every pull request

One job: every pull request to `main`, and every push to `main`, is linted, tested, scanned for secrets and its
image built on GitHub, with no secrets and no write access, so a broken change cannot be merged (D30).

## Inputs
- Working (this run): `pipelines/deployment/stages/03_tailnet-access/output/report.md`
- Reference (every run): `../plans/secure_hosting_icm_plan.md` (stage 04), `../project_governance.md` (D30)
- Reference (every run): `pipelines/core-ai-service/stages/07_tests-ci/output/report.md` (the offline suite,
  coverage floor, pre-commit), `pyproject.toml`, `../.pre-commit-config.yaml`

Do NOT load: the graph prompts, the eval sets, the login internals.

## Process
1. If an input is missing or empty, stop and say which.
2. `../.github/workflows/ci.yml` on `pull_request` to `main` and `push` to `main`: GitHub-hosted `ubuntu-24.04`
   only; `permissions: contents: read`; no secrets; every action pinned to a full commit SHA; no
   `pull_request_target`. Jobs: `lint` (ruff check, ruff format --check, shellcheck, `links.py`), `test` (Poetry
   from the lock file, `pytest` offline with the coverage floor, mypy), `secrets` (gitleaks), `image` (`docker
   build` of the api, not pushed; `docker compose config -q` for dev and hosted with a dummy env file).
3. `../.github/dependabot.yml` for GitHub Actions and Python.
4. The tech lead's one-time GitHub settings, written down in `HOSTING.md`: a ruleset on `main` (PR required, the 4
   jobs must pass, no force-push); fork pull request workflows need approval.

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
`.venv/bin/python _tools/check_ci.py`: actionlint on the workflow; read-only permissions, SHA-pinned actions, no
`pull_request_target`, no `self-hosted`; then the same 4 jobs run locally. **Person:** pushes the branch, opens a
PR and sees 4 green checks; a PR with a deliberately failing test shows red and cannot be merged.
