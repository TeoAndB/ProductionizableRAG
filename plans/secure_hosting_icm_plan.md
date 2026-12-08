# Plan: secure hosting and CI/CD, built as an ICM pipeline

Goal: the tech lead opens the assistant from their phone through a private Tailscale link and logs in with one of
five accounts. Every pull request is tested on GitHub. Every merge to `main` that passes is deployed to the laptop
automatically. Someone with the link and a password still cannot harm the laptop.

Status: **accepted 2026-12-07** (the tech lead's instruction to implement it), being built while the tech lead is
away; stages are checked but await sign-off. Branch `secure-hosting`. The first draft of stages 01-03 is kept as
tag `secure-hosting-draft` (commit `038ee12`, "wip(deployment/01)", originally `4ce45bc`). This plan splits it into reviewable stages and adds CI/CD
(stages 04-05). Decisions: D28 (laptop), D29 (hosting layers), D30 (CI/CD, proposed here) in
[project_governance.md](../project_governance.md). This plan replaces the stage table in
[deployment_options.md](deployment_options.md) section 7 once accepted.
Prerequisite: core-ai-service stage 05 signed (done 2026-12-06).

---

## 1. How ICM is used here

- Pipeline `knowledge-assistant/pipelines/deployment/`. Each stage has a contract
  (`stages/NN_*/CONTEXT.md`), one check command, and a `check.md` verdict. One stage = one reviewable increment =
  one commit `stage(deployment/NN): ...` after the tech lead signs off (D26).
- **Rebuild from the draft, one stage at a time.** Before stage 01, tag the draft `secure-hosting-draft` and reset
  `secure-hosting` to `main`. Each stage then brings over only its own files from the draft
  (`git checkout secure-hosting-draft -- <files>`), reviews and fixes them, and runs its check. Result: five small
  commits instead of one large one, and nothing written so far is lost.
- `_tools/check_hosting.py` is split by stage (`--stage login|hardening|access`). Each stage runs only its own
  checks; stage 03 runs them all.
- The agent never pushes (standing rule). Stages 04 and 05 need GitHub, so **the tech lead pushes** and opens the
  pull requests.

## 2. What gets built

```
 Phone (Tailscale app) ──HTTPS, tailnet only──► laptop :443 (tailscale serve)
                                                   │ ufw: only 443/tcp on tailscale0
                                                   ▼
                                     127.0.0.1:8000  api (hosted mode)
                                       login, session cookie, 5 accounts
                                       read-only FS, no capabilities, non-root
                                                   │ rag_reader (SELECT only)
                                                   ▼
                                     postgres / litellm / ollama (127.0.0.1 only)

 GitHub: PR ──► CI (GitHub-hosted runner): lint, tests, secret scan, image build ──► merge to main
                                                                                       │ CI on main passes
 Laptop: ka-deploy timer (every 5 min) ── pulls main, checks CI passed ── builds, restarts, smoke test, rollback
```

## 3. Stages (`knowledge-assistant/pipelines/deployment/stages/`)

| Stage | Job | Draft files it takes | Check |
|---|---|---|---|
| `01_login` | the login, sessions, lockout and chat page; hosted mode in the app | `src/rag/service/login.py`, `web.py`, `web/*`, `settings.py`, `main.py`, `tests/unit/test_login.py`, `tests/api/test_hosted.py` | script + **person** reviews the login page |
| `02_hardening` | locked-down container, read-only database account, secrets in `.env` | `infra/compose.hosted.yml`, `infra/db/hosted_reader.sql`, `_tools/hosting.py`, `.env.example` | script |
| `03_tailnet-access` | `host.sh`, firewall, Tailscale install and `serve`, the access rule, `HOSTING.md` | `host.sh`, `HOSTING.md`, `_shared/*` updates | script + **person** logs in from the phone |
| `04_ci` | GitHub Actions on every pull request | new | script + **person** opens a PR and sees it green |
| `05_cd` | deploy each passing merge to the laptop | new | script (drill) + **person** merges a PR and sees it live |
| later `06_operate` | backups with a restore test, uptime monitoring, image scan, runbook (D22) | new | script + **person** signs the runbook |
| later `07_multi-user` | Keycloak, a token per user (D20/D21), when more people need access | new | script |

### 01_login: who you are decides what you see
- **Reads:** `_shared/access-model.md`, `src/rag/service/auth.py`, core stage 05 report.
- **Builds:** scrypt password hashes; an HMAC-signed session cookie (HttpOnly, Secure, SameSite=Strict, 12 h)
  carrying a fingerprint of the password hash, so a new password ends old sessions; a lockout after 5 failures
  (15 min), with failed logins slowed down; a guard on every route in `APP_ENV=hosted` (only the login page and
  its 3 assets are public; Swagger hidden; cross-site POST refused; strict CSP and security headers); `/login`,
  `/logout`, `/api/v1/me`; a phone-first chat page that shows answers as text only. The app refuses to start in
  hosted mode without accounts or a 32+ character secret.
- **Check:** `check_hosting.py --stage login`: ruff and the 26 login and hosted tests; then, live, every route
  without a session (303 or 401), Swagger 404, headers; a session per account gives the right groups and
  `/topics` counts (2/4/3/6/6) with the `X-User-Groups` header ignored; a wrong password gets 401, the lockout
  429, a tampered cookie 401, a cross-site POST 403. **Person:** logs in on the laptop browser and reviews the
  page.

### 02_hardening: if the app were broken into
- **Builds:** `compose.hosted.yml` (read-only filesystem, 16 MB `noexec` `/tmp`, `cap_drop: ALL`,
  `no-new-privileges`, 128 processes, no host folders, no Docker socket; `no-new-privileges` on every service);
  `hosted_reader.sql` (idempotent role `rag_reader`: SELECT on `documents` and `chunks`, read-only transactions);
  `hosting.py ensure-secrets` (session secret and reader password in `.env`, mode 600).
- **Check:** `check_hosting.py --stage hardening`: `docker inspect` facts; writing `/app` fails; a file copied to
  `/tmp` cannot run; the reader can SELECT, but update, insert, delete, truncate, create, drop and
  `COPY TO PROGRAM` are refused (and the same probe run as the owner is allowed, so the probe is real); every
  published port is on 127.0.0.1.

### 03_tailnet-access: the private link
- **Builds:** `host.sh` (`up`, `down`, `status`, `users [--reset NAME]`, `policy`); `ufw` with deny incoming and
  allow 443/tcp on `tailscale0` only; Tailscale from its official apt repository; `tailscale serve --https=443`
  (never Funnel); the access rule from `host.sh policy`; logins written once to a mode-600 file, never shown in
  a transcript; `HOSTING.md` for people.
- **Check:** `check_hosting.py` (all stages): shellcheck; the firewall rules; Tailscale signed in; `serve` sends
  443 to the api only and Funnel is off. **Person:** the phone login (`employee` gets the labelled general answer
  to the VaR question, `trading` gets the document answer), the access rule pasted, two-factor sign-in on,
  passwords moved to a password manager.

### 04_ci: tests on every pull request
- **Builds:** `.github/workflows/ci.yml`, on `pull_request` to `main` and `push` to `main`:
  - runs on GitHub-hosted `ubuntu-24.04` runners only, with `permissions: contents: read`, no secrets, and every
    action pinned to a full commit SHA;
  - job `lint`: `ruff check`, `ruff format --check`, `shellcheck host.sh`, `python -I _tools/links.py`;
  - job `test`: Poetry install from the lock file, `pytest -q`. Tests that need the live stack skip themselves
    (they already do: `tests/integration` checks for Postgres). Unit and API tests use fakes, so no model runs on
    GitHub;
  - job `secrets`: gitleaks over the diff (enforces "no secrets in code");
  - job `image`: `docker build` of the api image (not pushed anywhere), and `docker compose config -q` for the
    dev and hosted files with a dummy env file;
  - `.github/dependabot.yml` for GitHub Actions and Python updates.
- This takes the GitHub Actions part of core stage `07_tests-ci`; core 07 keeps test coverage and pre-commit
  (one home per job, D30).
- **The tech lead's one-time settings on GitHub:** a ruleset on `main` (pull request required, the 4 CI jobs
  must pass, no force-push); Actions > "Fork pull request workflows": require approval for all outside
  collaborators.
