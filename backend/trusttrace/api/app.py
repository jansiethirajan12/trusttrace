"""The web API. Start it from the backend folder:

    python -m uvicorn trusttrace.api.app:create_app --factory

Then open http://127.0.0.1:8000/docs for a page where every endpoint can be tried.
"""

from __future__ import annotations

import sqlalchemy as sa
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ..assistant.models import model_from
from ..config import Config
from ..db.companies import AlteredSnapshot, NoSnapshot
from ..db.engine import connect
from ..observe import Monitor, configure_logging
from ..policy.opa import PolicyUnavailable, policy_from
from ..settings import Settings, load_settings
from ..tracing import start_tracing
from . import (
    access,
    assistant,
    changes,
    company,
    controls,
    experiments,
    governance,
    lab,
    people,
    research,
    risks,
    snapshots,
    status,
)
from .analysis import AnalysisStore
from .limits import limits

# FastAPI's own tracing records full addresses and error texts, which can name people. observe.py does it without them
FRAMEWORK_TRACING = {"tracing": False, "operation_spans": False, "metrics": False, "logs": False, "auto_configure": False}


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="TrustTrace", version="0.1.0",
                  description="Research prototype on fictional data. It recommends; it never changes a real system.",
                  telemetry=FRAMEWORK_TRACING)
    app.state.settings = settings or load_settings()
    configure_logging(app.state.settings.log_format)
    start_tracing()
    app.state.monitor = Monitor()
    app.add_middleware(limits)
    app.add_middleware(app.state.monitor.middleware)  # added last, so it is outermost and also counts what is refused
    app.state.db = connect(app.state.settings.database_url)
    app.state.bench = experiments.Bench(app.state.db)
    app.state.model = model_from(app.state.settings)
    app.state.analyses = AnalysisStore(app.state.db, Config(), policy_from(app.state.settings.opa_url))
    app.include_router(people.router)
    app.include_router(company.router)
    app.include_router(lab.router)
    app.include_router(changes.router)
    app.include_router(assistant.router)
    app.include_router(research.router)
    app.include_router(experiments.router)
    app.include_router(snapshots.router)
    app.include_router(status.router)
    app.include_router(governance.router)
    app.include_router(access.router)
    app.include_router(risks.router)
    app.include_router(controls.router)

    @app.get("/health", tags=["status"])
    def health() -> dict[str, str]:
        """Is the API running, and can it reach its database?"""
        try:
            with app.state.db.connect() as conn:
                conn.execute(sa.select(1))
        except sa.exc.SQLAlchemyError:
            raise HTTPException(503, "the database cannot be reached") from None
        return {"status": "ok"}

    @app.exception_handler(NoSnapshot)
    def no_company(_: Request, error: NoSnapshot) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 503)

    @app.exception_handler(AlteredSnapshot)
    def altered(_: Request, error: AlteredSnapshot) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 503)

    @app.exception_handler(PolicyUnavailable)
    def no_policy(_: Request, error: PolicyUnavailable) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 503)

    @app.exception_handler(RequestValidationError)
    def bad_input(_: Request, error: RequestValidationError) -> JSONResponse:
        # The default answer repeats what was sent, which could be a password
        return JSONResponse({"detail": [{k: e[k] for k in ("loc", "msg", "type")} for e in error.errors()]}, 422)

    return app
