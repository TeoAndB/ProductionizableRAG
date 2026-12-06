# Deployment options: a free, open-source path from laptop to a running service with a UI

Status: research, 2026-12-06. Nothing here is built. **D22 (deployment and access: this laptop over Tailscale) D23 (a Swagger preview over
Tailscale right after core stage 05) and D19 (licence-clean models) were accepted by the tech lead on 2026-12-06**; D20-D21 in [project_governance.md](../project_governance.md) are still
proposals awaiting approval. Licence facts were checked on
the web on 2026-12-06 (sources at the end). Before going live, re-read each project's own LICENSE file.

Constraint (tech lead, 2026-12-06): it must be deployable at some point, with a UI, using **free and open-source**
components. Azure stays the target-state mapping (D1). Every pick below has a named Azure equivalent, so moving to Azure
later swaps components, not code.

---

## 1. What deployment adds to today's local stack

| Gap | Today (local) | Needed when deployed |
|---|---|---|
| A UI for non-developers | Swagger `/docs` | a chat page that shows answers with citations |
| Who the caller is | `X-User-Groups` header, which anyone can set | a real login; groups read from a **signed token**, never from a header the browser controls |
| One safe entry point | ports on 127.0.0.1 | HTTPS on one port, everything else private |
| A host that stays up | the laptop, while it is on | a machine that runs 24/7 (or accepts that it doesn't) |
| Shipping | `docker compose up` by hand | CI builds and scans images, then the host pulls them |
| Secrets | `.env` on the laptop | `.env` on the host, encrypted at rest in git or kept outside it |
| Data safety | a Docker volume | nightly database backup, stored off the host |
| Knowing it works | `docker ps` | an uptime check and logs |
| Licences | not checked for the models | every component and **every model** allowed for company use |

---

## 2. Recommended stack

| Concern | Pick | Licence | Why | Rejected | Azure equivalent |
|---|---|---|---|---|---|
| Chat UI | **Chainlit** (Python), a thin client over `/api/v1/ask` | Apache-2.0 | Python only, as is the rest of the codebase. Built-in chat, streaming and source panels for citations. Built-in OAuth login (Keycloak, Azure AD / Entra ID, generic OIDC). | **Open WebUI**: since 2025 a BSD-3 licence with a branding clause, so not OSI open source; it also runs its own RAG, which duplicates ours. **LibreChat** (MIT): heavy (MongoDB, Meilisearch). **Gradio** (Apache-2.0): no built-in OIDC login. | Container Apps (same image) |
| UI fallback | **Streamlit** (`st.login` for OIDC) | Apache-2.0 | Backed by Snowflake. Use it if Chainlit's community maintenance stalls: its original company stepped back in May 2025 and volunteer maintainers run it now. | - | Container Apps |
| Login and groups | **Keycloak** | Apache-2.0 | The closest open-source stand-in for Entra ID: OIDC, groups, and a `groups` claim mapper. The API checks the token and reads `groups`, which is the same code path as Entra ID in production (D11). | **Zitadel**: AGPL-3.0. **Authelia** (Apache-2.0): a forward-auth proxy that passes groups as a header, not in a token. **Authentik**: MIT core plus a source-available enterprise folder, and lighter than Keycloak; second choice. | Entra ID |
| Private access (**accepted, D22**) | **Tailscale**: free Personal plan, client BSD-3. **Headscale** (BSD-3), the open-source control server, is the switch if the free plan's terms stop fitting (section 3a). | see left | Colleagues reach the service without any port open to the internet; only people invited to the tailnet can connect. | Cloudflare Tunnel: free but proprietary, and public. Use it only if a public URL is ever required. | Private endpoints / VPN gateway |
| HTTPS and routing | **Tailscale Serve** on the Tailscale deployment: HTTPS with the tailnet's `*.ts.net` certificate, `/` to the UI and `/auth` to Keycloak. **Caddy** (Apache-2.0) only on a public host. | BSD-3 / Apache-2.0 | No certificate handling and no extra container on the laptop. | Traefik (MIT): more configuration for one host. nginx: TLS by hand. | Front Door / Application Gateway |
| Deployment unit | **Docker Compose** plus a `compose.deploy.yml` override (ui, keycloak, uptime-kuma) | Apache-2.0 | Same files as development; no new platform to learn. | **Kubernetes / k3s** (Apache-2.0): too much for one host. **Coolify** (Apache-2.0): handy git-push deploys, but uses extra RAM; consider it once there's a server. **Dokploy**: part source-available. | Container Apps / AKS |
| Inference | **Ollama** (MIT) behind **LiteLLM** (MIT core) | MIT | Already in place (D3, D4). LiteLLM's SSO and audit logs are enterprise features. We don't need them: login happens in Keycloak, not in LiteLLM. | vLLM (Apache-2.0): needs more GPU than 4 GB | Azure OpenAI |
| Database | **PostgreSQL 16 + pgvector** | PostgreSQL licence | Already in place (D5). | - | Azure Database for PostgreSQL |
| Tracing | **Langfuse Cloud** Hobby tier for now; **self-hosted Langfuse** (MIT core) when there's a server with 16 GB or more | MIT core (`ee/` folders excluded) | D8 unchanged. A self-hosted Langfuse needs ClickHouse (at least 8 GiB), Redis and S3, which is too much for this laptop. | **Arize Phoenix**: one container, but Elastic License 2.0 (source-available). **Opik** (Apache-2.0): even heavier. | Application Insights + self-hosted Langfuse |
| CI/CD | **GitHub Actions** + **GHCR** (already core stage 07), **Trivy** image scan (Apache-2.0), **Dependabot** | free tiers / Apache-2.0 | Builds, tests and scans every image; the host pulls tagged images. | Jenkins: one more server to run | Azure DevOps / GitHub Actions |
| Secrets | `.env` on the host; optionally **SOPS + age** to keep it encrypted in git | MPL-2.0 / BSD-3 | No new service to run. | Vault (BUSL since 2023), Infisical: another service | Key Vault |
| Backups | nightly `pg_dump` + **restic** to a second disk or free object storage | BSD-2 | The knowledge base can be rebuilt by re-ingesting, but users and audit data cannot. | - | Built-in PostgreSQL backups |
| Uptime | **Uptime Kuma** | MIT | One container; checks `/health` and alerts. | Prometheus + Grafana: about 500 MB, worth it later | Azure Monitor |

---

## 3. Where to run it for free

| Host | What you get | Fit | Watch out |
|---|---|---|---|
| **This laptop** (or a spare PC) + Tailscale | RTX 3050 4 GB, 7.5 GB RAM | The only free option with a GPU. Good for a demo to a few colleagues. | Only up while the laptop is on. RAM is tight (section 5). |
| **Oracle Cloud Always Free**, Ampere A1 (ARM) | Reported **halved from 15 June 2026 to 2 OCPU / 12 GB** (older pages still say 4 / 24) | Enough RAM for the whole stack including Keycloak. Always on. | **CPU only**: a 1.5B-4B model answers in tens of seconds. Needs a card at sign-up. Idle instances can be reclaimed. Not open source, just free. |
| **Hugging Face Spaces**, CPU basic | 2 vCPU / 16 GB, free on paper | The UI alone, at most | One container per Space, sleeps after 48 h idle, and 2026 forum reports say free quotas are unreliable. Not for this stack. |

**Decision (D22, accepted 2026-12-06):** deploy first on this laptop with Tailscale (zero cost, has the GPU). Oracle
Always Free stays the option if an always-on host is needed, with the 1.5B model and Tailscale on it as well. Move to
Azure when there's budget, following the mapping in section 2.

### 3a. Tailscale: how it is used and its limits

- **What it does:** every machine joins a private network (a *tailnet*) through WireGuard. The laptop gets a name such
  as `knowledge-assistant.<tailnet>.ts.net`, reachable only from devices logged in to the same tailnet. Nothing is
  opened on the router or to the internet.
- **Setup on the laptop (deployment stage 01_tailnet-preview, section 7):** install Tailscale from its apt repository, then `sudo tailscale up`. In the admin
  console, turn on **MagicDNS** and **HTTPS certificates**. Run `tailscale serve` to publish HTTPS on the `ts.net` name,
  with `/` going to the UI and `/auth` to Keycloak. The containers stay bound to 127.0.0.1. Exact commands are tested in
  stage 01 and written into stage 03's runbook.
- **Who gets in:** invite colleagues to the tailnet, or *share* only this one machine with them. Add a tailnet access
  rule that allows them port 443 on this machine and nothing else. **The tailnet decides who can connect; Keycloak
  decides who they are and which groups they hold** (D21). Both are needed.
- **Free Personal plan limits (checked 2026-12-06):** up to **6 users**, unlimited devices, 3 ACL groups, and
  **non-commercial use only**. That fits a demo and this case study. **For company use**, switch to **Headscale**
  (BSD-3, self-hosted, no user limit or use restriction; the same Tailscale apps connect to it) or to a paid Tailscale
  plan. The compose files and the app don't change either way.
- **What it doesn't solve:** the service is up only while the laptop is on and online.

---

## 4. Target architecture (deploy profile)

```
 colleague's device ──tailnet (WireGuard)──► tailscale serve :443 (https://knowledge-assistant.<tailnet>.ts.net)
                                               ├── /      ──► ui (Chainlit) ──Bearer token──► api (FastAPI) /api/v1/ask
                                               └── /auth  ──► Keycloak (login, groups)                │
                                                                                                      ├─ SQL with WHERE access_groups && :token_groups
                                                                                                      │      └─► PostgreSQL + pgvector
                                                                                                      └─► LiteLLM ─► Ollama (GPU)
 bound to 127.0.0.1, never on the tailnet: postgres, litellm, ollama, keycloak admin.  Tracing ─► Langfuse Cloud (synthetic data only, D8)
 on a public host instead: Caddy :443 takes the place of tailscale serve.
```

The rule that changes in production: **the API trusts groups only from a token it verifies** against Keycloak's signing
keys (JWKS), read from the `groups` claim. The `X-User-Groups` header works only when `APP_ENV=dev`. The same check
later points at Entra ID by changing the token issuer URL.

---

## 5. RAM budget (estimates to be measured, not facts)

| Container | Laptop, GPU profile | Oracle 12 GB, CPU profile |
|---|---|---|
| postgres | ~0.1 GB | ~0.2 GB |
| ollama + chat model | ~0.5 GB RAM (model in VRAM) | ~1.5-3 GB (1.5B-4B model in RAM) |
| litellm | 1.0-1.5 GB (measured idle ~0.97 GB, D15) | 1.0-1.5 GB |
| api | ~0.3 GB | ~0.3 GB |
| ui (Chainlit) | ~0.2 GB | ~0.2 GB |
| keycloak | ~0.5-1 GB | ~0.5-1 GB |
| uptime-kuma (+ caddy on a public host); tailscaled runs on the host | ~0.1 GB | ~0.1 GB |
| **total** | **~3-4 GB**: fits only with other desktop apps closed | **~4-6.5 GB**: fits |

LiteLLM is the largest single item. If RAM runs short on the laptop, Keycloak can run only for the demo, while
development keeps the header mode.

---

## 6. Licence findings that affect existing decisions

1. **`qwen2.5:3b-instruct` is not Apache-2.0.** It uses the *Qwen Research* licence, which secondary sources describe as
   non-commercial; the other Qwen2.5 sizes, including 1.5B, are Apache-2.0. It is the core plan's primary model (D3), so
   it is acceptable for a demo but not for a company deployment. Replacement (D19, **accepted 2026-12-06**): **`qwen3:4b`** (Apache-2.0,
   about 2.5 GB at Q4; measured: fully on the GPU only with `num_gpu 99`, ~36 tok/s, see `knowledge-assistant/_shared/models.md`), with
   `qwen2.5:1.5b-instruct` (Apache-2.0) as the fallback.
2. **`llama3.2:3b`** (core plan fallback) uses the Llama 3.2 Community Licence: free with conditions (attribution, an
   acceptable-use policy), but not OSI open source. Keep it only if the tech lead accepts that licence. Otherwise use
   `qwen3:1.7b` (Apache-2.0).
3. **Open WebUI** is not OSI open source since 2025 (the branding clause applies above 50 users in 30 days).
4. **Arize Phoenix** is Elastic License 2.0. **Langfuse** and **LiteLLM** are MIT except their enterprise folders,
   which this project doesn't use.
5. `nomic-embed-text` (Apache-2.0), Ollama (MIT), PostgreSQL and pgvector (PostgreSQL licence) raise no issues.

---

## 7. The deployment pipeline (third pipeline in the `knowledge-assistant/` umbrella)

Deployment is its own ICM pipeline, `pipelines/deployment/`. Its stages hang off core-ai-service stages instead of
extending that pipeline's numbering, so core keeps stages 01-08 (and 09 stays free for operational data). Each stage
starts only when the core stage it depends on has passed.

| Stage | Starts after | Job | Check |
|---|---|---|---|
| `01_tailnet-preview` (**accepted, D23**) | core `05_api-swagger` passes | Share Swagger with a few invited people over Tailscale, as early as possible (below) | script + **person** |
| `02_ui-auth` (proposed, D20 + D21) | core `08_evals` passes | Keycloak realm with the 4 groups (D18) and test users; the API verifies JWTs and reads `groups` (header only when `APP_ENV=dev`); a Chainlit UI with login, citations, and a clearly different look for `general_knowledge` answers (D27 label) | script: a token for each test user sees exactly the table in governance section 11; a **person** tries the UI |
| `03_deploy` (D22) | `02_ui-auth` passes | `compose.deploy.yml` (keycloak, ui, uptime-kuma); `tailscale serve` moves from `/docs` to the UI (`/`) and Keycloak (`/auth`); the backup job; a CI image scan; a runbook | script: HTTPS health check on the `ts.net` name from a second tailnet device, ports 5432/4000/11434 unreachable over the tailnet, a restore test from the backup; a **person** signs the runbook |

### Stage 01_tailnet-preview: Swagger over Tailscale, right after core stage 05

- **Starts after:** core `05_api-swagger/output/check.md` says `pass`. Its inputs are the running compose stack (postgres,
  ollama, litellm, api) and this document's section 3a.
- **Prerequisites (tech lead, once, needs `sudo`):** install Tailscale on the laptop and run `sudo tailscale up`; create
  the tailnet (free Personal plan); turn on MagicDNS and HTTPS certificates in the admin console; install the Tailscale
  app on the device that will test it (phone or a second computer).
- **Process:**
  1. Confirm the `api` service is bound to `127.0.0.1:8000` only, like every other port in compose.
  2. Publish it on the tailnet with HTTPS: `tailscale serve --bg 8000`, which gives
     `https://<laptop>.<tailnet>.ts.net/docs`. Swagger and `/api/v1/ask` sit behind the one name; nothing else is published.
  3. Write the tailnet access rule: invited users may reach port 443 on this machine only.
  4. Invite up to 5 people (free plan: 6 users including you), or share only this machine with them.
  5. Write `output/preview_guide.md` for the testers: the URL, the 3 Swagger examples, how to set `X-User-Groups` to
     try each group, and the limits below.
- **Check:**
  - **Script** (`_tools/check_preview.py`, run from a second tailnet device or with the laptop's tailnet IP):
    `/docs` and `/health` answer over HTTPS on the `ts.net` name; one `/ask` example returns citations; ports 5432, 4000
    and 11434 are **not** reachable on the tailnet IP. Writes `check.md`.
  - **Person:** the tech lead opens Swagger from the second device and runs the 3 examples.
- **Limits of the preview (accepted, D23):** there is no login yet, so anyone invited can set `X-User-Groups` and read
  every group's documents. That is acceptable **only** because all data is public (SKAT) or synthetic. No real company
  document is ingested until `02_ui-auth` passes. The preview is up only while the laptop is on, and
  `tailscale serve --https=443 off` turns it off. With the GPU profile, answers arrive within the core plan's p95 target;
  on CPU expect slower answers.

### Design note for core stage 05 (so stage 02 is a small change)

Core stage 05 reads the caller's groups through **one** FastAPI dependency (`get_caller_groups()`), which today reads
the `X-User-Groups` header. `02_ui-auth` then replaces only that function's body with JWT verification. No route or
retrieval code changes.

### Decisions needed before core stages
- Before core stage 02: decide D19 (models). The GPU works again since the reboot (`nvidia-smi` OK on 2026-12-06).
  Installing the NVIDIA Container Toolkit (`sudo`) lets the GPU profile come back (D12), which also makes the preview
  answer faster.
- Before core stage 05: the design note above (cheap now, a refactor later).

---

## Sources (checked 2026-12-06)

- Open WebUI licence: [docs.openwebui.com/license](https://docs.openwebui.com/license/), [WZ-IT analysis](https://wz-it.com/en/blog/open-webui-license-branding-business/)
- Chainlit governance: [Open Collective](https://opencollective.com/chainlit), [PyPI](https://pypi.org/project/chainlit/)
- Qwen licences: [Qwen2.5-3B-Instruct LICENSE history](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/commits/main/LICENSE), [licence discussion](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/discussions/1), [Qwen3 Apache-2.0 (DataCamp)](https://www.datacamp.com/blog/qwen3), [ollama qwen3:4b](https://ollama.com/library/qwen3%3A4b)
- Oracle Always Free: [Oracle docs](https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm), [InfoQ, July 2026](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)
- Hugging Face Spaces hardware: [HF docs](https://huggingface.co/docs/hub/main/spaces-gpus), [forum on quotas](https://discuss.huggingface.co/t/free-cpu-basic-quota-is-0-on-new-account/180764)
- Langfuse self-hosting: [scaling](https://langfuse.com/self-hosting/scaling), [ClickHouse sizing](https://langfuse.com/resources/engineering/clickhouse-for-self-hosted-langfuse)
- Tracing licences: [MLflow comparison 2026](https://mlflow.org/articles/best-open-source-llm-tracing-tools-2026/), [Langfuse vs Phoenix](https://langfuse.com/compare/arize-phoenix)
- Coolify vs Dokploy: [getdeploying.com](https://getdeploying.com/guides/coolify-vs-dokploy), [LogRocket](https://blog.logrocket.com/dokploy-vs-coolify-production/)
- Identity providers: [Authgear comparison](https://www.authgear.com/post/best-open-source-identity-providers), [authentik licence](https://github.com/goauthentik/authentik), [Keycloak vs Zitadel](https://www.authgear.com/post/keycloak-vs-zitadel)
- LiteLLM enterprise: [docs.litellm.ai/docs/enterprise](https://docs.litellm.ai/docs/enterprise)
- Tailscale plans: [pricing](https://tailscale.com/pricing?plan=personal), [pricing FAQ (Personal = non-commercial)](https://tailscale.com/kb/1251/pricing-faq), [pricing v4, April 2026 (6 users)](https://tailscale.com/blog/pricing-v4)
