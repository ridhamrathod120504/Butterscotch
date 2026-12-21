"""
Database migration script for AI Lead Generation SaaS

This script executes the schema.sql file against your Supabase database.
Make sure SUPABASE_URL and SUPABASE_KEY are set in your environment.
"""

import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from supabase import create_client
from app.config import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def read_schema_file() -> str:
    """Read the schema.sql file"""
    schema_path = Path(__file__).parent / "schema.sql"
    
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")
    
    with open(schema_path, 'r', encoding='utf-8') as f:
        return f.read()


def execute_migration():
    """Execute database migration"""
    
    logger.info("=" * 70)
    logger.info("AI Lead Generation SaaS - Database Migration")
    logger.info("=" * 70)
    
    # Verify environment variables
    if not settings.SUPABASE_URL:
        logger.error("❌ SUPABASE_URL not set in environment")
        logger.error("Please set SUPABASE_URL in your .env file")
        return False
    
    if not settings.SUPABASE_KEY:
        logger.error("❌ SUPABASE_KEY not set in environment")
        logger.error("Please set SUPABASE_KEY in your .env file")
        return False
    
    logger.info(f"📡 Connecting to Supabase...")
    logger.info(f"   URL: {settings.SUPABASE_URL}")
    
    try:
        # Create Supabase client
        supabase = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
        logger.info("✅ Connected to Supabase")
        
        # Read schema
        logger.info("📄 Reading schema.sql...")
        schema_sql = read_schema_file()
        logger.info(f"   Schema size: {len(schema_sql)} characters")
        
        # Execute schema
        logger.info("🚀 Executing migration...")
        logger.info("   This may take a minute...")
        
        # Note: Supabase Python client doesn't support raw SQL execution directly
        # We need to use the REST API or execute via SQL Editor
        # For production, use psycopg2 or asyncpg directly
        
        logger.warning("⚠️  Supabase Python client doesn't support raw SQL execution")
        logger.warning("Please use one of these methods:")
        logger.warning("")
        logger.warning("1. Supabase SQL Editor (Recommended):")
        logger.warning("   - Open https://app.supabase.com")
        logger.warning("   - Go to SQL Editor")
        logger.warning("   - Paste contents of schema.sql")
        logger.warning("   - Click Run")
        logger.warning("")
        logger.warning("2. PostgreSQL psql client:")
        logger.warning("   - Get connection string from Supabase dashboard")
        logger.warning("   - Run: psql <connection_string>")
        logger.warning("   - Execute: \\i database/schema.sql")
        logger.warning("")
        logger.warning("3. Direct PostgreSQL connection:")
        logger.warning("   - Install asyncpg: pip install asyncpg")
        logger.warning("   - Use connection string from Supabase")
        logger.warning("")
        
        # Verify connection works
        logger.info("🔍 Verifying database connection...")
        
        # Try to query a system table
        try:
            response = supabase.table('workspaces').select('count', count='exact').execute()
            logger.info("✅ Database connection verified")
            
            # Check if tables exist
            logger.info("📋 Checking for existing tables...")
            
            tables_to_check = [
                'workspaces',
                'workspace_members', 
                'businesses',
                'leads',
                'lead_generation_batches',
                'lead_generation_settings',
                'job_status'
            ]
            
            existing_tables = []
            for table in tables_to_check:
                try:
                    supabase.table(table).select('count', count='exact').limit(0).execute()
                    existing_tables.append(table)
                    logger.info(f"   ✓ {table}")
                except Exception:
                    logger.info(f"   ✗ {table} (not found)")
            
            if len(existing_tables) == len(tables_to_check):
                logger.info("")
                logger.info("✅ All tables exist!")
                logger.info("   Migration appears to be complete")
                return True
            else:
                logger.info("")
                logger.info(f"⚠️  Found {len(existing_tables)}/{len(tables_to_check)} tables")
                logger.info("   Please execute schema.sql manually")
                return False
                
        except Exception as e:
            logger.error(f"❌ Database connection test failed: {e}")
            return False
        
    except Exception as e:
        logger.error(f"❌ Migration failed: {e}")
        return False


def main():
    """Main entry point"""
    success = execute_migration()
    
    logger.info("")
    logger.info("=" * 70)
    
    if success:
        logger.info("🎉 Migration verification complete!")
        logger.info("")
        logger.info("Next steps:")
        logger.info("1. Test the database connection: python database/verify_db.py")
        logger.info("2. (Optional) Seed test data: python database/seed.py")
        logger.info("3. Start the backend server: uvicorn app.main:app --reload")
    else:
        logger.info("❌ Migration incomplete")
        logger.info("")
        logger.info("Please follow the manual migration steps above")
    
    logger.info("=" * 70)
    
    return 0 if success else 1


if __name__ == "__main__":
    exit(main())