- **Check:** `_tools/check_ci.py`: actionlint on the workflow; asserts read-only permissions, SHA-pinned actions,
  no `pull_request_target`, and no `self-hosted` runner; runs the same 4 jobs locally. **Person:** pushes the
  branch, opens a PR, and sees 4 green checks; then a PR with a deliberately failing test shows red and cannot be
  merged.

### 05_cd: every passing merge goes live on the laptop
- **Design (D30, proposed): the laptop pulls; GitHub never reaches in.** The repository is public, and GitHub
  recommends against self-hosted runners on public repositories: a fork's pull request can change a workflow to
  run its own code on the runner, which here is the laptop. So no GitHub job runs on the laptop, GitHub holds no
  secret, and the laptop opens no new port.
- **Builds:**
  - `./host.sh deploy`, non-interactive and without sudo (the firewall and Tailscale are set up once in stage 03):
    1. `git fetch` in a separate deploy clone, `~/knowledge-assistant-deploy` (the working copy you edit is never
       touched). It links to the one `.env`.
    2. If `origin/main` moved, ask GitHub's public API (no token needed for a public repository) whether the CI
       workflow passed for that exact commit; if not, wait.
    3. Tag the running image `knowledge-assistant-api:previous`, check out the commit, build, apply
       `hosted_reader.sql`, `compose up -d` with the hosted overlay, and wait for health.
    4. Smoke test: `check_hosting.py --smoke` (no rebuild, no sudo, no model-heavy questions: login, groups,
       hardening, one `/ask`).
    5. If anything fails, restart the `previous` image and record the failure. The link stays up throughout:
       `tailscale serve` keeps pointing at 127.0.0.1:8000.
    6. Write `~/.local/state/knowledge-assistant/deployed.json` (commit, time, result). `host.sh status` and
       `/api/v1/health/live` show the deployed commit (the image gets a `GIT_SHA` build argument).
  - `ka-deploy.service` and `ka-deploy.timer`: systemd **user** units, every 5 minutes, installed by
    `./host.sh deploy --install`. GitHub's anonymous API limit (60 requests an hour) allows that.
  - `./host.sh deploy --pause` and `--resume`: switch automatic deploys off while you work in dev mode on the same
    containers.
