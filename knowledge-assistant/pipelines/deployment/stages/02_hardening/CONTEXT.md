# 02_hardening - if the app were broken into

One job: even someone who takes over the `api` process cannot change the app, run downloaded files, write to the
database, or reach the laptop.

## Inputs
- Working (this run): `pipelines/deployment/stages/01_login/output/report.md`
- Reference (every run): `../plans/secure_hosting_icm_plan.md` (stage 02), `../project_governance.md` (D29)
- Reference (every run): `_shared/db-schema.md` (tables, roles), `_shared/stack.md` (containers), `infra/compose.yml`

Do NOT load: the login internals beyond the stage 01 report, the graph, the eval sets.

## Process
1. If an input is missing or empty, stop and say which.
2. `infra/compose.hosted.yml`: the `api` read-only, a 16 MB `noexec` `/tmp`, `cap_drop: ALL`,
   `no-new-privileges`, 128 processes, no host folders, no Docker socket, the `rag_reader` account;
   `no-new-privileges` on every service.
3. `infra/db/hosted_reader.sql`: idempotent role `rag_reader`, SELECT on `documents` and `chunks`, read-only
   transactions, no create.
4. `_tools/hosting.py ensure-secrets` also writes `RAG_READER_PASSWORD`; `apply-reader` applies the SQL with the
   password on stdin (never on a command line). `.env` stays mode 600.

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
`.venv/bin/python _tools/check_hosting.py --stage hardening`: `docker inspect` facts; writing `/app` fails; a file
copied to `/tmp` cannot run; the reader can SELECT, but update, insert, delete, truncate, create, drop and
`COPY TO PROGRAM` are refused, while the same probe as the owner is allowed (so the probe is real); every
published port is on 127.0.0.1.
