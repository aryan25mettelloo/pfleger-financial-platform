from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine
from app.routers import auth, dashboard, imports


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


settings = get_settings()
app = FastAPI(
    title="Pfleger Financial Platform API",
    version="0.1.0",
    description="Private financial data processing API. Only approved imports affect dashboard totals.",
    lifespan=lifespan,
    docs_url="/docs" if settings.database_url.startswith("sqlite") else None,
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth.router, prefix="/api")
app.include_router(imports.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")


@app.get("/health", tags=["operations"])
def health() -> dict[str, str]:
    return {"status": "ok"}
