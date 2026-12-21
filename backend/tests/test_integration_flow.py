"""End-to-end API integration test for core Workspace + CRM Lead flows (Task 4.6)."""

from __future__ import annotations

import sys
from unittest.mock import MagicMock

if "tiktoken" not in sys.modules:
    try:
        import tiktoken  # noqa: F401
    except ModuleNotFoundError:
        sys.modules["tiktoken"] = MagicMock()

from app.api.v1.leads import (
    bulk_update_leads,
    export_leads_csv,
    get_lead_detail,
    list_leads,
    update_lead_detail,
)
from app.api.v1.workspaces import list_workspaces
from app.main import health_check
from app.schemas.auth import UserResponse
from app.schemas.lead import LeadBulkUpdateRequest, LeadUpdateRequest


def _run_sync_coro(coro):
    """Drive a non-blocking coroutine without creating a Windows ProactorEventLoop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def test_workspace_to_leads_crm_integration_flow():
    mock_db = MagicMock()
    mock_user = UserResponse(id="user-1", email="founder@acme.com", name="Founder")

    mock_db.get_user_workspaces.return_value = [
        {
            "workspace_id": "ws-1",
            "role": "owner",
            "workspaces": {"id": "ws-1", "name": "Acme Workspace", "owner_id": "user-1"},
        }
    ]
    mock_db.get_business.return_value = {"id": "biz-1", "workspace_id": "ws-1"}
    mock_db.is_workspace_member.return_value = True
    mock_db.get_business_leads.return_value = {
        "leads": [
            {
                "id": "lead-1",
                "business_id": "biz-1",
                "company_name": "Beta Solutions",
                "lead_score": 88,
                "lead_tier": "hot",
                "pipeline_stage": "new",
            }
        ],
        "total": 1,
    }
    mock_db.get_lead.return_value = {
        "id": "lead-1",
        "business_id": "biz-1",
        "company_name": "Beta Solutions",
        "lead_score": 88,
        "lead_tier": "hot",
        "pipeline_stage": "new",
    }
    mock_db.update_lead.return_value = {
        "id": "lead-1",
        "business_id": "biz-1",
        "company_name": "Beta Solutions",
        "lead_score": 88,
        "lead_tier": "hot",
        "pipeline_stage": "qualified",
        "notes": "Booked intro call",
    }
    mock_db.get_leads_by_ids.return_value = [
        {
            "id": "lead-1",
            "business_id": "biz-1",
            "company_name": "Beta Solutions",
            "pipeline_stage": "qualified",
        }
    ]
    mock_db.bulk_update_leads.return_value = [
        {"id": "lead-1", "pipeline_stage": "contacted"}
    ]

    # 1. Health check
    health = _run_sync_coro(health_check())
    assert health["status"] == "healthy"

    # 2. List workspaces
    ws_resp = _run_sync_coro(list_workspaces(current_user=mock_user, db=mock_db))
    assert ws_resp["workspaces"][0]["id"] == "ws-1"

    # 3. List leads
    leads_resp = _run_sync_coro(
        list_leads(
            business_id="biz-1",
            pipeline_stage=None,
            lead_tier=None,
            generation_batch_id=None,
            search=None,
            sort_by="lead_score",
            sort_order="desc",
            page=1,
            limit=50,
            current_user=mock_user,
            db=mock_db,
        )
    )
    assert leads_resp["total_count"] == 1

    # 4. Get & update lead detail
    detail_resp = _run_sync_coro(
        get_lead_detail(lead_id="lead-1", current_user=mock_user, db=mock_db)
    )
    assert detail_resp["lead"]["company_name"] == "Beta Solutions"

    patch_resp = _run_sync_coro(
        update_lead_detail(
            lead_id="lead-1",
            body=LeadUpdateRequest(pipeline_stage="qualified", notes="Booked intro call"),
            current_user=mock_user,
            db=mock_db,
        )
    )
    assert patch_resp["lead"]["pipeline_stage"] == "qualified"

    # 5. Bulk stage update & CSV export
    bulk_resp = _run_sync_coro(
        bulk_update_leads(
            body=LeadBulkUpdateRequest(
                business_id="biz-1",
                lead_ids=["lead-1"],
                action="change_stage",
                pipeline_stage="contacted",
            ),
            current_user=mock_user,
            db=mock_db,
        )
    )
    assert bulk_resp["updated_count"] == 1

    csv_resp = _run_sync_coro(
        export_leads_csv(
            business_id="biz-1",
            lead_ids="lead-1",
            current_user=mock_user,
            db=mock_db,
        )
    )
    assert "Beta Solutions" in csv_resp.body.decode("utf-8")
