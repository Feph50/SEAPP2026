from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional
import numpy as np

from .config import CONFIG, AppConfig
from .security import escape_milvus_str
from .text_norm import NORMALIZED_SEPARATOR, fold_text

logger = logging.getLogger("MilvusManager")


class MilvusManager:
    """Manages the connection, collection schema, indexing, and hybrid querying for Milvus."""

    def __init__(self, config: AppConfig = CONFIG):
        self.config = config
        self.collection_name = config.milvus_collection
        self.embedding_dim = config.embedding_dim
        self.alias = "default"
        self._collection = None
        self.connect()

    def is_connected(self) -> bool:
        from pymilvus import connections
        try:
            return connections.has_connection(self.alias)
        except Exception:
            return False

    def ensure_connected(self) -> bool:
        if not self.is_connected():
            return self.connect()
        return True

    def connect(self) -> bool:
        """Establishes connection to Milvus standalone instance."""
        from pymilvus import connections

        try:
            logger.info("Connecting to Milvus at %s:%d ...", self.config.milvus_host, self.config.milvus_port)
            connections.connect(
                alias=self.alias,
                host=self.config.milvus_host,
                port=str(self.config.milvus_port),
                timeout=15,
            )
            logger.info("Connected to Milvus successfully.")
            return True
        except Exception as exc:
            logger.error("Failed to connect to Milvus: %s", exc)
            return False

    def ensure_collection(self):
        """Ensures the collection exists with the standard video moments schema."""
        self.ensure_connected()
        from pymilvus import (
            Collection,
            CollectionSchema,
            DataType,
            FieldSchema,
            utility,
        )

        if not utility.has_collection(self.collection_name, using=self.alias):
            logger.info("Creating Milvus collection: %s", self.collection_name)
            fields = [
                FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
                FieldSchema(name="video_id", dtype=DataType.VARCHAR, max_length=128),
                FieldSchema(name="keyframe_id", dtype=DataType.VARCHAR, max_length=128),
                FieldSchema(name="timestamp_ms", dtype=DataType.INT64),
                FieldSchema(name="frame_idx", dtype=DataType.INT64),
                FieldSchema(name="image_path", dtype=DataType.VARCHAR, max_length=512),
                FieldSchema(name="visual_vector", dtype=DataType.FLOAT_VECTOR, dim=self.embedding_dim),
                FieldSchema(name="ocr_text", dtype=DataType.VARCHAR, max_length=8192),
                FieldSchema(name="asr_text", dtype=DataType.VARCHAR, max_length=8192),
            ]
            schema = CollectionSchema(
                fields=fields,
                description="SEAPP 2026 Multimodal Video Moments (MetaCLIP-2, OCR, ASR)",
                enable_dynamic_field=True,
            )
            self._collection = Collection(
                name=self.collection_name,
                schema=schema,
                using=self.alias,
                consistency_level="Strong",
            )
            # Create HNSW index for vector search
            index_params = {
                "metric_type": self.config.milvus_metric_type,
                "index_type": "HNSW",
                "params": {"M": 16, "efConstruction": 200},
            }
            logger.info("Building HNSW index on visual_vector ...")
            self._collection.create_index(field_name="visual_vector", index_params=index_params)

            # Create scalar indexes for fast filtering
            self._collection.create_index(field_name="video_id", index_name="idx_video_id")
            self._collection.create_index(field_name="timestamp_ms", index_name="idx_timestamp_ms")
        else:
            self._collection = Collection(name=self.collection_name, using=self.alias)

        self._collection.load()
        logger.info("Milvus collection %s loaded with %d entities.", self.collection_name, self._collection.num_entities)
        return self._collection

    @property
    def collection(self):
        self.ensure_connected()
        if self._collection is None:
            self.ensure_collection()
        return self._collection

    def insert_batch(self, entities: List[Dict[str, Any]]) -> int:
        """Inserts a batch of video frame entities into Milvus."""
        if not entities:
            return 0

        # Milvus row-based format in pymilvus
        mr = self.collection.insert(entities)
        return len(mr.primary_keys)

    def insert_entities(self, entities: List[Dict[str, Any]]) -> List[int]:
        """Inserts rows and returns their auto-generated primary keys."""
        if not entities:
            return []
        mr = self.collection.insert(entities)
        return [int(pk) for pk in mr.primary_keys]

    def delete_ids(self, ids: List[int], chunk_size: int = 1000) -> None:
        """Deletes rows by primary key (used to replace visual-only rows after OCR/ASR)."""
        clean = [int(i) for i in ids]
        for start in range(0, len(clean), chunk_size):
            chunk = clean[start:start + chunk_size]
            self.collection.delete(f"id in [{', '.join(str(i) for i in chunk)}]")

    def search_vector(
        self,
        query_vector: np.ndarray,
        top_k: int = 100,
        video_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Dense visual vector search using MetaCLIP-2 query vector."""
        if query_vector.ndim == 1:
            query_vector = np.expand_dims(query_vector, axis=0)

        expr = f'video_id == "{escape_milvus_str(video_id)}"' if video_id else None
        ef_val = max(int(top_k), 64)
        search_params = {
            "metric_type": self.config.milvus_metric_type,
            "params": {"ef": ef_val},
        }
        output_fields = [
            "id",
            "video_id",
            "keyframe_id",
            "timestamp_ms",
            "frame_idx",
            "image_path",
            "ocr_text",
            "asr_text",
        ]

        results = self.collection.search(
            data=query_vector.tolist(),
            anns_field="visual_vector",
            param=search_params,
            limit=top_k,
            expr=expr,
            output_fields=output_fields,
        )

        hits = []
        if results and len(results) > 0:
            for hit in results[0]:
                entity = {k: hit.entity.get(k) for k in output_fields}
                for text_key in ("ocr_text", "asr_text"):
                    if isinstance(entity.get(text_key), str):
                        entity[text_key] = entity[text_key].split(NORMALIZED_SEPARATOR)[0]
                entity["score"] = float(hit.score)
                entity["distance"] = float(hit.distance)
                hits.append(entity)
        return hits

    def search_text(
        self,
        field_name: str,
        keyword: str,
        limit: int = 100,
        video_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Scalar text search on ocr_text or asr_text using case-insensitive LIKE queries."""
        if field_name not in ("keyframe_id", "ocr_text", "asr_text"):
            raise ValueError(f"Unsupported text search field: {field_name}")

        kw_raw = (keyword or "").strip()
        if not kw_raw:
            return []

        if field_name == "keyframe_id":
            expr = f'{field_name} == "{escape_milvus_str(kw_raw)}"'
        else:
            # Case variants for the raw text, plus the accent-folded form that matches the
            # "---NORMALIZED---" section written at ingestion/seed time (e.g. "ha noi" -> "Hà Nội").
            variants = [kw_raw]
            for v in [kw_raw.lower(), kw_raw.upper(), kw_raw.title(), fold_text(kw_raw)]:
                if v and v not in variants:
                    variants.append(v)
            or_clauses = [f'{field_name} like "%{escape_milvus_str(v)}%"' for v in variants]
            expr = " or ".join(or_clauses)
            if len(or_clauses) > 1:
                expr = f"({expr})"

        if video_id:
            expr = f'video_id == "{escape_milvus_str(video_id)}" and ({expr})'

        output_fields = [
            "id",
            "video_id",
            "keyframe_id",
            "timestamp_ms",
            "frame_idx",
            "image_path",
            "ocr_text",
            "asr_text",
        ]

        results = self.collection.query(
            expr=expr,
            output_fields=output_fields,
            limit=limit,
        )

        # Clean any normalized metadata separator before returning
        for hit in results:
            if "ocr_text" in hit and isinstance(hit["ocr_text"], str):
                hit["ocr_text"] = hit["ocr_text"].split("\n---NORMALIZED---\n")[0]
            if "asr_text" in hit and isinstance(hit["asr_text"], str):
                hit["asr_text"] = hit["asr_text"].split("\n---NORMALIZED---\n")[0]

        return results

    def delete_video(self, video_id: str) -> bool:
        """Deletes all entities belonging to a specific video."""
        if not video_id:
            raise ValueError("video_id is required for deletion")
        expr = f'video_id == "{escape_milvus_str(video_id)}"'
        self.collection.delete(expr)
        logger.info("Deleted video %s from Milvus.", video_id)
        return True

    def drop_collection(self) -> bool:
        """Completely drops the collection from Milvus."""
        from pymilvus import utility

        self.ensure_connected()
        self._collection = None
        if utility.has_collection(self.collection_name, using=self.alias):
            utility.drop_collection(self.collection_name, using=self.alias)
            logger.info("Dropped collection %s from Milvus.", self.collection_name)
            return True
        return False

    def clear_all(self) -> bool:
        """Deletes all entities and re-initializes an empty collection with indexes."""
        self.drop_collection()
        self.ensure_collection()
        logger.info("Recreated empty collection %s.", self.collection_name)
        return True

    def get_stats(self) -> Dict[str, Any]:
        """Returns statistics on the current collection. Queries live entities to ignore tombstones."""
        try:
            res = self.collection.query(expr="id >= 0", output_fields=["count(*)"])
            if res and isinstance(res, list) and len(res) > 0 and "count(*)" in res[0]:
                count = int(res[0]["count(*)"])
            else:
                count = self.collection.num_entities
        except Exception:
            count = self.collection.num_entities

        return {
            "collection_name": self.collection_name,
            "total_entities": count,
            "embedding_dim": self.embedding_dim,
        }

