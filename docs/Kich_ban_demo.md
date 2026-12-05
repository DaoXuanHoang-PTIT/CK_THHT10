# KỊCH BẢN DEMO TRỰC TIẾP — CHỦ ĐỀ 10 (10–12 PHÚT, 3 THÀNH VIÊN)

> **Mục tiêu buổi demo**: Chứng minh trực tiếp qua giao tiếp HTTP/Middleware thực tế giữa các tiến trình độc lập:
> 1. **Phiên bản A (Tight Coupling)** gãy ở các tình huống thay đổi/sự cố, sai lệch quy tắc nghiệp vụ và sinh hóa đơn "ma" khi timeout.
> 2. **Phiên bản C (HTTP + Config + Contract + Adapter)** chứng minh HTTP không mặc định chặt ở chiều vị trí/dữ liệu/nghiệp vụ, chỉ còn phụ thuộc chiều thời điểm.
> 3. **Phiên bản B (Loose Coupling)** cô lập đủ 5 chiều phụ thuộc bằng **Canonical Contract + Config ngoài + Adapter + Hàng đợi store-and-forward (SQLite)** kèm **phát lại `DEAD_LETTER`**.

---

## CHUẨN BỊ TRƯỚC KHI LÊN DEMO (1 phút)

1. Mở Windows Terminal tại thư mục gốc repository (`CK_THHT`), chuẩn bị sẵn 4 tab PowerShell.
2. Mở sẵn tab Preview của báo cáo `docs/Bao_cao_Chu_de_10_Coupling.md`.
3. Xóa file hàng đợi tạm (nếu đã chạy thử trước đó):
   ```powershell
   Remove-Item data\middleware_queue.db -ErrorAction SilentlyContinue
   ```

---

## PHẦN 1. GIỚI THIỆU KIẾN TRÚC 3 PHIÊN BẢN (2 phút — Thành viên 1 / Nhóm trưởng)

- Mở `version_a_tight/academic_a.py` và chỉ **4 điểm gắn cứng** của Phiên bản A:
  1. `HARDCODED_FINANCE_A_URL` (`:8101`) — *Location Coupling* (tham số `finance_url` trong hàm chỉ dùng cho script thực nghiệm mô phỏng; chạy thật dùng hằng số gắn cứng).
  2. `HARDCODED_PRICE_PER_CREDIT = 480000` — *Business Rule Coupling*.
  3. Payload `ma_sv`, `ho_ten`, `so_tin_chi` — *Data Schema & Interface Coupling*.
  4. Gọi `urllib.request.urlopen(..., timeout=1.0)` đồng bộ — *Temporal Coupling*.
- Mở `config/version_b_config.json`, `contracts/enrollment_event_v1.schema.json` và `version_c_http_loose/academic_c.py` để giới thiệu cách Phiên bản B và C tách rời các phụ thuộc.

---

## PHẦN 2. BASELINE & BUSINESS RULE COUPLING (2 phút — Thành viên 2)

### Bước 2.1. Phiên bản A (2 Terminal)
- **Terminal 1 (Finance A):** `python version_a_tight\finance_a.py --port 8101 --schema-mode v1 --delay 0.0`
- **Terminal 2 (Academic A gửi `SV002` — hệ CLC, 7 tín chỉ, có lab, học bổng 30%):**
  ```powershell
  python -c "import json; from version_a_tight.academic_a import submit_enrollment_tight; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][1]; print(submit_enrollment_tight(d))"
  ```
- **Giải thích**: `Academic A` tự tính sai thành `3,360,000 VND` vì gắn cứng giá `480,000đ/TC`.

### Bước 2.2. Phiên bản B (4 Terminal)
- **Terminal 1 (Finance B):** `python version_b_loose\finance_b.py --port 8202 --schema-mode v1 --delay 0.0`
- **Terminal 2 (Adapter):** `python version_b_loose\finance_adapter.py`
- **Terminal 3 (Middleware):** `python version_b_loose\middleware_broker.py`
- **Terminal 4 (Academic B gửi `SV002` và kiểm tra bằng `get_enrollment_status`):**
  ```powershell
  python -c "import json; from version_b_loose.academic_b import submit_enrollment_loose, get_enrollment_status; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][1]; print(submit_enrollment_loose(d)); import time; time.sleep(0.5); print(get_enrollment_status(d['eventId']))"
  ```
- **Giải thích**: `Academic B` nhận `HTTP 202`, `Finance B` tính đúng `5,155,000 VND` (`status = DELIVERED`).

---

## PHẦN 3. THỬ 4 TÌNH HUỐNG + NGOẠI LỆ + PHÁT LẠI DLQ (5 phút — Thành viên 3 & Thành viên 1)

### Tình huống 1 — Thay đổi địa chỉ đích (Location Change)
1. **Phiên bản A**: Tắt `finance_a.py` ở `8101`, bật lại ở `--port 8102`. Gọi `submit_enrollment_tight` → **Lỗi kết nối** vì URL `8101` gắn cứng trong `academic_a.py`.
2. **Phiên bản B**: Tắt `finance_b.py` ở `8202`, bật ở `--port 8203`. Chỉ sửa `"finance_url"` trong `config/version_b_config.json` thành `8203`, gửi `EVT-LIVE-01`:
   ```powershell
   python -c "import json; from version_b_loose.academic_b import submit_enrollment_loose, get_enrollment_status; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][0]; d['eventId']='EVT-LIVE-01'; print(submit_enrollment_loose(d)); import time; time.sleep(0.5); print(get_enrollment_status('EVT-LIVE-01'))"
   ```
   → `DELIVERED`, **0 dòng code bị sửa**.

