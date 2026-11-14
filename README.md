# SEAPP 2026: Multimodal Video Retrieval System
### *Real-time Video Ingestion, Scene-Text OCR, Multilingual ASR & MetaCLIP-2 Semantic Search*

Dự án phát triển cho **Cuộc thi Triển lãm Ứng dụng SEAPP 2026 (UIT)**, kế thừa nền tảng nghiên cứu từ bài báo khoa học SOICT 2026: *"Hierarchical OCR Refinement and Object-Grounded Motion Retrieval for Interactive Video Search"*.

---

## 🌟 Tính năng Cốt lõi
1. **Real-time Video Ingestion Pipeline (Upload -> tìm kiếm được ngay khi xử lý xong)**:
   - Người dùng tải lên bất kỳ video nào (`.mp4`, `.mov`, `.mkv`).
   - Tự động phân tách cảnh & trích xuất keyframe chất lượng cao bằng **OmniShotCut**.
   - Bóc tách giọng nói tiếng Việt / tiếng Anh bằng **ChunkFormer ASR** (`khanhld/chunkformer-ctc-large-vie` & `khanhld/chunkformer-large-en-libri-960h`).
   - Nhận diện văn bản trên khung hình bằng **PP-OCRv6 Safetensors** (`PaddlePaddle/PP-OCRv6_medium`).
   - Tính toán vector đặc trưng hình ảnh bằng **MetaCLIP-2** (`facebook/metaclip-2-worldwide-b16-384`).
   - Nạp dữ liệu vào **Milvus Standalone** theo thời gian thực kèm thanh tiến trình trực quan (**Live Stepper**).
2. **Truy vấn Đa phương thức (Multimodal Retrieval)**:
   - Tìm kiếm theo nội dung hình ảnh (Visual Semantic).
   - Tìm kiếm theo chữ xuất hiện trên video (Scene-text OCR).
   - Tìm kiếm theo lời nói / giọng nói (ASR Voiceover).
   - Dung hợp đa phương thức: trung bình điều hòa có trọng số giữa điểm hình ảnh và OCR, cộng thêm điểm ASR theo trọng số. Mặc định Text 100 · OCR 50 · ASR 50; chỉ các ô có nhập câu tìm mới chia điểm (dùng riêng một ô = 100%, cả ba ô = 50% / 25% / 25%). Điểm hình ảnh được quy về thang của lần tìm (khung khớp nhất = 1,0) để không bị kết quả khớp từ khóa lấn át. Ba nhánh hình / OCR / ASR chạy song song.
   - Tìm kiếm chữ (OCR/ASR) không phân biệt hoa thường và không cần gõ dấu ("ha noi" khớp "Hà Nội").
   - **Tìm theo nghĩa** cho chữ và lời nói bằng `intfloat/multilingual-e5-base`: gõ "kẻ gian lẻn vào cửa hàng" ra câu "sau khi lẻn vào bên trong tiệm…". Khớp từ khóa chính xác vẫn được xếp trên cùng.
3. **Định vị & Nhảy mốc thời gian Video (Jump-to-Second Player)**:
   - Kết quả trả về chính xác mốc phút:giây (`MM:SS`).
   - Bấm vào kết quả để mở video player tự động tua đến đúng khoảnh khắc đó.

---

## 📁 Cấu trúc Mã nguồn (Thiết kế OOP Tối giản)

