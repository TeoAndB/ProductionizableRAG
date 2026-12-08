# Running and hosting the Knowledge Assistant

How to run the assistant on this laptop, how to open it from your phone, and how the hosted mode is
secured. Run every command from `knowledge-assistant/`.

Status: the hosted mode is built and its script checks pass (deployment stages 01-03, awaiting the tech lead's
sign-off). The last checks are a person signing the laptop in to Tailscale and logging in from the phone. Design:
decisions D29 (hosting) and D30 (CI/CD) in [../project_governance.md](../project_governance.md); the stages:
[pipelines/deployment/](pipelines/deployment/CONTEXT.md).

## 1. Two ways to run it

| Mode | For | Who can reach it | Groups come from | Swagger |
|---|---|---|---|---|
| **dev** (`APP_ENV=dev`) | building and testing on the laptop | this laptop only, `http://127.0.0.1:8000` | the `X-User-Groups` header (anyone can set it) | yes, `/docs` |
| **hosted** (`./host.sh up`) | using it from your phone | your devices signed in to your Tailscale account | the account you log in with | no |

Never expose dev mode beyond 127.0.0.1: the header lets a caller claim any group.

## 2. First-time setup (both modes)

1. Install Docker (with the NVIDIA Container Toolkit for the GPU) and Poetry, then run `poetry install`.
2. `cp .env.example .env`, then set `POSTGRES_PASSWORD` and `LITELLM_MASTER_KEY` to long random values. `.env`
   is gitignored. Leave the three hosted-mode values empty: `host.sh` fills them in.
3. Start the stack in dev mode (next section). On the first start `ollama-init` downloads the models, which takes
   a few minutes.
4. Load the documents (the ingestion pipeline, [pipelines/ingestion/](pipelines/ingestion/CONTEXT.md)):
   ```
   poetry run ingest parse --manifest data/manifest.yaml --out pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl
   poetry run ingest load --chunks pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl
   ```

## 3. Dev mode

```
docker compose -f infra/compose.yml -f infra/compose.gpu.yml --env-file .env up -d   # drop the gpu file without a GPU
```

Open `http://127.0.0.1:8000/docs`. `POST /api/v1/ask` has three ready examples; set `X-User-Groups` (for example
`trading-desk`) to act as a member of a group. Stop with the same command and `stop` instead of `up -d`.

## 4. Hosted mode: open it from your phone

| Command | What it does |
|---|---|
| `./host.sh up` | starts everything and opens the private link (the first run also does the one-time setup below) |
| `./host.sh status` | containers, health, the link, the firewall |
| `./host.sh down` | closes the link and stops the containers; your data is kept |
| `./host.sh users` | new passwords for all five logins, written to `~/knowledge-assistant-logins.txt` (mode 600) |
| `./host.sh users --reset NAME` | a new password for one login (added to the end of that file); signs that login out everywhere |
| `./host.sh policy` | prints the Tailscale access rule to paste in the admin console |

The first `./host.sh up`:
1. creates `SESSION_SECRET`, `RAG_READER_PASSWORD` and the five logins in `.env` (password hashes only). The
   passwords go to `~/knowledge-assistant-logins.txt` (mode 600), never to the screen: save them in a password
   manager, then delete the file;
2. creates the read-only database account, builds the app and starts the containers in hosted mode;
3. turns on the firewall (needs your sudo password): it blocks every incoming connection, except HTTPS from
   your Tailscale devices;
4. installs Tailscale if it is missing and shows a link to sign this laptop in (use the same account as on
   your phone);
5. opens the link with `tailscale serve` and prints it (and a QR code, if `qrencode` is installed).

If it says HTTPS certificates are off, turn on MagicDNS and HTTPS in the Tailscale admin console and run
`./host.sh up` again.

Once, on your phone and in the Tailscale console:
- install the Tailscale app on the phone and sign in with the same account;
- run `./host.sh policy` and paste the rule at https://login.tailscale.com/admin/acls: your devices can then reach
  this laptop on HTTPS only;
