"""Run ingest jobs on a small background thread pool."""

import logging
from concurrent.futures import ThreadPoolExecutor

from django.db import close_old_connections

from . import pipeline

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="vid2art-ingest")


def _run(video_id):
    # Each worker thread needs its own database connection lifecycle.
    close_old_connections()
    try:
        pipeline.run_ingest(video_id)
    finally:
        close_old_connections()


def _log_failure(future):
    error = future.exception()
    if error:
        logger.error("Background ingest job failed: %s", error)


def start_ingest(video_id):
    """Queue a video for ingest and return the underlying future."""
    future = _executor.submit(_run, video_id)
    future.add_done_callback(_log_failure)
    return future
