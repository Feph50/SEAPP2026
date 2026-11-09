#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
SEAPP 2026 — HLS Stream Remuxing & Batch Slicing Tool
==============================================================================
Mục đích:
    Cắt video MP4 thành các phân đoạn HLS (.m3u8 + .ts) chuẩn 3 giây để
    phát mượt mà, không giật lag, không drop frame và hỗ trợ micro-buffering.
    Sử dụng FFmpeg Stream Copy (-c copy) không encode lại, giữ 100% chất lượng gốc
    với tốc độ cực nhanh (~0.8s - 1s cho video 15 phút).

Cách dùng:
    # 1. Cắt thử 1 video cụ thể:
    python scripts/convert_hls.py -v L21_V005

    # 2. Cắt hàng loạt tất cả video trong storage/videos/:
    python scripts/convert_hls.py --all

    # 3. Cắt hàng loạt đa luồng (ví dụ 6 workers) và ghi đè video cũ:
    python scripts/convert_hls.py --all -w 6 --force

    # 4. Chỉ định thư mục input và output tùy chỉnh:
    python scripts/convert_hls.py -i D:/my_videos -o D:/my_hls --all
==============================================================================
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# Đảm bảo in tiếng Việt mượt mà trên Windows console (cp1252 / cp936)
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from backend.config import CONFIG
    DEFAULT_INPUT_DIR = CONFIG.videos_dir
    DEFAULT_OUTPUT_DIR = CONFIG.hls_dir
except Exception:
    DEFAULT_INPUT_DIR = PROJECT_ROOT / "storage" / "videos"
    DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "storage" / "hls"

try:
    from tqdm import tqdm
except ImportError:
    tqdm = None


