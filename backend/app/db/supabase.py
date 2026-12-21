"""Supabase database client for direct SQL queries and authentication"""

from typing import Optional, Any, Dict, List
from supabase import create_client, Client
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class SupabaseClient:
    """Singleton Supabase client for database operations"""
    
    _instance: Optional[Client] = None
    _service_instance: Optional[Client] = None
    
    @classmethod
    def get_client(cls) -> Client:
        """Get or create Supabase client instance (anon key for auth flows)"""
        if cls._instance is None:
            if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
                raise ValueError(
                    "SUPABASE_URL and SUPABASE_KEY must be set in environment"
                )
            
            cls._instance = create_client(
                settings.SUPABASE_URL,
                settings.SUPABASE_KEY
            )
            logger.info("Supabase client initialized")
        
        return cls._instance

    @classmethod
    def get_service_client(cls) -> Client:
        """Get or create server-side Supabase client (uses service_role key when set)."""
        if cls._service_instance is None:
            key = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY
            if not settings.SUPABASE_URL or not key:
                raise ValueError(
                    "SUPABASE_URL and SUPABASE_KEY/SUPABASE_SERVICE_ROLE_KEY must be set"
                )
            cls._service_instance = create_client(settings.SUPABASE_URL, key)
            logger.info("Supabase service client initialized")
        return cls._service_instance
    
    @classmethod
    def reset(cls):
        """Reset client instance (useful for testing)"""
        cls._instance = None
        cls._service_instance = None


# Convenience function to get client (lazy initialization)
def get_supabase_client() -> Client:
    """Get Supabase client instance (lazy initialization)"""
    return SupabaseClient.get_client()


def get_supabase_service_client() -> Client:
    """Get server-side Supabase service client instance."""
    return SupabaseClient.get_service_client()


