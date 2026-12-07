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

## What leaves the laptop (tracing, D31)

Traces of `/ask` go to Langfuse Cloud EU (core-ai-service stage 06). A chunk counts as **restricted** when its
`access_groups` are anything other than exactly `[all-employees]` (an empty list counts as restricted).
`src/rag/service/tracing.py` masks before anything reaches the SDK:

- restricted chunk text becomes `[restricted: <title>, p.<n>]`, prompts included;
- a model reply whose prompt held restricted text, and a `documents` answer written from restricted chunks,
  become `[restricted answer: <titles>]`;
- the caller is stored as a salted hash (`TRACE_SALT`), never the login name; groups are trace tags.

Questions, public chunks and general-knowledge answers are sent as they are. `TRACE_RESTRICTED_CONTENT=true`
turns masking off, for synthetic data only. LiteLLM's own Langfuse callback stays off (it cannot mask).

The eval runner (`_tools/run_evals.py`, core-ai-service stage 08) uploads datasets and experiment results through its own
masked client (`src/rag/eval/masking.py`): any string holding restricted chunk text, a `must_not_contain` phrase,
or the expected answer or evidence of a restricted document becomes `[restricted]`, and answers written from restricted
documents become `[restricted answer: <titles>]`. Its judge calls go to LiteLLM untraced.