### Tình huống 2 — Thay đổi cấu trúc trường dữ liệu (`schema v1 → v2`)
1. **Phiên bản A**: Chạy `finance_a.py --port 8101 --schema-mode v2`. Gọi `submit_enrollment_tight` → **`HTTP 400 SCHEMA_MISMATCH`**.
2. **Phiên bản B**: Chạy `finance_b.py --port 8203 --schema-mode v2`. Trong `config/version_b_config.json` đổi `"target_internal_schema": "v2"`. Gửi `EVT-LIVE-02` → hàm ánh xạ `v2` trong `finance_adapter.py` dịch sang `learner_code` / `subjects` (`Academic B` và `Middleware` không đổi code) → `DELIVERED` (`internalSchemaUsed = "v2"`).

### Tình huống 3 — Độ trễ phản hồi cao (`delay = 2.0s > timeout`)
1. **Phiên bản A**: Chạy `finance_a.py --port 8101 --schema-mode v1 --delay 2.0`. Gọi `submit_enrollment_tight` → `Academic A` báo **`timed out`**, **nhưng chỉ cho giảng viên xem terminal Finance A ~1 giây sau vẫn in log `POST /api/v1/tuition/charge 200`** (hóa đơn "ma" đã được tạo!).
2. **Phiên bản B**:
   - Đang chạy `finance_b.py` ở `8203`, gọi endpoint đổi độ trễ động (không khởi động lại để giữ bảng idempotency):
     ```powershell
     Invoke-RestMethod -Method Post "http://127.0.0.1:8203/admin/delay?sec=2.0"
     ```
   - Gửi `EVT-LIVE-03` → `Academic B` nhận **`HTTP 202` tức thì**; tra `/events/status?eventId=EVT-LIVE-03` thấy `RETRY_PENDING` (nhờ cấu hình backoff 10 lần chịu được ~50s).
   - Hạ độ trễ về `0`:
     ```powershell
     Invoke-RestMethod -Method Post "http://127.0.0.1:8203/admin/delay?sec=0.0"
     ```
   - Đợi ~1–2 giây rồi kiểm tra `get_enrollment_status('EVT-LIVE-03')` → **`DELIVERED`** (nói rõ lần giao thành công cuối thường là **`IDEMPOTENT_OK`** vì Finance B đã lập đúng 1 hóa đơn từ request bị timeout trước đó).

### Tình huống 4 — Trạng thái Finance (Tắt Finance → Bật lại đúng cổng trong vòng 50s)
1. Tắt hẳn `finance_b.py` (`Ctrl+C`).
2. Gửi đơn `EVT-LIVE-04` → `Academic B` vẫn trả **`HTTP 202`**; tra `/events/status?eventId=EVT-LIVE-04` thấy `RETRY_PENDING` (cấu hình mặc định chịu gián đoạn ~50s với exponential backoff `0.3 → 0.6 → 1.2 → 2.4 → 4.8 → 9.6 → 10s`).
3. Trong khoảng ~10–20 giây (nhỏ hơn ngưỡng ~50s), bật lại `finance_b.py --port 8203 --schema-mode v2` đúng cổng cũ (không sửa file config) → đợi chu kỳ retry kế tiếp → kiểm tra lại thấy **`DELIVERED`**.

*(Khôi phục `config/version_b_config.json` về cổng `8202`, `"v1"` sau khi demo tay xong.)*

### Tình huống 5, 6, 7, 8 — Ngoại lệ, Replay DLQ & Chốt bằng script tự động
- Chạy một lệnh tổng hợp toàn bộ **TH0–TH8** (bao gồm `TH6b` phát lại `DEAD_LETTER` bằng `POST /events/replay`, `TH7` tắt/bật lại Middleware với file SQLite và `TH8` đối chứng **Phiên bản C**) và bộ `unittest` **14/14 PASS**:
  ```powershell
  python experiments\run_4_scenarios.py
  python experiments\show_replay_dlq.py
  python -m unittest discover -s tests -v
  ```

---

## PHẦN 4. CHỐT KẾT LUẬN & TRẢ LỜI ĐÁNH ĐỔI (2 phút — Nhóm trưởng)

1. **HTTP không luôn chặt và Message Queue không luôn lỏng**: Dẫn chứng bằng bảng `A / C / B` từ `TH8` (Phiên bản C dùng HTTP đồng bộ vẫn chịu được đổi địa chỉ, đổi schema và tách quy tắc tính tiền) và ca `DEAD_LETTER` ở `TH6` (hàng đợi vẫn lỗi nếu sai schema nội bộ).
2. **Đánh đổi độ phức tạp**: Phiên bản B tăng từ `263` dòng (2 file) ở A lên `1,049` dòng (4 file, gấp ~4,0 lần); thêm tệp cấu hình, cơ chế `DEAD_LETTER` + `/events/replay` và truy vết `eventId`.
3. **Đánh đổi nhất quán dữ liệu**: Phiên bản A **không phải nhất quán tức thời hoàn toàn** (khi timeout, `Academic A` báo lỗi nhưng `Finance A` vẫn ghi hóa đơn; gửi lại bị tính tiền 2 lần). Phiên bản B áp dụng **Eventual Consistency** kết hợp **Idempotency** theo `eventId` nên dù retry nhiều lần vẫn chỉ có đúng 1 hóa đơn.