```text
D:\SEAPP_2026_Website\
├── docker-compose.yml          # Milvus Standalone (etcd, minio, milvus v2.4.15)
├── setup.ps1                   # Cài đặt máy mới (venv, thư viện ghim phiên bản, model)
├── start_app.ps1               # Script khởi động Milvus & FastAPI Backend
├── stop_app.ps1                # Tắt an toàn (flush Milvus rồi dừng container)
├── backend\                    # Thư mục backend phẳng duy nhất (Chuẩn OOP)
│   ├── config.py               # Class AppConfig (Cấu hình hệ thống & đường dẫn)
│   ├── milvus_manager.py       # Class MilvusManager (Quản lý collection & HNSW search)
│   ├── embedder.py             # Class MetaClipEmbedder (Encode text & batch frames)
│   ├── ocr_engine.py           # Class PPOCREngine (PP-OCRv6 det & rec safetensors)
│   ├── asr_engine.py           # Class ChunkFormerASR (Hỗ trợ model VI & EN)
│   ├── keyframe_extractor.py   # Class KeyframeExtractor (OmniShotCut streaming)
│   ├── ingestion_pipeline.py   # Class VideoIngestionPipeline (Điều phối upload realtime)
│   ├── search_service.py       # Class SearchService (Dung hợp điểm Harmonic + ASR)
│   └── server.py               # Class AppServer (FastAPI, SSE progress, video stream)
├── frontend\                   # Kế thừa frontend Prometheus + Bổ sung UI Upload & Progress
│   ├── index.html              # Giao diện chính (giữ nguyên bảng query đa phương thức)
│   ├── seapp_extension.css     # CSS cho Upload Modal, Stepper, Milvus Status
│   └── seapp_extension.js      # JS xử lý upload, progress polling, jump-to-timestamp
├── storage\                    # Nơi lưu trữ dữ liệu cục bộ (100% bên trong SEAPP_2026_Website)
│   ├── artifacts\              # Kho dữ liệu precomputed dành riêng cho SEAPP
│   │   └── group_l\            # 37,805 vector MetaCLIP-2, records, OCR, ASR cho 50 video đại diện (L21..L30)
│   ├── videos\                 # File video người dùng tải lên
│   ├── keyframes\              # Thư mục frames (37,805 ảnh keyframe của 50 video đã trích xuất, ts_ms.npy)
│   └── audio\                  # File audio wav và transcript
└── scripts\
    └── seed_group_l.py         # Nạp kho dữ liệu 50 Video L (37,805 frame) vào Milvus
```

---

## 🧰 Cài đặt trên máy mới

Yêu cầu: Windows, Python 3.10, FFmpeg, Docker Desktop, GPU NVIDIA (khuyến nghị, ≥ 4 GB VRAM).

```powershell
.\setup.ps1                 # tạo .venv, cài thư viện đúng phiên bản (requirements.lock.txt), tải model (~3,7 GB)
.\setup.ps1 -SkipModels     # nếu đã chép sẵn thư mục models\ từ máy khác
.\setup.ps1 -CpuOnly        # máy không có GPU NVIDIA (chậm hơn nhiều)
```

- Mọi thư viện được ghim phiên bản chính xác (`requirements.txt` cho thư viện chính, `requirements.lock.txt` cho cả thư viện gián tiếp). Không dùng `pip install` tự do để tránh lệch phiên bản.
- Trọng số model nằm trong `models\huggingface` (nằm trong thư mục dự án, không ghi vào ổ C). Đặt biến môi trường `HF_HOME` để dùng thư mục khác. Kiểm tra: `python scripts/download_models.py --check`.
- `.\start_app.ps1` tự dùng `.venv`; tắt an toàn bằng `.\stop_app.ps1` (ghi dữ liệu Milvus xuống đĩa rồi dừng container). **Luôn tắt bằng `stop_app.ps1` trước khi rút USB hoặc tắt máy.**
- Upload video trực tiếp chỉ cho phép từ chính máy chạy server. Thiết bị khác trong mạng gửi video bằng mã QR (có giới hạn thời gian, số lượt, dung lượng). Đặt `SEAPP_ALLOW_REMOTE_UPLOAD=1` nếu cố ý mở upload cho cả mạng.
- Milvus có `restart: unless-stopped`: Docker Desktop mở lên là Milvus tự chạy lại.

## 🚀 Hướng dẫn Chạy Hệ thống

### 1. Khởi động Cơ sở dữ liệu Milvus
Mở PowerShell và chạy:
```powershell
docker compose up -d
```
Kiểm tra trạng thái Milvus:
```powershell
docker compose ps
```

### 2. Nạp dữ liệu Video L có sẵn vào Milvus (Chỉ cần chạy 1 lần)
> Script seed không tự xóa dữ liệu cũ. Nếu collection đã có dữ liệu, reset trước (từ chính máy chạy server):
> `Invoke-RestMethod -Method Post http://localhost:9090/api/admin/reset_database`, rồi mới seed lại.

Để nạp thử 1,000 frames (kiểm thử nhanh trong 5 giây):
```powershell
python scripts\seed_group_l.py --limit 1000
```
Để nạp toàn bộ 37,805 frames của Group L (50 video):
```powershell
python scripts\seed_group_l.py
```

Sau đó nạp chỉ mục tìm theo nghĩa cho chữ và lời nói (khoảng 1–2 phút, chạy lại được nhiều lần):
```powershell
python scripts\index_text_units.py
```
Video upload mới được tự động nạp chỉ mục này, không cần chạy lại script.

