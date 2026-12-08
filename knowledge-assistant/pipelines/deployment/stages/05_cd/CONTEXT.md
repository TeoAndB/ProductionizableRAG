# 05_cd - every passing merge goes live on the laptop

One job: a commit on `main` whose CI passed is deployed to the laptop within minutes, smoke-tested, and rolled
back if it breaks, while GitHub never reaches in and holds no secret (D30: the laptop pulls).

## Inputs
- Working (this run): `pipelines/deployment/stages/04_ci/output/report.md`
- Reference (every run): `../plans/secure_hosting_icm_plan.md` (stage 05), `../project_governance.md` (D29, D30)
- Reference (every run): `host.sh`, `_tools/check_hosting.py`, `infra/compose.hosted.yml`

Do NOT load: the graph, the eval sets.

## Process
1. If an input is missing or empty, stop and say which.
2. `./host.sh deploy` (no sudo, non-interactive): fetch in a separate deploy clone (`~/knowledge-assistant-deploy`,
   linked to the one `.env`); if `origin/main` moved, ask GitHub's public API whether CI passed for that commit,
   else wait; tag the running image `knowledge-assistant-api:previous`; check out, build with `GIT_SHA`, apply
   the reader SQL, `compose up -d` with the hosted overlay, wait for health; smoke test
   (`check_hosting.py --smoke`); on failure restart `previous`; write
   `~/.local/state/knowledge-assistant/deployed.json`.
3. `ka-deploy.service` and `ka-deploy.timer` (systemd user units, every 5 min) via `./host.sh deploy --install`;
   `--pause` and `--resume`. `/api/v1/health/live` and `host.sh status` show the deployed commit.

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
`.venv/bin/python _tools/check_cd.py`: a drill with a local bare repository as `origin` and a fake CI status: a
passing commit is deployed and healthy; a commit whose CI failed is skipped; a commit that breaks health is rolled
back to `previous` within 3 minutes; a paused deployer does nothing. **Person:** merges a small PR on GitHub and
sees it on the phone within 10 minutes.
