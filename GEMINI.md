# HƯỚNG DẪN KỸ THUẬT VÀ BỐI CẢNH DỰ ÁN (GEMINI.md)

Tài liệu này cung cấp toàn bộ ngữ cảnh kiến trúc, quy ước phát triển và hướng dẫn vận hành cho repository **CK_THHT (Chủ đề 10: Đánh giá Tight Coupling và Loose Coupling trong thiết kế tích hợp)**. Mọi tương tác hoặc can thiệp mã nguồn trong tương lai cần tuân thủ nghiêm ngặt các nguyên tắc trong tài liệu này.

---

## 1. TỔNG QUAN DỰ ÁN (PROJECT OVERVIEW)

- **Môn học / Bối cảnh**: Bài tập lớn cuối kỳ môn *Nhập môn Tích hợp Hệ thống* (Học viện Công nghệ Bưu chính Viễn thông - PTIT).
- **Chủ đề 10**: Đánh giá và so sánh thực nghiệm giữa **Tight Coupling (Ghép nối chặt)** và **Loose Coupling (Ghép nối lỏng)** trên bài toán trao đổi dữ liệu đăng ký học phần và tính học phí giữa phân hệ Đào tạo (**Academic**) và phân hệ Tài chính (**Finance**).
- **Nguyên tắc kỹ thuật tối cao (Zero External Dependencies)**: Toàn bộ hệ thống được xây dựng **100% bằng Python chuẩn (Standard Library)**, không sử dụng hoặc cài đặt bất kỳ thư viện ngoài nào (không cần `pip install`, không dùng `requests`, `flask`, `pydantic`, `celery`,...).

### 3 Phiên bản kiến trúc đối chứng:

1. **Phiên bản A (`version_a_tight/`) — Tight Coupling (Ghép nối chặt)**:
   - Gọi HTTP REST trực tiếp đồng bộ từ `Academic A` sang `Finance A`.
   - Gắn cứng URL (`http://127.0.0.1:8101/...`) và đơn giá học phí (`480,000 VND`) trực tiếp trong mã nguồn `Academic A`.
   - Phụ thuộc chặt chẽ vào schema nội bộ `v1` của `Finance A`.
   - Nếu `Finance A` bị trễ (`delay_sec > timeout`) hoặc offline: `Academic A` báo lỗi, hoặc có thể tạo "hóa đơn ma" / hóa đơn trùng khi thử lại.

2. **Phiên bản B (`version_b_loose/`) — Loose Coupling (Ghép nối lỏng đa chiều)**:
   - **Location Decoupling**: Đọc URL/port từ file cấu hình ngoài `config/version_b_config.json` hoặc biến môi trường `ACADEMIC_MIDDLEWARE_URL`.
   - **Data Schema Decoupling**: Giao tiếp thông qua **Hợp đồng thông điệp chuẩn (Canonical Message Contract v1)** (`contracts/enrollment_event_v1.schema.json`).
   - **Interface Decoupling**: Tách biệt qua **Finance Adapter** (Anti-Corruption Layer), chuyển đổi từ Canonical v1 sang Schema nội bộ của Finance (`v1` hoặc `v2`).
   - **Business Rule Decoupling**: `Academic B` chỉ gửi dữ liệu đăng ký thô; `Finance B` hoàn toàn làm chủ chính sách giá, phụ phí thực hành và quy tắc miễn giảm/học bổng.
   - **Temporal Decoupling**: Giao tiếp bất đồng bộ qua **Middleware Broker** với hàng đợi bền vững **Store-and-Forward (SQLite)**, trả ngay `HTTP 202 Accepted`. Hỗ trợ Exponential Backoff Retry, Dead-Letter Queue (`DEAD_LETTER`), API tra cứu trạng thái (`GET /events/status`) và API phát lại (`POST /events/replay`).
   - **Idempotency**: `Finance B` xử lý chống trùng lặp nguyên tử (`invoices_by_event`) dựa trên `eventId` / `tx_ref`.

