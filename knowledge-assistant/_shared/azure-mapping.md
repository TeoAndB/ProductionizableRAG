# Azure mapping - local component to Azure target (Part 1 answer)

Nothing here is deployed (D1: no Azure subscription). Each local container maps 1:1 to a managed Azure
service, so the move is configuration, not a rewrite.

| Concern | Local (this workspace) | Azure target |
|---|---|---|
| Ingestion & indexing | `rag.ingestion` CLI, `pypdf`, run once | Azure Data Factory / Functions + Document Intelligence; Event Grid on SharePoint/Blob changes |
| Golden source + vectors | PostgreSQL 16 + pgvector container | Azure Database for PostgreSQL Flexible Server + pgvector (Azure AI Search at larger scale) |
| Retrieval & grounding | hybrid SQL (vector + tsvector, RRF), access-group filter | same SQL; groups from the Entra ID token |
| Model gateway | LiteLLM proxy -> Ollama (CPU or GPU) | LiteLLM or Azure API Management -> Azure OpenAI (EU data zone) |
| Embeddings | `nomic-embed-text` via LiteLLM alias `embed` | Azure OpenAI `text-embedding-3-small` behind the same alias (re-ingest required: new dimension) |
| Serving | FastAPI + uvicorn container | Azure Container Apps behind APIM |
| Monitoring & LLMOps | Langfuse Cloud (EU) | Langfuse self-hosted in the VNet, or Azure AI Foundry evaluations + Application Insights |
| Identity & secrets | `X-User-Groups` header, `.env` | Entra ID (OAuth2/OIDC), managed identities, Key Vault |
| DevOps | Docker Compose, Pytest, GitHub Actions | GitHub Actions / Azure DevOps, Bicep/Terraform, ACR, dev/test/prod |
