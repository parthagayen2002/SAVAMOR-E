from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import (
    auth,
    categories,
    commitments,
    dashboard,
    demo,
    expenses,
    finance,
    forecast,
    imports,
    insights,
    notify,
    recurring,
    simulator,
    trips,
    wishlist,
)
from app.clock import Clock, SystemClock
from app.config import Settings
from app.db import make_engine, make_session_factory
from app.errors import install_error_handlers
from app.services.rephrase import make_rephraser

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or Settings()
    settings.validate_for_runtime()

    app = FastAPI(
        title="Savamore API",
        version="0.1.0",
        description="Explainable, predictive personal finance assistant. Amounts are in paise.",
    )
    engine = make_engine(settings.database_url)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.clock = clock or SystemClock()
    app.state.rephraser = make_rephraser(
        settings.ai_rephrase, settings.ai_model, settings.anthropic_api_key
    )

    install_error_handlers(app)
    # Browser access only (Expo web in dev; the web app and explicit origins in prod). Auth is a
    # bearer header, not cookies, so credentials stay off.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins(),
        allow_origin_regex=settings.cors_origin_regex(),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
        max_age=600,
    )
    for module in (
        auth,
        categories,
        expenses,
        recurring,
        finance,
        dashboard,
        forecast,
        insights,
        imports,
        simulator,
        wishlist,
        trips,
        commitments,
        notify,
        demo,
    ):
        app.include_router(module.router, prefix=API_PREFIX)

    @app.get("/health", tags=["meta"])
    def health():
        return {"status": "ok"}

    return app
