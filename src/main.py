from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.budgets import router as budgets_router
from src.api.categories import router as categories_router
from src.api.goals import router as goals_router
from src.api.proposals import router as proposals_router
from src.api.routes import router
from src.api.transactions import router as transactions_router
from src.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    print(f"Starting {settings.app_name} in {settings.app_env} mode")
    yield
    print("Shutting down...")


app = FastAPI(
    title="AI20K Agent",
    description="AI Agent built with LangGraph",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")
app.include_router(categories_router, prefix="/api/v1", tags=["categories"])
app.include_router(transactions_router, prefix="/api/v1", tags=["transactions"])
app.include_router(budgets_router, prefix="/api/v1", tags=["budgets"])
app.include_router(goals_router, prefix="/api/v1", tags=["goals"])
app.include_router(proposals_router, prefix="/api/v1", tags=["proposals"])


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}