3. **Phiên bản C (`version_c_http_loose/`) — Đối chứng "HTTP không luôn chặt"**:
   - Sử dụng HTTP đồng bộ trực tiếp tới `Finance Adapter` (không qua Middleware Broker).
   - Vẫn đọc cấu hình ngoài (`config/version_c_config.json`), phát Canonical Event v1 và đi qua Adapter.
   - Minh chứng khoa học: HTTP đồng bộ vẫn có thể lỏng ở 4 chiều (Location, Data Schema, Interface, Business Rule); chỉ chặt ở chiều thời gian (**Temporal Coupling**).

---

## 2. CẤU TRÚC THƯ MỤC VÀ TÀI NGUYÊN (DIRECTORY STRUCTURE)

```text
D:\CK_THHT\
├── config/
│   ├── version_b_config.json             # Cấu hình độc lập mã nguồn cho Phiên bản B
│   └── version_c_config.json             # Cấu hình độc lập mã nguồn cho Phiên bản C
├── contracts/
│   └── enrollment_event_v1.schema.json   # Đặc tả Canonical Message Contract v1
├── data/
│   └── mock_enrollments.json             # Dữ liệu mẫu (sinh viên, học phần, biểu phí, miễn giảm)
├── version_a_tight/                      # PHIÊN BẢN A (TIGHT COUPLING)
│   ├── academic_a.py                     # Gọi đồng bộ, gắn cứng URL, tự tính học phí sai quy tắc
│   └── finance_a.py                      # HTTP Server nhận schema cố định, hỗ trợ delay/thay đổi schema
├── version_b_loose/                      # PHIÊN BẢN B (LOOSE COUPLING)
│   ├── academic_b.py                     # Đọc config ngoài, phát Canonical v1, tra cứu trạng thái
│   ├── middleware_broker.py              # Store-and-Forward SQLite Queue, HTTP 202, Backoff, DLQ & Replay
│   ├── finance_adapter.py                # Adapter (Anti-Corruption Layer) chuyển đổi v1 -> v1/v2
│   └── finance_b.py                      # Sở hữu quy tắc tính tiền, kiểm tra Idempotent nguyên tử
├── version_c_http_loose/                 # PHIÊN BẢN C (ĐỐI CHỨNG HTTP LOOSE)
│   └── academic_c.py                     # HTTP đồng bộ + Config ngoài + Canonical v1 + Adapter
├── experiments/
│   ├── run_4_scenarios.py                # Chạy tự động chuỗi thực nghiệm toàn diện TH0 - TH8
│   ├── show_adapter_and_status.py        # Tái lập chuyển đổi v1 -> v2 và tra cứu trạng thái sự kiện
│   └── show_replay_dlq.py                # Minh họa Dead-Letter Queue và API phát lại POST /events/replay
├── tests/
│   └── test_coupling_comparison.py       # Bộ kiểm thử tự động 14 ca (test_01 -> test_14)
├── evidence/
│   ├── screenshots/                      # Ảnh chụp màn hình minh chứng thực nghiệm
│   ├── scenario_results.txt              # Log xuất từ experiments/run_4_scenarios.py
│   └── test_results.txt                  # Log xuất từ bộ test unittest
└── docs/
    ├── Bao_cao_Chu_de_10_Coupling.md     # Báo cáo chuyên đề hoàn chỉnh
    └── Kich_ban_demo.md                  # Kịch bản thuyết trình demo trực tiếp 10-12 phút
```

---

## 3. LỆNH XÂY DỰNG, THỰC THI VÀ KIỂM THỬ (COMMANDS)

Yêu cầu môi trường: **Python 3.10 trở lên** (Đã kiểm thử trên Python 3.13 và 3.15, hệ điều hành Windows/Linux/macOS). Không cần cài đặt `pip requirements`.

### 3.1. Chạy bộ kiểm thử tự động (Unit Tests)

Bộ kiểm thử gồm **14 ca test** kiểm chứng toàn diện mọi chiều phụ thuộc và cơ chế phục hồi lỗi:

```powershell
# Chạy bộ test hiển thị chi tiết (verbose)
python -m unittest discover -s tests -v

# Chạy và lưu log UTF-8 vào thư mục evidence/
python -m unittest discover -s tests -v 2>&1 | Out-File -Encoding utf8 evidence\test_results.txt
```

