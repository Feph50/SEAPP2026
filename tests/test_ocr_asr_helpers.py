"""
Unit tests for OCR & ASR text preprocessing, accent folding and timestamp parsing.
"""

from __future__ import annotations

import pytest
from backend.ocr_engine import fold_ocr_text, normalize_ocr_text
from backend.asr_engine import fold_asr_text, normalize_asr_text, ChunkFormerASR


def test_fold_ocr_text_vietnamese():
    """Verify that Vietnamese diacritics are stripped accurately for text search."""
    text = "Hệ thống Truy vấn Video Đa phương thức SEAPP 2026"
    folded = fold_ocr_text(text)
    assert "he thong truy van video da phuong thuc seapp 2026" == folded


def test_fold_asr_text_vietnamese():
    """Verify accent folding consistency across ASR speech transcripts."""
    text = "Trường Đại học Công nghệ Thông tin"
    folded = fold_asr_text(text)
    assert "truong dai hoc cong nghe thong tin" == folded


def test_normalize_ocr_text_unicode_nfc():
    """Verify NFC normalization and whitespace collapse."""
    text = "  Việt    Nam   Vô   Địch  "
    normalized = normalize_ocr_text(text)
    assert normalized == "việt nam vô địch"


def test_chunkformer_parse_time_str():
    """Verify time string parsing across multiple ASR timestamp formats."""
    # HH:MM:SS:mmm
    assert ChunkFormerASR._parse_time_str("[00:01:23:456]") == 83456
    # HH:MM:SS.mmm
    assert ChunkFormerASR._parse_time_str("00:01:23.456") == 83456
    # MM:SS.mmm
    assert ChunkFormerASR._parse_time_str("01:23.456") == 83456
    # Edge case: zero or invalid
    assert ChunkFormerASR._parse_time_str("invalid") == 0
