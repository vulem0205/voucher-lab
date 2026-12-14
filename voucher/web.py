"""Local aggregate-only HTTP interface. No upload or model routes."""
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from policy.verify import COMPLETED
from . import VERSION
from .operations import event
from .scenarios import EVIDENCE, Inputs, Scenario, Snapshot

ASSETS = Path(__file__).parent/"static"


class Health(BaseModel):
    version: str
    receipt: str
    mode: Literal["aggregates_only"]
    requests: int
    errors: int


class Problem(BaseModel):
    code: str
    message: str


class Failure(BaseModel):
    error: Problem


def error(status, code, message):
    body = Failure(error=Problem(code=code, message=message))
    return JSONResponse(status_code=status, content=body.model_dump())


def create_app(directory: Path = EVIDENCE):
    @asynccontextmanager
    async def lifespan(app):
        try:
            app.state.snapshot = Snapshot(directory)
        except Exception as exc:
            event("evidence_rejected", reason=type(exc).__name__)
            raise RuntimeError("Check aggregate integrity before starting") from None
        app.state.requests = app.state.errors = 0
        event("service_ready", receipt=COMPLETED)
        yield
        event("service_stopped", requests=app.state.requests, errors=app.state.errors)

    app = FastAPI(title="Voucher Lab", version=VERSION, lifespan=lifespan,
                  docs_url=None, redoc_url=None, redirect_slashes=False)

    @app.middleware("http")
    async def diagnostics(request, call_next):
        start = time.perf_counter()
        app.state.requests += 1
        host = request.headers.get("host", "").split(":")[0].lower()
        try:
            if host not in ("127.0.0.1", "localhost"):
                response = error(400, "invalid_host", "Chỉ dùng địa chỉ cục bộ.")
            else:
                response = await call_next(request)
        except Exception as exc:
            event("request_failed", reason=type(exc).__name__)
            response = error(500, "service_error", "Không thể tính kịch bản.")
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; "
                                       "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"})
        if response.status_code >= 400:
            app.state.errors += 1
        route = getattr(request.scope.get("route"), "path", "other")
        event("request", route=route, status=response.status_code,
              ms=round((time.perf_counter()-start)*1000, 2))
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(422, "invalid_scenario", "Kiểm tra hạn mức, giá trị và chi phí.")

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        if exc.status_code == 422:
            return await invalid(request, exc)
        return error(exc.status_code, "http_error", "Đường dẫn hoặc phương thức không được hỗ trợ.")

    @app.get("/healthz")
    async def health() -> Health:
        return Health(version=VERSION, receipt=COMPLETED, mode="aggregates_only",
                      requests=app.state.requests, errors=app.state.errors)

    @app.get("/api/v1/scenario", responses={422: {"model": Failure}, 500: {"model": Failure}})
    async def scenario(request: Request, inputs: Annotated[Inputs, Query()]) -> Scenario:
        params = request.query_params
        if (len(params.multi_items()) != 3 or set(params) != {"capacity", "value", "cost"}
                or params["capacity"] not in ("5", "10", "20", "40")):
            raise HTTPException(422)
        return app.state.snapshot.scenario(inputs)

    @app.get("/", include_in_schema=False)
    async def dashboard():
        return FileResponse(ASSETS/"index.html")

    @app.get("/app.js", include_in_schema=False)
    async def script():
        return FileResponse(ASSETS/"app.js", media_type="text/javascript")

    @app.get("/style.css", include_in_schema=False)
    async def stylesheet():
        return FileResponse(ASSETS/"style.css", media_type="text/css")

    @app.get("/mark.svg", include_in_schema=False)
    async def mark():
        return FileResponse(ASSETS/"mark.svg", media_type="image/svg+xml")

    return app
