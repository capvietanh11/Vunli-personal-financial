import json

import pytest
from sqlalchemy import select

from src.db.models import ActionSource, ApprovalStatus, AuditLog, Budget, Goal


async def _seed_pending_proposal(session_factory, **overrides) -> int:
    payload = {
        "type": "update_budget",
        "category_id": 1,
        "period": "2025-08",
        "new_limit_amount": 300000,
        "reason": "test",
    }
    payload.update(overrides.pop("payload", {}))

    async with session_factory() as session:
        proposal = AuditLog(
            user_id=1,
            action="Cập nhật ngân sách",
            old_value="Không giới hạn",
            new_value="300,000đ",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            result="pending",
            action_payload=json.dumps(payload),
            **overrides,
        )
        session.add(proposal)
        await session.commit()
        await session.refresh(proposal)
        return proposal.id


async def _seed_pending_goal_proposal(session_factory, **payload_overrides) -> int:
    payload = {
        "type": "create_goal",
        "name": "Mua xe máy",
        "target_amount": 30_000_000,
        "deadline": "2025-12-31",
        "icon": "🎯",
    }
    payload.update(payload_overrides)

    async with session_factory() as session:
        proposal = AuditLog(
            user_id=1,
            action="Tạo mục tiêu tiết kiệm",
            old_value=None,
            new_value=f"{payload['name']}: {payload['target_amount']:,}đ, hạn {payload['deadline']}",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            result="pending",
            action_payload=json.dumps(payload),
        )
        session.add(proposal)
        await session.commit()
        await session.refresh(proposal)
        return proposal.id


@pytest.mark.asyncio
async def test_get_proposal(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.get(f"/api/v1/proposals/{proposal_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["approval"] == "pending"
    assert body["category_name"] == "Ăn uống"
    assert body["new_value"] == "300,000đ"


@pytest.mark.asyncio
async def test_approve_proposal_creates_budget(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200
    assert r.json()["approval"] == "approved"
    assert r.json()["result"] == "success"

    async with session_factory() as session:

        budget = (await session.execute(select(Budget))).scalar_one()
        assert budget.limit_amount == 300000
        assert budget.category_id == 1
        assert budget.period == "2025-08"


@pytest.mark.asyncio
async def test_approve_proposal_updates_existing_budget(client_with_db):
    client, session_factory = client_with_db

    async with session_factory() as session:
        session.add(Budget(user_id=1, category_id=1, period="2025-08", limit_amount=1_000_000))
        await session.commit()

    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:

        budgets = (await session.execute(select(Budget))).scalars().all()
        assert len(budgets) == 1
        assert budgets[0].limit_amount == 300000


@pytest.mark.asyncio
async def test_reject_proposal_does_not_touch_budget(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 200
    assert r.json()["approval"] == "rejected"
    assert r.json()["result"] == "cancelled"

    async with session_factory() as session:

        assert (await session.execute(select(Budget))).scalars().first() is None


@pytest.mark.asyncio
async def test_double_approve_conflicts(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r1 = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r1.status_code == 200

    r2 = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_get_unknown_proposal_404(client_with_db):
    client, _ = client_with_db
    r = await client.get("/api/v1/proposals/999")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_get_goal_proposal_has_no_category(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_goal_proposal(session_factory)

    r = await client.get(f"/api/v1/proposals/{proposal_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["category_name"] is None
    assert body["old_value"] is None
    assert "Mua xe máy" in body["new_value"]


@pytest.mark.asyncio
async def test_approve_goal_proposal_creates_goal(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_goal_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200
    assert r.json()["approval"] == "approved"

    async with session_factory() as session:
        goal = (await session.execute(select(Goal))).scalar_one()
        assert goal.name == "Mua xe máy"
        assert goal.target_amount == 30_000_000
        assert goal.saved_amount == 0
        assert goal.deadline.isoformat() == "2025-12-31"
        assert goal.user_id == 1


@pytest.mark.asyncio
async def test_approve_goal_proposal_without_deadline(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_goal_proposal(session_factory, deadline=None)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        goal = (await session.execute(select(Goal))).scalar_one()
        assert goal.deadline is None


@pytest.mark.asyncio
async def test_reject_goal_proposal_does_not_create_goal(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_goal_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 200
    assert r.json()["approval"] == "rejected"

    async with session_factory() as session:
        assert (await session.execute(select(Goal))).scalars().first() is None