### 3. Khởi chạy Ứng dụng Web
Chạy file script khởi động (bật Milvus, chờ Milvus sẵn sàng, chạy backend, tự mở trình duyệt khi model đã nạp xong):
```powershell
.\start_app.ps1           # mở trình duyệt thường
.\start_app.ps1 -Kiosk    # mở Edge toàn màn hình cho gian triển lãm
```
Trang kiểm tra trước khi demo: **`http://localhost:9090/status.html`** (Milvus, GPU, FFmpeg, ổ đĩa).
Hoặc chạy trực tiếp server:
```powershell
python -m backend.server
```
Mở trình duyệt truy cập: **`http://localhost:9090`**

---

## 💡 Kịch bản Demo tại Triển lãm SEAPP 2026
1. **Tìm kiếm trên kho video có sẵn (Group L)**:
   - Thử các câu truy vấn phức tạp bằng tiếng Việt (Visual, OCR, ASR).
   - Bấm vào thẻ kết quả để trình phát video tua đến đúng giây đó.
2. **Demo Upload Video mới thời gian thực**:
   - Bấm nút **"Upload Video"** ở góc trên thanh Topbar.
   - Kéo thả 1 video mới bất kỳ (bản tin, bài giảng, clip ngắn).
   - Chọn ngôn ngữ giọng nói: Tiếng Việt hoặc Tiếng Anh.
   - Bấm **"Bắt đầu Xử lý"** $\rightarrow$ Thanh **Live Stepper** chạy từng bước từ 0% đến 100% (cắt frame, ASR, OCR, MetaCLIP, lưu vào Milvus).
   - Ngay sau khi hoàn tất, gõ từ khóa vừa xuất hiện trong video đó để tìm kiếm ngay lập tức!

---

## 🎛️ Chế độ hiển thị
- **Chế độ demo (mặc định):** ẩn các công cụ dành cho thi đấu (Note đồng bộ đội, Log), hiện hàng nút **"Thử ngay"** với câu hỏi mẫu cho khách tham quan.
- **Chế độ đầy đủ:** mở `http://localhost:9090/?full=1` (trình duyệt sẽ nhớ). Quay lại chế độ demo bằng `?full=0`.

## 🔒 Bảo mật & cấu hình
| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `SEAPP_ALLOW_REMOTE_ADMIN` | (tắt) | Đặt `1` để cho phép xóa video / reset database từ máy khác trong mạng LAN. Mặc định chỉ máy chạy server được làm. |
| `SEAPP_ALLOW_REMOTE_UPLOAD` | (tắt) | Đặt `1` để cho phép upload video trực tiếp từ thiết bị khác trong mạng (mặc định chỉ máy chạy server; điện thoại dùng mã QR). |
| `HF_HOME` | `models\huggingface` | Thư mục chứa trọng số model. |
| `SEAPP_CORS_ORIGINS` | (rỗng) | Danh sách origin được gọi API từ trang khác, phân tách bằng dấu phẩy. Giao diện chạy cùng địa chỉ server nên không cần đặt. |
| `SEAPP_MAX_UPLOAD_MB` | `2048` | Dung lượng tối đa của một video tải lên. |
| `SEAPP_SEMANTIC_TEXT` | `1` | `0` để tắt tìm theo nghĩa cho OCR/ASR (không nạp model văn bản, tiết kiệm ~540 MB VRAM). |
| `SEAPP_TEXT_MODEL` / `SEAPP_TEXT_DIM` | `intfloat/multilingual-e5-base` / `768` | Model văn bản và số chiều vector. Đổi model thì phải xóa collection `seapp_text_units` và chạy lại script nạp. |
| `SEAPP_TEXT_MIN_SIM` | `0.82` | Ngưỡng độ giống tối thiểu (cosine) để coi là liên quan. |
| `SEAPP_ASR_PARALLEL` | `auto` | Chạy ASR song song với OCR. `auto`: chỉ bật khi GPU có từ 8 GB VRAM (hoặc chạy CPU); `1` bật, `0` tắt. |
| `SEAPP_OCR_REUSE_SIMILARITY` | `0.97` | Keyframe giống khung đã OCR trước đó từ ngưỡng này (cosine MetaCLIP) sẽ dùng lại chữ, không OCR lại. `1.0` để tắt. |
| `SEAPP_PUBLIC_URL` | (tự dò IP LAN) | Địa chỉ điện thoại dùng để mở link trong mã QR, ví dụ `http://192.168.1.5:9090`. Đặt khi máy có nhiều card mạng và IP tự dò bị sai. |
| `SEAPP_MAX_CLIP_SECONDS` | `180` | Độ dài tối đa của một đoạn clip cắt ra. |
| `SEAPP_PHONE_UPLOAD_MB` / `SEAPP_PHONE_UPLOAD_MAX` / `SEAPP_PHONE_UPLOAD_TTL_MIN` | `500` / `3` / `30` | Giới hạn của mỗi mã QR upload: dung lượng mỗi video, số video, số phút hiệu lực. |

