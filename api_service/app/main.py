import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.api.routes import conversations, health, messages
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.session import create_session_factory, engine as default_engine


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    db_engine: AsyncEngine = application.state.db_engine
    try:
        async with db_engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        yield
    finally:
        await db_engine.dispose()


def create_app(
    settings: Settings | None = None,
    *,
    db_engine: AsyncEngine | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    configure_logging(app_settings)

    application = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        debug=app_settings.debug,
        lifespan=lifespan,
    )
    db_engine = db_engine or default_engine
    application.state.db_engine = db_engine
    application.state.session_factory = create_session_factory(db_engine)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials="*" not in app_settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(health.router)
    application.include_router(
        conversations.router,
        prefix=app_settings.api_v1_prefix,
    )
    application.include_router(
        messages.router,
        prefix=app_settings.api_v1_prefix,
    )

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
        loop=(
            "app.core.loop:selector_event_loop_factory"
            if sys.platform == "win32"
            else "auto"
        ),
    )
