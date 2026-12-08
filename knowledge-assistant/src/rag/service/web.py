"""Hosted mode (deployment stage 01, D29): login, the chat page, and the guard in front of every route.

Active only when `APP_ENV=hosted`. Then:
- every route needs a valid session, except the login page, its assets and the container's liveness probe;
  API calls without one get 401, pages are redirected to /login;
- the caller's groups come from the account (`request.state.user_groups`), never from a header;
- Swagger and the OpenAPI schema are not served;
- requests with an `Origin` from another site are rejected (and SameSite=Strict cookies);
- every response carries strict security headers (no inline scripts, no framing, no caching).
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Body, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from rag.common.settings import Settings
from rag.service.login import COOKIE, LoginGuard, SessionSigner, authenticate, load_accounts

logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).parent / "web"
ASSETS = {"app.css", "chat.js", "login.js"}  # the only static files served
PUBLIC_PATHS = {"/login", "/api/v1/health/live"} | {f"/static/{a}" for a in ASSETS}
HIDDEN_PATHS = {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
FAILED_LOGIN_DELAY_S = 0.5

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
    ),
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",
    "Cross-Origin-Opener-Policy": "same-origin",
}

router = APIRouter()


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


def setup_hosted(app: FastAPI, settings: Settings) -> None:
    """Called at startup in hosted mode. Refuses to start without a strong secret and at least one account."""
    accounts = load_accounts(settings.hosted_users)
    if not accounts:
        raise RuntimeError("APP_ENV=hosted needs accounts in HOSTED_USERS (run ./host.sh users)")
    app.state.accounts = accounts
    app.state.signer = SessionSigner(settings.session_secret, int(settings.session_hours * 3600))
    app.state.login_guard = LoginGuard(settings.login_max_failures, settings.login_lockout_minutes * 60)
    logger.info("hosted mode: %d accounts, login required on every route", len(accounts))


def _same_origin(request: Request) -> bool:
    """No `Origin` (not a browser form or fetch) or the page's own host. Behind `tailscale serve` the
    browser's host may arrive as `X-Forwarded-Host`; a cross-site page cannot set that header without a
    CORS preflight, which this app never answers."""
    origin = request.headers.get("origin")
    if origin is None:
        return True
    hosts = {request.headers.get("host", ""), request.headers.get("x-forwarded-host", "")} - {""}
    return urlsplit(origin).netloc in hosts


async def hosted_guard(request: Request, call_next):  # noqa: ANN001,ANN201
    """HTTP middleware; a no-op unless APP_ENV=hosted."""
    state = request.app.state
    if getattr(state, "settings", None) is None or state.settings.app_env != "hosted":
        return await call_next(request)
    path = request.url.path
    if path in HIDDEN_PATHS:
        response: Response = JSONResponse({"detail": "Not Found"}, status.HTTP_404_NOT_FOUND)
    elif request.method not in ("GET", "HEAD") and not _same_origin(request):
        response = JSONResponse({"detail": "cross-site request refused"}, status.HTTP_403_FORBIDDEN)
    else:
        token = request.cookies.get(COOKIE)
        account = state.signer.verify(token, state.accounts) if token else None
        if account is not None:
            request.state.user_name = account.username  # read by auth.get_caller_id (tracing, stage 06)
            request.state.user_groups = account.groups
            response = await call_next(request)
        elif path in PUBLIC_PATHS:
            response = await call_next(request)
        elif path.startswith("/api/"):
            response = JSONResponse({"detail": "login required"}, status.HTTP_401_UNAUTHORIZED)
        else:
            response = RedirectResponse("/login", status.HTTP_303_SEE_OTHER)
    for k, v in SECURITY_HEADERS.items():
        response.headers[k] = v
    return response


def _hosted(request: Request) -> None:
    if request.app.state.settings.app_env != "hosted":
        raise HTTPException(status.HTTP_404_NOT_FOUND)


@router.get("/", include_in_schema=False)
def chat_page(request: Request) -> FileResponse:
    _hosted(request)
    return FileResponse(WEB_DIR / "chat.html")


@router.get("/login", include_in_schema=False)
def login_page(request: Request) -> Response:
    _hosted(request)
    if getattr(request.state, "user_name", None):
        return RedirectResponse("/", status.HTTP_303_SEE_OTHER)
    return FileResponse(WEB_DIR / "login.html")


@router.get("/static/{name}", include_in_schema=False)
def asset(request: Request, name: str) -> FileResponse:
    _hosted(request)
    if name not in ASSETS:  # a fixed list: no path is ever built from user input
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return FileResponse(WEB_DIR / name)


@router.post("/login", include_in_schema=False)
async def login(request: Request, body: Annotated[LoginRequest, Body()]) -> Response:
    _hosted(request)
    state = request.app.state
    username = body.username.strip().lower()
    if state.login_guard.locked(username):
        await asyncio.sleep(FAILED_LOGIN_DELAY_S)
        return JSONResponse({"detail": "too many attempts, try later"}, status.HTTP_429_TOO_MANY_REQUESTS)
    account = await asyncio.to_thread(authenticate, state.accounts, username, body.password)
    if account is None:
        state.login_guard.failed(username)
        logger.warning("failed login for %r", username[:64])
        await asyncio.sleep(FAILED_LOGIN_DELAY_S)
        return JSONResponse({"detail": "wrong username or password"}, status.HTTP_401_UNAUTHORIZED)
    state.login_guard.succeeded(username)
    logger.info("login: %s", username)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.set_cookie(
        COOKIE,
        state.signer.issue(account),
        max_age=state.signer.max_age_s,
        httponly=True,
        secure=True,
        samesite="strict",
        path="/",
    )
    return response


@router.post("/logout", include_in_schema=False)
def logout(request: Request) -> Response:
    _hosted(request)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="strict")
    return response


@router.get("/api/v1/me", include_in_schema=False)
def me(request: Request) -> dict[str, object]:
    _hosted(request)
    return {"username": request.state.user_name, "groups": request.state.user_groups}
