# 02_schema - create tables and indexes

One job: make the database match the data contract in `_shared/db-schema.md`, from code.

## Inputs
- Working (this run): `pipelines/ingestion/stages/01_infra/output/report.md`
- Reference (every run): `_shared/db-schema.md`
- Reference (every run): `_shared/coding-standards.md`

Do NOT load: the access model, chunking rules, later stages, the course repo.

## Process
1. If an input is missing or empty, stop and say which.
2. Write `infra/db/init/001_schema.sql`: idempotent (`IF NOT EXISTS`), mounted into
   `/docker-entrypoint-initdb.d` so a fresh volume self-initialises.
3. Apply it to the running database (the volume already exists from stage 01):
   `docker compose -f infra/compose.yml --env-file .env exec -T postgres psql -U rag -d rag -f /docker-entrypoint-initdb.d/001_schema.sql`.
4. Write the matching SQLAlchemy 2 models in `src/rag/common/db.py` (+ session factory from settings).

## Outputs
- `report.md` -> `output/`

## Check
Run `.venv/bin/python _tools/check_schema.py`: compares `information_schema` + `pg_indexes` against
`_shared/db-schema.md` (every table, column and index present, vector dim = 768), and confirms the
SQLAlchemy models' tables and columns match. Writes `output/check.md`.