- `video_id` chỉ gồm chữ, số, `_`, `-`, `.`; tên file tải lên được làm sạch tự động. Upload trùng tên sẽ tự thêm hậu tố `_2`, `_3`... thay vì ghi đè.
- Mỗi lần chỉ xử lý một video; video tải lên sau sẽ chờ trong hàng đợi.

## 📱 Cắt clip & quét QR

- **Cắt clip:** trong trình phát video, bấm **Cắt clip**, chọn điểm đầu/cuối (mặc định 30 giây quanh thời điểm đang xem, nút *Lấy hiện tại* để đặt nhanh). **Tải về máy** tải file MP4; **Gửi sang điện thoại** hiện mã QR để quét và tải đoạn clip về điện thoại. Clip được mã hóa lại (H.264/AAC) nên bắt đầu đúng giây đã chọn; đoạn 30 giây 720p cắt mất khoảng 4 giây. Link clip là mã ngẫu nhiên, tự xóa sau 1 giờ.
- **Upload từ điện thoại:** trong *Quản lý Video → Tải lên*, bấm **Tải lên từ điện thoại (quét QR)**. Khách quét mã, chọn hoặc quay video rồi gửi; tiến trình hiện trên cả điện thoại và máy trình diễn. Chỉ máy chạy server mới tạo được mã QR; mỗi mã mặc định có hiệu lực 30 phút, tối đa 3 video, 500 MB mỗi video, và có thể tắt ngay bằng nút **Tắt mã QR**.
- Điện thoại phải **dùng chung mạng Wi-Fi** với máy trình diễn. Nếu điện thoại không mở được link, kiểm tra Windows Firewall đã cho phép Python nhận kết nối ở cổng 9090 (mạng Private).

## 🧪 Kiểm thử
```powershell
python -m pytest -q
python scripts\seapp_doctor.py
```

## 🎓 Dùng cho video bài giảng
- **Lời giảng gắn theo slide:** khi nạp video, mỗi câu nói được gắn với slide đang hiện trên màn hình trong suốt thời gian slide đó tồn tại (không chỉ ±1 giây quanh keyframe), nên tìm theo lời giảng vẫn ra đúng slide dù thầy nói giữa chừng.
- **Nhảy đúng giây câu nói:** kết quả tìm theo ASR mở video tại đúng câu chứa cụm từ (tìm không dấu vẫn được), thay vì đầu slide.
- **Mục lục tự động:** trong trình phát, tab **Mục lục** chia video thành các chương theo lúc chữ trên màn hình đổi (slide mới); tên chương lấy từ dòng tiêu đề slide, nếu không có chữ thì lấy câu nói đầu chương (in nghiêng). API: `GET /api/videos/{video_id}/chapters`.
- **Đổi bộ demo:** câu hỏi mẫu và dòng phụ đề lấy từ `frontend/demo_config.json`. Mẫu cho bài giảng: `frontend/demo_config.lecture.example.json` (sửa câu hỏi cho khớp video thật rồi đổi tên thành `demo_config.json`).

> Video đã nạp trước thay đổi này cần nạp lại để có cách gắn lời giảng theo slide.

## ⚡ Nạp video theo lớp
Video tải lên **tìm được bằng hình ảnh ngay sau bước MetaCLIP**, không phải chờ hết pipeline:
1. Cắt cảnh, trích keyframe (âm thanh được tách song song bằng ffmpeg).
2. Tính vector MetaCLIP-2 và ghi ngay vào Milvus → **đã tìm được bằng hình**, giao diện báo ngay.
3. Nhận dạng lời nói (ASR) — chạy song song với bước 4 nếu GPU đủ VRAM.
4. Nhận dạng chữ (OCR), bỏ qua các khung gần như trùng khung trước.
5. Ghi bản đầy đủ (kèm chữ và lời nói) rồi xóa bản chỉ có hình, video không lúc nào biến mất khỏi kết quả tìm.

Thời gian từng bước được lưu trong `storage/videos/<video_id>_manifest.json` (`step_seconds`, `time_to_searchable_seconds`), dùng để lấy số liệu cho poster.