def check_ffmpeg() -> bool:
    """Kiểm tra FFmpeg đã được cài đặt và có trong PATH chưa."""
    try:
        res = subprocess.run(["ffmpeg", "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return res.returncode == 0
    except FileNotFoundError:
        return False


def remux_video_to_hls(
    mp4_path: Path,
    output_base_dir: Path,
    segment_time: int = 3,
    force: bool = False,
) -> tuple[bool, str]:
    """
    Cắt 1 video MP4 thành định dạng HLS (.m3u8 và seg_%04d.ts).
    Trả về (thành_công: bool, thông_điệp: str).
    """
    video_id = mp4_path.stem
    out_dir = output_base_dir / video_id
    playlist_path = out_dir / "playlist.m3u8"

    # Nếu đã tồn tại và không ép ghi đè -> Bỏ qua
    if playlist_path.is_file() and not force:
        # Kiểm tra xem có ít nhất 1 file .ts không
        ts_count = len(list(out_dir.glob("*.ts")))
        if ts_count > 0:
            return True, f"[BỎ QUA] {video_id} đã có {ts_count} phân đoạn HLS."

    out_dir.mkdir(parents=True, exist_ok=True)
    temp_playlist = out_dir / "playlist_temp.m3u8"
    segment_pattern = str(out_dir / "seg_%04d.ts")

    cmd = [
        "ffmpeg", "-y",
        "-i", str(mp4_path),
        "-c", "copy",
        "-f", "hls",
        "-hls_time", str(segment_time),
        "-hls_list_size", "0",
        "-hls_segment_filename", segment_pattern,
        str(temp_playlist),
    ]

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if proc.returncode != 0:
            shutil.rmtree(out_dir, ignore_errors=True)
            return False, f"[LỖI FFmpeg] {video_id}: {proc.stderr[-300:] if proc.stderr else 'Unknown error'}"

        if temp_playlist.is_file():
            if playlist_path.is_file():
                playlist_path.unlink()
            temp_playlist.replace(playlist_path)

        elapsed = time.perf_counter() - t0
        ts_count = len(list(out_dir.glob("*.ts")))
        return True, f"[THÀNH CÔNG] {video_id} -> {ts_count} segments ({elapsed:.2f}s)"

    except Exception as e:
        shutil.rmtree(out_dir, ignore_errors=True)
        return False, f"[NGOẠI LỆ] {video_id}: {e}"


def main():
    parser = argparse.ArgumentParser(
        description="SEAPP 2026 — Công cụ cắt video sang định dạng HLS (.m3u8 + .ts)"
    )
    parser.add_argument(
        "-v", "--video",
        type=str,
        help="ID video hoặc tên tệp MP4 cần cắt (ví dụ: L21_V005 hoặc L21_V005.mp4)",
    )
    parser.add_argument(
        "-a", "--all",
        action="store_true",
        help="Cắt toàn bộ video có trong thư mục đầu vào",
    )
    parser.add_argument(
        "-i", "--input-dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help=f"Thư mục chứa video MP4 gốc (mặc định: {DEFAULT_INPUT_DIR})",
    )
    parser.add_argument(
        "-o", "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Thư mục lưu trữ các phân đoạn HLS (mặc định: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "-t", "--segment-time",
        type=int,
        default=3,
        help="Độ dài mỗi phân đoạn HLS tính theo giây (mặc định: 3 giây)",
    )
    parser.add_argument(
        "-w", "--workers",
        type=int,
        default=min(4, os.cpu_count() or 1),
        help="Số luồng xử lý song song khi cắt hàng loạt (mặc định: min(4, CPU cores))",
    )
    parser.add_argument(
        "-f", "--force",
        action="store_true",
        help="Ép tạo lại và ghi đè các phân đoạn HLS đã tồn tại",
    )

    args = parser.parse_args()

    # Kiểm tra FFmpeg
    if not check_ffmpeg():
        print("[LỖI] Không tìm thấy FFmpeg trong hệ thống! Vui lòng cài đặt FFmpeg hoặc thêm vào PATH.", file=sys.stderr)
        sys.exit(1)

    input_dir = args.input_dir.resolve()
    output_dir = args.output_dir.resolve()

    if not input_dir.is_dir():
        print(f"[LỖI] Thư mục đầu vào không tồn tại: {input_dir}", file=sys.stderr)
        sys.exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 64)
    print("      SEAPP 2026 — HLS VIDEO STREAM SLICER")
    print("=" * 64)
    print(f"  • Thư mục MP4 nguồn : {input_dir}")
    print(f"  • Thư mục HLS đích  : {output_dir}")
    print(f"  • Độ dài phân đoạn  : {args.segment_time} giây")
    print(f"  • Số luồng worker   : {args.workers}")
    print(f"  • Ghi đè file cũ    : {'CÓ' if args.force else 'KHÔNG (tự động bỏ qua)'}")
    print("=" * 64)

    # Trường hợp 1: Cắt 1 video đơn lẻ
    if args.video:
        vid = args.video.strip()
        if vid.endswith(".mp4"):
            vid = vid[:-4]
        target_file = input_dir / f"{vid}.mp4"
        if not target_file.is_file():
            print(f"[LỖI] Không tìm thấy tệp video: {target_file}", file=sys.stderr)
            sys.exit(1)

        print(f"\n[*] Đang xử lý video: {vid} ...")
        success, msg = remux_video_to_hls(
            target_file,
            output_dir,
            segment_time=args.segment_time,
            force=args.force,
        )
        print(f"  -> {msg}")
        return

    # Trường hợp 2: Cắt toàn bộ video
    if args.all:
        video_files = sorted(list(input_dir.glob("*.mp4")))
        # Loại bỏ các file tạm hoặc file ẩn
        video_files = [p for p in video_files if not p.name.startswith((".", "_")) and not p.stem.endswith("_temp_raw")]

        if not video_files:
            print(f"[CẢNH BÁO] Không tìm thấy video MP4 nào trong thư mục {input_dir}")
            return

        print(f"\n[*] Tìm thấy {len(video_files)} video. Bắt đầu tiến trình cắt HLS song song...")
        t_start = time.perf_counter()
        success_count = 0
        skip_count = 0
        fail_count = 0

        if tqdm:
            pbar = tqdm(total=len(video_files), desc="Remuxing HLS", unit="vid")
        else:
            pbar = None

        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            future_to_video = {
                executor.submit(
                    remux_video_to_hls,
                    v_path,
                    output_dir,
                    args.segment_time,
                    args.force,
                ): v_path
                for v_path in video_files
            }

            for future in as_completed(future_to_video):
                v_path = future_to_video[future]
                try:
                    success, msg = future.result()
                    if success:
                        if "BỎ QUA" in msg:
                            skip_count += 1
                        else:
                            success_count += 1
                    else:
                        fail_count += 1
                        print(f"\n{msg}", file=sys.stderr)
                except Exception as exc:
                    fail_count += 1
                    print(f"\n[LỖI] {v_path.stem}: {exc}", file=sys.stderr)

                if pbar:
                    pbar.update(1)
                else:
                    done = success_count + skip_count + fail_count
                    print(f"  [Tiến độ: {done}/{len(video_files)}] {v_path.stem}")

        if pbar:
            pbar.close()

        total_time = time.perf_counter() - t_start
        print("\n" + "=" * 64)
        print("                 KẾT QUẢ HOÀN TẤT")
        print("=" * 64)
        print(f"  • Tổng video đã quét : {len(video_files)}")
        print(f"  • Cắt mới thành công : {success_count}")
        print(f"  • Đã có sẵn (bỏ qua) : {skip_count}")
        print(f"  • Thất bại           : {fail_count}")
        print(f"  • Tổng thời gian     : {total_time:.2f} giây ({total_time / max(1, len(video_files)):.3f}s / video)")
        print(f"  • Thư mục kết quả    : {output_dir}")
        print("=" * 64)
        return

    # Nếu không truyền -v hay --all -> In hướng dẫn
    parser.print_help()


if __name__ == "__main__":
    main()
