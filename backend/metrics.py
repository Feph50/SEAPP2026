"""
SEAPP 2026: Prometheus Metrics & Observability Module
Provides enterprise-grade latency tracking, throughput counters, and GPU monitoring.
"""

from __future__ import annotations

import logging
import time
from typing import Optional
import torch

try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        REGISTRY,
        generate_latest,
        CONTENT_TYPE_LATEST,
    )
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

logger = logging.getLogger("Metrics")

# ------------------------------------------------------------------------------
# Prometheus Metrics Definitions
# ------------------------------------------------------------------------------
if PROMETHEUS_AVAILABLE:
    # Search Throughput Counter
    SEARCH_REQUESTS_TOTAL = Counter(
        "seapp_search_requests_total",
        "Total number of multimodal search requests processed",
        ["search_mode", "has_ocr", "has_asr"],
    )

    # Detailed Search Latency Histogram (Buckets from 5ms to 5000ms)
    SEARCH_LATENCY_SECONDS = Histogram(
        "seapp_search_latency_seconds",
        "Latency breakdown of search execution stages",
        ["stage"],
        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
    )

    # Video Ingestion Active Jobs Gauge
    INGESTION_ACTIVE_JOBS = Gauge(
        "seapp_ingestion_active_jobs",
        "Number of video ingestion pipelines currently running",
    )

    # Video Ingestion Stage Duration
    INGESTION_STAGE_SECONDS = Histogram(
        "seapp_ingestion_stage_seconds",
        "Duration of individual video ingestion pipeline steps",
        ["step_name"],
        buckets=(1.0, 5.0, 15.0, 30.0, 60.0, 120.0, 300.0),
    )

    # GPU Memory Metrics
    GPU_VRAM_ALLOCATED_BYTES = Gauge(
        "seapp_gpu_vram_allocated_bytes",
        "Current GPU memory allocated by PyTorch tensors",
    )
    GPU_VRAM_RESERVED_BYTES = Gauge(
        "seapp_gpu_vram_reserved_bytes",
        "Current GPU memory reserved by PyTorch caching allocator",
    )
else:
    SEARCH_REQUESTS_TOTAL = None
    SEARCH_LATENCY_SECONDS = None
    INGESTION_ACTIVE_JOBS = None
    INGESTION_STAGE_SECONDS = None
    GPU_VRAM_ALLOCATED_BYTES = None
    GPU_VRAM_RESERVED_BYTES = None


def record_search_metrics(
    search_mode: str,
    has_ocr: bool,
    has_asr: bool,
    timings: dict[str, float],
) -> None:
    """Records latency percentiles and throughput counters for search requests."""
    if not PROMETHEUS_AVAILABLE:
        return

    try:
        SEARCH_REQUESTS_TOTAL.labels(
            search_mode=search_mode or "hybrid",
            has_ocr="true" if has_ocr else "false",
            has_asr="true" if has_asr else "false",
        ).inc()

        for stage, ms in timings.items():
            stage_name = stage.replace("_ms", "")
            SEARCH_LATENCY_SECONDS.labels(stage=stage_name).observe(ms / 1000.0)

        # Update GPU memory gauge
        if torch.cuda.is_available():
            GPU_VRAM_ALLOCATED_BYTES.set(torch.cuda.memory_allocated())
            GPU_VRAM_RESERVED_BYTES.set(torch.cuda.memory_reserved())
    except Exception as exc:
        logger.debug("Failed to record search metrics: %s", exc)


def get_prometheus_payload() -> tuple[bytes, str]:
    """Generates the latest Prometheus exposition format text payload."""
    if not PROMETHEUS_AVAILABLE:
        return b"# Prometheus client not installed\n", "text/plain"

    if torch.cuda.is_available():
        try:
            GPU_VRAM_ALLOCATED_BYTES.set(torch.cuda.memory_allocated())
            GPU_VRAM_RESERVED_BYTES.set(torch.cuda.memory_reserved())
        except Exception:
            pass

    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST
