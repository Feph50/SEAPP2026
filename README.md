<p align="center">
  <img src="docs/brand/seapp-horizontal.svg" alt="SEAPP 2026" width="380">
</p>

<p align="center">
  <a href="docs/images/hero.jpg"><img src="docs/images/hero.jpg" alt="SEAPP 2026: tìm đúng khoảnh khắc trong kho video lớn"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/SEAPP-2026-2563eb?style=flat-square" alt="SEAPP 2026">
  <img src="https://img.shields.io/badge/B%E1%BA%A3ng-App%20%C2%B7%20Web-0f172a?style=flat-square" alt="Bảng App, Web">
  <img src="https://img.shields.io/badge/SOICT-2026-7c3aed?style=flat-square" alt="SOICT 2026">
  <br>
  <img src="https://img.shields.io/badge/Python-3.10-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.10">
  <img src="https://img.shields.io/badge/FastAPI-009485?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Milvus-2.4.15-00a1ea?style=flat-square" alt="Milvus 2.4.15">
  <img src="https://img.shields.io/badge/PyTorch-ee4c2c?style=flat-square&logo=pytorch&logoColor=white" alt="PyTorch">
  <img src="https://img.shields.io/badge/tests-98%20passed-2e7d32?style=flat-square" alt="98 tests passed">
  <img src="https://img.shields.io/badge/license-Apache%202.0-475569?style=flat-square" alt="Apache 2.0">
</p>

# SEAPP 2026: Hệ thống tìm kiếm khoảnh khắc trong video đa phương thức

**Tìm đúng khoảnh khắc trong kho video lớn bằng một câu mô tả tiếng Việt hoặc tiếng Anh**, theo nội dung hình ảnh, chữ xuất hiện trên màn hình (OCR) và lời nói (ASR), rồi mở video tại đúng giây đó.

