from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import logging
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
import numpy as np

from .config import CONFIG, AppConfig
from .milvus_manager import MilvusManager
from .embedder import MetaClipEmbedder
from .lecture import find_phrase_start
from .text_units import content_key, similar_keys

AsrSegmentLoader = Callable[[str], List[Dict[str, Any]]]

logger = logging.getLogger("SearchService")


def format_timestamp(ms: int) -> str:
    """Formats millisecond integer to HH:MM:SS or MM:SS."""
    seconds = max(0, ms // 1000)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def normalize_scores(items: List[Dict[str, Any]], score_key: str = "score") -> List[Dict[str, Any]]:
    """Normalizes scores to range [0, 1]. Clamps cosine similarity cleanly."""
    if not items:
        return items
    for item in items:
        s = float(item[score_key])
        item["norm_score"] = max(0.0, min(1.0, s))
    return items


class SearchService:
    """Multimodal search service: weighted harmonic fusion of visual and OCR scores plus a weighted ASR term."""

    def __init__(
        self,
        config: AppConfig = CONFIG,
        milvus_manager: Optional[MilvusManager] = None,
        embedder: Optional[MetaClipEmbedder] = None,
        asr_segment_loader: Optional[AsrSegmentLoader] = None,
        text_embedder: Optional[Any] = None,
    ):
        self.config = config
        self.milvus = milvus_manager or MilvusManager(config)
        self.embedder = embedder or MetaClipEmbedder(config)
        # Returns a video's timestamped ASR segments; used to jump to the exact spoken second.
        self.asr_segment_loader = asr_segment_loader
        # Multilingual sentence embedder; when set, OCR/ASR queries also match by meaning.
        self.text_embedder = text_embedder
        # Visual / OCR / ASR branches of one search run side by side (Milvus calls are I/O bound).
        self._pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="search")

    def _semantic_score(self, similarity: float) -> float:
        """Maps E5 cosine (useful range ~min_sim..0.92) to (0, 0.95]; an exact keyword hit stays 1.0."""
        lo = float(getattr(self.config, "text_min_similarity", 0.82))
        hi = max(lo + 0.01, 0.92)
        return round(0.95 * max(0.05, min(1.0, (similarity - lo) / (hi - lo))), 4)

    def _merge_semantic_text(
        self,
        results_by_keyframe: Dict[str, Dict[str, Any]],
        source: str,
        keyword: str,
        top_k: int,
        video_id: Optional[str],
    ) -> int:
        """Adds meaning-based OCR/ASR matches; returns how many units matched."""
        units = self._fetch_semantic_units(source, keyword, top_k, video_id)
        return self._apply_semantic_units(results_by_keyframe, source, units)

    def _fetch_semantic_units(self, source: str, keyword: str, top_k: int, video_id: Optional[str]) -> List[Dict[str, Any]]:
        """Meaning-based OCR/ASR candidates (E5 query vector -> text-unit collection)."""
        if self.text_embedder is None or not hasattr(self.milvus, "search_text_units"):
            return []
        try:
            query_vec = self.text_embedder.encode_query(keyword)
            return self.milvus.search_text_units(
                query_vec,
                top_k=top_k * 2,
                source=source,
                video_id=video_id,
                min_similarity=float(getattr(self.config, "text_min_similarity", 0.82)),
            ) or []
        except Exception as exc:
            logger.warning("Semantic %s search failed: %s", source, exc)
            return []

    def _apply_semantic_units(
        self,
        results_by_keyframe: Dict[str, Dict[str, Any]],
        source: str,
        units: List[Dict[str, Any]],
    ) -> int:
        score_key = f"{source}_score"
        text_key = f"{source}_text"
        seen_moments: List[Tuple[str, str, int]] = []
        for unit in units:
            kid = unit.get("keyframe_id")
            if not kid:
                continue
            # The same caption/sentence a few seconds apart is one moment, not several results.
            key = content_key(unit.get("text", ""))
            t_ms = int(unit.get("start_ms") or 0)
            if any(v == unit["video_id"] and abs(t - t_ms) <= 15000 and similar_keys(k, key) for v, k, t in seen_moments):
                continue
            seen_moments.append((unit["video_id"], key, t_ms))
            score = self._semantic_score(float(unit["similarity"]))
            item = results_by_keyframe.get(kid)
            if item is None:
                item = {
                    "id": None,
                    "video_id": unit["video_id"],
                    "keyframe_id": kid,
                    "timestamp_ms": unit["timestamp_ms"],
                    "frame_idx": unit["frame_idx"],
                    "image_path": unit["image_path"],
                    "ocr_text": "",
                    "asr_text": "",
                    "visual_score": 0.0,
                    "ocr_score": 0.0,
                    "asr_score": 0.0,
                    "match_type": f"{source}_semantic",
                }
                results_by_keyframe[kid] = item
            elif item.get("match_type") not in (f"{source}_semantic",):
                item["match_type"] = "hybrid"
            if score <= item.get(score_key, 0.0):
                continue
            item[score_key] = score
            item[f"{source}_similarity"] = round(float(unit["similarity"]), 4)
            item[f"{source}_matched_text"] = unit["text"]
            if not item.get(text_key):
                item[text_key] = unit["text"]
            if source == "asr":
                # Jump to the sentence that matched by meaning.
                item["asr_start_ms"] = int(unit["start_ms"])
                item["asr_end_ms"] = int(unit["end_ms"])
        return len(units)

    def _attach_phrase_times(self, items: List[Dict[str, Any]], keyword: str) -> None:
        """Sets asr_start_ms/asr_end_ms on ASR hits to the segment where the phrase is spoken."""
        if not self.asr_segment_loader or not keyword:
            return
        cache: Dict[str, List[Dict[str, Any]]] = {}
        for item in items:
            vid = item.get("video_id")
            if not vid:
                continue
            if vid not in cache:
                try:
                    cache[vid] = self.asr_segment_loader(vid) or []
                except Exception as exc:
                    logger.warning("ASR segment lookup failed for %s: %s", vid, exc)
                    cache[vid] = []
            match = find_phrase_start(cache[vid], keyword, int(item.get("timestamp_ms") or 0))
            if match:
                item["asr_start_ms"] = match["start_ms"]
                item["asr_end_ms"] = match["end_ms"]

    def execute_search(
        self,
        query: str = "",
        ocr_query: str = "",
        asr_query: str = "",
        video_id: Optional[str] = None,
        metaclip_weight: float = 1.0,
        ocr_weight: float = 0.5,
        asr_weight: float = 0.5,
        top_k: int = 60,
        return_timings: bool = False,
    ) -> Union[List[Dict[str, Any]], Tuple[List[Dict[str, Any]], Dict[str, float]]]:
        """
        Executes multimodal search across Visual (MetaCLIP-2), Scene Text (OCR), and Speech (ASR).
        Accurately measures detailed wall-clock execution time for each major stage.

        Weights (default Text 1.0 / OCR 0.5 / ASR 0.5) are shared only among the sources that have
        a query: one source alone gets 100%, all three together get 50% / 25% / 25%.
        """
        t0_total = time.perf_counter()
        top_k = max(1, int(top_k))
        query = (query or "").strip()
        metaclip_weight, ocr_weight, asr_weight = (max(0.0, float(w)) for w in (metaclip_weight, ocr_weight, asr_weight))

        # Legacy single-box mode: with visual weight 0 the text query also feeds OCR/ASR.
        ocr_terms = (ocr_query or (query if ocr_weight > 0 and not metaclip_weight else "")).strip()
        asr_terms = (asr_query or (query if asr_weight > 0 and not metaclip_weight else "")).strip()

        # Only sources that actually have a query take part in the weighting.
        active = {
            "metaclip": metaclip_weight if query else 0.0,
            "ocr": ocr_weight if ocr_terms else 0.0,
            "asr": asr_weight if asr_terms else 0.0,
        }
        weight_sum = sum(active.values())
        if weight_sum <= 0:
            # Every slider of a filled box is at 0: share equally between the filled boxes.
            active = {
                "metaclip": 1.0 if query else 0.0,
                "ocr": 1.0 if ocr_terms else 0.0,
                "asr": 1.0 if asr_terms else 0.0,
            }
            weight_sum = sum(active.values())
        if weight_sum <= 0:
            return ([], {"total_ms": 0.0}) if return_timings else []
        metaclip_weight = active["metaclip"] / weight_sum
        ocr_weight = active["ocr"] / weight_sum
        asr_weight = active["asr"] / weight_sum

        results_by_keyframe: Dict[str, Dict[str, Any]] = {}

        # 1-3. Visual (MetaCLIP-2), OCR and ASR candidates are fetched in parallel; they are
        # merged below in a fixed order so results do not depend on which branch finishes first.
        t_embed = 0.0
        t_vec = 0.0
        run_ocr = bool(ocr_terms and ocr_weight > 0)
        run_asr = bool(asr_terms and asr_weight > 0)

        def visual_branch():
            t0 = time.perf_counter()
            vec = self.embedder.encode_text(query)
            t1 = time.perf_counter()
            hits = self.milvus.search_vector(vec, top_k=top_k * 2, video_id=video_id)
            return hits, (t1 - t0) * 1000.0, (time.perf_counter() - t1) * 1000.0

        t0_text = time.perf_counter()
        futures = {}
        if query and metaclip_weight > 0:
            futures["visual"] = self._pool.submit(visual_branch)
        if run_ocr:
            futures["ocr_kw"] = self._pool.submit(self.milvus.search_text, "ocr_text", ocr_terms, limit=top_k * 2, video_id=video_id)
            futures["ocr_sem"] = self._pool.submit(self._fetch_semantic_units, "ocr", ocr_terms, top_k, video_id)
        if run_asr:
            futures["asr_kw"] = self._pool.submit(self.milvus.search_text, "asr_text", asr_terms, limit=top_k * 2, video_id=video_id)
            futures["asr_sem"] = self._pool.submit(self._fetch_semantic_units, "asr", asr_terms, top_k, video_id)
        done = {name: f.result() for name, f in futures.items()}  # re-raises branch errors

        if "visual" in done:
            raw_visual, t_embed, t_vec = done["visual"]
            visual_hits = normalize_scores(raw_visual, "score")
            # MetaCLIP cosines sit around 0.2-0.35 while an exact keyword hit scores 1.0; rescale so the
            # best visual match of this search is 1.0, otherwise the Text box (weight 100) is drowned
            # out by OCR/ASR keyword hits (weight 50).
            best = max((h["norm_score"] for h in visual_hits), default=0.0)
            for hit in visual_hits:
                kid = hit["keyframe_id"]
                results_by_keyframe[kid] = {
                    **hit,
                    "visual_similarity": round(hit["norm_score"], 4),
                    "visual_score": round(hit["norm_score"] / best, 4) if best > 0 else 0.0,
                    "ocr_score": 0.0,
                    "asr_score": 0.0,
                    "match_type": "semantic",
                }

        if run_ocr:
            for hit in done["ocr_kw"] or []:
                kid = hit["keyframe_id"]
                hit["score"] = 1.0  # Exact match score
                if kid in results_by_keyframe:
                    results_by_keyframe[kid]["ocr_score"] = 1.0
                    results_by_keyframe[kid]["match_type"] = "hybrid"
                else:
                    results_by_keyframe[kid] = {
                        **hit,
                        "visual_score": 0.0,
                        "ocr_score": 1.0,
                        "asr_score": 0.0,
                        "match_type": "ocr",
                    }
            self._apply_semantic_units(results_by_keyframe, "ocr", done["ocr_sem"])

        if run_asr:
            for hit in done["asr_kw"] or []:
                kid = hit["keyframe_id"]
                if kid in results_by_keyframe:
                    results_by_keyframe[kid]["asr_score"] = 1.0
                    results_by_keyframe[kid]["match_type"] = "hybrid"
                else:
                    results_by_keyframe[kid] = {
                        **hit,
                        "visual_score": 0.0,
                        "ocr_score": 0.0,
                        "asr_score": 1.0,
                        "match_type": "asr",
                    }
            self._attach_phrase_times(
                [item for item in results_by_keyframe.values() if item.get("asr_score", 0) > 0],
                asr_terms,
            )
            self._apply_semantic_units(results_by_keyframe, "asr", done["asr_sem"])
        # Wall time of all branches minus the visual part = time spent waiting only for text search.
        t_text = max(0.0, (time.perf_counter() - t0_text) * 1000.0 - t_embed - t_vec)

        # 4. Multimodal Fusion (Harmonic for Visual + OCR, linear combination for ASR)
        t0_fuse = time.perf_counter()
        final_list = []
        eps = 1e-6
        for kid, item in results_by_keyframe.items():
            v_score = item["visual_score"]
            o_score = item["ocr_score"]
            a_score = item["asr_score"]

            if v_score > 0 and o_score > 0:
                denom = (metaclip_weight / (v_score + eps)) + (ocr_weight / (o_score + eps))
                vo_score = (metaclip_weight + ocr_weight) / max(eps, denom)
            elif v_score > 0:
                vo_score = v_score * metaclip_weight
            elif o_score > 0:
                vo_score = o_score * ocr_weight
            else:
                vo_score = 0.0

            total_score = vo_score + asr_weight * a_score
            item["final_score"] = round(total_score, 4)
            item["score"] = item["final_score"]
            item["timestamp_formatted"] = format_timestamp(item.get("timestamp_ms", 0))
            final_list.append(item)

        # Sort descending by final score
        final_list.sort(key=lambda x: x["final_score"], reverse=True)
        t_fuse = (time.perf_counter() - t0_fuse) * 1000.0
        t_total = (time.perf_counter() - t0_total) * 1000.0

        timings = {
            "text_embedding_ms": round(t_embed, 2),
            "milvus_search_ms": round(t_vec, 2),
            "text_search_ms": round(t_text, 2),
            "fusion_ranking_ms": round(t_fuse, 2),
            "total_ms": round(t_total, 2),
        }

        if return_timings:
            return final_list[:top_k], timings
        return final_list[:top_k]