- **Check:** `_tools/check_cd.py`, a drill with a local bare repository as `origin` and a fake CI status: a
  passing commit is deployed and healthy; a commit whose CI failed is skipped; a commit that breaks health is
  rolled back to `previous` within 3 minutes; a paused deployer does nothing. **Person:** merges a small PR on
  GitHub (for example, a wording change on the login page) and sees it on the phone within 10 minutes.
- **Rejected alternatives:**
  - a self-hosted runner on the laptop: unsafe with a public repository, as above. If the repository ever becomes
    private, it becomes acceptable with a protected `laptop` environment that needs your approval;
  - a GitHub runner that joins the tailnet and logs in over SSH: it would need a Tailscale key stored in GitHub
    and an SSH port open on the laptop, against D29 (only 443).

## 4. Decisions to accept with this plan

| Ref | Decision | Why |
|---|---|---|
| D29 | the five hosting layers (already proposed) | signed with stage 03 |
| D30 | CI on GitHub-hosted runners for every PR and for `main`; CD by a pull-based deployer on the laptop that deploys only commits on `main` whose CI passed; GitHub Actions moves from core 07 to deployment 04 | a public repository; no secrets in GitHub; no inbound access; one home per job |
| - | rebuild `secure-hosting` from the draft, one stage per commit | the tech lead's review: the draft is too large to review at once |

## 5. Watch out for

- The laptop is on the phone's hotspot. When it is offline, deploys wait and the link is down; both recover by
  themselves.
- Dev mode and hosted mode share the same containers. `check_ask.py` and dev work restart the api without the
  hardening, so pause the deployer first and run `./host.sh up` afterwards.
- The GitHub repository has no branches yet. The first push of `main` is the tech lead's.
- The Tailscale Personal plan is for non-commercial use (D22). For company use: Headscale or a paid plan.

## Sources (checked 2026-12-06)
- GitHub on self-hosted runners and public repositories: [approving workflow runs from public forks](https://docs.github.com/en/enterprise-server@3.12/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/approving-workflow-runs-from-public-forks),
  [GitHub Community](https://github.community/t/self-hosted-runner-security-with-public-repositories/17860),
  [Cortex AppSec rule](https://cortex-docs.paloaltonetworks.com/appsec-rules/ci-cd-security/system-configurations/appsec-cicd-181),
  [StepSecurity](https://www.stepsecurity.io/blog/defend-your-github-actions-ci-cd-environment-in-public-repositories)