| | |
|---|---|
| Chương trình | Phát triển Ứng dụng Sinh viên 2026 (SEAPP 2026), Khoa Công nghệ Phần mềm, Trường ĐH Công nghệ Thông tin, ĐHQG TP.HCM |
| Bảng | App, sản phẩm web (web-based product) |
| Bản chạy thử | https://streaming-car-everywhere-constitutional.trycloudflare.com (Cloudflare quick tunnel, địa chỉ đổi mỗi lần khởi động lại) |
| Nền tảng nghiên cứu | Bài báo SOICT 2026: *Contextual OCR Refinement and Object-Grounded Motion-Description Retrieval for Interactive Video Search* |
| Giấy phép mã nguồn | Apache License 2.0 (xem [LICENSE](LICENSE)); trọng số model theo giấy phép riêng, xem [Thành phần bên thứ ba](#thành-phần-bên-thứ-ba) |

---

## Bài toán

Kho video ngày càng lớn (bản tin, bài giảng, camera, video mạng xã hội), nhưng việc tìm lại một khoảnh khắc cụ thể vẫn chủ yếu là tua và xem thủ công. SEAPP cho phép người dùng (sinh viên, giảng viên, nhà báo, người làm nội dung) mô tả điều mình nhớ, ví dụ *"xe máy trên phố đông"*, *chữ "giá xăng"* hoặc *lời nói "tai nạn giao thông"*, và nhận về các khung hình khớp nhất kèm mốc thời gian chính xác.

## Tính năng chính

1. **Tìm theo hình ảnh** bằng câu mô tả tự nhiên tiếng Việt/tiếng Anh (MetaCLIP-2).
2. **Tìm theo chữ trên khung hình** (PP-OCRv6), không phân biệt hoa thường, không cần gõ dấu.
3. **Tìm theo lời nói** (ChunkFormer ASR tiếng Việt và tiếng Anh), kể cả **tìm theo nghĩa** bằng multilingual-E5.
4. **Dung hợp đa phương thức:** kết hợp điểm hình ảnh, chữ và lời nói để xếp hạng; ba nhánh chạy song song.
5. **Mở video đúng giây:** trình phát HLS tua đến khoảnh khắc khớp, kèm dải khung hình lân cận và lời thoại.
6. **Tải video mới và tìm được ngay:** video tìm được bằng hình ảnh ngay sau bước MetaCLIP, OCR và ASR được bổ sung sau; tiến trình hiển thị trực tiếp.
7. **Điện thoại:** giao diện riêng cho màn hình nhỏ (form tìm kiếm và kết quả tách thành hai màn hình), tải video lên bằng mã QR, cắt clip và gửi sang điện thoại qua mã QR.
8. **Video bài giảng:** tự tạo mục lục chương theo slide, lời giảng gắn với slide đang hiển thị.

## Giao diện

### Tìm theo hình ảnh
Câu mô tả tự nhiên *"xe máy trên phố đông"*: MetaCLIP-2 trả về các khung hình khớp nhất trong 50 video, kèm mã video và mốc thời gian.

[![Tìm theo hình ảnh](docs/images/desktop-search-visual.jpg)](docs/images/desktop-search-visual.jpg)

### Tìm theo chữ trên màn hình và theo lời nói

| Chữ trên khung hình (OCR): *"giá xăng"* | Lời nói (ASR): *"tai nạn giao thông"* |
|---|---|
| [![Tìm theo chữ](docs/images/desktop-search-ocr.jpg)](docs/images/desktop-search-ocr.jpg) | [![Tìm theo lời nói](docs/images/desktop-search-asr.jpg)](docs/images/desktop-search-asr.jpg) |
| Khớp dòng chữ chạy trên bản tin, không cần gõ dấu. | Khớp câu nói trong bản ghi lời thoại, kể cả theo nghĩa. |

### Mở video đúng giây
Trình phát tua đến khoảnh khắc khớp. Bên phải là lời thoại theo thời gian (câu đang phát được tô sáng) và mục lục chương; bên dưới là dải khung hình lân cận, nút cắt clip và tốc độ phát.

[![Trình phát video](docs/images/desktop-player.jpg)](docs/images/desktop-player.jpg)

### Tải video mới
Kéo thả video, chọn ngôn ngữ giọng nói; video tìm được bằng hình ảnh ngay khi bước MetaCLIP xong. Khách tại triển lãm có thể gửi video từ điện thoại bằng mã QR.

[![Tải video lên](docs/images/desktop-upload.jpg)](docs/images/desktop-upload.jpg)

### Trên điện thoại
Form tìm kiếm và kết quả là hai màn hình riêng; chạm vào kết quả để mở video đúng giây.

[![Giao diện điện thoại](docs/images/phone-showcase.jpg)](docs/images/phone-showcase.jpg)

### Bộ nhận diện
Biểu tượng kính lúp bát giác với nút phát ở giữa: *tìm* trong *video*. File gốc dạng SVG trong [`docs/brand`](docs/brand).

[![Logo SEAPP](docs/brand/seapp-preview.png)](docs/brand/seapp-preview.png)

## Danh sách chức năng đầy đủ

### 1. Tìm kiếm
| Chức năng | Cách dùng |
|---|---|
| Tìm theo mô tả hình ảnh | Ô *Text Query*, câu tiếng Việt hoặc tiếng Anh. MetaCLIP-2 so khớp câu với từng keyframe. |
| Tìm theo chữ trên khung hình | Ô *OCR Query*. Khớp từ khóa không dấu, không phân biệt hoa thường, kèm tìm theo nghĩa (multilingual-E5). |
| Tìm theo lời nói | Ô *ASR Query*. Khớp câu trong lời thoại ChunkFormer, kèm tìm theo nghĩa. |
| Kết hợp nhiều ô | Điền một hoặc nhiều ô rồi Enter. Ba nhánh chạy song song; điểm cuối là tổng có trọng số (Text 100, OCR 50, ASR 50), chỉ tính các ô có nhập. |
| Nhiều stage | `Alt + A` thêm một stage, `Alt + D` xóa stage cuối. Mỗi stage có bộ ô Text/OCR/ASR riêng và được tìm riêng, dùng để mô tả các khoảnh khắc nối tiếp nhau. |
| Câu hỏi mẫu | Hàng nút **Thử ngay** (chế độ demo) điền sẵn một câu mẫu cho từng loại tìm kiếm. Danh sách mẫu lấy từ `frontend/demo_config.json`. |
| Thời gian xử lý | Nút đồng hồ trên thanh kết quả mở bảng thời gian từng bước của lần tìm vừa chạy: mã hóa câu hỏi, Milvus, tìm OCR/ASR, dung hợp, truyền mạng, dựng giao diện, ảnh đầu tiên hiện ra. |

### 2. Xem kết quả
| Thao tác trên thẻ kết quả | Kết quả |
|---|---|
| Bấm vào ảnh (máy tính) | Mở **trình xem ảnh**: keyframe độ phân giải gốc, chữ OCR và lời thoại tại thời điểm đó, nút **Copy** để sao chép chữ. |
| Nút ▶ khi rê chuột / chạm vào thẻ (điện thoại) | Mở **trình phát video** tua đúng giây của khoảnh khắc. |
| Chuột phải | Mở **bộ sưu tập frame** của cả video (khung gốc được đánh dấu); bấm một frame để mở video tại đó, phím ↑/↓ để cuộn. |

| Trình xem ảnh | Bộ sưu tập frame |
|---|---|
| [![Trình xem ảnh](docs/images/desktop-image-viewer.jpg)](docs/images/desktop-image-viewer.jpg) | [![Bộ sưu tập frame](docs/images/desktop-frame-gallery.jpg)](docs/images/desktop-frame-gallery.jpg) |

### 3. Trình phát video
- Phát HLS (hls.js), tua ngay đến giây khớp; lần mở đầu tiên đóng gói video thành đoạn 3 giây mất khoảng 1 giây.
- Nút lùi/tiến, âm lượng, tốc độ x0.25 đến x10; phím `Space` phát/dừng, `←`/`→` tua 1 giây, `Shift + ←/→` tua 10 giây.
- Dải khung hình lân cận bên dưới; bấm một khung để tua đến đó.
- Nút **ASR** mở bảng bên phải với hai tab:
  - **Lời thoại:** toàn bộ lời nói theo thời gian, câu đang phát được tô sáng, bấm câu để tua.
  - **Mục lục:** chương tự tạo tại những chỗ chữ trên màn hình đổi (slide mới), đặt tên theo chữ đó hoặc theo lời đang nói khi khung không có chữ; mỗi chương có ảnh đại diện và mốc thời gian, bấm để tua.
- Nút **Cắt clip:** chọn điểm đầu/cuối (nút *Lấy hiện tại*), **Tải về máy** hoặc **Gửi sang điện thoại** bằng mã QR (xem mục *Cắt clip và quét mã QR*).

| Mục lục chương | Cắt clip và gửi sang điện thoại |
|---|---|
| [![Mục lục](docs/images/desktop-chapters.jpg)](docs/images/desktop-chapters.jpg) | [![Cắt clip](docs/images/desktop-clip.jpg)](docs/images/desktop-clip.jpg) |

### 4. Quản lý video
- **Tải lên:** kéo thả MP4/MOV/MKV/WebM, đặt mã video (mặc định theo tên file), chọn ngôn ngữ lời nói (Tiếng Việt / English). Tiến trình hiện theo từng bước: cắt cảnh, MetaCLIP-2 (tìm được bằng hình từ đây), ASR, OCR, lập chỉ mục văn bản.
- **Tải lên từ điện thoại bằng mã QR:** máy trình diễn hiện mã QR; khách quét, chọn hoặc quay video và gửi. Tiến trình hiện trên cả hai màn hình. Mỗi mã có hạn 30 phút, tối đa 3 video, 500 MB mỗi video, tắt ngay bằng **Tắt mã QR**.
- **Kho video:** danh sách video đã tự nạp (dung lượng, số frame, trạng thái); xóa từng video hoặc xóa toàn bộ video tự nạp. Chỉ máy chạy server được xóa.

| Mã QR trên máy trình diễn (đã nhận một video) | Trang upload trên điện thoại |
|---|---|
| [![QR upload](docs/images/desktop-qr-upload.jpg)](docs/images/desktop-qr-upload.jpg) | [![Upload từ điện thoại](docs/images/phone-upload.jpg)](docs/images/phone-upload.jpg) |

### 5. Giao diện điện thoại (màn hình ≤ 760 px)
- Form tìm kiếm và danh sách kết quả là hai màn hình riêng. Tìm xong, form thu về nút ở góc trên bên trái; bấm để quay lại.
- Nút **Tìm kiếm** cố định cuối form; chạm vào thẻ kết quả để mở video đúng giây.
- Trình phát, lời thoại, mục lục và cắt clip dùng được trên điện thoại.

### 6. Phím tắt và chế độ hiển thị
| Phím | Tác dụng |
|---|---|
| `/` | Đưa con trỏ vào ô tìm kiếm |
| `Enter` | Tìm kiếm |
| `Alt + A` / `Alt + D` | Thêm stage / xóa stage cuối |
| `Space`, `←`, `→`, `Shift + ←/→` | Điều khiển video |
| `Tab` | Bật/tắt ghi chú nhanh (chế độ đầy đủ) |
| `Esc` | Đóng cửa sổ đang mở trên cùng, dừng video |
| `?` | Bảng phím tắt |

- **Chế độ demo** (mặc định) gọn cho khách tham quan; **chế độ đầy đủ** (`?full=1`) mở thêm công cụ thi đấu: ghi chú nhanh, khay frame kéo thả, nhật ký kết nối, đồng bộ với đội.

[![Bảng phím tắt](docs/images/desktop-shortcuts.jpg)](docs/images/desktop-shortcuts.jpg)

### 7. Vận hành
- `GET /api/health`: trạng thái backend, Milvus (số khung hình), GPU, FFmpeg, ổ đĩa, tìm theo nghĩa. `GET /metrics`: số liệu cho Prometheus.
- Ảnh thu nhỏ 480 px được tạo một lần và cache lâu dài; HTML/JS/CSS/JSON được nén gzip.
- Mỗi lần xử lý một video, các video sau chờ trong hàng đợi; xóa video và reset dữ liệu chỉ làm được từ chính server.

## Kiến trúc

[![Kiến trúc hệ thống SEAPP](docs/images/fig-architecture.png)](docs/images/fig-architecture.png)

**Hình 1.** Kiến trúc hệ thống: backend FastAPI, pipeline nạp video theo lớp, dịch vụ tìm kiếm đa phương thức và Milvus.


```text
Trình duyệt (máy tính / điện thoại)
   │  HTML/CSS/JS thuần, hls.js
   ▼
FastAPI backend (backend/server.py, cổng 9090)
   ├─ Nạp video: OmniShotCut (cắt cảnh, keyframe) → MetaCLIP-2 → ChunkFormer ASR ∥ PP-OCRv6 → E5
   ├─ Tìm kiếm: SearchService dung hợp điểm hình ảnh + OCR + ASR
   ├─ Phát video: HLS tạo khi cần (ffmpeg -c copy), ảnh thu nhỏ 480 px có cache
   └─ Chia sẻ: cắt clip, mã QR, upload từ điện thoại
   ▼
Milvus 2.4.15 (etcd + MinIO + standalone)
   ├─ seapp_video_moments : vector hình MetaCLIP-2, 512 chiều
   └─ seapp_text_units    : vector chữ/lời nói E5, 768 chiều
```

Bộ dữ liệu trình diễn (Group L): 50 video, 37.805 keyframe, đã tính sẵn vector, OCR và ASR (`storage/artifacts/group_l`).

**Tài nguyên đo được** trên RTX 2080 Ti 11 GB: khoảng 1,9 GB VRAM sau khi nạp đủ model, đỉnh khoảng 5,4 GB khi xử lý video mới, khoảng 2,6 GB khi nghỉ.

---

## Cấu trúc mã nguồn

```text
SEAPP_2026_Website/
├── backend/
│   ├── config.py               AppConfig: đường dẫn, Milvus, model
│   ├── server.py               AppServer: API FastAPI, upload, tìm kiếm, HLS, ảnh thu nhỏ
│   ├── search_service.py       Dung hợp điểm hình ảnh / OCR / ASR
│   ├── ingestion_pipeline.py   Nạp video theo lớp
│   ├── milvus_manager.py       Quản lý collection và truy vấn Milvus
│   ├── embedder.py             MetaCLIP-2
│   ├── text_embedder.py        multilingual-E5 (tìm theo nghĩa)
│   ├── ocr_engine.py           PP-OCRv6
│   ├── asr_engine.py           ChunkFormer ASR
│   ├── keyframe_extractor.py   OmniShotCut
│   ├── lecture.py              Mục lục chương cho video bài giảng
│   ├── share.py                Cắt clip, mã QR, upload từ điện thoại, URL công khai
│   └── security.py             Kiểm tra đầu vào, phân quyền máy chủ / khách
├── frontend/
│   ├── index.html, app.js, styles.css           Giao diện chính
│   ├── seapp_extension.js / .css                Upload, tiến trình, trạng thái Milvus
│   ├── mobile.css                               Giao diện điện thoại (≤ 760 px)
│   ├── logo.svg                                 Logo SEAPP
│   └── mobile_upload.html                       Trang upload qua QR
├── deploy/server/              Triển khai trên server Linux có GPU + Cloudflare Tunnel
├── docs/images, docs/brand     Ảnh chụp giao diện, sơ đồ, logo
├── scripts/                    Nạp dữ liệu, tải model, chẩn đoán (seapp_doctor.py)
├── tests/                      Kiểm thử pytest
├── docker-compose.yml          Milvus cho máy Windows
├── setup.ps1, start_app.ps1, stop_app.ps1      Cài đặt và chạy trên Windows
├── requirements.txt, requirements.lock.txt     Thư viện ghim phiên bản
└── storage/                    Dữ liệu (không đưa lên git): video, keyframe, HLS, artifacts
```

---

## Cài đặt và chạy trên Windows

Yêu cầu: Windows, Python 3.10, FFmpeg, Docker Desktop, GPU NVIDIA (khuyến nghị, từ 4 GB VRAM).

```powershell
.\setup.ps1                 # tạo .venv, cài thư viện đúng phiên bản, tải model (~3,7 GB)
.\setup.ps1 -SkipModels     # nếu đã chép sẵn thư mục models\ từ máy khác
.\setup.ps1 -CpuOnly        # máy không có GPU NVIDIA (chậm hơn nhiều)
```

- Mọi thư viện được ghim phiên bản (`requirements.txt` cho thư viện chính, `requirements.lock.txt` cho cả thư viện gián tiếp).
- Trọng số model nằm trong `models\huggingface`. Đặt `HF_HOME` để dùng thư mục khác. Kiểm tra: `python scripts/download_models.py --check`.

**Nạp bộ dữ liệu trình diễn** (chạy một lần, khi Milvus đã chạy):

```powershell
docker compose up -d
python scripts\seed_group_l.py            # 37.805 khung hình của 50 video Group L
python scripts\index_text_units.py        # chỉ mục tìm theo nghĩa cho OCR/ASR (1–2 phút)
```

Seed không tự xóa dữ liệu cũ. Muốn nạp lại thì reset trước (từ chính máy chạy server): `Invoke-RestMethod -Method Post http://localhost:9090/api/admin/reset_database`.

**Chạy ứng dụng:**

```powershell
.\start_app.ps1           # bật Milvus, chạy backend, mở trình duyệt khi model đã nạp xong
.\start_app.ps1 -Kiosk    # mở Edge toàn màn hình cho gian triển lãm
.\stop_app.ps1            # tắt an toàn: ghi dữ liệu Milvus xuống đĩa rồi dừng container
```

Giao diện: `http://localhost:9090`. Kiểm tra nhanh trước khi trình diễn: `http://localhost:9090/api/health` (Milvus, GPU, FFmpeg, ổ đĩa).

## Triển khai trên server Linux

Thư mục [`deploy/server`](deploy/server) chạy hệ thống trên một server Linux có GPU và công khai ra Internet bằng Cloudflare quick tunnel (không cần tài khoản). Mọi thứ (môi trường Python, model, cache, dữ liệu Milvus) nằm trong thư mục dự án; nên đặt dự án trên ổ cục bộ (SSD/RAID) thay vì ổ mạng để đọc keyframe và video nhanh.

**Chuẩn bị một lần:**

```bash
python3.10 -m venv .venv && source deploy/server/env.sh
pip install --no-deps -r requirements.lock.txt      # torch theo bản CUDA của server
python scripts/download_models.py                   # hoặc chép thư mục models/ sang
# ffmpeg/ffprobe và cloudflared (bản tĩnh) đặt vào .venv/bin
```

**Chạy** (ba terminal, ví dụ ba cửa sổ tmux; dừng bằng Ctrl+C theo thứ tự 3 → 2 → 1):

```bash
# 1. Milvus
docker compose -f deploy/server/docker-compose.milvus.yml up
# 2. Backend (khi Milvus đã sẵn sàng)
bash deploy/server/run_backend.sh
# 3. Link công khai (khi backend báo "Uvicorn running on http://0.0.0.0:9090")
bash deploy/server/run_tunnel.sh
```

- Lần đầu: nạp bộ dữ liệu trình diễn bằng `seed_group_l.py` và `index_text_units.py` như trên (sau khi `source deploy/server/env.sh` và đặt `MILVUS_HOST`).
- Nếu backend chạy trong một container khác (không chạy thẳng trên host), nối container đó vào network của Milvus một lần: `docker network connect seapp_default <container>`, rồi chạy bước 2 và 3 bên trong container.
- `run_backend.sh` bật `SEAPP_ALLOW_REMOTE_UPLOAD=1` để khách có link được tải video lên; xóa video và reset dữ liệu vẫn chỉ làm được từ chính server.
- Kiểm tra nhanh: `bash deploy/server/status.sh`.

## Cách sử dụng

- **Máy tính:** nhập câu mô tả vào *Text Query*, chữ cần tìm vào *OCR Query*, lời nói vào *ASR Query* (dùng một hoặc nhiều ô), nhấn Enter. Bấm vào kết quả để mở video đúng giây. Hàng nút **Thử ngay** có sẵn câu hỏi mẫu.
- **Điện thoại:** nhập câu tìm rồi bấm **Tìm kiếm**; màn hình chuyển sang danh sách kết quả. Nút ở góc trên bên trái để quay lại form tìm kiếm.
- **Tải video lên:** nút **Upload Video**, chọn ngôn ngữ giọng nói, theo dõi tiến trình; video tìm được ngay khi bước hình ảnh xong.

## Kịch bản trình diễn tại triển lãm

1. Tìm trên kho Group L bằng các câu tiếng Việt theo hình ảnh, chữ và lời nói; mở kết quả để video tua đúng giây.
2. Khách quét mã QR, tải video từ điện thoại; tiến trình chạy trên cả điện thoại và màn hình trình diễn.
3. Ngay khi xử lý xong, tìm một chi tiết vừa xuất hiện trong video đó.
4. Cắt một đoạn clip và gửi sang điện thoại của khách bằng mã QR.

---

## Chế độ hiển thị
- **Chế độ demo (mặc định):** ẩn các công cụ dành cho thi đấu (Note đồng bộ đội, Log), hiện hàng nút **"Thử ngay"** với câu hỏi mẫu cho khách tham quan.
- **Chế độ đầy đủ:** mở `http://localhost:9090/?full=1` (trình duyệt sẽ nhớ). Quay lại chế độ demo bằng `?full=0`.

## Bảo mật và cấu hình
| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `SEAPP_ALLOW_REMOTE_ADMIN` | (tắt) | Đặt `1` để cho phép xóa video / reset database từ máy khác trong mạng LAN. Mặc định chỉ máy chạy server được làm. |
| `SEAPP_ALLOW_REMOTE_UPLOAD` | (tắt) | Đặt `1` để cho phép upload video trực tiếp từ thiết bị khác trong mạng (mặc định chỉ máy chạy server; điện thoại dùng mã QR). |
| `HF_HOME` | `models\huggingface` | Thư mục chứa trọng số model. |
| `MILVUS_HOST` / `MILVUS_PORT` | `127.0.0.1` / `19530` | Địa chỉ Milvus. Trên server Linux, `run_backend.sh` đặt `<SEAPP_STACK>-milvus`. |
| `SEAPP_STACK` | `seapp` | Tiền tố tên project, container và network Docker của Milvus trên server Linux. |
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

- Yêu cầu đi qua proxy hoặc tunnel (có header `Cf-Connecting-Ip`, `X-Forwarded-For`, `X-Real-Ip` hoặc `Forwarded`) không bao giờ được coi là "từ chính máy chủ", nên khách truy cập qua link công khai không thể xóa video hay reset dữ liệu.
- `video_id` chỉ gồm chữ, số, `_`, `-`, `.`; tên file tải lên được làm sạch tự động. Upload trùng tên sẽ tự thêm hậu tố `_2`, `_3`... thay vì ghi đè.
- Mỗi lần chỉ xử lý một video; video tải lên sau sẽ chờ trong hàng đợi.

## Cắt clip và quét mã QR

- **Cắt clip:** trong trình phát video, bấm **Cắt clip**, chọn điểm đầu/cuối (mặc định 30 giây quanh thời điểm đang xem, nút *Lấy hiện tại* để đặt nhanh). **Tải về máy** tải file MP4; **Gửi sang điện thoại** hiện mã QR để quét và tải đoạn clip về điện thoại. Clip được mã hóa lại (H.264/AAC) nên bắt đầu đúng giây đã chọn; đoạn 30 giây 720p cắt mất khoảng 4 giây. Link clip là mã ngẫu nhiên, tự xóa sau 1 giờ.
- Khi truy cập qua tunnel, link QR dùng đúng tên miền công khai của tunnel thay vì IP LAN.
- **Upload từ điện thoại:** trong *Quản lý Video → Tải lên*, bấm **Tải lên từ điện thoại (quét QR)**. Khách quét mã, chọn hoặc quay video rồi gửi; tiến trình hiện trên cả điện thoại và máy trình diễn. Người được phép upload mới tạo được mã QR: luôn là máy chạy server, và mọi người có link khi bật `SEAPP_ALLOW_REMOTE_UPLOAD=1` (bản chạy thử công khai). Mỗi mã mặc định có hiệu lực 30 phút, tối đa 3 video, 500 MB mỗi video, và có thể tắt ngay bằng nút **Tắt mã QR**.
- Khi chạy trong mạng LAN (không qua tunnel), điện thoại phải **dùng chung mạng Wi-Fi** với máy trình diễn. Nếu điện thoại không mở được link, kiểm tra Windows Firewall đã cho phép Python nhận kết nối ở cổng 9090 (mạng Private).

## Kiểm thử
```powershell
python -m pytest -q
python scripts\seapp_doctor.py
```

## Video bài giảng
- **Lời giảng gắn theo slide:** khi nạp video, mỗi câu nói được gắn với slide đang hiện trên màn hình trong suốt thời gian slide đó tồn tại (không chỉ ±1 giây quanh keyframe), nên tìm theo lời giảng vẫn ra đúng slide dù thầy nói giữa chừng.
- **Nhảy đúng giây câu nói:** kết quả tìm theo ASR mở video tại đúng câu chứa cụm từ (tìm không dấu vẫn được), thay vì đầu slide.
- **Mục lục tự động:** trong trình phát, tab **Mục lục** chia video thành các chương theo lúc chữ trên màn hình đổi (slide mới); tên chương lấy từ dòng tiêu đề slide, nếu không có chữ thì lấy câu nói đầu chương (in nghiêng). API: `GET /api/videos/{video_id}/chapters`.
- **Đổi bộ demo:** câu hỏi mẫu và dòng phụ đề lấy từ `frontend/demo_config.json`. Mẫu cho bài giảng: `frontend/demo_config.lecture.example.json` (sửa câu hỏi cho khớp video thật rồi đổi tên thành `demo_config.json`).

> Video đã nạp trước thay đổi này cần nạp lại để có cách gắn lời giảng theo slide.

## Nạp video theo lớp
Video tải lên **tìm được bằng hình ảnh ngay sau bước MetaCLIP**, không phải chờ hết pipeline:
1. Cắt cảnh, trích keyframe (âm thanh được tách song song bằng ffmpeg).
2. Tính vector MetaCLIP-2 và ghi ngay vào Milvus → **đã tìm được bằng hình**, giao diện báo ngay.
3. Nhận dạng lời nói (ASR) — chạy song song với bước 4 nếu GPU đủ VRAM.
4. Nhận dạng chữ (OCR), bỏ qua các khung gần như trùng khung trước.
5. Ghi bản đầy đủ (kèm chữ và lời nói) rồi xóa bản chỉ có hình, video không lúc nào biến mất khỏi kết quả tìm.

Thời gian từng bước được lưu trong `storage/videos/<video_id>_manifest.json` (`step_seconds`, `time_to_searchable_seconds`), dùng để lấy số liệu cho poster.

## Thành phần bên thứ ba

| Thành phần | Vai trò | Nguồn |
|---|---|---|
| MetaCLIP-2 (`facebook/metaclip-2-worldwide-b16-384`) | Vector hình ảnh | Hugging Face model card |
| PP-OCRv6 (`PaddlePaddle/PP-OCRv6_medium_*_safetensors`) | Nhận dạng chữ | Hugging Face model card |
| ChunkFormer (`khanhld/chunkformer-ctc-large-vie`, `khanhld/chunkformer-large-en-libri-960h`) | Nhận dạng giọng nói | Hugging Face, giấy phép CC BY-NC 4.0 (phi thương mại) |
| multilingual-E5 (`intfloat/multilingual-e5-base`) | Tìm theo nghĩa | Hugging Face model card |
| OmniShotCut (`uva-cv-lab/OmniShotCut`) | Cắt cảnh, trích keyframe | Hugging Face model card |
| Milvus 2.4.15 | Cơ sở dữ liệu vector | milvus.io |
| hls.js, Lucide | Phát HLS, biểu tượng | `frontend/vendor` (Lucide: ISC) |
| FFmpeg | Tách âm thanh, HLS, cắt clip | ffmpeg.org |

Trọng số model không nằm trong repo; `scripts/download_models.py` tải đúng phiên bản đã dùng. Người dùng tuân theo giấy phép của từng model, đặc biệt ChunkFormer chỉ dùng cho mục đích phi thương mại.
