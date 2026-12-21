"""Hugging Face Gradio Space entrypoint (app_file: run_hf.py).

Avoids naming the entrypoint app.py so it never shadows the backend `app/` package.
Starts local redis-server (if REDIS_URL is unset), Celery worker, Celery beat,
and Uvicorn serving FastAPI + Socket.io on port 7860.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys


def _ensure_redis() -> None:
    if os.environ.get("REDIS_URL"):
        return
    if shutil.which("redis-server"):
        print("[run_hf] REDIS_URL not set; starting local redis-server...", flush=True)
        subprocess.run(
            ["redis-server", "--daemonize", "yes", "--dir", "/tmp"],
            check=False,
        )
    os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6379/0")
    os.environ.setdefault("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
    os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://127.0.0.1:6379/1")


def _ensure_playwright_browser() -> None:
    try:
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            check=False,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[run_hf] Playwright install skipped: {exc}", flush=True)


def main() -> None:
    _ensure_redis()
    _ensure_playwright_browser()

    subprocess.Popen(
        [
            sys.executable,
            "-m",
            "celery",
            "-A",
            "app.celery_app",
            "worker",
            "--loglevel=info",
            "--concurrency=2",
            "-Q",
            "default,enrichment,scraping",
        ]
    )
    subprocess.Popen(
        [
            sys.executable,
            "-m",
            "celery",
            "-A",
            "app.celery_app",
            "beat",
            "--loglevel=info",
        ]
    )

    port = int(os.environ.get("PORT", "7860"))
    import uvicorn  # noqa: PLC0415

    uvicorn.run("app.main:socket_app", host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
