"""
Downloads every model SEAPP needs into models/huggingface (inside the project), or checks that they are there.

    python scripts/download_models.py           # download what is missing (~3.7 GB), skip what exists
    python scripts/download_models.py --check   # offline check only; exit code 1 if something is missing

Run this once on a new machine (setup.ps1 does it). Afterwards the app runs fully offline.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import CONFIG  # noqa: E402  (sets HF_HOME to models/huggingface before huggingface_hub loads)
from backend.keyframe_extractor import KeyframeExtractor  # noqa: E402

import huggingface_hub  # noqa: E402
from huggingface_hub import hf_hub_download, snapshot_download  # noqa: E402

REPOS = [
    ("MetaCLIP-2 (visual search)", CONFIG.metaclip_model_id),
    ("PP-OCRv6 detector", CONFIG.ocr_det_model_id),
    ("PP-OCRv6 recognizer", CONFIG.ocr_rec_model_id),
    ("ChunkFormer Vietnamese ASR", CONFIG.asr_vi_model_id),
    ("ChunkFormer English ASR", CONFIG.asr_en_model_id),
    ("multilingual-e5 (meaning-based search)", CONFIG.text_model_id),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="Only check that the models are in the local cache")
    args = parser.parse_args()

    print(f"Model folder: {huggingface_hub.constants.HF_HUB_CACHE}")
    missing = []
    items = [(label, repo, None) for label, repo in REPOS]
    items.append(("OmniShotCut (shot detection)", KeyframeExtractor.HF_REPO, KeyframeExtractor.HF_FILENAME))
    for label, repo, filename in items:
        try:
            if filename:
                path = hf_hub_download(repo, filename, local_files_only=args.check)
            else:
                path = snapshot_download(repo, local_files_only=args.check)
            print(f"  OK       {label:42s} {repo}")
            del path
        except Exception as exc:
            missing.append(repo)
            print(f"  MISSING  {label:42s} {repo}  ({type(exc).__name__})")
    if missing:
        print(f"\n{len(missing)} model(s) missing." + ("" if not args.check else " Run without --check to download."))
        return 1
    print("\nAll models are available locally.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
