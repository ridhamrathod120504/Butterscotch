"""Business service: encapsulates Supabase DB operations for businesses."""

import logging
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from app.db.supabase import DatabaseService
from app.schemas.business import BusinessCreate, BusinessUpdate

logger = logging.getLogger(__name__)


class BusinessService:
    """Service layer for business profile CRUD operations.

    All mutating operations verify that the requesting user is a member of
    the target workspace before touching the database (Req 2.3, 2.7).
    """

    def __init__(self, db: DatabaseService):
        self.db = db

    # ------------------------------------------------------------------
    # Workspace membership guard
    # ------------------------------------------------------------------

    def _assert_workspace_member(self, workspace_id: str, user_id: str) -> None:
        """Raise HTTP 403 when the user is not a member of *workspace_id*.

        Uses ``is_workspace_member`` on the DatabaseService which queries the
        ``workspace_members`` table.  If the workspace itself does not exist
        the check still fails, returning 403 (we avoid leaking whether a
        workspace exists via a 404 for non-members).
        """
        if not self.db.is_workspace_member(workspace_id, user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this workspace",
            )

    def _assert_business_access(self, business_id: str, user_id: str) -> Dict[str, Any]:
        """Fetch the business and verify the user can access it.

        Returns the business dict on success.
        Raises HTTP 404 if the business does not exist, HTTP 403 if the
        user is not a member of the business's workspace.
        """
        business = self.db.get_business(business_id)
        if business is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Business {business_id} not found",
            )
        self._assert_workspace_member(business["workspace_id"], user_id)
        return business

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def list_businesses(
        self,
        workspace_id: str,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Return all businesses in a workspace (Req 3.1).

        Verifies workspace membership before fetching.
        """
        self._assert_workspace_member(workspace_id, user_id)
        return self.db.get_workspace_businesses(workspace_id, limit=limit, offset=offset)

    def create_business(
        self,
        body: BusinessCreate,
        user_id: str,
    ) -> Dict[str, Any]:
        """Create a new business profile (Req 3.8).

        Verifies the user is a member of the target workspace before inserting.
        Returns the created business record.
        """
        self._assert_workspace_member(body.workspace_id, user_id)

        business_data: Dict[str, Any] = {
            "workspace_id": body.workspace_id,
            "company_name": body.company_name,
            "industry": body.industry,
            # Store form text in matching DB columns
            # target_customer and offerings are form-level fields; we map them
            # to ideal_lead_profile / primary_offerings respectively, and also
            # keep them as additional_context for the enrichment pipeline.
            "ideal_lead_profile": body.target_customer,
            "primary_offerings": body.offerings,
            "website_url": body.website_url,
            "company_size": body.company_size,
            "geographic_focus": body.geographic_focus if body.geographic_focus else [],
            "additional_context": body.additional_context,
            "document_urls": body.document_urls if body.document_urls else [],
            "enrichment_status": "pending",
        }

        return self.db.create_business(business_data)

    def get_business(self, business_id: str, user_id: str) -> Dict[str, Any]:
        """Return a single business by ID, enforcing workspace access (Req 3.1)."""
        return self._assert_business_access(business_id, user_id)

    def update_business(
        self,
        business_id: str,
        body: BusinessUpdate,
        user_id: str,
    ) -> Dict[str, Any]:
        """Apply a partial update to a business profile (Req 3.8).

        Only non-None fields in *body* are written to the database.
        Raises HTTP 400 when no updatable fields are provided.
        """
        self._assert_business_access(business_id, user_id)

        updates = body.model_dump(exclude_none=True)
        if not updates:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No fields provided to update",
            )

        updated = self.db.update_business(business_id, updates)
        if updated is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Business {business_id} not found",
            )
        return updated

    def delete_business(self, business_id: str, user_id: str) -> None:
        """Delete a business profile.

        Raises HTTP 403 if the user lacks access, HTTP 404 if the business
        does not exist.
        """
        self._assert_business_access(business_id, user_id)
        self.db.delete_business(business_id)
