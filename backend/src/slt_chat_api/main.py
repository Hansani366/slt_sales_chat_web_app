"""FastAPI app. Run it with `python -m slt_chat_api`."""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from . import config
from .db import init_db
from .routes import admin, auth, chats, customers, reports

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("slt_chat_api.http")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not config.JWT_SECRET:
        raise RuntimeError("Set JWT_SECRET in .env")
    init_db()
    yield


app = FastAPI(title="SLT Sales Chat API", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")


@app.middleware("http")
async def access_log(request: Request, call_next):
    """Log the method and the path and the time. Never the query or the body (NFR-013).

    The uvicorn access log is off because it prints the query string. A chat search puts its words there.
    """
    start = time.perf_counter()
    response = await call_next(request)
    log.info("%s %s %s %.0fms", request.method, request.url.path, response.status_code, (time.perf_counter() - start) * 1000)
    return response


@app.get("/api/health")
def health():
    return {"ok": True}


for module in (auth, chats, customers, admin, reports):
    app.include_router(module.router)
