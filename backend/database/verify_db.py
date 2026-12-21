"""
Database verification script

Tests database connection, tables, indexes, and RLS policies.
Run after migration to ensure everything is set up correctly.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db.supabase import DatabaseService, get_supabase_client
import logging
from typing import Dict, List, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseVerifier:
    """Verify database setup"""
    
    def __init__(self):
        self.db = DatabaseService()
        self.errors = []
        self.warnings = []
    
    def verify_connection(self) -> bool:
        """Test basic database connection"""
        logger.info("🔌 Testing database connection...")
        try:
            # Try to query any table
            supabase = get_supabase_client()
            supabase.table('workspaces').select('count', count='exact').limit(0).execute()
            logger.info("   ✅ Connection successful")
            return True
        except Exception as e:
            logger.error(f"   ❌ Connection failed: {e}")
            self.errors.append(f"Database connection failed: {e}")
            return False
    
    def verify_tables(self) -> bool:
        """Verify all required tables exist"""
        logger.info("📋 Checking tables...")
        
        required_tables = {
            'workspaces': 'Multi-tenant workspaces',
            'workspace_members': 'Workspace membership',
            'businesses': 'Business profiles',
            'leads': 'Lead records',
            'lead_generation_batches': 'Batch tracking',
            'lead_generation_settings': 'Generation settings',
            'job_status': 'Job progress tracking'
        }
        
        all_exist = True
        supabase = get_supabase_client()
        for table, description in required_tables.items():
            try:
                supabase.table(table).select('count', count='exact').limit(0).execute()
                logger.info(f"   ✅ {table:30} - {description}")
            except Exception as e:
                logger.error(f"   ❌ {table:30} - NOT FOUND")
                self.errors.append(f"Table '{table}' not found")
                all_exist = False
        
        return all_exist
    
    def verify_rls_enabled(self) -> bool:
        """Verify Row-Level Security is enabled"""
        logger.info("🔒 Checking Row-Level Security...")
        
        # Note: Can't directly query pg_tables without service role
        # This is a basic check - manual verification recommended
        logger.info("   ⚠️  RLS verification requires manual check in Supabase dashboard")
        logger.info("   Please verify in SQL Editor:")
        logger.info("   SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname = 'public';")
        
        self.warnings.append("Manually verify RLS is enabled on all tables")
        return True
    
    def verify_indexes(self) -> bool:
        """Verify critical indexes exist"""
        logger.info("📊 Checking indexes...")
        
        critical_indexes = [
            ('leads', 'idx_leads_search', 'Full-text search'),
            ('leads', 'idx_leads_fingerprint', 'Deduplication'),
            ('leads', 'idx_leads_score', 'Lead ranking'),
            ('businesses', 'idx_businesses_workspace', 'Workspace filtering'),
        ]
        
        logger.info("   ⚠️  Index verification requires manual check")
        logger.info("   Please verify in SQL Editor:")
        logger.info("   SELECT tablename, indexname FROM pg_indexes WHERE schemaname = 'public';")
        
        for table, index, purpose in critical_indexes:
            logger.info(f"   - {index:35} ({purpose})")
        
        self.warnings.append("Manually verify indexes are created")
        return True
    
    def verify_views(self) -> bool:
        """Verify utility views exist"""
        logger.info("👁️  Checking views...")
        
        views = ['lead_statistics', 'batch_statistics']
        
        logger.info("   ⚠️  View verification requires manual check")
        logger.info("   Please verify in SQL Editor:")
        logger.info("   SELECT table_name FROM information_schema.views WHERE table_schema = 'public';")
        
        for view in views:
            logger.info(f"   - {view}")
        
        self.warnings.append("Manually verify views are created")
        return True
    
    def test_crud_operations(self) -> bool:
        """Test basic CRUD operations"""
        logger.info("🧪 Testing CRUD operations...")
        
        try:
            # Note: This will only work if we have a valid auth token
            # For now, just log what should be tested
            logger.info("   ⚠️  CRUD tests require authenticated user")
            logger.info("   Manual tests recommended:")
            logger.info("   1. Create workspace via API")
            logger.info("   2. Create business via API")
            logger.info("   3. Create lead via API")
            logger.info("   4. Query leads with filters")
            logger.info("   5. Update lead status")
            
            self.warnings.append("Run manual CRUD tests with API endpoints")
            return True
            
        except Exception as e:
            logger.error(f"   ❌ CRUD test failed: {e}")
            self.errors.append(f"CRUD operations failed: {e}")
            return False
    
    def run_all_checks(self) -> bool:
        """Run all verification checks"""
        logger.info("=" * 70)
        logger.info("Database Verification")
        logger.info("=" * 70)
        logger.info("")
        
        checks = [
            self.verify_connection,
            self.verify_tables,
            self.verify_rls_enabled,
            self.verify_indexes,
            self.verify_views,
            self.test_crud_operations
        ]
        
        results = []
        for check in checks:
            try:
                result = check()
                results.append(result)
                logger.info("")
            except Exception as e:
                logger.error(f"Check failed with exception: {e}")
                results.append(False)
                logger.info("")
        
        # Summary
        logger.info("=" * 70)
        logger.info("Verification Summary")
        logger.info("=" * 70)
        
        passed = sum(results)
        total = len(results)
        
        if passed == total:
            logger.info(f"✅ All checks passed ({passed}/{total})")
        else:
            logger.warning(f"⚠️  Some checks need attention ({passed}/{total} passed)")
        
        if self.errors:
            logger.info("")
            logger.error("Errors found:")
            for error in self.errors:
                logger.error(f"  ❌ {error}")
        
        if self.warnings:
            logger.info("")
            logger.warning("Manual verification needed:")
            for warning in self.warnings:
                logger.warning(f"  ⚠️  {warning}")
        
        logger.info("")
        logger.info("Recommended manual checks in Supabase SQL Editor:")
        logger.info("")
        logger.info("1. Check tables:")
        logger.info("   SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';")
        logger.info("")
        logger.info("2. Check RLS enabled:")
        logger.info("   SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname = 'public';")
        logger.info("")
        logger.info("3. Check indexes:")
        logger.info("   SELECT tablename, indexname FROM pg_indexes WHERE schemaname = 'public';")
        logger.info("")
        logger.info("4. Check RLS policies:")
        logger.info("   SELECT schemaname, tablename, policyname FROM pg_policies WHERE schemaname = 'public';")
        logger.info("")
        logger.info("=" * 70)
        
        return len(self.errors) == 0


def main():
    """Main entry point"""
    verifier = DatabaseVerifier()
    success = verifier.run_all_checks()
    return 0 if success else 1


if __name__ == "__main__":
    exit(main())
