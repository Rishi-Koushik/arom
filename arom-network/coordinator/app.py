"""create_app(): the FastAPI coordinator (module 01)."""
from __future__ import annotations

import pathlib

import asyncio
import logging
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from coordinator import email_verify, loops, routes_email, routes_files, routes_providers, routes_system, routes_users
from coordinator.auth_limits import AuthLimits
from coordinator.context import CoordinatorContext
from coordinator.errors import APIError, code_for_status, error_response
from coordinator.modules import Modules
from coordinator.relay import HostHttp
from shared.config import ROOT, load_config

log = logging.getLogger("coordinator")


def create_app(config: dict | None = None, mods: Modules | None = None, start_loops: bool = True) -> FastAPI:
    config = config or load_config()
    ctx = CoordinatorContext(config, mods)
    ctx.auth_limits = AuthLimits(ctx.config)   # CONTRACT-CHANGES #10 (I2), in memory only
    for note in ctx.mods.notes:
        log.info("optional module %s", note)
    if email_verify.enabled(ctx):
        log.info("email verification: on (%s)", email_verify.problem(ctx) or "mail server set")
    key = os.environ.get(routes_providers.NETWORK_KEY_ENV, "")   # CONTRACT-CHANGES #10 (I3)
    if key:
        log.info("network key: set (adding a host needs it)")
        if len(key) < 24:
            log.warning("network key is short (%d characters): use at least 24 random characters", len(key))
    elif not ctx.config.get("demo_mode"):
        log.warning("network key: NOT set. Anyone who can reach this network can add a host. "
                    "Set env %s on internet-facing networks.", routes_providers.NETWORK_KEY_ENV)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        ctx.http = HostHttp(httpx.AsyncClient(), ctx.relay)  # relay:// hosts go through the hub (#11)
        tasks = loops.start_all(ctx) if start_loops else []
        try:
            yield
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await ctx.http.aclose()
            ctx.close_db()

    app = FastAPI(title="Backslash Zero coordinator", lifespan=lifespan, docs_url="/api/docs",
                  openapi_url="/api/openapi.json", redoc_url=None)
    app.state.ctx = ctx

    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                       expose_headers=["X-Served-By"])

    @app.exception_handler(APIError)
    async def _api_error(request: Request, exc: APIError):
        return error_response(exc.status, exc.code, exc.message, **exc.extra)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        return error_response(exc.status_code, code_for_status(exc.status_code), str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        return error_response(400, "BAD_REQUEST", "invalid request parameters")

    @app.exception_handler(Exception)
    async def _crash(request: Request, exc: Exception):
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return error_response(500, "INTERNAL", "something went wrong on the coordinator")

    for r in (routes_users.router, routes_email.router, routes_files.router, routes_providers.router,
              routes_system.router):
        app.include_router(r)

    @app.get("/api/status")
    async def status():
        return {"name": "Backslash Zero coordinator", "modules": ctx.mods.status(),
                "demo_mode": bool(ctx.config.get("demo_mode")), "clock": ctx.clock.snapshot(),
                # CONTRACT-CHANGES #14: how many copies the network keeps of each file, for the apps to show
                "replicas": int(ctx.config["replicas"]), "dynamic_placement": bool(ctx.config.get("dynamic_placement"))}

    # Static pages, after the API (only if the module has built them).
    if (ROOT / "webcrypto").is_dir():
        app.mount("/webcrypto", StaticFiles(directory=ROOT / "webcrypto"), name="webcrypto")
    if (ROOT / "dashboard" / "index.html").exists():
        app.mount("/dashboard", StaticFiles(directory=ROOT / "dashboard", html=True), name="dashboard")
    if (ROOT / "webapp" / "index.html").exists():
        app.mount("/", StaticFiles(directory=ROOT / "webapp", html=True), name="webapp")
    else:
        share_page = pathlib.Path(__file__).with_name("share_page.html")

        @app.get("/")
        async def root():
            # CONTRACT-CHANGES #13: the page that opens share links (#/share/...); it also says what this server is
            if share_page.exists():
                return HTMLResponse(share_page.read_text(encoding="utf-8"), headers={"Cache-Control": "no-cache"})
            return {"name": "Backslash Zero coordinator", "web_app": "not built yet", "api": "/api/status"}

    return app
