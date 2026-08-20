"""Backfill AI-suggested categories onto existing transactions that have none
(category_id IS NULL) — e.g. old bank-sync imports that were never classified,
or data from before this app had any auto-categorization at all. Reuses the
same batch classifier as CSV import (src/services/categorization.py
suggest_categories), so results are exactly as consistent/confident as any
other AI category suggestion in the app.

Dry-run by default — reports what WOULD change without writing anything, same
"never silently write" principle as the rest of the app's AI features. Pass
--apply to actually update the database. Transactions the model is confident
about (>= settings.classification_confidence_threshold) get category_id set;
everything else is left uncategorized but marked classification_status=
needs_review so it's easy to find later (e.g. a future "cần xem lại" filter
in the UI), never silently guessed.

Usage:
    python -m scripts.backfill_categories                    # dry-run, all users
    python -m scripts.backfill_categories --apply            # write changes, all users
    python -m scripts.backfill_categories --user-id 3 --apply
"""

import argparse
import asyncio
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import or_, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from src.config import get_settings  # noqa: E402
from src.db.base import AsyncSessionLocal  # noqa: E402
from src.db.models import Category, ClassificationStatus, Transaction  # noqa: E402
from src.models.schemas import CsvImportRow  # noqa: E402
from src.services.categorization import MAX_ROWS_PER_CALL, suggest_categories  # noqa: E402


async def _backfill_user(session: AsyncSession, user_id: int, apply: bool) -> dict[str, int]:
    transactions = (
        await session.scalars(
            select(Transaction).where(Transaction.user_id == user_id, Transaction.category_id.is_(None))
        )
    ).all()
    if not transactions:
        return {"scanned": 0, "classified": 0, "needs_review": 0}

    categories = (
        await session.scalars(select(Category).where(or_(Category.user_id.is_(None), Category.user_id == user_id)))
    ).all()
    threshold = get_settings().classification_confidence_threshold
    classified = 0
    needs_review = 0

    for i in range(0, len(transactions), MAX_ROWS_PER_CALL):
        chunk = transactions[i : i + MAX_ROWS_PER_CALL]
        rows = [
            CsvImportRow(
                row_number=t.id,
                tx_date=t.tx_date,
                description=t.description,
                type=t.type,
                amount=abs(t.amount),
                category_name=None,
                matched_category_id=None,
                note=t.note,
                valid=True,
                error=None,
            )
            for t in chunk
        ]
        suggestions = await suggest_categories(rows, list(categories))

        for t in chunk:
            suggestion = suggestions.get(t.id)
            if suggestion is None:
                needs_review += 1
                if apply:
                    t.classification_status = ClassificationStatus.needs_review
                continue

            if suggestion.confidence >= threshold:
                classified += 1
                if apply:
                    t.category_id = suggestion.category_id
                    t.classification_confidence = suggestion.confidence
                    t.classification_status = ClassificationStatus.classified
                    t.merchant = suggestion.merchant
            else:
                needs_review += 1
                if apply:
                    t.classification_confidence = suggestion.confidence
                    t.classification_status = ClassificationStatus.needs_review

    return {"scanned": len(transactions), "classified": classified, "needs_review": needs_review}


async def main(user_id: int | None, apply: bool) -> None:
    async with AsyncSessionLocal() as session:
        if user_id is not None:
            user_ids = [user_id]
        else:
            result = await session.execute(
                select(Transaction.user_id).where(Transaction.category_id.is_(None)).distinct()
            )
            user_ids = [row[0] for row in result]

        if not user_ids:
            print("Không có giao dịch nào chưa phân loại.")
            return

        totals: dict[str, int] = defaultdict(int)
        for uid in user_ids:
            result = await _backfill_user(session, uid, apply)
            if result["scanned"] == 0:
                continue
            print(
                f"User {uid}: {result['scanned']} giao dịch chưa phân loại — "
                f"{result['classified']} AI gợi ý đủ tự tin, {result['needs_review']} cần xem lại thủ công."
            )
            for k, v in result.items():
                totals[k] += v

        if apply:
            await session.commit()
            print(
                f"\nĐã ghi vào DB: {totals['classified']} giao dịch được gán danh mục, "
                f"{totals['needs_review']} đánh dấu needs_review (không tự gán danh mục)."
            )
        else:
            print(
                f"\n[DRY-RUN] Tổng {totals['scanned']} giao dịch quét được: "
                f"{totals['classified']} sẽ được phân loại, {totals['needs_review']} sẽ cần xem lại thủ công. "
                "Chạy lại với --apply để ghi thật vào DB."
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--user-id", type=int, default=None, help="Chỉ backfill cho một user (mặc định: tất cả)")
    parser.add_argument("--apply", action="store_true", help="Ghi thật vào DB (mặc định chỉ dry-run, không ghi)")
    args = parser.parse_args()
    asyncio.run(main(args.user_id, args.apply))