### 3.2. Chạy các kịch bản thực nghiệm (Experiments)

```powershell
# 1. Chạy chuỗi thực nghiệm đầy đủ (TH0 đến TH8)
python experiments\run_4_scenarios.py

# Xuất kết quả thực nghiệm ra file UTF-8
python experiments\run_4_scenarios.py | Out-File -Encoding utf8 evidence\scenario_results.txt

# 2. Minh họa chuyển đổi Adapter và trạng thái Middleware
python experiments\show_adapter_and_status.py

# 3. Minh họa Dead-Letter Queue và phát lại sự kiện (Replay API)
python experiments\show_replay_dlq.py
```

### 3.3. Chạy từng thành phần độc lập trong nhiều Terminal

#### Khởi chạy Phiên bản A (Tight Coupling)
```powershell
# Terminal 1: Khởi động Finance A
python version_a_tight\finance_a.py --port 8101 --schema-mode v1 --delay 0.0

# Terminal 2: Academic A gửi đăng ký học phần
python -c "import json; from version_a_tight.academic_a import submit_enrollment_tight; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][0]; print(submit_enrollment_tight(d))"
```

#### Khởi chạy Phiên bản B (Loose Coupling)
```powershell
# Terminal 1: Khởi động Finance B
python version_b_loose\finance_b.py --port 8202 --schema-mode v1 --delay 0.0

# Terminal 2: Khởi động Finance Adapter
python version_b_loose\finance_adapter.py

# Terminal 3: Khởi động Middleware Broker
python version_b_loose\middleware_broker.py

# Terminal 4: Academic B gửi sự kiện, tra cứu trạng thái và phát lại DLQ
python -c "import json; from version_b_loose.academic_b import submit_enrollment_loose, get_enrollment_status; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][0]; print(submit_enrollment_loose(d)); print(get_enrollment_status(d['eventId']))"
Invoke-RestMethod -Method Post "http://127.0.0.1:8200/events/replay?eventId=EVT-2026-0001"
```

#### Khởi chạy Phiên bản C (HTTP Loose Coupling)
```powershell
# Terminal 1: Khởi động Finance B
python version_b_loose\finance_b.py --port 8302 --schema-mode v1

# Terminal 2: Khởi động Finance Adapter với config phiên bản C
python version_b_loose\finance_adapter.py --config config\version_c_config.json

# Terminal 3: Academic C gửi Canonical Event đồng bộ qua Adapter
python -c "import json; from version_c_http_loose.academic_c import submit_enrollment_http_loose; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][1]; print(submit_enrollment_http_loose(d))"
```

---

## 4. QUY TẮC PHÁT TRIỂN VÀ QUY ƯỚC MÃ NGUỒN (CONVENTIONS & GUIDELINES)

Khi phát triển thêm tính năng, sửa lỗi hoặc tái cấu trúc mã nguồn trong kho này, BẮT BUỘC tuân thủ các quy tắc sau:

### 4.1. Không thêm thư viện phụ thuộc bên ngoài
- Nghiêm cấm đưa vào các thư viện ngoài qua `pip` (như `requests`, `aiohttp`, `fastapi`, `flask`, `pydantic`, `pytest`).
- Luôn tận dụng các mô-đun chuẩn của Python:
  - Mạng / HTTP Server: `http.server.ThreadingHTTPServer`, `http.server.BaseHTTPRequestHandler`
  - HTTP Client: `urllib.request.Request`, `urllib.request.urlopen`, `urllib.error.HTTPError`, `urllib.error.URLError`
  - Cơ sở dữ liệu: `sqlite3`
  - Luồng / Đồng thời: `threading.Thread`, `threading.Lock`, `concurrent.futures.ThreadPoolExecutor`
  - Kiểm thử: `unittest`

