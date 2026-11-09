"""
SEAPP 2026 — AI Evaluation & Benchmark Suite
Calculates Information Retrieval (IR) metrics: Recall@K, MRR, and Latency breakdown
to quantitatively prove multimodal retrieval performance for scientific and industrial portfolios.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np

# Ensure root directory is in sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import CONFIG, AppConfig
from backend.search_service import SearchService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("BenchmarkEval")

# Standard Golden Evaluation Dataset for Multimodal Retrieval
BENCHMARK_GROUND_TRUTH = [
    {
        "query_id": "Q01",
        "query": "Steve Jobs Theater presentation",
        "ocr_query": "JobsTheater",
        "asr_query": "",
        "target_keywords": ["JobsTheater", "Steve Jobs", "Theater"],
        "target_video": "DEMO_1",
        "description": "Visual keynote stage with Jobs Theater branding",
    },
    {
        "query_id": "Q02",
        "query": "AirPower wireless charging pad",
        "ocr_query": "AirPower",
        "asr_query": "airpower",
        "target_keywords": ["AirPower", "airpower"],
        "target_video": "DEMO_1",
        "description": "Product launch slide for AirPower mat",
    },
    {
        "query_id": "Q03",
        "query": "charging device anywhere on the mat",
        "ocr_query": "AND IT CHARGES ANYWHERE",
        "asr_query": "charges anywhere",
        "target_keywords": ["CHARGES", "ANYWHERE"],
        "target_video": "DEMO_1",
        "description": "Bold text slide stating AND IT CHARGES ANYWHERE",
    },
    {
        "query_id": "Q04",
        "query": "engineer working with electronics on desk",
        "ocr_query": "",
        "asr_query": "",
        "target_keywords": ["desk", "electronics", "engineer"],
        "target_video": "DEMO_1",
        "description": "Close-up of workbench with soldering iron and coils",
    },
    {
        "query_id": "Q05",
        "query": "multiple copper wire charging coils",
        "ocr_query": "",
        "asr_query": "coils",
        "target_keywords": ["coils", "copper"],
        "target_video": "DEMO_1",
        "description": "Internal disassembly showing overlapping charging coils",
    },
    {
        "query_id": "Q06",
        "query": "Apple gave up on product announcement",
        "ocr_query": "",
        "asr_query": "gave up",
        "target_keywords": ["Apple", "gave up"],
        "target_video": "DEMO_1",
        "description": "Opening hook explaining why Apple cancelled the device",
    },
]


def evaluate_retrieval(
    searcher: SearchService,
    dataset: List[Dict[str, Any]],
    mode_name: str,
    weights: tuple[float, float, float],
    top_k: int = 20,
) -> Dict[str, Any]:
    """Runs evaluation on a dataset for a specific weight configuration."""
    v_w, o_w, a_w = weights
    recalls_at_1 = []
    recalls_at_5 = []
    recalls_at_10 = []
    reciprocal_ranks = []
    latencies = []

    logger.info("Evaluating mode: %s (weights: CLIP=%.1f, OCR=%.1f, ASR=%.1f) ...", mode_name, v_w, o_w, a_w)

    for item in dataset:
        q_text = item["query"]
        q_ocr = item["ocr_query"] if o_w > 0 else ""
        q_asr = item["asr_query"] if a_w > 0 else ""
        target_keys = [k.lower() for k in item["target_keywords"]]
        target_vid = item.get("target_video", "").lower()

        t0 = time.perf_counter()
        results, timings = searcher.execute_search(
            query=q_text,
            ocr_query=q_ocr,
            asr_query=q_asr,
            metaclip_weight=v_w,
            ocr_weight=o_w,
            asr_weight=a_w,
            top_k=top_k,
            return_timings=True,
        )
        latency = (time.perf_counter() - t0) * 1000.0
        latencies.append(latency)

        # Check hit position
        found_rank = None
        for rank_idx, hit in enumerate(results, start=1):
            hit_ocr = str(hit.get("ocr_text", "")).lower()
            hit_asr = str(hit.get("asr_text", "")).lower()
            hit_vid = str(hit.get("video_id", "")).lower()

            is_match = False
            # Check target video alignment
            if target_vid and (target_vid in hit_vid or "built" in hit_vid):
                # Check keyword match in text or visual hit
                if any(k in hit_ocr or k in hit_asr for k in target_keys) or hit.get("visual_score", 0.0) > 0.4:
                    is_match = True
            elif any(k in hit_ocr or k in hit_asr for k in target_keys):
                is_match = True

            if is_match:
                found_rank = rank_idx
                break

        if found_rank is not None:
            recalls_at_1.append(1.0 if found_rank == 1 else 0.0)
            recalls_at_5.append(1.0 if found_rank <= 5 else 0.0)
            recalls_at_10.append(1.0 if found_rank <= 10 else 0.0)
            reciprocal_ranks.append(1.0 / found_rank)
        else:
            recalls_at_1.append(0.0)
            recalls_at_5.append(0.0)
            recalls_at_10.append(0.0)
            reciprocal_ranks.append(0.0)

    return {
        "mode": mode_name,
        "weights": {"metaclip": v_w, "ocr": o_w, "asr": a_w},
        "recall_at_1": round(float(np.mean(recalls_at_1)) * 100.0, 1),
        "recall_at_5": round(float(np.mean(recalls_at_5)) * 100.0, 1),
        "recall_at_10": round(float(np.mean(recalls_at_10)) * 100.0, 1),
        "mrr": round(float(np.mean(reciprocal_ranks)), 4),
        "latency_mean_ms": round(float(np.mean(latencies)), 2),
        "latency_p95_ms": round(float(np.percentile(latencies, 95)), 2),
    }


def main():
    parser = argparse.ArgumentParser(description="SEAPP 2026 Multimodal Retrieval Benchmark Evaluator")
    parser.add_argument("--top-k", type=int, default=20, help="Top-K candidates to evaluate")
    parser.add_argument("--output-json", type=str, default="storage/evaluation_results.json", help="Path to export JSON")
    args = parser.parse_args()

    config = AppConfig()
    searcher = SearchService(config)

    # 3 Comparative Modes
    modes = [
        ("Visual Semantic Only (MetaCLIP-2)", (1.0, 0.0, 0.0)),
        ("Scene Text Only (PP-OCRv6)", (0.0, 1.0, 0.0)),
        ("Multimodal Hybrid Fusion (SEAPP 2026)", (0.6, 0.2, 0.2)),
    ]

    all_results = []
    print("\n" + "=" * 80)
    print("      SEAPP 2026 MULTIMODAL RETRIEVAL BENCHMARK EVALUATION (IR METRICS)")
    print("=" * 80)

    for mode_name, weights in modes:
        res = evaluate_retrieval(searcher, BENCHMARK_GROUND_TRUTH, mode_name, weights, top_k=args.top_k)
        all_results.append(res)

    print("\n" + "-" * 80)
    print(f"{'Retrieval Mode':<36} | {'R@1 (%)':<8} | {'R@5 (%)':<8} | {'MRR':<7} | {'Avg Latency':<11}")
    print("-" * 80)
    for r in all_results:
        print(f"{r['mode']:<36} | {r['recall_at_1']:<8.1f} | {r['recall_at_5']:<8.1f} | {r['mrr']:<7.4f} | {r['latency_mean_ms']:<7.1f} ms")
    print("-" * 80 + "\n")

    # Export to JSON
    out_path = Path(args.output_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    logger.info("Saved benchmark evaluation results to: %s", out_path)


if __name__ == "__main__":
    main()