- turn on two-factor sign-in for that account (whoever controls it can reach the link).

The logins:

| Login | Sees documents for |
|---|---|
| `employee` | all-employees |
| `trading` | all-employees, trading-desk |
| `investment` | all-employees, investment-committee |
| `compliance` | all-employees, compliance |
| `admin` | all four groups (sees everything; no other powers) |

The laptop runs on your phone's hotspot, so when the phone leaves, the link goes down too.

## 5. How the hosted mode is secured

Assume someone has the link **and** a username and password. Each layer below still holds if the one before
it fails.

| Layer | What it does | What it stops |
|---|---|---|
| **Private link** | `tailscale serve` publishes HTTPS only inside your tailnet. Funnel (public internet) is never used. | Anyone not signed in to your Tailscale account cannot even load the page. |
| **Access rule + firewall** | The Tailscale rule and `ufw` let your devices reach only port 443 of the laptop; all other incoming traffic is dropped. Every container port is bound to 127.0.0.1. | Reaching Postgres, LiteLLM, Ollama, SSH or other services on the laptop (such as Apache on port 80). |
| **Login on every route** | Passwords are stored as scrypt hashes. The session cookie is HMAC-signed, HttpOnly, Secure and SameSite=Strict, and lasts 12 h. A new password ends old sessions. 5 failures lock a username for 15 minutes, and failed logins are slowed down. | Guessing passwords; forged or edited cookies; other websites acting on your session. |
| **Narrow app surface** | A logged-in user can only ask questions and list topics. Swagger and the `X-User-Groups` header are off; groups come from the login. Strict content security policy; the page shows answers as text, never as HTML. | Claiming other groups; injecting scripts through an answer; exploring the API. |
| **Locked-down container** | The app runs as a non-root user with a read-only filesystem, no Linux capabilities, `no-new-privileges`, at most 128 processes, a memory limit, and a `noexec` `/tmp`. It has no host folders and no Docker socket. | A bug in the app becoming control of the laptop: it cannot install tools, change its code, or touch your files. |
| **Read-only database account** | The app connects as `rag_reader`: SELECT on `documents` and `chunks` only, read-only transactions, no admin rights. | Changing or deleting the knowledge base, even through a SQL injection bug. |

What is stored where:
- `.env` (mode 600, gitignored): the session secret, the database passwords, and the password hashes.
- `~/knowledge-assistant-logins.txt` (mode 600), after `./host.sh up` or `users`: the plain passwords. Move them
  to a password manager and delete the file.

What the layers do not cover:
- Someone who controls your Tailscale account and has a password sees what that login may see. Use two-factor
  sign-in, and use the `employee` login for demos.
- An answer can only show documents the login may read, and an admin login sees everything.
- Your own user account is in the `docker` group, which is root-equivalent on the laptop. The hosted app
  cannot use that, but keep the laptop's own login secure.
- Tailscale's free Personal plan is for non-commercial use (D22).

## 6. Checking it

```
.venv/bin/python _tools/check_hosting.py --stage login       # 01: login, sessions, groups, headers
.venv/bin/python _tools/check_hosting.py --stage hardening   # 02: container, database account, ports
sudo -v && .venv/bin/python _tools/check_hosting.py          # all, plus 03: host.sh, firewall, Tailscale
```

Each writes its stage's `output/check.md` under [pipelines/deployment/stages/](pipelines/deployment/CONTEXT.md).
They check every layer above without using any password: logins are signed with `SESSION_SECRET` for the test.
The Tailscale row stays `pending` until the laptop is signed in.

Note: `_tools/check_ask.py` (core stage 05) restarts the app in dev mode. Run `./host.sh up` again afterwards.

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `./host.sh up` stops at "did not start" | `docker logs knowledge-assistant-api-1`; in hosted mode it refuses to start without accounts or a 32+ character `SESSION_SECRET` |
| "too many attempts" on the phone | wait 15 minutes, or `docker restart knowledge-assistant-api-1` (clears the lockout) |
| forgot a password | `./host.sh users --reset NAME` |
| the link does not open | the Tailscale app is on and signed in on the phone; `./host.sh status` on the laptop |

