"""Who is asking: the caller's groups, read in exactly one place (core-ai-service stage 05).

- `APP_ENV=dev`: the `X-User-Groups` header (comma-separated; missing = `all-employees` only).
- Any other environment: the header is **ignored**; groups come from the logged-in session that the
  hosting layer puts on `request.state.user_groups` (deployment stage 01, D29). No session -> 401.
Routes and retrieval never read groups any other way, so changing how people log in touches only this file.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Header, HTTPException, Request, status

from rag.service.retrieval import normalize_groups

GROUPS_HEADER_HELP = (
    "Development only (`APP_ENV=dev`): the caller's access groups, comma-separated, e.g. "
    "`trading-desk,compliance`. Every caller also holds `all-employees`. Outside dev this header is "
    "ignored and groups come from the login."
)


def get_caller_groups(
    request: Request,
    x_user_groups: Annotated[str | None, Header(description=GROUPS_HEADER_HELP)] = None,
) -> list[str]:
    if request.app.state.settings.app_env == "dev":
        return normalize_groups(x_user_groups.split(",") if x_user_groups else None)
    session_groups = getattr(request.state, "user_groups", None)
    if session_groups is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "login required")
    return normalize_groups(session_groups)


def get_caller_id(request: Request) -> str:
    """Who is asking, for counting users in traces (stored only as a salted hash, stage 06).

    The hosting login (deployment stage 01) puts the login name on `request.state.user_name`; in dev
    there is no login, so every caller is "dev"."""
    return str(getattr(request.state, "user_name", None) or "dev")
