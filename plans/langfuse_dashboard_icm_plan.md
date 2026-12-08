# Plan: a traceability dashboard with Langfuse, built as an ICM pipeline

Goal: every question asked of the assistant (dev or hosted) becomes a Langfuse trace with one span per graph step,
the model actually used, tokens and latencies. A dashboard shows how the assistant behaves: volume, latency per
step, answer sources, fallbacks and errors. The tech lead can open it from the laptop or the phone. Restricted
document content never leaves the laptop.

Status: **accepted** (D31, 2026-12-06, with the change below); `03_dashboard` signed off 2026-12-08: the plan is complete on its branch. Decisions: D8 (Langfuse Cloud), D31 (where the
dashboard is hosted, proposed here) in [project_governance.md](../project_governance.md). This plan takes over
core-ai-service stage `06_tracing` ([core_ai_service_icm_plan.md](core_ai_service_icm_plan.md)). Core stage
`08_evals` writes its scores into the same Langfuse project.

**Changed when D31 was accepted (2026-12-06):** tracing stays in core stage `06_tracing` (branch
`core-ai-service-tracing-and-evals`), which builds what sections 3.01 and 3.02 describe (Langfuse settings, keys
in `.env`, instrumentation, masking, outage drill). This plan keeps only `03_dashboard`, on branch
`langfuse-dashboard`, after core 06 is signed.
Prerequisite: core-ai-service stage 05 signed (done). It is independent of the hosting plan; when both are done,
hosted requests are traced too.

---

## 1. Where the dashboard is hosted (D31, proposed)

**Recommendation: Langfuse Cloud, EU region, free Hobby plan (D8 stays). Self-host later, on a server with 16 GB
or more.**

| Option | Fits? | Why |
|---|---|---|
| **Langfuse Cloud EU, Hobby** (recommended) | yes | Free: 50,000 units a month (about 6,000 questions at roughly 8 observations each), 30 days of data, 2 users. Uses no laptop memory, works from the phone, and is always on, even when the laptop is offline. Data stays in the EU. |
| Self-host on this laptop | **no** | Langfuse v3/v4 runs 6 containers (web, worker, Postgres, ClickHouse, Redis/Valkey, S3/MinIO). The official minimums add up to about 21.5 GiB, ClickHouse alone 8 GiB. The laptop has 7.7 GB, about 4 GB free with the stack running, and swap almost full. It would starve the models and the assistant, and ClickHouse is reported to be OOM-killed during background merges below its minimum. |
| Self-host on Oracle Always Free | no | Cut to 2 OCPU / 12 GB in June 2026: below the minimum. It also adds a server to patch and back up, and idle instances can be reclaimed. |
| Langfuse v2 (one container) | no | End of life: no security fixes, which a safe setup cannot accept. |
| Arize Phoenix (one container) | no | Elastic License 2.0, not open source (rejected earlier, D8). |

What this means for the original constraints:
- **Local only.** D8 already allows traces to go to Langfuse EU. This plan adds masking (section 3), so the
  content of restricted documents and the answers built from them stay on the laptop.
- **No required API keys.** Tracing is optional: with no keys in `.env` it is switched off, and the assistant works
  the same. The tech lead creates the keys in Langfuse and pastes them into `.env`; the agent never asks for
  them and never prints them.

The move to self-hosting later is a configuration change: `LANGFUSE_HOST` and the keys. See section 4, "Later".

## 2. How ICM is used here

- New pipeline `knowledge-assistant/pipelines/observability/`, the fourth in the umbrella. Each stage has a
  contract, one check command, and a `check.md` verdict. The tech lead signs each stage off, then the agent
  commits `stage(observability/NN): ...` (D26).
- Core stage `06_tracing` becomes a pointer to this pipeline (one home per job).

```
 /ask ─► LangGraph (guardrail ─► retrieve ─► grade ─► generate ─► validate)
            │  one trace per request, one span per step, masked at export
            ▼
   Langfuse Python SDK (OpenTelemetry, batched in the background, never blocks a request)
            │  HTTPS, outbound only
            ▼
   Langfuse Cloud EU ─► project "knowledge-assistant" ─► dashboard "Assistant operations"
                                                          (laptop browser or phone, your login + 2FA)
```

## 3. Stages (`knowledge-assistant/pipelines/observability/stages/`)

| Stage | Job | Check |
|---|---|---|
| `01_langfuse-project` | the Langfuse organization, project and keys; secure sign-in; settings in `.env` | script (connection) + **person** (account set-up) |
| `02_instrumentation` | traces and spans from the service, masking, outage-safe | script |
| `03_dashboard` | the dashboard and saved views | script (numbers match) + **person** signs the dashboard |

