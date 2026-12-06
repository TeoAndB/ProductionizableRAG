# Access model - groups and what each may read

Access control is an `access_groups text[]` label on every document, copied onto every chunk, and
filtered in SQL with the caller's groups **before** anything reaches the LLM (D11).

## Groups (finance demo)

| Group | Can read |
|---|---|
| `all-employees` | public / general policy documents |
| `trading-desk` | trading limits, desk procedures |
| `investment-committee` | investment memos |
| `compliance` | everything above + compliance reviews |

## Rules

1. **Every caller holds `all-employees`.** A request with no group information is treated as
   `[all-employees]` only.
2. Groups are additive: a caller sees a chunk when `chunk.access_groups && caller_groups` (array overlap).
3. "Compliance reads everything above" is implemented in the **labels**, not in code: every restricted
   document lists `compliance` in its `access_groups`, and compliance staff also hold `all-employees`.
   There is no group hierarchy in SQL, so the rule is auditable by reading `data/manifest.yaml`.
4. A document must carry at least one group. Labels are set in `data/manifest.yaml` (ingestion stage 03)
   and approved by a person, because this is the GDPR/RBAC decision.

## Where the caller's groups come from

| Environment | Source | Name |
|---|---|---|
| local dev | HTTP header | `X-User-Groups: trading-desk,compliance` (comma-separated) |
| production | Entra ID token | `groups` claim, mapped to these names by the infrastructure engineer |
