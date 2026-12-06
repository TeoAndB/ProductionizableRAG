pass

# 05_api-swagger - check (2026-12-06 21:15 UTC)

Command: `.venv/bin/python _tools/check_ask.py` (live: the rebuilt `api` container).

| Check | Result | Detail |
|---|---|---|
| ruff check | ok | All checks passed! |
| API tests (fake graph) | ok | 15 passed in 1.57s |
| api image rebuilt | ok |  Image knowledge-assistant-api:local Built |
| api container restarted and healthy | ok |  Container knowledge-assistant-litellm-1 Healthy |
| SKAT question -> documents, cites the SKAT PDF | ok | 200, documents, 2.7 s: In 2027, the tax rate on share income is 27% on the first DKK 89,600 and 42% on share inco |
| trading-desk question with the group -> documents | ok | 200, documents, 2.1 s: The daily VaR limit for the Nordic power desk is EUR 2.4 million [1] |
| same question without the group -> labelled general answer, no figure | ok | 200, general_knowledge, 4.7 s |
| weather -> labelled general answer | ok | 200, general_knowledge, 4.3 s |
| /topics per caller = section 11 (2/4/3/6) | ok | {"null": 2, "trading-desk": 4, "investment-committee": 3, "compliance": 6} |
| invalid input -> 422 | ok | [422, 422, 422] |
| OpenAPI: 3 examples and the groups header | ok | out-of-scope, skat, trading-desk |
| api memory below its limit | ok | 150 MiB of 512 MiB |

Script check only: the stage is complete when the tech lead signs it off.

**Signed off by Teodora Andreea, 2026-12-06** (tech lead): stage 05 approved as built.
