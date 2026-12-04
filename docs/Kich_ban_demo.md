# KỊCH BẢN DEMO TRỰC TIẾP — CHỦ ĐỀ 10 (10–12 PHÚT, 3 THÀNH VIÊN)

> **Mục tiêu buổi demo**: Chứng minh trực tiếp qua giao tiếp HTTP/Middleware thực tế giữa các tiến trình độc lập:
> 1. **Phiên bản A (Tight Coupling)** gãy ở cả 4 tình huống thay đổi/sự cố và sai lệch quy tắc nghiệp vụ.
> 2. **Phiên bản B (Loose Coupling)** cô lập được từng chiều phụ thuộc bằng **Canonical Contract + Config ngoài + Adapter + Middleware Outbox**.
> 3. Kiểm thử tình huống lỗi/ngoại lệ và chứng minh **Message Queue không mặc định lỏng** nếu sai schema.

---

## CHUẨN BỊ TRƯỚC KHI LÊN DEMO (1 phút)

1. Mở Windows Terminal tại `D:\CK_THHT`, chuẩn bị sẵn 4 tab PowerShell (hoặc chạy 1 lệnh tổng hợp ở Bước 4 nếu thời gian gấp).
2. Mở sẵn tab Preview của báo cáo [Bao_cao_Chu_de_10_Coupling.md](file:///d:/CK_THHT/docs/Bao_cao_Chu_de_10_Coupling.md) để đối chiếu bảng kết quả sau khi chạy xong.
3. Nếu đã chạy thử trước đó, xóa file DB tạm của Middleware (nếu có) để hàng đợi sạch:
   ```powershell
   Remove-Item data\middleware_queue.db -ErrorAction SilentlyContinue
   ```

---

## PHẦN 1. GIỚI THIỆU KIẾN TRÚC 2 PHIÊN BẢN (2 phút — Thành viên 1 / Nhóm trưởng)

- Mở [academic_a.py](file:///d:/CK_THHT/version_a_tight/academic_a.py) và chỉ nhanh **4 điểm gắn cứng** của Phiên bản A:
  1. `HARDCODED_FINANCE_A_URL` (`:8101`) — **Location Coupling**.
  2. `HARDCODED_PRICE_PER_CREDIT = 480000` — **Business Rule Coupling**.
  3. Payload `ma_sv`, `ho_ten`, `so_tin_chi` — **Data Schema & Interface Coupling**.
  4. Gọi `urllib.request.urlopen(..., timeout=1.0)` đồng bộ — **Temporal Coupling**.
- Mở [version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json) và [enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json) để chỉ cách Phiên bản B tách rời:
  - Địa chỉ đọc từ cấu hình ngoài.
  - Hợp đồng thông điệp chuẩn `AcademicEnrollmentEvent_v1` (không chứa đơn giá tiền).
  - Thêm `Middleware Broker` (SQLite Outbox, `HTTP 202`) và `Finance Adapter` (`v1 ↔ v2`).

---

## PHẦN 2. CHẠY TRẠNG THÁI BÌNH THƯỜNG & CHỨNG MINH BUSINESS RULE COUPLING (2 phút — Thành viên 2)

### Bước 2.1. Chạy Phiên bản A (2 Terminal)
- **Terminal 1 (Finance A):**
  ```powershell
  python version_a_tight\finance_a.py --port 8101 --schema-mode v1 --delay 0.0
  ```
- **Terminal 2 (Academic A gửi đơn `SV002` — hệ CLC, 7 tín chỉ, có lab, học bổng 30%):**
  ```powershell
  python -c "import json; from version_a_tight.academic_a import submit_enrollment_tight; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][1]; print(submit_enrollment_tight(d))"
  ```
- **Điểm cần nói với giảng viên**: *"Đơn được chấp nhận (`HTTP 200`), nhưng `Academic A` tự tính sai thành `3,360,000 VND` vì gắn cứng giá `480,000đ/TC`, không biết hệ Chất lượng cao, phí thực hành và học bổng 30%."*

### Bước 2.2. Chạy Phiên bản B (4 Terminal)
- **Terminal 1 (Finance B):** `python version_b_loose\finance_b.py --port 8202 --schema-mode v1 --delay 0.0`
- **Terminal 2 (Adapter):** `python version_b_loose\finance_adapter.py`
- **Terminal 3 (Middleware):** `python version_b_loose\middleware_broker.py`
- **Terminal 4 (Academic B gửi đúng đơn `SV002`):**
  ```powershell
  python -c "import json; from version_b_loose.academic_b import submit_enrollment_loose; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][1]; print(submit_enrollment_loose(d))"
  ```
  Xem trạng thái xử lý trong Middleware:
  ```powershell
  Invoke-RestMethod "http://127.0.0.1:8200/events/status?eventId=EVT-2026-0002" | ConvertTo-Json -Depth 6
  ```
- **Điểm cần nói**: *"Academic B nhận `HTTP 202 QUEUED` và không tính tiền; `Finance B` tự áp biểu phí tính đúng `5,155,000 VND` (`status = DELIVERED`)."*

---

## PHẦN 3. THỬ 4 TÌNH HUỐNG BIẾN ĐỘNG + NGOẠI LỆ (5 phút — Thành viên 3 & Thành viên 1)

### Tình huống 1 — Thay đổi địa chỉ đích (Location Change)
1. **Phiên bản A**: Ở Terminal 1, nhấn `Ctrl+C` tắt `finance_a.py` rồi bật ở cổng mới `--port 8102`. Gọi lại lệnh `submit_enrollment_tight` → **Lỗi timeout/kết nối** vì URL `8101` bị gắn cứng trong `academic_a.py`.
2. **Phiên bản B**: Tắt `finance_b.py` ở `8202`, bật ở `--port 8203`. Chỉ sửa `"finance_url"` trong [version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json) thành `8203` (**không sửa dòng code nào, không tắt `academic_b`**), gửi đơn mới `EVT-LIVE-01`:
   ```powershell
   python -c "import json; from version_b_loose.academic_b import submit_enrollment_loose; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][0]; d['eventId']='EVT-LIVE-01'; print(submit_enrollment_loose(d))"
   ```
   Kiểm tra `/events/status?eventId=EVT-LIVE-01` → **`DELIVERED`**.

### Tình huống 2 — Thay đổi cấu trúc trường dữ liệu (`schema v1 → v2`)
1. **Phiên bản A**: Chạy `finance_a.py --port 8101 --schema-mode v2`. Gọi `submit_enrollment_tight` → **`HTTP 400 SCHEMA_MISMATCH`** (thiếu `student_code`, `course_items`).
2. **Phiên bản B**: Chạy `finance_b.py --port 8203 --schema-mode v2`. Trong `config/version_b_config.json` đổi `"target_internal_schema": "v2"`. Gửi đơn `EVT-LIVE-02` → `Academic B` và `Middleware` không sửa code, `Adapter` tự map sang `learner_code` / `subjects` và trả `DELIVERED` (`internalSchemaUsed = "v2"`).

### Tình huống 3 — Độ trễ phản hồi cao (`delay = 2.0s > timeout`)
1. **Phiên bản A**: Chạy `finance_a.py --port 8101 --schema-mode v1 --delay 2.0`. Gọi `submit_enrollment_tight` → **Treo 1 giây rồi lỗi `timed out`**, từ chối đơn.
2. **Phiên bản B**: Chạy `finance_b.py --port 8203 --schema-mode v2 --delay 2.0`. Gửi `EVT-LIVE-03` → `Academic B` nhận **`HTTP 202` ngay lập tức**, Middleware giữ `RETRY_PENDING` và tự giao khi giảm độ trễ.

### Tình huống 4 — Trạng thái Finance (Tắt Finance → Bật lại)
1. Nhấn `Ctrl+C` tắt hẳn `finance_b.py`.
2. Gửi đơn `EVT-LIVE-04` từ `Academic B` → vẫn trả **`HTTP 202` (`accepted=True`)**; kiểm tra `/events/status?eventId=EVT-LIVE-04` thấy `status = "RETRY_PENDING"`.
3. Bật lại `finance_b.py --port 8203 --schema-mode v2` → đợi ~1 giây rồi kiểm tra lại `/events/status?eventId=EVT-LIVE-04` thấy **`DELIVERED`** (chứng minh **Eventual Consistency**).

*(Khôi phục lại `config/version_b_config.json` về cổng `8202`, `"v1"` sau khi demo tay xong.)*

### Tình huống 5 & 6 — Ngoại lệ Hợp đồng & Chốt toàn bộ bằng script tự động
- **Thử ngoại lệ `CONTRACT_VIOLATION`** (gửi `courses=[]`):
  ```powershell
  python -c "import json; from version_b_loose.academic_b import submit_enrollment_loose; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][0]; d['eventId']='EVT-BAD'; d['courses']=[]; print(submit_enrollment_loose(d))"
  ```
  → Trả `HTTP 400 CONTRACT_VIOLATION` ngay tại Middleware.
- **Chạy kiểm chứng đầy đủ 4 tình huống + ca `DEAD_LETTER` (phản biện Queue không mặc định lỏng) + `unittest`:**
  ```powershell
  python experiments\run_4_scenarios.py
  python -m unittest discover -s tests -v
  ```

---

## PHẦN 4. KẾT LUẬN & TRẢ LỜI ĐÁNH ĐỔI (2 phút — Nhóm trưởng)

Chốt 3 ý trọng tâm trên bảng ở **Chương 4 (4.2) và Chương 5** của báo cáo:
1. **HTTP không luôn chặt và Message Queue không luôn lỏng**: Ca `EVT-DLQ-006` / `test_06` chứng minh dù đi qua hàng đợi, nếu schema giữa các bên lệch nhau thì thông điệp vẫn rơi vào `DEAD_LETTER`.
2. **Đánh đổi độ phức tạp**: Phiên bản B tăng từ 2 lên 4 thành phần, phải quản lý cấu hình, truy vết `eventId` và xử lý `DEAD_LETTER`.
3. **Đánh đổi nhất quán dữ liệu**: Chuyển từ *nhất quán tức thời* (Phiên bản A) sang *nhất quán cuối cùng (Eventual Consistency)* (Phiên bản B), bắt buộc phải có **Idempotency** theo `eventId` ở `Finance B`.
