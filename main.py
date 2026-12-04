import os
import json

from time import perf_counter
from fastapi import Request
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, HTTPException
from fastapi import Path as ApiPath

from csv_import import parse_expenses
from db import init_db, save_import, get_summary


def create_app(db_path: Path) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(db_path)
        yield

    app = FastAPI(title="Költségimport", lifespan=lifespan)

    registry = CollectorRegistry()
    import_requests = Counter(
        "koltseg_import_requests_total",
        "CSV import requests by HTTP status",
        ("status",),
        registry=registry,
    )
    import_duration = Histogram(
        "koltseg_import_duration_seconds",
        "CSV import duration by HTTP status",
        ("status",),
        buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
        registry=registry,
    )

    @app.middleware("http")
    async def record_import(request: Request, call_next):
        if request.method != "POST" or request.url.path != "/imports":
            return await call_next(request)

        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            elapsed = perf_counter() - started
            import_requests.labels(status=str(status)).inc()
            import_duration.labels(status=str(status)).observe(elapsed)
            print(json.dumps({
                "event": "csv_import",
                "status": status,
                "duration_ms": round(elapsed * 1000, 2),
            }), flush=True)

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    @app.post("/imports", status_code=201)
    def create_import(csv_data: Annotated[bytes, Body(media_type="text/csv")]):
        try:
            expenses = parse_expenses(csv_data.decode("utf-8-sig"))
        except UnicodeDecodeError as exc:
            raise HTTPException(422, "A CSV kódolása UTF-8 legyen") from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

        try:
            import_id = save_import(db_path, expenses)
        except OverflowError as exc:
            raise HTTPException(422, "Az egyik összeg túl nagy") from exc

        return {"id": import_id, "row_count": len(expenses)}

    @app.get("/imports/{import_id}/summary")
    def import_summary(import_id: Annotated[int, ApiPath(ge=1, le=2**63 - 1)]):
        totals = get_summary(db_path, import_id)
        if not totals:
            raise HTTPException(404, "Az import nem található")
        return {"id": import_id, "totals_huf": totals}

    return app


app = create_app(Path(os.environ.get("EXPENSES_DB_PATH", "expenses.db")))