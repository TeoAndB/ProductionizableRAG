# Deployment pipeline - from a working `/ask` to an assistant you can open safely, tested and deployed by CI/CD

The flow in one line: **log in -> lock the container down -> open a private link on the tailnet -> test every pull
request on GitHub -> deploy every passing merge to the laptop -> (later) operate it, more users.**

Plan of record: `../plans/secure_hosting_icm_plan.md` (repo root); hosting choice D28 (option D, the laptop),
design D29, CI/CD D30. Branch `secure-hosting`, rebuilt from the draft (tag `secure-hosting-draft`) one stage per
commit. Starts after core-ai-service `05_api-swagger` (signed 2026-12-06).

| Stage | Job | Check |
|---|---|---|
| [01_login](stages/01_login/CONTEXT.md) | login, sessions, lockout, the chat page; hosted mode in the app | script `_tools/check_hosting.py --stage login` + **person** reviews the login page |
| [02_hardening](stages/02_hardening/CONTEXT.md) | locked-down `api` container, read-only database account, secrets in `.env` | script `_tools/check_hosting.py --stage hardening` |
| [03_tailnet-access](stages/03_tailnet-access/CONTEXT.md) | `host.sh`, firewall, Tailscale `serve`, the access rule, `HOSTING.md` | script `_tools/check_hosting.py` (all stages) + **person** logs in from the phone |
| [04_ci](stages/04_ci/CONTEXT.md) | GitHub Actions on every pull request and push to `main` | script `_tools/check_ci.py` + **person** opens a PR and sees it green |
| [05_cd](stages/05_cd/CONTEXT.md) | a pull-based deployer on the laptop: each passing merge to `main` goes live | script `_tools/check_cd.py` (drill) + **person** merges a PR and sees it live |
| 06_operate (later, D22) | backups with a restore test, uptime monitoring, image scan, runbook | script + **person** signs the runbook |
| 07_multi-user (later, D20/D21) | Keycloak, a token per user, when more people need access | script |

A stage's contract (`stages/NN_*/CONTEXT.md`) is written from the plan's stage section. Paths are relative to the
workspace root (`knowledge-assistant/`), where every command runs.

**Done and signed:** `output/check.md` starts with `pass` **and** the tech lead has signed it off. Then the agent
records it in `../project_governance.md` and the stage commit is marked signed off. Person checks done by an agent
while the tech lead is away say `provisional: awaiting human review` (D13).

Status (2026-12-07): 01-05 built and checked while the tech lead was away, none signed yet; start with
[RUN_SUMMARY.md](RUN_SUMMARY.md).

The agent never pushes. Stages 04 and 05 need GitHub: **the tech lead pushes** and opens the pull requests.
