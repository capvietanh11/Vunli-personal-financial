import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import ActionSource, ApprovalStatus, AuditLog, Budget, Category
from src.models.schemas import ProposalOut

router = APIRouter()


async def _get_pending_proposal(db: AsyncSession, proposal_id: int) -> AuditLog:
    proposal = await db.get(AuditLog, proposal_id)
    if proposal is None or proposal.source != ActionSource.ai_agent or proposal.action_payload is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if proposal.approval != ApprovalStatus.pending:
        raise HTTPException(status_code=409, detail=f"Proposal already {proposal.approval}")
    return proposal


async def _to_proposal_out(db: AsyncSession, proposal: AuditLog) -> ProposalOut:
    category_name = None
    if proposal.action_payload:
        payload = json.loads(proposal.action_payload)
        category = await db.get(Category, payload.get("category_id"))
        category_name = category.name if category else None

    return ProposalOut(
        id=proposal.id,
        user_id=proposal.user_id,
        action=proposal.action,
        old_value=proposal.old_value,
        new_value=proposal.new_value,
        category_name=category_name,
        approval=proposal.approval,
        result=proposal.result,
        created_at=proposal.created_at,
    )


@router.get("/proposals/{proposal_id}", response_model=ProposalOut)
async def get_proposal(proposal_id: int, db: AsyncSession = Depends(get_db)):
    proposal = await db.get(AuditLog, proposal_id)
    if proposal is None or proposal.source != ActionSource.ai_agent or proposal.action_payload is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return await _to_proposal_out(db, proposal)


@router.post("/proposals/{proposal_id}/approve", response_model=ProposalOut)
async def approve_proposal(proposal_id: int, db: AsyncSession = Depends(get_db)):
    proposal = await _get_pending_proposal(db, proposal_id)
    payload = json.loads(proposal.action_payload)

    if payload["type"] != "update_budget":
        raise HTTPException(status_code=400, detail=f"Unknown proposal type: {payload['type']}")

    # Look up (or create) the target budget row and apply the proposed limit.
    existing = await db.scalar(
        select(Budget).where(
            Budget.user_id == proposal.user_id,
            Budget.category_id == payload["category_id"],
            Budget.period == payload["period"],
        )
    )
    if existing is not None:
        existing.limit_amount = payload["new_limit_amount"]
    else:
        db.add(
            Budget(
                user_id=proposal.user_id,
                category_id=payload["category_id"],
                period=payload["period"],
                limit_amount=payload["new_limit_amount"],
            )
        )

    proposal.approval = ApprovalStatus.approved
    proposal.result = "success"
    await db.commit()
    await db.refresh(proposal)
    return await _to_proposal_out(db, proposal)


@router.post("/proposals/{proposal_id}/reject", response_model=ProposalOut)
async def reject_proposal(proposal_id: int, db: AsyncSession = Depends(get_db)):
    proposal = await _get_pending_proposal(db, proposal_id)
    proposal.approval = ApprovalStatus.rejected
    proposal.result = "cancelled"
    await db.commit()
    await db.refresh(proposal)
    return await _to_proposal_out(db, proposal)
