import asyncio
import contextlib
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.admin import router as admin_router
from src.api.auth import router as auth_router
from src.api.budgets import router as budgets_router
from src.api.categories import router as categories_router
from src.api.csv_import import router as csv_import_router
from src.api.goals import router as goals_router
from src.api.notifications import router as notifications_router
from src.api.ocr import router as ocr_router
from src.api.proposals import router as proposals_router
from src.api.routes import router
from src.api.transactions import router as transactions_router
from src.api.usage import router as usage_router
from src.config import get_settings
from src.services.scheduler import spending_pattern_scheduler_loop


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    print(f"Starting {settings.app_name} in {settings.app_env} mode")
    scheduler_task = asyncio.create_task(
        spending_pattern_scheduler_loop(settings.spending_pattern_check_interval_minutes * 60)
    )
    yield
    scheduler_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await scheduler_task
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

app.include_router(auth_router, prefix="/api/v1", tags=["auth"])
app.include_router(router, prefix="/api/v1")
app.include_router(categories_router, prefix="/api/v1", tags=["categories"])
app.include_router(transactions_router, prefix="/api/v1", tags=["transactions"])
app.include_router(csv_import_router, prefix="/api/v1", tags=["csv-import"])
app.include_router(ocr_router, prefix="/api/v1", tags=["ocr"])
app.include_router(budgets_router, prefix="/api/v1", tags=["budgets"])
app.include_router(goals_router, prefix="/api/v1", tags=["goals"])
app.include_router(notifications_router, prefix="/api/v1", tags=["notifications"])
app.include_router(proposals_router, prefix="/api/v1", tags=["proposals"])
app.include_router(usage_router, prefix="/api/v1", tags=["usage"])
app.include_router(admin_router, prefix="/api/v1", tags=["admin"])


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}
