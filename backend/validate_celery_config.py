"""
Validation script to verify Celery configuration without requiring running services.

This script validates:
1. Celery app configuration is correct
2. Task discovery works
3. Configuration meets requirements from requirements.md

Usage:
    python validate_celery_config.py
"""

import sys
import os

# Add the app directory to path
sys.path.insert(0, os.path.dirname(__file__))

def validate_celery_config():
    """Validate Celery configuration"""
    print("=" * 60)
    print("CELERY CONFIGURATION VALIDATION")
    print("=" * 60)
    
    errors = []
    warnings = []
    
    # Test 1: Import Celery app
    print("\n1. Testing Celery app import...")
    try:
        from app.celery_app import celery_app
        print("   ✓ Celery app imported successfully")
    except ImportError as e:
        error_msg = f"Failed to import celery_app: {e}"
        print(f"   ✗ {error_msg}")
        errors.append(error_msg)
        return errors, warnings
    
    # Test 2: Validate broker configuration
    print("\n2. Validating broker configuration...")
    broker_url = celery_app.conf.broker_url
    if broker_url and "redis" in broker_url:
        print(f"   ✓ Broker URL configured: {broker_url}")
        print("   ✓ Requirement 19.2: Redis as message broker - SATISFIED")
    else:
        error_msg = f"Invalid broker URL: {broker_url}"
        print(f"   ✗ {error_msg}")
        errors.append(error_msg)
    
    # Test 3: Validate result backend
    print("\n3. Validating result backend...")
    result_backend = celery_app.conf.result_backend
    if result_backend and "redis" in result_backend:
        print(f"   ✓ Result backend configured: {result_backend}")
    else:
        warning_msg = f"Result backend not configured properly: {result_backend}"
        print(f"   ⚠ {warning_msg}")
        warnings.append(warning_msg)
    
    # Test 4: Validate concurrency settings
    print("\n4. Validating concurrency settings...")
    concurrency = celery_app.conf.worker_concurrency
    if concurrency == 4:
        print(f"   ✓ Worker concurrency set to: {concurrency}")
        print("   ✓ Requirement 19.3: 4 concurrent workers - SATISFIED")
    else:
        warning_msg = f"Worker concurrency is {concurrency}, expected 4"
        print(f"   ⚠ {warning_msg}")
        warnings.append(warning_msg)
    
    # Test 5: Validate task time limits
    print("\n5. Validating task time limits...")
    time_limit = celery_app.conf.task_time_limit
    soft_time_limit = celery_app.conf.task_soft_time_limit
    
    if time_limit == 3600:
        print(f"   ✓ Task time limit: {time_limit}s (1 hour)")
        print("   ✓ Requirement 19.4: 1 hour hard limit - SATISFIED")
    else:
        warning_msg = f"Task time limit is {time_limit}s, expected 3600s"
        print(f"   ⚠ {warning_msg}")
        warnings.append(warning_msg)
    
    if soft_time_limit == 3000:
        print(f"   ✓ Task soft time limit: {soft_time_limit}s (50 minutes)")
        print("   ✓ Requirement 19.5: 50 minute soft limit - SATISFIED")
    else:
        warning_msg = f"Task soft time limit is {soft_time_limit}s, expected 3000s"
        print(f"   ⚠ {warning_msg}")
        warnings.append(warning_msg)
    
    # Test 6: Validate retry settings
    print("\n6. Validating retry settings...")
    max_retries = celery_app.conf.task_max_retries
    if max_retries == 2:
        print(f"   ✓ Max retries: {max_retries}")
        print("   ✓ Requirement 19.10: Retry up to 2 times - SATISFIED")
    else:
        warning_msg = f"Max retries is {max_retries}, expected 2"
        print(f"   ⚠ {warning_msg}")
        warnings.append(warning_msg)
    
    # Test 7: Validate task routing
    print("\n7. Validating task routing...")
    task_routes = celery_app.conf.task_routes
    if task_routes:
        print(f"   ✓ Task routes configured:")
        for pattern, config in task_routes.items():
            print(f"     - {pattern} → {config.get('queue', 'default')}")
    else:
        warning_msg = "No task routes configured"
        print(f"   ⚠ {warning_msg}")
        warnings.append(warning_msg)
    
    # Test 8: Task discovery
    print("\n8. Testing task discovery...")
    try:
        from app.tasks.test_tasks import (
            test_basic_task,
            test_long_running_task,
            test_retry_task,
        )
        print("   ✓ Test tasks imported successfully:")
        print(f"     - {test_basic_task.name}")
        print(f"     - {test_long_running_task.name}")
        print(f"     - {test_retry_task.name}")
    except ImportError as e:
        error_msg = f"Failed to import test tasks: {e}"
        print(f"   ✗ {error_msg}")
        errors.append(error_msg)
    
    # Test 9: Validate serialization settings
    print("\n9. Validating serialization settings...")
    task_serializer = celery_app.conf.task_serializer
    accept_content = celery_app.conf.accept_content
    result_serializer = celery_app.conf.result_serializer
    
    if task_serializer == "json":
        print(f"   ✓ Task serializer: {task_serializer}")
    else:
        warning_msg = f"Task serializer is {task_serializer}, recommended: json"
        print(f"   ⚠ {warning_msg}")
        warnings.append(warning_msg)
    
    if "json" in accept_content:
        print(f"   ✓ Accept content: {accept_content}")
    else:
        warning_msg = f"JSON not in accept_content: {accept_content}"
        print(f"   ⚠ {warning_msg}")
        warnings.append(warning_msg)
    
    return errors, warnings


def main():
    """Run validation"""
    errors, warnings = validate_celery_config()
    
    # Summary
    print("\n" + "=" * 60)
    print("VALIDATION SUMMARY")
    print("=" * 60)
    
    if not errors and not warnings:
        print("✓ All checks passed!")
        print("\nCelery configuration meets all requirements:")
        print("  - 19.2: Redis as message broker")
        print("  - 19.3: 4 concurrent workers")
        print("  - 19.4: 1 hour task time limit")
        print("  - 19.5: 50 minute soft time limit")
        print("  - 19.10: Retry up to 2 times")
        
        print("\n" + "=" * 60)
        print("NEXT STEPS")
        print("=" * 60)
        print("1. Start Docker Desktop")
        print("2. Start Redis: docker compose up -d redis")
        print("3. Start Celery worker:")
        print("   celery -A app.celery_app worker --loglevel=info --concurrency=4")
        print("4. Run full test: python test_celery_setup.py")
        
        return 0
    else:
        if errors:
            print(f"\n✗ {len(errors)} error(s) found:")
            for error in errors:
                print(f"  - {error}")
        
        if warnings:
            print(f"\n⚠ {len(warnings)} warning(s):")
            for warning in warnings:
                print(f"  - {warning}")
        
        return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

