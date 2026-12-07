---
stage: deployment/02_hardening
status: checked
check: pass
date: 2026-12-07
---
# 02_hardening - report

## Plan
- Bring `infra/compose.hosted.yml` (hardening part) and `infra/db/hosted_reader.sql` over from the draft; review.
- Move the reader-account step from `host.sh` (bash + psql) into `_tools/hosting.py apply-reader`, so the deployer
  (stage 05) and the checks reuse it without a shell.
- Check with `_tools/check_hosting.py --stage hardening`: container facts, write and exec probes, a database probe
  as the reader and the same harmless probe as the owner, ports, `no-new-privileges` everywhere.

## What was built
| File | Purpose |
|---|---|
| `infra/compose.hosted.yml` | `api`: `rag_reader`, `read_only`, `/tmp` 16 MB `noexec,nosuid,nodev`, `cap_drop: ALL`, `no-new-privileges`, 128 pids; `no-new-privileges` on postgres, litellm, ollama, ollama-init |
| `infra/db/hosted_reader.sql` | idempotent `rag_reader`: SELECT on `documents`, `chunks`; read-only default; no create; `NOBYPASSRLS` |
| `_tools/hosting.py` | `ensure-secrets` also writes `RAG_READER_PASSWORD`; `apply-reader` (password on stdin); `compose_cmd()` shared with the checks |
| `_tools/check_hosting.py` | `--stage hardening` |
| `_shared/db-schema.md`, `_shared/stack.md`, `.env.example` | roles table, hosted overlay, the new variable name |

## Review fixes (against the draft)
| Finding | Fix |
|---|---|
| `GRANT CONNECT ON DATABASE rag` hard-coded the database name | granted on `current_database()` |
| `ollama-init` lacked `no-new-privileges` | added; the check now inspects every running service |
| The database probe only proved "refused" if the reader was actually tested | the harmless probes (update/delete `where false`, create) also run as the owner and must be allowed |
| Sequences were not revoked | `REVOKE ALL ON ALL SEQUENCES` |
| The /tmp exec probe accepted any non-zero exit | requires exit 126 (permission denied) and exit 1 for the `/app` write |

## Results
`.venv/bin/python _tools/check_hosting.py --stage hardening`: **11/11 ok**.
- `api`: user `app` (uid 10001), read-only root, caps dropped (none added), `no-new-privileges`, pids 128, no
  mounts, not privileged, `APP_ENV=hosted`, `POSTGRES_USER=rag_reader`. `touch /app/x` -> exit 1; `/tmp/t` -> 126.
- Reader: reads 20 chunks; superuser/createrole/createdb all false; update, delete, create ->
  `InsufficientPrivilege`; update without `read write` -> `ReadOnlySqlTransaction`; insert, truncate, drop,
  `COPY TO PROGRAM` refused. Owner: the same update, delete and create are `ALLOWED` (rolled back).
- Ports: 8000, 4000, 5432, 11434 all on 127.0.0.1. `/topics` as admin still 6 documents through `rag_reader`.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| Reader SQL applied by Python (`hosting.py apply-reader`), not bash | the deployer and checks reuse it; the password stays on stdin | D29 |
| The owner probe runs only harmless statements | it proves the probe can succeed without risking data (destructive probes run only as the reader, each rolled back) | none |

## Check
Command: `.venv/bin/python _tools/check_hosting.py --stage hardening` -> `check.md` first line: `pass` (attempt 2).
Attempt 1 failed in the check itself: the exec probe's stderr was read after stdout, so the exit code looked
missing; the probe now merges them (`2>&1`). The container was not changed between attempts.

## For the next stage
- The `api` runs hardened in hosted mode on 127.0.0.1:8000; `tailscale serve` can point at it.
- Dev work (`check_ask.py`, Swagger) needs the dev overlay again: `docker compose -f infra/compose.yml ... up -d api`.
