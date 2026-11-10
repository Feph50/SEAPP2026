# Đợt test kỹ — tiến độ

Commit gần nhất đã push: `ee2a2ec` (cắt clip + upload QR). Mọi thay đổi bên dưới **chưa commit**.
Trạng thái cuối: 85 test pytest đạt, `seapp_doctor.py` đạt toàn bộ (gồm 13 test Esc/modal, 7 test endpoint).

## 1. Lỗi đã sửa

| # | Lỗi | Cách sửa | Kiểm chứng |
|---|---|---|---|
| M | Lệnh xóa của Milvus mất khi Docker tắt đột ngột → video đã xóa sống lại, mỗi khung hình của video upload bị lặp 2 dòng | `MilvusManager.persist()` (flush); gọi sau `delete_video` và cuối mỗi lần nạp. Script `scripts/repair_milvus.py` dọn dòng trùng / xóa video | Đã xóa 1.126 dòng trùng + 4 video thử; `docker kill` Milvus 2 lần → dữ liệu vẫn đúng 38.314 dòng |
| A | Câu tìm dài (> 77 token) → HTTP 500 | `embedder.encode_text` truyền `max_length` của text tower | Câu 800 token trả 200 |
| B, C | `top_k` quá lớn / âm / không phải số → HTTP 500 | Validator trên `SearchRequest`: giới hạn 1..1000; trọng số âm → 0 | 100000 → 1000 kết quả, -5 → 1 |
| D | (báo nhầm) điểm hình ảnh = 0 | Script test đọc sai trường; trường đúng là `visual_score` | — |
| F | Gộp 3 ô: top 60 không có kết quả hình ảnh nào — cosine MetaCLIP ~0,28 bị kết quả khớp từ khóa (1,0) lấn át | Điểm hình ảnh chia cho điểm hình tốt nhất của lần tìm (tốt nhất = 1,0); giữ cosine gốc ở `visual_similarity` | Gộp 3 ô: top đầu khớp cả hình lẫn chữ |
| P | Tìm chậm: gộp 3 ô p50 = 2,0 s; mỗi lần tìm chạy thêm `count(*)` (~0,4 s) | Chạy song song nhánh hình / OCR / ASR (`ThreadPoolExecutor`); cache tổng số khung hình 30 s | p50: hình 0,40 s · OCR 0,36 s · ASR 0,22 s · gộp 0,40 s |
| G | Cắt clip có điểm bắt đầu sau cuối video → 200 kèm file rỗng; tên file ghi sai mốc cuối | ffprobe đọc độ dài (cache); bắt đầu sau cuối → 400; điểm cuối bị cắt về độ dài thật | "Điểm bắt đầu nằm sau cuối video (video dài 0:12)" |
| H | Nạp video lỗi (file hỏng) để lại file + thư mục keyframe không xóa được từ giao diện | Khi nạp thất bại tự gọi hàm dọn dẹp như nút Xóa | Không còn file sót sau test |

## 2. Yêu cầu mới: trọng số Text 100 · OCR 50 · ASR 50
- Mặc định: Text Query = 100, thanh OCR = 50, thanh ASR = 50 (backend `SearchRequest`, `execute_search`, `/api/health`, và `app.js`).
- Hai thanh OCR/ASR **độc lập** (bỏ ràng buộc OCR + ASR ≤ 100).
- Chỉ các ô có nhập câu tìm mới chia điểm:
  - Dùng riêng 1 ô → ô đó 100%.
  - OCR + ASR → 50% / 50%.
  - Cả 3 ô → Hình 50% · OCR 25% · ASR 25% (tỉ lệ 100 : 50 : 50).
  - Các ô có chữ nhưng thanh đều = 0 → chia đều.
- Dòng tóm tắt kết quả hiện đủ phần trăm, vd. "MetaCLIP-2 50% · OCR 25% · ASR 25%".
- Test: `tests/test_weights_and_limits.py`.

## 3. Test trường hợp lỗi (upload / clip / QR) — 14/14 đạt
File hỏng · video không có tiếng · trùng tên (→ `_2`) · 2 video xếp hàng · clip trong / vượt cuối / bắt đầu sau cuối / quá 3 phút / thiếu tham số · 6 clip đồng thời (0,6 s) · tải clip · QR sai định dạng (không trừ lượt) · QR đã hủy → 404 · video đã xóa không còn trong kết quả.

## 4. Giao diện
- Thanh trượt mặc định 50/50, kéo một thanh không đổi thanh kia.
- Tìm thật 3 ô qua giao diện: kết quả đúng ngữ cảnh, ảnh tải dần, console không lỗi.

## 5. Đề xuất cải thiện còn lại (chưa làm)
1. **Gộp kết quả gần trùng (E):** nhiều khung hình liền nhau cùng một cảnh/caption chiếm chỗ trong top. Gộp theo shot hoặc theo cửa sổ ~5 s, hiện "+N khung tương tự".
2. **Payload trùng:** `/api/search` trả cả `hits` và `results` (cùng nội dung, ~65 KB / 60 kết quả). Bỏ `hits` sau khi cập nhật test API.
3. **Backend tắt theo phiên làm việc:** khi chạy demo nên dùng `start_app.ps1` để backend chạy độc lập.
4. **Kiểm tra trùng lặp trong doctor:** thêm mục báo số dòng trùng `keyframe_id` để phát hiện sớm nếu lỗi M quay lại.
5. **Đo chất lượng (gói D):** Recall@K với bộ ~50 câu hỏi gán nhãn, trước/sau các thay đổi trọng số.

## Ghi chú môi trường
- Docker Desktop phải chạy trước khi demo; backend tự kết nối lại khi Milvus lên.
- Test bằng curl trên Git Bash gửi tiếng Việt bị lỗi mã hóa; dùng script Python (`python -I -X utf8`).
