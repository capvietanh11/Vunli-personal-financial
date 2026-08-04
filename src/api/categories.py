from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Category, TxType
from src.models.schemas import CategoryOut

router = APIRouter()


@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(type: TxType | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(Category)
    if type is not None:
        stmt = stmt.where(Category.type == type)
    result = await db.execute(stmt.order_by(Category.name))
    return result.scalars().all()
