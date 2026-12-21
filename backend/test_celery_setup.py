"""
Test script to verify Celery and Redis setup.

This script:
1. Tests Redis connection
2. Tests Celery task execution
3. Verifies task result retrieval

Usage:
    1. Start Redis: docker-compose up -d redis
    2. Start Celery worker: celery -A app.celery_app worker --loglevel=info --concurrency=4
    3. Run this script: python test_celery_setup.py
"""

import sys
import time
from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

# Add the app directory to path
sys.path.insert(0, ".")

from app.config import settings
from app.tasks.test_tasks import test_basic_task, test_long_running_task


def test_redis_connection():
    """Test Redis connection"""
    print("=" * 60)
    print("Testing Redis Connection...")
    print("=" * 60)
    
    try:
        redis_client = Redis.from_url(settings.REDIS_URL)
        redis_client.ping()
        print("✓ Redis connection successful!")
        
        # Test set/get
        redis_client.set("test_key", "test_value")
        value = redis_client.get("test_key")
        assert value == b"test_value", "Redis get/set failed"
        redis_client.delete("test_key")
        print("✓ Redis get/set operations working!")
        
        return True
    except RedisConnectionError as e:
        print(f"✗ Redis connection failed: {e}")
        print("\nMake sure Redis is running:")
        print("  docker-compose up -d redis")
        return False
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        return False


def test_basic_celery_task():
    """Test basic Celery task execution"""
    print("\n" + "=" * 60)
    print("Testing Basic Celery Task...")
    print("=" * 60)
    
    try:
        # Enqueue task
        print("Enqueueing test task...")
        result = test_basic_task.apply_async(args=["Test message from setup script"])
        
        print(f"Task ID: {result.id}")
        print(f"Task State: {result.state}")
        
        # Wait for result (timeout 10 seconds)
        print("Waiting for task result...")
        task_result = result.get(timeout=10)
        
        print(f"✓ Task completed successfully!")
        print(f"  Result: {task_result}")
        
        return True
    except TimeoutError:
        print("✗ Task execution timed out!")
        print("\nMake sure Celery worker is running:")
        print("  celery -A app.celery_app worker --loglevel=info --concurrency=4")
        return False
    except Exception as e:
        print(f"✗ Task execution failed: {e}")
        return False


def test_long_running_task():
    """Test long-running task with progress updates"""
    print("\n" + "=" * 60)
    print("Testing Long-Running Task with Progress...")
    print("=" * 60)
    
    try:
        # Enqueue task
        print("Enqueueing long-running task (5 seconds)...")
        result = test_long_running_task.apply_async(args=[5])
        
        print(f"Task ID: {result.id}")
        
        # Poll for progress
        print("Polling for progress updates...")
        while not result.ready():
            if result.state == "PROGRESS":
                info = result.info
                current = info.get("current", 0)
                total = info.get("total", 0)
                status = info.get("status", "")
                print(f"  Progress: {current}/{total} - {status}")
            time.sleep(1)
        
        # Get final result
        task_result = result.get()
        print(f"✓ Task completed successfully!")
        print(f"  Result: {task_result}")
        
        return True
    except Exception as e:
        print(f"✗ Task execution failed: {e}")
        return False


def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("CELERY SETUP TEST SUITE")
    print("=" * 60)
    
    # Test Redis
    redis_ok = test_redis_connection()
    if not redis_ok:
        print("\n✗ Setup incomplete: Redis is not running")
        sys.exit(1)
    
    # Test basic Celery task
    basic_ok = test_basic_celery_task()
    if not basic_ok:
        print("\n✗ Setup incomplete: Celery worker is not running")
        sys.exit(1)
    
    # Test long-running task
    long_ok = test_long_running_task()
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Redis Connection:        {'✓ PASS' if redis_ok else '✗ FAIL'}")
    print(f"Basic Task Execution:    {'✓ PASS' if basic_ok else '✗ FAIL'}")
    print(f"Long-Running Task:       {'✓ PASS' if long_ok else '✗ FAIL'}")
    print("=" * 60)
    
    if redis_ok and basic_ok and long_ok:
        print("\n✓ All tests passed! Celery setup is working correctly.")
        print("\nNext steps:")
        print("  1. Implement enrichment_tasks.py for business enrichment")
        print("  2. Implement scraping_tasks.py for lead generation")
        print("  3. Add database job status tracking")
        sys.exit(0)
    else:
        print("\n✗ Some tests failed. Please fix the issues above.")
        sys.exit(1)


if __name__ == "__main__":
    main()