### 01_langfuse-project: the place the traces go
- **The tech lead does (once):**
  - create a Langfuse Cloud account in the **EU** region (`cloud.langfuse.com`), signing in with Google or
    GitHub with two-factor sign-in on;
  - create the organization and the project `knowledge-assistant`; no other members (Hobby allows 2 users);
    public trace sharing off;
  - create a project API key pair and paste it into `.env` (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`).
- **The agent builds:**
  - `.env.example` gets `LANGFUSE_PUBLIC_KEY=`, `LANGFUSE_SECRET_KEY=`, `LANGFUSE_HOST=https://cloud.langfuse.com`,
    `TRACE_RESTRICTED_CONTENT=false` and `TRACE_SALT=` (created by `hosting.py ensure-secrets`);
  - `settings.py` gets those settings;
  - `compose.yml` and `compose.hosted.yml` pass them to the `api`;
  - the Langfuse SDK is added with Poetry and pinned in the lock file.
- **Check:** `_tools/check_langfuse.py --connect`: the keys are present (never printed); the SDK `auth_check()`
  passes; the host is the EU one; the `api` container can reach it (in hosted mode, too). **Person:** confirms
  two-factor sign-in and that the project has no other members.

### 02_instrumentation: what each trace contains
- **Builds** (`src/rag/service/tracing.py`, wired in `graph/workflow.py` and `ask.py`):
  - one trace per `/ask`:
    - `user_id`: an HMAC of the login name with `TRACE_SALT`, so the dashboard can count users without naming
      them;
    - tags: the caller's groups and `answer_source`;
    - `environment`: `dev` or `hosted`;
    - `release`: the git commit (`GIT_SHA`);
  - one span per step: `guardrail`, `retrieve` (query, top_k, hits, chunk ids, document titles), `grade`,
    `rewrite`, `generate` (a generation with the model alias, the model actually used, tokens and latency),
    `validate_citations`. The trace output carries `timings_ms`;
  - **masking at export** (`mask_otel_spans`, which also covers spans from LangChain and LangGraph): the text of
    any chunk whose groups are not only `all-employees` is replaced by
    `[restricted: <document title>, p.<n>]`, and so is the answer and the prompt of any request that used one.
    `TRACE_RESTRICTED_CONTENT=true` turns masking off, for a debugging session with synthetic data only;
  - **LiteLLM's own Langfuse callback stays off**: it would send prompts, restricted chunks included, without our
    masking. Model details come from the app's `generate` span instead;
  - **outage-safe**: the SDK sends in the background with short timeouts. If Langfuse is unreachable, `/ask`
    still answers at its normal speed. The SDK flushes on shutdown.
- **Check:** `_tools/check_traces.py` sends 3 questions (SKAT from documents; the weather, a general answer; the
  VaR question as `trading`, restricted), then fetches the traces through the Langfuse public API and asserts:
  - every step span is present with a latency;
  - the generation has `model_used` and tokens;
  - the restricted trace has no "2.4 million" anywhere, and its chunks show as `[restricted: ...]`;
  - `user_id` is not a login name;
  - `environment` and `release` are set.

  A drill then points `LANGFUSE_HOST` at an unreachable address: `/ask` still returns 200 with no added latency
  over 1 s. It then restores the host.

### 03_dashboard: what the tech lead looks at
- **Builds:** `_shared/dashboard.md`, the dashboard spec: one home for what each widget means. The tech lead
  builds the dashboard "Assistant operations" from it in Langfuse (custom dashboards), or the agent creates it
  through the API if Langfuse offers one for dashboards at that time.
  - Volume: questions per day, split by `environment`.
  - Latency: p50 and p95 of the whole request and of each step (target from core stage 08: p95 ≤ 20 s).
  - Answer sources: shares of `documents`, `general_knowledge` and `refused` (D27).
  - Models: the share of answers from `chat-fallback` (a rising share means the primary model is failing).
  - Errors: 503s (busy, models down) and failed citation checks.
  - Tokens per day.
  - After core 08: the eval scores per release (hit@5, source_correct, access_leak).
  - Saved views: "slow requests" (> 20 s), "general answers" (to find gaps in the documents), "fallbacks".
- **Check:** `_tools/check_dashboard.py` sends 5 known questions, then queries the Langfuse metrics API for the
  last hour and asserts that the counts per `answer_source` and the trace count match what it sent. **Person:**
  opens the dashboard on the laptop and on the phone, checks that the widgets match the spec, and signs.

## 4. Later (not in this plan)

- **Self-hosting**, once there is a server with 16 GB or more (or the laptop is upgraded):
  - the official Docker Compose (web, worker, Postgres, ClickHouse, Valkey, MinIO), with memory limits;
  - headless initialization (`LANGFUSE_INIT_*`: organization, project, keys, one user) and
    `AUTH_DISABLE_SIGNUP=true`;
  - every port on 127.0.0.1, reached through `tailscale serve --https=8443`, with a `ufw` rule for 8443 on
    `tailscale0` (the same pattern as D29);
  - then switch `LANGFUSE_HOST` and the keys. Traces already in Cloud stay there (30 days on Hobby).
- Alerts (for example, an email when the p95 latency or the fallback share crosses a threshold), if Langfuse
  offers them on the plan in use.

## 5. Decisions to accept with this plan

| Ref | Decision | Why |
|---|---|---|
| D31 | The dashboard is hosted on Langfuse Cloud EU (Hobby); self-hosting waits for a 16 GB+ server | the laptop cannot hold self-hosted Langfuse next to the models |
| D31 | Restricted content is masked at export; LiteLLM's callback stays off | traces leave the laptop; only public and synthetic content may |
| D31 | Core `06_tracing` moves to `observability/02_instrumentation` | one home per job |

## Sources (checked 2026-12-06)
- Langfuse self-hosting sizing: [scaling](https://langfuse.com/self-hosting/scaling),
  [ClickHouse for self-hosted Langfuse](https://langfuse.com/resources/engineering/clickhouse-for-self-hosted-langfuse),
  [ClickHouse](https://langfuse.com/self-hosting/infrastructure/clickhouse),
  [deployment traps (OOM during merges)](https://yaohehe.github.io/2026-05-18-langfuse-self-hosted-deployment-traps-6-real-probl-en.html)
- Langfuse Cloud plans: [pricing](https://langfuse.com/pricing)
- Masking: [masking docs](https://langfuse.com/docs/observability/features/masking),
  [export-stage masking, June 2026](https://langfuse.com/changelog/2026-06-16-python-sdk-export-stage-masking.md)
- Self-host hardening, for later: [headless initialization](https://langfuse.com/self-hosting/headless-initialization),
  [hardening](https://langfuse.com/self-hosting/configuration/hardening)
- Oracle Always Free: [InfoQ, July 2026](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)