class DatabaseService:
    """Service for database operations using Supabase"""
    
    def __init__(self, client: Optional[Client] = None):
        self.client = client or get_supabase_service_client()
    
    # ========================================================================
    # Workspace Operations
    # ========================================================================
    
    def create_workspace(self, name: str, owner_id: str) -> Dict[str, Any]:
        """Create a new workspace"""
        try:
            response = self.client.table('workspaces').insert({
                'name': name,
                'owner_id': owner_id
            }).execute()
            
            workspace = response.data[0] if response.data else None
            logger.info(f"Created workspace: {workspace['id']}")
            return workspace
        except Exception as e:
            logger.error(f"Failed to create workspace: {e}")
            raise
    
    def get_user_workspaces(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all workspaces for a user"""
        try:
            response = self.client.table('workspace_members') \
                .select('workspace_id, role, workspaces(*)') \
                .eq('user_id', user_id) \
                .execute()
            
            return response.data
        except Exception as e:
            logger.error(f"Failed to get user workspaces: {e}")
            raise
    
    def get_workspace(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        """Get workspace by ID"""
        try:
            response = self.client.table('workspaces') \
                .select('*') \
                .eq('id', workspace_id) \
                .single() \
                .execute()
            
            return response.data
        except Exception as e:
            logger.error(f"Failed to get workspace {workspace_id}: {e}")
            return None

    def is_workspace_member(self, workspace_id: str, user_id: str) -> bool:
        """Return True when user_id is a member of workspace_id.

        Used to enforce workspace-level access control (Req 2.3, 2.7).
        Returns False on any error so the caller can deny access safely.
        """
        return self.get_workspace_member_role(workspace_id, user_id) is not None

    def get_workspace_member_role(
        self, workspace_id: str, user_id: str
    ) -> Optional[str]:
        """Return the member's role ('owner', 'admin', 'member', 'viewer') or None."""
        try:
            response = self.client.table('workspace_members') \
                .select('role') \
                .eq('workspace_id', workspace_id) \
                .eq('user_id', user_id) \
                .execute()
            if response.data:
                return response.data[0].get('role')
            return None
        except Exception as e:
            logger.error(
                f"Failed to check workspace membership "
                f"(workspace={workspace_id}, user={user_id}): {e}"
            )
            return None

    def get_workspace_members(self, workspace_id: str) -> List[Dict[str, Any]]:
        """Return all members for a workspace."""
        try:
            response = self.client.table('workspace_members') \
                .select('id, workspace_id, user_id, role, created_at') \
                .eq('workspace_id', workspace_id) \
                .execute()
            return response.data or []
        except Exception as e:
            logger.error(f"Failed to get workspace members for {workspace_id}: {e}")
            raise

    def add_workspace_member(
        self, workspace_id: str, user_id: str, role: str = "member"
    ) -> Dict[str, Any]:
        """Add a user to a workspace with the given role."""
        try:
            response = self.client.table('workspace_members').insert({
                'workspace_id': workspace_id,
                'user_id': user_id,
                'role': role,
            }).execute()
            return response.data[0] if response.data else {
                'workspace_id': workspace_id,
                'user_id': user_id,
                'role': role,
            }
        except Exception as e:
            logger.error(f"Failed to add workspace member: {e}")
            raise

    def find_user_id_by_email(self, email: str) -> Optional[str]:
        """Look up a Supabase Auth user ID by email via admin API."""
        target = email.strip().lower()
        try:
            users_resp = self.client.auth.admin.list_users()
            users = getattr(users_resp, 'users', users_resp) or []
            for user in users:
                user_email = getattr(user, 'email', None) or (
                    user.get('email') if isinstance(user, dict) else None
                )
                if user_email and user_email.lower() == target:
                    return getattr(user, 'id', None) or (
                        user.get('id') if isinstance(user, dict) else None
                    )
        except Exception as e:
            logger.warning(f"Failed to look up user by email {email}: {e}")
        return None

    # ========================================================================
    # Business Operations
    # ========================================================================
    
    def create_business(self, business_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new business profile"""
        try:
            response = self.client.table('businesses').insert(business_data).execute()
            
            business = response.data[0] if response.data else None
            logger.info(f"Created business: {business['id']}")
            return business
        except Exception as e:
            logger.error(f"Failed to create business: {e}")
            raise
    
    def get_business(self, business_id: str) -> Optional[Dict[str, Any]]:
        """Get business by ID"""
        try:
            response = self.client.table('businesses') \
                .select('*') \
                .eq('id', business_id) \
                .single() \
                .execute()
            
            return response.data
        except Exception as e:
            logger.error(f"Failed to get business {business_id}: {e}")
            return None
    
    def update_business(
        self, 
        business_id: str, 
        updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update business profile"""
        try:
            response = self.client.table('businesses') \
                .update(updates) \
                .eq('id', business_id) \
                .execute()
            
            business = response.data[0] if response.data else None
            logger.info(f"Updated business: {business_id}")
            return business
        except Exception as e:
            logger.error(f"Failed to update business {business_id}: {e}")
            raise
    
    def get_workspace_businesses(
        self, 
        workspace_id: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Get all businesses in a workspace"""
        try:
            response = self.client.table('businesses') \
                .select('*') \
                .eq('workspace_id', workspace_id) \
                .order('created_at', desc=True) \
                .limit(limit) \
                .offset(offset) \
                .execute()
            
            return response.data
        except Exception as e:
            logger.error(f"Failed to get workspace businesses: {e}")
            raise

    def delete_business(self, business_id: str) -> None:
        """Delete a business profile by ID.

        Raises on error so the caller can surface a 503 to the client.
        """
        try:
            self.client.table('businesses') \
                .delete() \
                .eq('id', business_id) \
                .execute()
            logger.info(f"Deleted business: {business_id}")
        except Exception as e:
            logger.error(f"Failed to delete business {business_id}: {e}")
            raise

    # ========================================================================
    # Lead Operations
    # ========================================================================
    
    def create_lead(self, lead_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new lead"""
        try:
            response = self.client.table('leads').insert(lead_data).execute()
            
            lead = response.data[0] if response.data else None
            logger.info(f"Created lead: {lead['id']}")
            return lead
        except Exception as e:
            logger.error(f"Failed to create lead: {e}")
            raise
    
    def bulk_create_leads(self, leads_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Bulk insert leads"""
        try:
            response = self.client.table('leads').insert(leads_data).execute()
            
            logger.info(f"Bulk created {len(response.data)} leads")
            return response.data
        except Exception as e:
            logger.error(f"Failed to bulk create leads: {e}")
            raise
    
    def get_lead(self, lead_id: str) -> Optional[Dict[str, Any]]:
        """Get lead by ID"""
        try:
            response = self.client.table('leads') \
                .select('*') \
                .eq('id', lead_id) \
                .single() \
                .execute()
            
            return response.data
        except Exception as e:
            logger.error(f"Failed to get lead {lead_id}: {e}")
            return None

    def get_leads_by_ids(
        self,
        lead_ids: List[str],
        business_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch multiple leads by ID, optionally scoped to a business."""
        if not lead_ids:
            return []
        try:
            query = self.client.table('leads').select('*').in_('id', lead_ids)
            if business_id:
                query = query.eq('business_id', business_id)
            response = query.execute()
            return response.data or []
        except Exception as e:
            logger.error(f"Failed to get leads by ids: {e}")
            raise

    def bulk_update_leads(
        self,
        lead_ids: List[str],
        updates: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Apply the same update dict to multiple leads by ID."""
        if not lead_ids or not updates:
            return []
        try:
            response = self.client.table('leads') \
                .update(updates) \
                .in_('id', lead_ids) \
                .execute()
            return response.data or []
        except Exception as e:
            logger.error(f"Failed to bulk update leads: {e}")
            raise
    
    def update_lead(
        self, 
        lead_id: str, 
        updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update lead"""
        try:
            response = self.client.table('leads') \
                .update(updates) \
                .eq('id', lead_id) \
                .execute()
            
            lead = response.data[0] if response.data else None
            logger.info(f"Updated lead: {lead_id}")
            return lead
        except Exception as e:
            logger.error(f"Failed to update lead {lead_id}: {e}")
            raise
    
    def get_business_leads(
        self,
        business_id: str,
        stage: Optional[str] = None,
        tier: Optional[str] = None,
        batch_id: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: str = "lead_score",
        sort_order: str = "desc",
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Get leads for a business with filters, sorting, and pagination."""
        allowed_sort_columns = {
            "company_name",
            "contact_person_name",
            "industry",
            "phone",
            "email",
            "lead_score",
            "lead_tier",
            "pipeline_stage",
            "created_at",
        }
        safe_sort = sort_by if sort_by in allowed_sort_columns else "lead_score"
        is_desc = sort_order.lower() != "asc"

        try:
            query = self.client.table('leads') \
                .select('*', count='exact') \
                .eq('business_id', business_id)
            
            if stage:
                query = query.eq('pipeline_stage', stage)
            
            if tier:
                query = query.eq('lead_tier', tier)

            if batch_id:
                query = query.eq('generation_batch_id', batch_id)
            
            if search:
                query = query.or_(
                    f"company_name.ilike.%{search}%,"
                    f"contact_person_name.ilike.%{search}%,"
                    f"industry.ilike.%{search}%,"
                    f"email.ilike.%{search}%"
                )
            
            response = query \
                .order(safe_sort, desc=is_desc) \
                .order('created_at', desc=True) \
                .limit(limit) \
                .offset(offset) \
                .execute()
            
            return {
                'leads': response.data or [],
                'total': response.count or 0
            }
        except Exception as e:
            logger.error(f"Failed to get business leads: {e}")
            raise
    
    def check_lead_exists(self, business_id: str, fingerprint: str) -> bool:
        """Check if lead with fingerprint already exists"""
        try:
            response = self.client.table('leads') \
                .select('id') \
                .eq('business_id', business_id) \
                .eq('fingerprint', fingerprint) \
                .execute()
            
            return len(response.data) > 0
        except Exception as e:
            logger.error(f"Failed to check lead existence: {e}")
            return False
    
    # ========================================================================
    # Lead Generation Batch Operations
    # ========================================================================
    
    def create_batch(self, batch_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new lead generation batch"""
        try:
            response = self.client.table('lead_generation_batches') \
                .insert(batch_data) \
                .execute()
            
            batch = response.data[0] if response.data else None
            logger.info(f"Created batch: {batch['id']}")
            return batch
        except Exception as e:
            logger.error(f"Failed to create batch: {e}")
            raise
    
    def update_batch(
        self, 
        batch_id: str, 
        updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update batch"""
        try:
            response = self.client.table('lead_generation_batches') \
                .update(updates) \
                .eq('id', batch_id) \
                .execute()
            
            batch = response.data[0] if response.data else None
            logger.info(f"Updated batch: {batch_id}")
            return batch
        except Exception as e:
            logger.error(f"Failed to update batch {batch_id}: {e}")
            raise
    
    def get_business_batches(
        self,
        business_id: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get lead generation batches for a business"""
        try:
            response = self.client.table('lead_generation_batches') \
                .select('*') \
                .eq('business_id', business_id) \
                .order('created_at', desc=True) \
                .limit(limit) \
                .execute()
            
            return response.data
        except Exception as e:
            logger.error(f"Failed to get business batches: {e}")
            raise
    
    # ========================================================================
    # Job Status Operations
    # ========================================================================
    
    def create_job(self, job_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new job status record"""
        try:
            response = self.client.table('job_status') \
                .insert(job_data) \
                .execute()
            
            job = response.data[0] if response.data else None
            logger.info(f"Created job: {job['id']}")
            return job
        except Exception as e:
            logger.error(f"Failed to create job: {e}")
            raise
    
    def update_job(
        self, 
        job_id: str, 
        updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update job status"""
        try:
            response = self.client.table('job_status') \
                .update(updates) \
                .eq('id', job_id) \
                .execute()
            
            job = response.data[0] if response.data else None
            return job
        except Exception as e:
            logger.error(f"Failed to update job {job_id}: {e}")
            raise
    
    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job status by ID"""
        try:
            response = self.client.table('job_status') \
                .select('*') \
                .eq('id', job_id) \
                .single() \
                .execute()
            
            return response.data
        except Exception as e:
            logger.error(f"Failed to get job {job_id}: {e}")
            return None
    
    # ========================================================================
    # Settings Operations
    # ========================================================================
    
    def get_or_create_settings(
        self,
        business_id: str
    ) -> Dict[str, Any]:
        """Get lead generation settings or create default"""
        try:
            # Try to get existing
            response = self.client.table('lead_generation_settings') \
                .select('*') \
                .eq('business_id', business_id) \
                .execute()
            
            if response.data:
                return response.data[0]
            
            # Create default settings
            default_settings = {
                'business_id': business_id,
                'target_lead_count': 100,
                'schedule_type': 'manual',
                'minimum_lead_score': 60,
                'require_email': True,
                'require_phone': True,
                'require_linkedin': False,
                'exclude_duplicates': True
            }
            
            response = self.client.table('lead_generation_settings') \
                .insert(default_settings) \
                .execute()
            
            return response.data[0]
        except Exception as e:
            logger.error(f"Failed to get/create settings: {e}")
            raise
    
    def update_settings(
        self,
        business_id: str,
        updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update lead generation settings"""
        try:
            response = self.client.table('lead_generation_settings') \
                .update(updates) \
                .eq('business_id', business_id) \
                .execute()
            
            settings = response.data[0] if response.data else None
            logger.info(f"Updated settings for business: {business_id}")
            return settings
        except Exception as e:
            logger.error(f"Failed to update settings: {e}")
            raise


# Convenience function to get database service
def get_db() -> DatabaseService:
    """Dependency injection for FastAPI endpoints"""
    return DatabaseService()
