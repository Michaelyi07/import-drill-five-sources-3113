# -*- coding: utf-8 -*-
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .errors import ApiError
from .routes import router


def create_app() -> FastAPI:
    app = FastAPI(title="member-space import drill API", version="1.0.0")
    app.include_router(router)

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError):
        payload = {"code": exc.code, "message": exc.message}
        payload.update(exc.extra)
        return JSONResponse(status_code=exc.http, content=payload)

    @app.get("/healthz")
    async def healthz():
        from sqlalchemy import text

        from . import config
        from .db import engine

        db_ok = True
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception:
            db_ok = False
        redis_ok = True
        try:
            import redis as redis_lib

            client = redis_lib.Redis.from_url(config.REDIS_URL, socket_connect_timeout=2, socket_timeout=2)
            redis_ok = bool(client.ping())
        except Exception:
            redis_ok = False
        return {"status": "ok" if (db_ok and redis_ok) else "degraded", "db": db_ok, "redis": redis_ok}

    return app


app = create_app()
