from __future__ import annotations

import json
import logging
from pathlib import Path
import re
import subprocess
from typing import Any, Dict, List, Optional
import unicodedata
import torch

from .config import CONFIG, AppConfig

logger = logging.getLogger("ChunkFormerASR")


def fold_asr_text(value: str) -> str:
    """Removes Vietnamese accents and cleans whitespace for ASR search."""
    normalized = unicodedata.normalize("NFD", " ".join(str(value).casefold().split()))
    stripped = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    return stripped.replace("đ", "d").replace("Đ", "D")


def normalize_asr_text(value: str) -> str:
    """Normalizes text with NFC unicode."""
    return " ".join(unicodedata.normalize("NFC", str(value)).casefold().split())


class ChunkFormerASR:
    """Transcribes audio from videos into timestamped segments using ChunkFormer (VI & EN)."""

    def __init__(self, config: AppConfig = CONFIG):
        self.config = config
        self.device = config.device
        self._vi_model = None
        self._en_model = None

    def _get_model(self, lang: str):
        from chunkformer import ChunkFormerModel

        # from_pretrained loads on CPU; endless_decode follows the model's device, so move it to the GPU here.
        lang = lang.lower().strip()
        if lang in ("vi", "vie", "vietnamese"):
            if self._vi_model is None:
                logger.info("Loading ChunkFormer Vietnamese model: %s ...", self.config.asr_vi_model_id)
                self._vi_model = ChunkFormerModel.from_pretrained(self.config.asr_vi_model_id).to(self.device).eval()
            return self._vi_model
        else:
            if self._en_model is None:
                logger.info("Loading ChunkFormer English model: %s ...", self.config.asr_en_model_id)
                self._en_model = ChunkFormerModel.from_pretrained(self.config.asr_en_model_id).to(self.device).eval()
            return self._en_model

    @staticmethod
    def extract_audio(video_path: Path, output_wav_path: Path) -> bool:
        """Extracts 16kHz mono WAV audio from a video using FFmpeg."""
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "ffmpeg",
            "-y",
            "-i", str(video_path),
            "-vn",
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            str(output_wav_path),
        ]
        try:
            logger.info("Extracting audio with FFmpeg to %s ...", output_wav_path)
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            return output_wav_path.exists()
        except subprocess.CalledProcessError as exc:
            logger.error("FFmpeg audio extraction failed: %s", exc.stderr.decode("utf-8", errors="ignore"))
            return False

    @staticmethod
    def _parse_time_str(time_str: str) -> int:
        """Parses [HH:MM:SS:mmm], [HH:MM:SS.mmm], or [MM:SS.mmm] string into milliseconds."""
        cleaned = str(time_str).strip("[] ").strip()
        parts = cleaned.split(":")
        if len(parts) == 4:
            # HH:MM:SS:mmm format from ChunkFormer
            h, m, s, ms = parts
            return int(h) * 3600000 + int(m) * 60000 + int(s) * 1000 + int(ms)
        elif len(parts) == 3:
            h, m, s = parts
            return int(int(h) * 3600000 + int(m) * 60000 + float(s) * 1000)
        elif len(parts) == 2:
            m, s = parts
            return int(int(m) * 60000 + float(s) * 1000)
        else:
            try:
                return int(float(cleaned) * 1000)
            except ValueError:
                return 0

    @staticmethod
    def _split_long_segment(
        seg: Dict[str, Any],
        max_duration_ms: int = 6000,
        min_words: int = 7,
        max_words: int = 14,
    ) -> List[Dict[str, Any]]:
        """Splits a continuous multi-minute speech block into natural 2-5s sentence/clause chunks."""
        start_ms = int(seg["start_ms"])
        end_ms = int(seg["end_ms"])
        total_dur = end_ms - start_ms
        text = str(seg.get("text_raw") or "").strip()

        if total_dur <= max_duration_ms or not text:
            return [seg]

        words = text.split()
        if len(words) <= max_words:
            return [seg]

        split_markers = {
            # English
            "and", "so", "then", "but", "because", "when", "if", "actually", "instead",
            "to", "for", "finally", "however", "although", "or", "while", "that", "which",
            # Vietnamese
            "và", "nhưng", "hoặc", "nếu", "khi", "thì", "mà", "cho", "để", "bởi", "vì",
            "tuy", "tuy_nhiên", "đồng_thời", "ngoài_ra", "do_đó", "nên"
        }

        chunks: List[str] = []
        cur_words: List[str] = []

        for w in words:
            clean_w = w.lower().strip(".,?!:;")
            cur_words.append(w)
            has_punct = bool(re.search(r"[.,?!;]", w))
            is_marker = clean_w in split_markers
            if len(cur_words) >= min_words and (has_punct or (is_marker and len(cur_words) >= min_words) or len(cur_words) >= max_words):
                chunks.append(" ".join(cur_words))
                cur_words = []

        if cur_words:
            if chunks and len(cur_words) < 4:
                chunks[-1] = chunks[-1] + " " + " ".join(cur_words)
            else:
                chunks.append(" ".join(cur_words))

        if len(chunks) <= 1:
            return [seg]

        total_chars = sum(len(c) for c in chunks)
        sub_segments = []
        cur_t = start_ms

        for idx, c in enumerate(chunks):
            c = c.strip()
            if not c:
                continue
            dur = int(total_dur * (len(c) / total_chars)) if total_chars > 0 else (total_dur // len(chunks))
            dur = max(dur, 1000)
            e_ms = min(end_ms, cur_t + dur) if idx < len(chunks) - 1 else end_ms
            if e_ms <= cur_t:
                e_ms = cur_t + 1000

            sub_segments.append({
                "segment_id": 0,
                "start_ms": cur_t,
                "end_ms": e_ms,
                "text_raw": c,
                "text_normalized": normalize_asr_text(c),
                "text_folded": fold_asr_text(c),
            })
            cur_t = e_ms

        return sub_segments

    def transcribe(self, audio_path: Path, lang: str = "vi") -> List[Dict[str, Any]]:
        """Transcribes audio and returns a list of segments with exact millisecond timestamps."""
        model = self._get_model(lang)
        logger.info("Transcribing %s with ChunkFormer (%s) ...", audio_path, lang)

        raw_output = model.endless_decode(
            audio_path=str(audio_path),
            chunk_size=64,
            left_context_size=128,
            right_context_size=128,
            total_batch_duration=14400,
            return_timestamps=True,
        )

        segments: List[Dict[str, Any]] = []
        pattern = re.compile(r"\[(?P<start>[\d:.]+)\]\s*-\s*\[(?P<end>[\d:.]+)\]:\s*(?P<text>.*)")

        items = raw_output if isinstance(raw_output, list) else [raw_output]

        segment_id = 0
        for item in items:
            text = ""
            start_ms = 0
            end_ms = 0

            if isinstance(item, dict):
                # Standard ChunkFormer output: {'decode': '...', 'start': '00:00:00:000', 'end': '...'}
                text = str(item.get("decode") or item.get("text") or "").strip()
                start_ms = self._parse_time_str(str(item.get("start", "0")))
                end_ms = self._parse_time_str(str(item.get("end", "0")))
            elif isinstance(item, str):
                line = item.strip()
                if not line:
                    continue
                match = pattern.match(line)
                if match:
                    start_ms = self._parse_time_str(match.group("start"))
                    end_ms = self._parse_time_str(match.group("end"))
                    text = match.group("text").strip()
                else:
                    text = line
                    start_ms = segment_id * 5000
                    end_ms = (segment_id + 1) * 5000
            else:
                text = str(item).strip()

            if text:
                segments.append({
                    "segment_id": segment_id,
                    "start_ms": start_ms,
                    "end_ms": end_ms,
                    "text_raw": text,
                    "text_normalized": normalize_asr_text(text),
                    "text_folded": fold_asr_text(text),
                })
                segment_id += 1

        # Automatically split continuous multi-minute blocks into clean, natural 2-5s subtitle segments
        refined_segments: List[Dict[str, Any]] = []
        for s in segments:
            split_subs = self._split_long_segment(s)
            refined_segments.extend(split_subs)

        for idx, s in enumerate(refined_segments):
            s["segment_id"] = idx

        logger.info("Transcription completed with %d refined segments.", len(refined_segments))
        return refined_segments
