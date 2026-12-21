"""Unit tests for CRM lead list and batch list API endpoints."""

from __future__ import annotations

import sys
from unittest.mock import MagicMock

if "tiktoken" not in sys.modules:
    try:
        import tiktoken  # noqa: F401
    except ModuleNotFoundError:
        sys.modules["tiktoken"] = MagicMock()

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.leads import (
    bulk_update_leads,
    export_leads_csv,
    get_lead_detail,
    list_lead_batches,
    list_leads,
    update_lead_detail,
)
from app.schemas.auth import UserResponse
from app.schemas.lead import LeadBulkUpdateRequest, LeadUpdateRequest


def _run_sync_coro(coro):
    """Drive a non-blocking coroutine without creating a Windows ProactorEventLoop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def _mock_user() -> UserResponse:
    return UserResponse(id="user-1", email="test@example.com")


class TestLeadsListApi:
    def test_list_leads_returns_paginated_filtered_and_total_counts(self):
        mock_db = MagicMock()
        mock_db.get_business.return_value = {"id": "biz-1", "workspace_id": "ws-1"}
        mock_db.is_workspace_member.return_value = True
        mock_db.get_business_leads.side_effect = [
            {
                "leads": [{"id": "lead-1", "company_name": "Acme", "lead_score": 85}],
                "total": 1,
            },
            {"leads": [], "total": 12},
        ]

        body = _run_sync_coro(
            list_leads(
                business_id="biz-1",
                pipeline_stage="new",
                lead_tier="hot",
                generation_batch_id=None,
                search="Acme",
                sort_by="lead_score",
                sort_order="desc",
                page=1,
                limit=50,
                current_user=_mock_user(),
                db=mock_db,
            )
        )

        assert body["filtered_count"] == 1
        assert body["total_count"] == 12
        assert body["page"] == 1
        assert body["limit"] == 50
        assert len(body["leads"]) == 1

    def test_list_lead_batches_returns_batches(self):
        mock_db = MagicMock()
        mock_db.get_business.return_value = {"id": "biz-1", "workspace_id": "ws-1"}
        mock_db.is_workspace_member.return_value = True
        mock_db.get_business_batches.return_value = [
            {"id": "batch-1", "total_leads_stored": 25}
        ]

        body = _run_sync_coro(
            list_lead_batches(
                business_id="biz-1",
                current_user=_mock_user(),
                db=mock_db,
            )
        )

        assert body["batches"] == [{"id": "batch-1", "total_leads_stored": 25}]


class TestLeadDetailApi:
    def test_get_lead_detail_returns_lead_when_authorized(self):
        mock_db = MagicMock()
        mock_db.get_lead.return_value = {
            "id": "lead-1",
            "business_id": "biz-1",
            "company_name": "Acme",
            "lead_score": 85,
        }
        mock_db.get_business.return_value = {"id": "biz-1", "workspace_id": "ws-1"}
        mock_db.is_workspace_member.return_value = True

        body = _run_sync_coro(
            get_lead_detail(lead_id="lead-1", current_user=_mock_user(), db=mock_db)
        )

        assert body["lead"]["id"] == "lead-1"
        assert body["lead"]["company_name"] == "Acme"

    def test_get_lead_detail_raises_404_when_missing(self):
        mock_db = MagicMock()
        mock_db.get_lead.return_value = None

        with pytest.raises(HTTPException) as exc_info:
            _run_sync_coro(
                get_lead_detail(lead_id="missing", current_user=_mock_user(), db=mock_db)
            )

        assert exc_info.value.status_code == 404

    def test_update_lead_detail_persists_valid_updates(self):
        mock_db = MagicMock()
        mock_db.get_lead.return_value = {
            "id": "lead-1",
            "business_id": "biz-1",
            "company_name": "Acme",
            "pipeline_stage": "new",
        }
        mock_db.get_business.return_value = {"id": "biz-1", "workspace_id": "ws-1"}
        mock_db.is_workspace_member.return_value = True
        mock_db.update_lead.return_value = {
            "id": "lead-1",
            "business_id": "biz-1",
            "company_name": "Acme Corp",
            "pipeline_stage": "qualified",
            "notes": "Spoke with founder",
        }

        payload = LeadUpdateRequest(
            company_name="Acme Corp",
            pipeline_stage="qualified",
            notes="Spoke with founder",
        )
        body = _run_sync_coro(
            update_lead_detail(
                lead_id="lead-1",
                body=payload,
                current_user=_mock_user(),
                db=mock_db,
            )
        )

        mock_db.update_lead.assert_called_once_with(
            "lead-1",
            {
                "company_name": "Acme Corp",
                "pipeline_stage": "qualified",
                "notes": "Spoke with founder",
            },
        )
        assert body["lead"]["pipeline_stage"] == "qualified"

    def test_update_lead_detail_rejects_invalid_email_and_stage(self):
        with pytest.raises(ValidationError):
            LeadUpdateRequest(email="not-an-email")

        with pytest.raises(ValidationError):
            LeadUpdateRequest(pipeline_stage="unknown_stage")

        with pytest.raises(ValidationError):
            LeadUpdateRequest(website="ftp://example.com")


class TestBulkLeadsApi:
    def test_bulk_update_rejects_more_than_100_leads(self):
        too_many_ids = [f"lead-{i}" for i in range(101)]
        with pytest.raises(ValidationError):
            LeadBulkUpdateRequest(
                business_id="biz-1",
                lead_ids=too_many_ids,
                action="change_stage",
                pipeline_stage="qualified",
            )

    def test_bulk_change_stage_updates_all_matching_leads(self):
        mock_db = MagicMock()
        mock_db.get_business.return_value = {"id": "biz-1", "workspace_id": "ws-1"}
        mock_db.is_workspace_member.return_value = True
        mock_db.get_leads_by_ids.return_value = [
            {"id": "lead-1", "business_id": "biz-1"},
            {"id": "lead-2", "business_id": "biz-1"},
        ]
        mock_db.bulk_update_leads.return_value = [
            {"id": "lead-1", "pipeline_stage": "qualified"},
            {"id": "lead-2", "pipeline_stage": "qualified"},
        ]

        body = _run_sync_coro(
            bulk_update_leads(
                body=LeadBulkUpdateRequest(
                    business_id="biz-1",
                    lead_ids=["lead-1", "lead-2"],
                    action="change_stage",
                    pipeline_stage="qualified",
                ),
                current_user=_mock_user(),
                db=mock_db,
            )
        )

        mock_db.bulk_update_leads.assert_called_once_with(
            ["lead-1", "lead-2"], {"pipeline_stage": "qualified"}
        )
        assert body["updated_count"] == 2

    def test_bulk_assign_user_and_add_tag(self):
        mock_db = MagicMock()
        mock_db.get_business.return_value = {"id": "biz-1", "workspace_id": "ws-1"}
        mock_db.is_workspace_member.return_value = True
        mock_db.get_leads_by_ids.return_value = [
            {"id": "lead-1", "business_id": "biz-1", "notes": "Existing note"}
        ]
        mock_db.bulk_update_leads.return_value = [
            {"id": "lead-1", "assigned_to": "user-2"}
        ]

        assign_res = _run_sync_coro(
            bulk_update_leads(
                body=LeadBulkUpdateRequest(
                    business_id="biz-1",
                    lead_ids=["lead-1"],
                    action="assign_user",
                    assigned_to="user-2",
                ),
                current_user=_mock_user(),
                db=mock_db,
            )
        )
        assert assign_res["updated_count"] == 1

        mock_db.update_lead.return_value = {
            "id": "lead-1",
            "notes": "Existing note\n[tag:priority]",
        }
        tag_res = _run_sync_coro(
            bulk_update_leads(
                body=LeadBulkUpdateRequest(
                    business_id="biz-1",
                    lead_ids=["lead-1"],
                    action="add_tag",
                    tag="priority",
                ),
                current_user=_mock_user(),
                db=mock_db,
            )
        )
        assert tag_res["updated_count"] == 1
        mock_db.update_lead.assert_called_once_with(
            "lead-1", {"notes": "Existing note\n[tag:priority]"}
        )

    def test_export_leads_csv_returns_csv_and_enforces_100_limit(self):
        mock_db = MagicMock()
        mock_db.get_business.return_value = {"id": "biz-1", "workspace_id": "ws-1"}
        mock_db.is_workspace_member.return_value = True
        mock_db.get_leads_by_ids.return_value = [
            {
                "id": "lead-1",
                "company_name": "Acme Corp",
                "email": "hi@acme.com",
                "lead_score": 90,
            }
        ]

        resp = _run_sync_coro(
            export_leads_csv(
                business_id="biz-1",
                lead_ids="lead-1",
                current_user=_mock_user(),
                db=mock_db,
            )
        )
        assert resp.media_type.startswith("text/csv")
        assert "leads-export.csv" in resp.headers["content-disposition"]
        text = resp.body.decode("utf-8")
        assert "company_name" in text
        assert "Acme Corp" in text

        too_many = ",".join(f"lead-{i}" for i in range(101))
        with pytest.raises(HTTPException) as exc_info:
            _run_sync_coro(
                export_leads_csv(
                    business_id="biz-1",
                    lead_ids=too_many,
                    current_user=_mock_user(),
                    db=mock_db,
                )
            )
        assert exc_info.value.status_code == 400
