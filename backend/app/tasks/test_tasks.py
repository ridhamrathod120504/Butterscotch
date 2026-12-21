"""Test tasks for verifying Celery setup"""

import time
from app.celery_app import celery_app


@celery_app.task(name="test_basic_task")
def test_basic_task(message: str = "Hello from Celery!") -> dict:
    """
    Basic test task to verify Celery is working correctly.
    
    Args:
        message: Test message to return
        
    Returns:
        Dictionary with task result and metadata
    """
    return {
        "status": "success",
        "message": message,
        "task_name": "test_basic_task"
    }


@celery_app.task(name="test_long_running_task", bind=True)
def test_long_running_task(self, duration: int = 10) -> dict:
    """
    Long-running test task to verify progress updates.
    
    Args:
        self: Task instance (bound task)
        duration: Duration in seconds to run
        
    Returns:
        Dictionary with task result
    """
    for i in range(duration):
        # Update task state with progress
        self.update_state(
            state="PROGRESS",
            meta={
                "current": i + 1,
                "total": duration,
                "status": f"Processing step {i + 1} of {duration}"
            }
        )
        time.sleep(1)
    
    return {
        "status": "completed",
        "message": f"Task completed after {duration} seconds",
        "task_name": "test_long_running_task"
    }


@celery_app.task(name="test_retry_task", bind=True, autoretry_for=(Exception,), retry_kwargs={"max_retries": 2})
def test_retry_task(self, should_fail: bool = False) -> dict:
    """
    Test task to verify retry logic.
    
    Args:
        self: Task instance (bound task)
        should_fail: If True, task will fail to test retry
        
    Returns:
        Dictionary with task result
        
    Raises:
        Exception: If should_fail is True
    """
    if should_fail and self.request.retries < 2:
        raise Exception(f"Intentional failure (attempt {self.request.retries + 1})")
    
    return {
        "status": "success",
        "message": "Task succeeded",
        "retries": self.request.retries,
        "task_name": "test_retry_task"
    }