### 4.2. Kiểu dữ liệu và phong cách mã nguồn
- Luôn sử dụng `from __future__ import annotations` ở đầu các tệp Python.
- Áp dụng type hinting đầy đủ theo chuẩn hiện đại: `dict[str, Any]`, `list[dict]`, `str | None`.
- Mã hóa ký tự: Mọi thao tác đọc/ghi tệp (I/O) và mã hóa HTTP payload **bắt buộc** chỉ định tường minh `encoding="utf-8"`.
- Tránh sửa đổi không cần thiết làm sai lệch định dạng UTF-8 trên Windows PowerShell.

### 4.3. Quy ước thuật ngữ kiến trúc chính xác
- **Store-and-Forward Queue (Hàng đợi lưu trữ và chuyển tiếp)**: Hàng đợi trong Phiên bản B nằm tại **Middleware Broker**, KHÔNG được gọi nhầm là *Transactional Outbox* (vì Transactional Outbox chuẩn phải nằm trong cơ sở dữ liệu của phân hệ gửi `Academic` và được cam kết nguyên tử cùng dữ liệu nghiệp vụ).
- **Anti-Corruption Layer (Adapter)**: `finance_adapter.py` đóng vai trò tầng bảo vệ miền nghiệp vụ của Finance B khỏi sự thay đổi của hợp đồng bên ngoài và ngược lại.
- **Idempotent Receiver**: `Finance B` duy trì bộ nhớ hoặc bảng kiểm soát `invoices_by_event` để đảm bảo nếu nhận cùng một `eventId` nhiều lần thì chỉ xuất đúng 1 hóa đơn và trả về trạng thái `IDEMPOTENT_OK`.

### 4.4. Quy tắc an toàn khi viết test và script thực nghiệm
- Tránh gắn cứng cổng mạng trong kiểm thử: Sử dụng cổng `0` (`port=0`) để hệ điều hành tự động cấp phát cổng trống khi khởi tạo server ngầm trong `test_coupling_comparison.py` và `run_4_scenarios.py`.
- Khởi chạy server nền trong tiến trình kiểm thử dưới dạng **daemon thread** (`daemon=True`) để không bị treo tiến trình khi kết thúc test.
- Khi ghi đè file cấu hình tạm thời, sử dụng kỹ thuật ghi nguyên tử (**atomic write**) qua file `.tmp` rồi `os.replace` để tránh tranh chấp truy cập (PermissionError) trên Windows.
- Khi kiểm thử DEAD_LETTER: Sự kiện sai định dạng vĩnh viễn (lệch schema, mã giảm giá không xác định) được ghi nhận `attempts == 1` và đẩy thẳng vào `DEAD_LETTER` chứ không retry vô tận.

---

## 5. BẢNG ĐỐI CHỨNG CÁC CHIỀU GHÉP NỐI (COUPLING COMPARISON MATRIX)

| Chiều phụ thuộc | Phiên bản A (Tight HTTP) | Phiên bản C (HTTP Loose) | Phiên bản B (Middleware Loose) |
|---|---|---|---|
| **Location** | **CHẶT**: Gắn cứng URL trong code | **LỎNG**: Đọc từ config JSON ngoài | **LỎNG**: Đọc từ config JSON ngoài |
| **Data Schema** | **CHẶT**: Phụ thuộc schema nội bộ `v1` | **LỎNG**: Dùng Canonical Contract v1 | **LỎNG**: Dùng Canonical Contract v1 |
| **Interface** | **CHẶT**: Trực tiếp tới REST nội bộ | **LỎNG**: Qua Adapter v1/v2 | **LỎNG**: Qua Adapter v1/v2 |
| **Business Rule** | **CHẶT**: Academic tự tính sai học phí | **LỎNG**: Finance B sở hữu biểu phí | **LỎNG**: Finance B sở hữu biểu phí |
| **Temporal** | **CHẶT**: Đồng bộ (Timeout / Chậm = Lỗi) | **CHẶT**: Đồng bộ (Finance tắt = Lỗi) | **LỎNG**: Bất đồng bộ (Store-and-Forward Queue) |
| **Xử lý sự cố** | Rớt đơn hoặc tạo hóa đơn trùng / ma | Báo lỗi ngay lập tức về Academic C | HTTP 202, Backoff Retry, DLQ, Replay API |