## 8. CI: every pull request is tested on GitHub (stage 04_ci, D30)

`.github/workflows/ci.yml` (repository root) runs on every pull request to `main` and every push to `main`,
on GitHub's own `ubuntu-24.04` machines, with a read-only token and no secrets:

| Job | What it runs |
|---|---|
| `lint` | `ruff check`, `ruff format --check` (the version in `poetry.lock`), `shellcheck host.sh`, `links.py` |
| `test` | `poetry install` from the lock file, the offline `pytest` suite with the 85 % coverage floor, `mypy` |
| `secrets` | gitleaks over the whole git history |
| `image` | `docker compose config` for the dev and hosted files with a dummy env, `docker build` of the api (not pushed) |

No model runs on GitHub: tests that need the live stack are marked `integration` and are left out. Every action is
pinned to a commit SHA and every image to a digest; Dependabot (`.github/dependabot.yml`) proposes updates weekly,
as pull requests that go through the same CI.

Before pushing, run the same rules and jobs on the laptop:

```
.venv/bin/python _tools/check_ci.py
```

**One-time settings on GitHub (the tech lead):**
1. Settings > Rules > Rulesets > New branch ruleset, target `main` (the default branch): turn on "Require a pull
   request before merging", "Require status checks to pass" with `lint`, `test`, `secrets` and `image`
   (they appear after the first CI run), "Block force pushes" and "Restrict deletions". Enforcement: Active.
2. Settings > Actions > General > "Approval for running fork pull request workflows from contributors": "Require
   approval for all external contributors". Workflow permissions: "Read repository contents".
3. Push the branch, open a pull request, and wait for 4 green checks.

## 9. CD: every passing merge goes live on the laptop (stage 05_cd, D30)

The laptop **pulls**; GitHub never connects to it and holds no secret. A systemd user timer runs a deploy pass
every 5 minutes, from a separate deploy clone, `~/knowledge-assistant-deploy` (the copy you edit is never touched;
both share one `.env` and one `.venv` through links):

1. `git fetch` `main`. Nothing new: done.
2. Ask GitHub's public API (no token) whether `ci.yml` passed for that exact commit. Still running: wait for the
   next pass. Failed: skip that commit for good.
3. Tag the running image `knowledge-assistant-api:previous`, check out the commit, build the api with its commit
   id, update the read-only database account, restart **only the api**.
4. Wait until `/api/v1/health/live` reports the new commit (`"release"`), then the smoke test
   (`check_hosting.py --smoke`: login, groups, defences, hardening, one `/ask`).
5. Anything fails: the `previous` image is restarted and the commit is remembered as failed. The link stays up.

| Command | What it does |
|---|---|
| `./host.sh deploy --install` | creates the deploy clone and turns the timer on (after `secure-hosting` is merged to `main`) |
| `./host.sh deploy` | one pass now |
| `./host.sh deploy --status` | the deployed commit, the last failure, what is running |
| `./host.sh deploy --pause` / `--resume` | switch automatic deploys off while you work in dev mode on the same containers |
| `./host.sh deploy --uninstall` | remove the timer (clone and state are kept) |

State: `~/.local/state/knowledge-assistant/deployed.json` and `deploy.log`; `journalctl --user -u ka-deploy`. Run
`loginctl enable-linger "$USER"` once so the timer also runs while you are logged out.

Not deployed automatically: changes to postgres, LiteLLM or Ollama (`infra/` other than the hosted overlay and the
reader SQL). The deployer logs "infra changed: run ./host.sh up"; run it when convenient. The deployer itself is
part of the repository: a merged change to `_tools/deploy.py` is used from the next pass on.

The drill: `.venv/bin/python _tools/check_cd.py` (a local bare repository as `origin`, a fake CI status; a passing
commit, a failed CI, a broken release rolled back, pause and resume). Pause the real deployer before running it.
