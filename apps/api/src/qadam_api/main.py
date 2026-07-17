"""FastAPI application entry point."""

from __future__ import annotations

from fastapi import FastAPI

from qadam_api.api.routes import analyses, feedback, questions


def create_app() -> FastAPI:
    application = FastAPI(
        title="QADAM AI API",
        version="0.1.0",
        description="Evidence-bound analysis of Kazakhstan rental contracts.",
    )
    application.include_router(analyses.router)
    application.include_router(questions.router)
    application.include_router(feedback.router)

    @application.get("/healthz", tags=["operations"])
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
