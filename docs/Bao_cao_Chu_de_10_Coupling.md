<div align="center">

**HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG**  
**HỌC PHẦN: NHẬP MÔN TÍCH HỢP HỆ THỐNG**  
**BÀI TẬP LỚN CUỐI KỲ**

# HỒ SƠ PHÂN TÍCH, THIẾT KẾ VÀ THỰC NGHIỆM
## CHỦ ĐỀ 10: ĐÁNH GIÁ TIGHT COUPLING VÀ LOOSE COUPLING TRONG THIẾT KẾ TÍCH HỢP
**Bài toán đối chứng Academic → Finance qua ba phiên bản kiến trúc (Tight HTTP vs Loose HTTP vs Middleware Store-and-Forward)**

| Thông tin nhóm thực hiện | Chi tiết |
|---|---|
| **Nhóm thực hiện** | `Nhóm 14` |
| **Thành viên 1 (Nhóm trưởng)** | `Đào Xuân Hoàng – B24DCCC124` |
| **Thành viên 2** | `Nguyễn Đức Minh – B24DCCC200` |
| **Thành viên 3** | `Mai Đức Duy – B24DCCC092` |
| **Giảng viên hướng dẫn** | `Nguyễn Huy Trung` |
| **Repository mã nguồn** | `https://github.com/DaoXuanHoang-PTIT/CK_THHT10.git` |

*Hà Nội, tháng 12/2026*

</div>

---

## MỤC LỤC

- [PHẦN MỞ ĐẦU](#phần-mở-đầu)
- [CHƯƠNG 1. CƠ SỞ LÝ THUYẾT VỀ COUPLING, COHESION VÀ CÁC CHIỀU PHỤ THUỘC](#chương-1-cơ-sở-lý-thuyết-về-coupling-cohesion-và-các-chiều-phụ-thuộc)
- [CHƯƠNG 2. KHẢO SÁT DỮ LIỆU GIẢ LẬP VÀ RÀNG BUỘC NGHIỆP VỤ](#chương-2-khảo-sát-dữ-liệu-giả-lập-và-ràng-buộc-nghiệp-vụ)
- [CHƯƠNG 3. THIẾT KẾ KIẾN TRÚC, GIAO DIỆN VÀ CHUYỂN ĐỔI CÁC PHIÊN BẢN](#chương-3-thiết-kế-kiến-trúc-giao-diện-và-chuyển-đổi-các-phiên-bản)
- [CHƯƠNG 4. THỰC NGHIỆM CÁC TÌNH HUỐNG, KIỂM THỬ VÀ ĐÁNH GIÁ PHỤ THUỘC](#chương-4-thực-nghiệm-các-tình-huống-kiểm-thử-và-đánh-giá-phụ-thuộc)
- [CHƯƠNG 5. ĐÁNH ĐỔI (TRADE-OFFS), VẬN HÀNH VÀ GIÁM SÁT PHIÊN BẢN B](#chương-5-đánh-đổi-trade-offs-vận-hành-và-giám-sát-phiên-bản-b)
- [TỔNG KẾT](#tổng-kết)
- [TÀI LIỆU THAM KHẢO](#tài-liệu-tham-khảo)
- [PHỤ LỤC A. HƯỚNG DẪN CÀI ĐẶT VÀ CHẠY LẠI DEMO (README)](#phụ-lục-a-hướng-dẫn-cài-đặt-và-chạy-lại-demo-readme)
- [PHỤ LỤC B. DANH MỤC MÃ NGUỒN, CẤU HÌNH VÀ HỢP ĐỒNG](#phụ-lục-b-danh-mục-mã-nguồn-cấu-hình-và-hợp-đồng)
- [PHỤ LỤC C. DANH SÁCH MINH CHỨNG VÀ CÔNG CỤ HỖ TRỢ](#phụ-lục-c-danh-sách-minh-chứng-và-công-cụ-hỗ-trợ)

---

## PHẦN MỞ ĐẦU

### 1. Giới thiệu bài toán
Trong hệ thống thông tin của một trường đại học (giả lập), phân hệ **Đào tạo (`Academic`)** quản lý hoạt động đăng ký học phần của sinh viên, còn phân hệ **Tài chính (`Finance`)** quản lý biểu phí, chính sách miễn giảm/học bổng và ghi nhận công nợ học phí. Khi sinh viên đăng ký học phần, thông tin cần được chuyển từ `Academic` sang `Finance` để tính tiền và xuất hóa đơn.

Đề tài xây dựng và đối chứng **ba phiên bản chạy thực tế bằng Python chuẩn** cho cùng bài toán `Academic → Finance`:
- **Phiên bản A (`version_a_tight/`) — Tight Coupling**: Gọi HTTP API trực tiếp, gắn cứng URL đích, gắn cứng schema nội bộ `v1`, tự tính học phí bằng đơn giá cố định trong `Academic A` và xử lý đồng bộ.
- **Phiên bản B (`version_b_loose/`) — Loose Coupling**: Sử dụng **hợp đồng thông điệp chuẩn (`Canonical Contract v1`)**, **cấu hình địa chỉ ngoài mã nguồn (`version_b_config.json`)**, **hàng đợi store-and-forward (SQLite)** trong **Middleware Broker** (`HTTP 202 Accepted`, exponential backoff Retry, `DEAD_LETTER`, `POST /events/replay`) và **Finance Adapter** để tách biệt cấu trúc dữ liệu nội bộ. *(Lưu ý thuật ngữ: Transactional Outbox chuẩn nằm trong CSDL của bên gửi `Academic` và ghi cùng transaction với dữ liệu nghiệp vụ; hàng đợi của nhóm nằm trong `Middleware` nên là hàng đợi store-and-forward.)*
- **Phiên bản C (`version_c_http_loose/`) — Đối chứng HTTP Loose**: Vẫn gọi HTTP đồng bộ trực tiếp tới `Finance Adapter` (không qua Middleware), nhưng đọc địa chỉ từ cấu hình ngoài (`version_c_config.json`), phát `Canonical Event v1` và đi qua Adapter — dùng để tách biệt tác động của **giao thức** khỏi tác động của **thiết kế hợp đồng**.

### 2. Mục tiêu đề tài
1. Trình bày cơ sở lý thuyết về **Coupling**, **Cohesion**, **5 chiều phụ thuộc** (giao diện, cấu trúc dữ liệu, vị trí dịch vụ, thời điểm hoạt động, quy tắc nghiệp vụ) và ảnh hưởng đến thay đổi, bảo trì, mở rộng.
2. Xây dựng mô hình thử nghiệm chạy lại được với trao đổi thông điệp HTTP/JSON thực tế giữa các tiến trình độc lập.
3. Thực nghiệm trực tiếp 4 tình huống biến động (**đổi địa chỉ đích**, **đổi cấu trúc trường dữ liệu**, **độ trễ phản hồi**, **trạng thái `Finance`**) kèm các ca mở rộng (**`CONTRACT_VIOLATION`**, **`DEAD_LETTER` + `POST /events/replay`**, **Middleware sập & SQLite bền vững**, **đối chứng Phiên bản C**) và khẳng định *"Không kết luận phương thức HTTP luôn chặt và Message Queue luôn lỏng"*.
4. Cung cấp bảng đánh giá **thành phần cần sửa – lỗi phát sinh – khả năng tiếp nhận yêu cầu**, đánh giá từng loại phụ thuộc thực tế và phân tích **đánh đổi** về độ phức tạp và nhất quán dữ liệu của Phiên bản B.

### 3. Kiến thức vận dụng

| Kiến thức học phần | Vận dụng trong đề tài | Chương |
|---|---|---|
| **Coupling & Cohesion** | Đánh giá mức phụ thuộc theo 5 chiều; gom quy tắc tài chính về đúng chủ sở hữu `Finance` | Chương 1, 2 |
| **Tích hợp dữ liệu** | Hợp đồng `Canonical Contract v1`, ánh xạ `Adapter (v1 ↔ v2)`, chống trùng idempotency theo `eventId` | Chương 2, 3 |
| **Tích hợp ứng dụng** | HTTP đồng bộ vs HTTP `202 Accepted` kèm polling `get_enrollment_status`, chặn `400 CONTRACT_VIOLATION` & `409 EVENT_ID_CONFLICT` | Chương 3, 4 |
| **Middleware & Kiến trúc** | Hàng đợi store-and-forward (SQLite), exponential backoff Retry, `DEAD_LETTER`, `POST /events/replay` | Chương 3, 5 |
| **Kiểm thử & Đánh giá** | Kịch bản đối chứng `TH0–TH8` (`run_4_scenarios.py`), bộ `unittest` 14 ca, ma trận truy vết | Chương 4, Tổng kết |

### 4. Phạm vi và nguyên tắc thực hiện
- **Trong phạm vi**: Trao đổi đăng ký học phần – tính học phí giữa `Academic` và `Finance` qua phiên bản A, C, B; thử nghiệm 4 tình huống gốc + tình huống ngoại lệ/phục hồi; phân tích đánh đổi.
- **Ngoài phạm vi**: Giao diện web, xác thực JWT/TLS, CSDL phân tán cho Finance B, hủy đăng ký học phần (nêu ở hướng phát triển).
- **Dữ liệu giả lập**: Toàn bộ thông tin trong [mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json) là dữ liệu giả lập.

### 5. Cấu trúc hồ sơ và đối chiếu yêu cầu đề bài

| Yêu cầu của đề (Chủ đề 10 & Hướng dẫn chung) | Vị trí trong hồ sơ | Tệp mã nguồn / Minh chứng tương ứng |
|---|---|---|
| Coupling, Cohesion, 5 chiều phụ thuộc, tác động bảo trì/mở rộng | Chương 1 (1.1–1.3) | [Bao_cao_Chu_de_10_Coupling.md](file:///d:/CK_THHT/docs/Bao_cao_Chu_de_10_Coupling.md) |
| Phiên bản A (HTTP gắn cứng cấu hình/định dạng) | Chương 3 (3.1) | [academic_a.py](file:///d:/CK_THHT/version_a_tight/academic_a.py), [finance_a.py](file:///d:/CK_THHT/version_a_tight/finance_a.py) |
| Phiên bản B (Contract ổn định, config ngoài, Middleware + Adapter) | Chương 3 (3.2–3.4) | [academic_b.py](file:///d:/CK_THHT/version_b_loose/academic_b.py), [middleware_broker.py](file:///d:/CK_THHT/version_b_loose/middleware_broker.py), [finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py), [finance_b.py](file:///d:/CK_THHT/version_b_loose/finance_b.py) |
| Không kết luận HTTP luôn chặt và Message Queue luôn lỏng | Chương 1 (1.4), Chương 4 (TH6, TH8) | [academic_c.py](file:///d:/CK_THHT/version_c_http_loose/academic_c.py), `test_06`, `test_12` |
| Thử 4 tình huống + bảng thành phần cần sửa, lỗi, khả năng tiếp nhận | Chương 4 (4.1–4.3) | [run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py), [02_4_scenarios_comparison.png](file:///d:/CK_THHT/evidence/screenshots/02_4_scenarios_comparison.png), [02b_summary_table_acb.png](file:///d:/CK_THHT/evidence/screenshots/02b_summary_table_acb.png) |
| Kiểm thử tình huống lỗi/ngoại lệ | Chương 4 (4.2, 4.4) | [test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py) (`14/14 OK`) |
| Đánh đổi độ phức tạp và nhất quán dữ liệu của Phiên bản B | Chương 5 | [03_adapter_and_queue_status.png](file:///d:/CK_THHT/evidence/screenshots/03_adapter_and_queue_status.png), [05_replay_dead_letter.png](file:///d:/CK_THHT/evidence/screenshots/05_replay_dead_letter.png) |

### 6. Tổ chức nhóm 3 thành viên và phân công

> **Nguyên tắc làm việc nhóm**: Cả 3 thành viên đều hiểu rõ kiến trúc 3 phiên bản (A, C, B), 5 chiều phụ thuộc, luồng dữ liệu qua Middleware/Adapter và tự chạy lại được toàn bộ demo trước khi bảo vệ.

| Thành viên | Vai trò | Phụ trách hồ sơ | Phụ trách mã nguồn & minh chứng |
|---|---|---|---|
| **Thành viên 1** *(Nhóm trưởng)*<br/>`Đào Xuân Hoàng – B24DCCC124` | Kiến trúc sư tích hợp & Xây dựng Phiên bản B, C | - Phần Mở đầu, Chương 1 (Lý thuyết & phản biện HTTP/Queue), Chương 3 (Thiết kế Phiên bản B & C), Chương 5 (Đánh đổi & vận hành), Tổng kết.<br/>- Hợp nhất và đối soát báo cáo. | - [enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json), [version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json), [version_c_config.json](file:///d:/CK_THHT/config/version_c_config.json)<br/>- [middleware_broker.py](file:///d:/CK_THHT/version_b_loose/middleware_broker.py), [finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py), [finance_b.py](file:///d:/CK_THHT/version_b_loose/finance_b.py), [academic_b.py](file:///d:/CK_THHT/version_b_loose/academic_b.py), [academic_c.py](file:///d:/CK_THHT/version_c_http_loose/academic_c.py)<br/>- Minh chứng #3, #5 |
| **Thành viên 2**<br/>`Nguyễn Đức Minh – B24DCCC200` | Phát triển Phiên bản A, Dữ liệu giả lập & Kiểm tra lỗi | - Chương 2 (Khảo sát dữ liệu giả lập, từ điển dữ liệu, ranh giới sở hữu), Chương 3 (3.1 Phiên bản A), Phụ lục A (`README.md`).<br/>- Rà soát chéo mã nguồn và báo cáo. | - [mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json)<br/>- [academic_a.py](file:///d:/CK_THHT/version_a_tight/academic_a.py), [finance_a.py](file:///d:/CK_THHT/version_a_tight/finance_a.py)<br/>- [README.md](file:///d:/CK_THHT/README.md)<br/>- Minh chứng #1 |
| **Thành viên 3**<br/>`Mai Đức Duy – B24DCCC092` | Thực nghiệm, Kiểm thử 14 ca & Bằng chứng | - Chương 4 (Kịch bản `TH0–TH8`, bảng tổng hợp, ma trận `R01–R14`), Phụ lục B & C, [Kich_ban_demo.md](file:///d:/CK_THHT/docs/Kich_ban_demo.md).<br/>- Chạy thực nghiệm trên Windows PowerShell và chụp ảnh. | - [run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py), [show_adapter_and_status.py](file:///d:/CK_THHT/experiments/show_adapter_and_status.py), [show_replay_dlq.py](file:///d:/CK_THHT/experiments/show_replay_dlq.py)<br/>- [test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py)<br/>- Minh chứng #2, #2b, #4 |

### 7. Tổng quan hệ thống thử nghiệm

| Phiên bản | Thành phần | Công nghệ | Vai trò |
|---|---|---|---|
| **A (Tight)** | `academic_a.py` | Python `urllib.request` | Gắn cứng URL (`:8101`), đơn giá `480k`, schema `v1`, gọi đồng bộ timeout `1.0s` |
| **A (Tight)** | `finance_a.py` | `ThreadingHTTPServer` | Nhận `POST /api/v1/tuition/charge`, hỗ trợ `--schema-mode`, `--delay`, `POST /admin/delay` |
| **C (HTTP Loose)** | `academic_c.py` | Python `urllib.request` + JSON Config | Đọc `adapter_url` từ config ngoài/env, gửi Canonical `v1` đồng bộ thẳng tới Adapter |
| **B (Loose)** | `academic_b.py` | Python `urllib.request` + JSON Config | Đọc `middleware_url`/`status_url` từ config ngoài/env, phát Canonical `v1`, tra `get_enrollment_status` |
| **B (Loose)** | `middleware_broker.py` | `ThreadingHTTPServer` + `sqlite3` + Worker | Validate `v1`, lưu hàng đợi store-and-forward (SQLite), trả `HTTP 202`, Retry exponential backoff, `DEAD_LETTER`, `/events/replay`, `/health` (`worker_alive`) |
| **B / C** | `finance_adapter.py` | `ThreadingHTTPServer` + JSON Config | Đọc `finance_url` & `target_internal_schema` từ config, chuyển đổi `Canonical v1 → Internal v1/v2` |
| **B / C** | `finance_b.py` | `ThreadingHTTPServer` + `threading.Lock` | Tự tính học phí, kiểm tra `programType`/`discountCode`, idempotent nguyên tử theo `eventId`, hỗ trợ `/admin/delay` |

---

## CHƯƠNG 1. CƠ SỞ LÝ THUYẾT VỀ COUPLING, COHESION VÀ CÁC CHIỀU PHỤ THUỘC

### 1.1. Coupling và Cohesion
- **Coupling (Liên kết phụ thuộc)**: Mức độ mà một thành phần biết và phụ thuộc vào chi tiết nội bộ của thành phần khác. Coupling càng chặt (*Tight Coupling*), thay đổi ở một bên càng dễ gây đứt gãy dây chuyền ở bên kia \[1\], \[2\].
- **Cohesion (Tính gắn kết nội bộ)**: Mức độ các trách nhiệm bên trong một thành phần phục vụ đúng một mục tiêu nghiệp vụ. Đánh giá từng thành phần trong dự án \[1\], \[2\]:
  - **`Academic A` có Cohesion thấp**: Ngoài nhiệm vụ đăng ký học phần, `Academic A` còn ôm công thức tính tiền `480,000đ/tín chỉ` của `Finance` và tự đóng gói cấu trúc trường nội bộ `v1`.
  - **`Finance B` có Cohesion cao**: Sở hữu trọn vẹn chính sách đơn giá, phí thực hành, tỷ lệ miễn giảm, kiểm tra mã chính sách hợp lệ và lưu hóa đơn idempotent.
  - **`Finance Adapter` và `Middleware Broker` đạt Cohesion cao (đơn trách nhiệm)**: `Adapter` chỉ làm nhiệm vụ ánh xạ schema (`v1 ↔ v2`); `Middleware Broker` chỉ làm nhiệm vụ kiểm tra hợp đồng, lưu hàng đợi store-and-forward (SQLite), retry và chuyển `DEAD_LETTER`.

### 1.2. Năm chiều phụ thuộc giữa các ứng dụng

| Chiều phụ thuộc | Câu hỏi nhận diện | Biểu hiện Tight Coupling (Phiên bản A) | Giải pháp giảm phụ thuộc (Phiên bản B) |
|---|---|---|---|
| **1. Giao diện (Interface Coupling)** | Hai bên gọi nhau qua API/lệnh cụ thể nào? | Gọi thẳng endpoint nội bộ `/api/v1/tuition/charge` với tham số cố định | Giao tiếp qua endpoint hợp đồng `/events/enrollment` và `Adapter` che giấu giao diện nội bộ của `Finance B` |
| **2. Cấu trúc dữ liệu (Data Schema Coupling)** | Hai bên dùng chung tên trường và định dạng nào? | Dùng trực tiếp tên trường nội bộ (`ma_sv`, `ho_ten`, `so_tin_chi`); đổi tên gây `HTTP 400` | Dùng `AcademicEnrollmentEvent_v1` chuẩn hóa; `Finance Adapter` dịch sang `v1` hoặc `v2` (`learner_code`, `subjects`) |
| **3. Vị trí dịch vụ (Location Coupling)** | Bên gửi tìm bên nhận bằng cách nào? | Gắn cứng `HARDCODED_FINANCE_A_URL` (`:8101`) trong code | `Academic B` đọc file config ngoài hoặc biến môi trường (`ACADEMIC_MIDDLEWARE_URL`); `Middleware` và `Adapter` đọc URL từ file cấu hình ngoài [version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json) |
| **4. Thời điểm hoạt động (Temporal Coupling)** | Bên nhận có phải online và phản hồi ngay không? | Gọi HTTP đồng bộ (`timeout = 1.0s`); `Finance A` chậm hoặc tắt thì `Academic A` từ chối đơn | `Middleware Broker` lưu hàng đợi store-and-forward (SQLite), trả `HTTP 202` và tự Retry theo exponential backoff |
| **5. Quy tắc nghiệp vụ (Business Rule Coupling)** | Bên gửi có biết và tính hộ logic bên nhận không? | `Academic A` tự nhân `480,000đ/TC`, bỏ sót hệ CLC/phí lab/học bổng | `Academic B` chỉ gửi sự kiện thô (`programType`, `discountCode`, `courses[]`); `Finance B` tự tính tiền |

### 1.3. Ảnh hưởng đến thay đổi, bảo trì và mở rộng
- **Thay đổi (Changeability)**: Ở Phiên bản A, đổi cổng mạng hay đổi tên một trường JSON buộc phải sửa code và triển khai lại `Academic A`. Ở Phiên bản B, đổi cổng chỉ sửa cấu hình JSON; đổi schema nội bộ `Finance B` chỉ sửa `Adapter`.
- **Bảo trì (Maintainability)**: Khi quy tắc giá bị sao chép sang `Academic A`, biểu phí mới gây sai lệch số tiền âm thầm (`3,360,000` vs `5,155,000 VND`).
- **Mở rộng (Extensibility)**: Hiện tại `Middleware Broker` mới chuyển tiếp tới một đích duy nhất (`adapter_url`), chưa cài đặt publish/subscribe. **Nếu mở rộng Middleware thành nhiều subscriber (pub/sub), một dịch vụ mới như `Notification` có thể nhận bản sao sự kiện mà không cần sửa mã nguồn `Academic B`** \[3\], \[4\].

### 1.4. Phân tích phản biện: Không kết luận HTTP luôn chặt và Message Queue luôn lỏng
Mức độ Coupling không tự động quyết định bởi giao thức truyền tải mà bởi **cách thiết kế hợp đồng, cấu hình và ranh giới nghiệp vụ** \[3\], \[4\]:

| Giao thức / Cơ chế | Thiết kế Tight Coupling | Thiết kế Loose Coupling |
|---|---|---|
| **HTTP / REST** | Gọi đồng bộ URL gắn cứng, gửi payload nội bộ không Adapter, nhúng công thức bên nhận *(Phiên bản A)*. | Đọc URL từ config ngoài, dùng Canonical Contract + Adapter *(Phiên bản C: `TH8`, `test_12`)*; hoặc trả `HTTP 202 Accepted` kèm tra trạng thái `get_enrollment_status` *(biên Academic B → Middleware)*. |
| **Message Queue / Broker** | Đẩy payload lệch hoặc phụ thuộc cấu trúc nội bộ của bên nhận lên hàng đợi *(Phiên bản B khi Adapter cấu hình lệch `v1 → v2` ở `TH6`, `test_06`)*. | Producer phát Canonical Event chuẩn hóa, Consumer tách nghiệp vụ qua Adapter và đảm bảo idempotency. |

**Bằng chứng thực nghiệm hai chiều**:
1. **Chiều Queue vẫn có thể hỏng/chặt (`TH6`, `test_06`)**: Dù đi qua hàng đợi Middleware, khi `Adapter` xuất payload `v1` tới `Finance B` dùng schema `v2`, thông điệp vẫn lỗi `HTTP 400 INTERNAL_SCHEMA_MISMATCH` và rơi vào `DEAD_LETTER`.
2. **Chiều HTTP vẫn có thể lỏng (`TH8`, `test_12` — Phiên bản C)**: `Academic C` dùng **HTTP đồng bộ** tới `Adapter` nhưng nhờ config ngoài + Canonical Contract + Adapter, Phiên bản C vẫn **tính đúng `5,155,000 VND`, chịu được đổi địa chỉ và đổi schema `v2`**; chỉ chiều **Temporal** (độ trễ cao, Finance tắt) mới phụ thuộc vào việc có Middleware.

---

## CHƯƠNG 2. KHẢO SÁT DỮ LIỆU GIẢ LẬP VÀ RÀNG BUỘC NGHIỆP VỤ

### 2.1. Dữ liệu giả lập và chính sách học phí
Toàn bộ dữ liệu thử nghiệm lưu tại [mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json):

| Mã sự kiện (`eventId`) | Mã SV | Họ tên (Giả lập) | Hệ đào tạo | Miễn giảm | Học phần (Tín chỉ, Lab) | Học phí đúng (`Finance B`) |
|---|---|---|---|---|---|---|
| `EVT-2026-0001` | `SV001` | Nguyen Van An (Gia lap) | `CHINH_QUY` (`480,000đ/TC`) | `NONE` (0%) | `IT305` (3 TC, Lab), `GE102` (2 TC, No Lab) | `2,400,000 + 250,000 = 2,650,000 VND` |
| `EVT-2026-0002` | `SV002` | Tran Thi Binh (Gia lap) | `CHAT_LUONG_CAO` (`950,000đ/TC`) | `HOC_BONG_30` (30%) | `IT201` (4 TC, Lab), `IT301` (3 TC, Lab) | `6,650,000 - 1,995,000 + 500,000 = 5,155,000 VND` |
| `EVT-2026-0003` | `SV003` | Le Hoang Cuong (Gia lap) | `CHINH_QUY` (`480,000đ/TC`) | `CHINH_SACH_50` (50%) | `IT305` (3 TC, Lab) | `1,440,000 - 720,000 + 250,000 = 970,000 VND` |

### 2.2. Từ điển dữ liệu và khóa liên kết

**Hợp đồng `AcademicEnrollmentEvent_v1`** ([enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json)) \[7\]:

| Trường | Kiểu | Bắt buộc | Ý nghĩa & Ràng buộc thực tế |
|---|---|---|---|
| `schemaVersion` | `string` (`"1.0"`) | Có | Phiên bản hợp đồng |
| `eventId` | `string` | Có | Khóa chống trùng idempotency; trùng `eventId` nhưng khác payload bị Middleware chặn `HTTP 409 EVENT_ID_CONFLICT` |
| `studentId`, `studentName` | `string` | Có | Định danh sinh viên giả lập |
| `programType` | `enum` (`CHINH_QUY`, `CHAT_LUONG_CAO`) | Có | Hệ đào tạo; giá trị lạ bị `Finance B` trả `400 UNKNOWN_PROGRAM_TYPE` |
| `discountCode` | `string` | Có | Mã chính sách miễn giảm; mã không có trong bảng giá (vd `HOC_BONG30`) bị `Finance B` từ chối `HTTP 400 UNKNOWN_DISCOUNT_CODE` → `DEAD_LETTER` |
| `semester` | `string` | Có | Học kỳ (`"2026-1"`) |
| `courses[]` | `array<object>` | Có (`minItems=1`) | Mỗi phần tử là object gồm `courseCode` (string khác rỗng), `credits` (int thực sự, loại trừ `bool` > 0), `hasLab` (`bool`) |

**Bảng lưu trạng thái hàng đợi SQLite (`events` trong `middleware_broker.py`):**
- `event_id (TEXT PK)`, `payload_json (TEXT)`, `status (QUEUED | RETRY_PENDING | DELIVERED | DEAD_LETTER)`, `attempts (INTEGER)`, `last_error (TEXT)`, `result_json (TEXT)`, `created_at (REAL)`, `updated_at (REAL)`, `next_attempt_at (REAL)`.

### 2.3. So sánh ranh giới sở hữu dữ liệu (Business Rule Coupling)
- **Phiên bản A**: `Academic A` tự tính `total_credits * 480000` nên với `SV002` gửi sang `3,360,000 VND` — sai lệch `1,795,000 VND` so với số đúng `5,155,000 VND`.
- **Phiên bản B & C**: `Academic` không tính tiền; `Finance B` tính đúng `5,155,000 VND` và trả hóa đơn ổn định `INV-B-{eventId}`.

### 2.4. Minh chứng 1 — Hợp đồng thông điệp chuẩn và Cấu hình ngoài mã nguồn
![Minh chứng 1: Cấu hình ngoài mã nguồn và Hợp đồng Canonical v1](../evidence/screenshots/01_contract_and_config.png)

---

## CHƯƠNG 3. THIẾT KẾ KIẾN TRÚC, GIAO DIỆN VÀ CHUYỂN ĐỔI CÁC PHIÊN BẢN

### 3.1. Kiến trúc Phiên bản A (Tight Coupling) và Phiên bản C (HTTP Loose)
```mermaid
flowchart LR
    subgraph VerA["Phiên bản A (Tight Coupling)"]
        ACA["Academic A<br/>- HARDCODED URL :8101<br/>- Giá 480k + Payload v1<br/>- HTTP đồng bộ timeout 1s"]
        FINA["Finance A<br/>POST /api/v1/tuition/charge<br/>(v1/v2, delay)"]
        ACA -- "HTTP POST đồng bộ" --> FINA
    end

    subgraph VerC["Phiên bản C (HTTP Loose - Đối chứng)"]
        CFGC[("version_c_config.json")]
        ACC["Academic C<br/>- Chỉ gửi Canonical v1"]
        ADPC["Finance Adapter<br/>(v1 -> v1/v2)"]
        FINC["Finance B"]
        CFGC -.-> ACC
        CFGC -.-> ADPC
        ACC -- "HTTP POST đồng bộ" --> ADPC
        ADPC --> FINC
    end
```

*(Ghi chú thiết kế Phiên bản A: hàm `submit_enrollment_tight` nhận tham số `finance_url` chỉ để script thực nghiệm mô phỏng khi server chạy trên cổng động; trong vận hành mặc định, `Academic A` dùng hằng số `HARDCODED_FINANCE_A_URL` gắn cứng trong mã nguồn.)*

### 3.2. Kiến trúc Phiên bản B (Loose Coupling)
```mermaid
flowchart LR
    CFG[("version_b_config.json")]
    ACB["Academic B<br/>(academic_b.py)<br/>- Gửi Canonical v1<br/>- Polling get_enrollment_status"]
    MW["Middleware Broker<br/>(middleware_broker.py)<br/>SQLite Store-and-Forward Queue"]
    ADP["Finance Adapter<br/>(finance_adapter.py)<br/>- Map Canonical v1 -> v1/v2"]
    FINB["Finance B<br/>(finance_b.py)<br/>- Tính tiền & Idempotent"]

    CFG -. "middleware_url / status_url (+env)" .-> ACB
    CFG -. "adapter_url, backoff, max_retries" .-> MW
    CFG -. "finance_url, target_internal_schema" .-> ADP
    ACB -- "1. POST /events/enrollment (HTTP 202)" --> MW
    ACB -. "GET /events/status" .-> MW
    MW -- "2. Backoff Retry Worker" --> ADP
    ADP -- "3. Internal Schema" --> FINB
```

*(Lưu ý phụ thuộc mới: `Academic B` không phụ thuộc trực tiếp thời điểm hoạt động của `Finance B`, nhưng **phụ thuộc vào `Middleware Broker`**. Nếu Middleware sập, `Academic B` sẽ bị từ chối yêu cầu mới; khi Middleware khởi động lại, các sự kiện cũ vẫn còn nguyên nhờ tệp SQLite store-and-forward — kiểm chứng ở `TH7`, `test_10`.)*

**Hình 3. Sequence diagram luồng xử lý khi Finance chậm / tắt rồi phục hồi (kèm nhánh hết lượt thử `DEAD_LETTER`):**
```mermaid
sequenceDiagram
    autonumber
    participant A as Academic B
    participant M as Middleware Broker (SQLite Store-and-Forward)
    participant D as Finance Adapter
    participant F as Finance B

    Note over F: Finance B đang nghẽn (delay 1.5s) hoặc tắt (Offline)
    A->>M: POST /events/enrollment (Canonical v1)
    M->>M: Validate Contract v1 & INSERT status='QUEUED'
    M-->>A: HTTP 202 Accepted (~27ms)

    loop Backoff Retry (0.3s x 2^(n-1), tối đa 10s, max_retries=10)
        M->>D: POST /adapter/charge
        D->>F: POST /finance/internal/bill
        F--xD: Timeout / ConnectionRefused
        D-->>M: HTTP 503 FINANCE_UNAVAILABLE
        alt Chưa hết max_retries
            M->>M: status='RETRY_PENDING', next_attempt_at = now + backoff
        else Hết max_retries hoặc HTTP 400
            M->>M: status='DEAD_LETTER' (phát lại bằng POST /events/replay)
        end
    end

    Note over F: Finance B hết nghẽn / khởi động lại đúng cổng
    M->>D: Retry tự động khi đến next_attempt_at
    D->>F: Chuyển đổi v1 -> v2 & gửi sang Finance B
    F-->>D: HTTP 200 BILLED hoặc IDEMPOTENT_OK
    D-->>M: HTTP 200
    M->>M: Cập nhật status='DELIVERED' (Eventual Consistency)
```

### 3.3. Đặc tả chuyển đổi dữ liệu tại Adapter (`Canonical v1 → Finance B v2`)
Hàm `transform_canonical_to_internal` trong [finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py) thực hiện ánh xạ khi `Finance B` nâng cấp schema nội bộ từ `v1` sang `v2`:

| Trường từ `Canonical Contract v1` | Trường đích `Finance B (schema v2)` | Quy tắc chuyển đổi |
|---|---|---|
| `eventId` | `tx_ref` | Giữ nguyên làm khóa idempotency và sinh `INV-B-{tx_ref}` |
| `studentId` | `learner_code` | Đổi tên trường |
| `programType` | `study_track` | Đổi tên trường |
| `discountCode` | `waiver_code` | Đổi tên trường |
| `courses[].courseCode` | `subjects[].code` | Ánh xạ từng phần tử mảng |
| `courses[].credits` | `subjects[].credit_units` | Ép kiểu `int` |
| `courses[].hasLab` | `subjects[].practice_lab` | Ép kiểu `bool` |

*(Ghi chú: Đề bài yêu cầu thử thay đổi cấu trúc một trường dữ liệu; `schema v2` trong dự án đổi cả 5 trường ở mức nặng hơn đề yêu cầu — ngay cả khi chỉ đổi 1 trường, Phiên bản A vẫn hỏng với `HTTP 400`, còn Phiên bản B vẫn chỉ cần sửa Adapter.)*

### 3.4. Xử lý ngoại lệ, Backoff Retry, Idempotency và Dead-Letter Queue
1. **Kiểm tra hợp đồng tại biên (`CONTRACT_VIOLATION`)**: `validate_canonical_event()` kiểm tra chặt kiểu dữ liệu (từ chối body không phải JSON object, `courses` rỗng hoặc phần tử không phải object, `credits` là `bool` như `true`, `courseCode` là số) và trả ngay `HTTP 400` tại cả `Middleware` lẫn `Finance Adapter` (bảo vệ cả Phiên bản C gọi thẳng Adapter).
2. **Xung đột `eventId` (`EVENT_ID_CONFLICT`)**: Nếu gửi trùng `eventId` với payload giống hệt, Middleware trả `HTTP 202 (created=false)`; nếu gửi trùng `eventId` nhưng **khác nội dung**, cả Middleware và `Finance B` (kiểm tra `fingerprints`) đều chặn với **`HTTP 409 EVENT_ID_CONFLICT`** (chống mất đơn âm thầm) \[6\].
3. **Exponential Backoff & Dead-Letter (`DEAD_LETTER` + `/events/replay`)**: Khi lỗi tạm thời (`503`, timeout), `next_attempt_at` tăng dần (`0.3 → 0.6 → 1.2 → 2.4 → 4.8 → 9.6 → 10s`, `max_retries=10`, chịu gián đoạn ~`50s`). Khi quá `max_retries` hoặc gặp `HTTP 400` (`INTERNAL_SCHEMA_MISMATCH`, `UNKNOWN_DISCOUNT_CODE`), sự kiện chuyển sang `DEAD_LETTER` với **đúng số `attempts` thực tế** (vd `attempts=1` ở lỗi 400) và có thể phát lại qua `POST /events/replay?eventId=...`.
4. **Độ bền luồng Worker (`worker_alive`)**: `_deliver_one` và `_worker_loop` bắt mọi `Exception` (kể cả `ValueError` khi thiếu `http://` hoặc `JSONDecodeError` khi phản hồi không phải JSON), ghi `last_error` (`ADAPTER_URL_MISSING` nếu URL rỗng) mà **không bao giờ làm chết worker thread**; `/health` báo `"worker_alive": true`.
5. **Idempotency nguyên tử tại Finance B**: Trong `with state.lock:`, `Finance B` tăng `received_count[tx_id]`, kiểm tra `invoices_by_event` và tạo hóa đơn `INV-B-{tx_id}` trong cùng khối khóa, trả `BILLED` lần đầu và `IDEMPOTENT_OK` cho mọi request trùng/retry \[3\], \[5\].

---

## CHƯƠNG 4. THỰC NGHIỆM CÁC TÌNH HUỐNG, KIỂM THỬ VÀ ĐÁNH GIÁ PHỤ THUỘC

### 4.1. Thiết kế các tình huống thực nghiệm
Script [run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py) chạy thực tế qua các HTTP server độc lập trên `127.0.0.1`:
- **TH0 (Baseline)**: Gửi đơn `SV002` kiểm chứng *Business Rule Coupling*.
- **TH1 (Đổi địa chỉ đích)**: Chuyển `Finance A` và `Finance B` sang cổng mới; Phiên bản B chỉ sửa `finance_url` trong file cấu hình.
- **TH2 (Đổi cấu trúc trường `v1 → v2`)**: `Finance A` và `Finance B` nâng cấp `schema_mode="v2"`; Phiên bản B dùng hàm ánh xạ `v2` trong `finance_adapter.py` + đổi `target_internal_schema` trong config (`Academic B` và `Middleware` giữ nguyên).
- **TH3 (Độ trễ phản hồi `1.5s > 0.6s`)**: Quan sát `Finance A` lập hóa đơn "ma" và lập 2 hóa đơn khi gửi lại, so với `Finance B` chỉ lập đúng 1 hóa đơn.
- **TH4 (Finance tắt → bật lại)**: `Finance B` (và `Finance A`) được **bật lại đúng cổng cũ, không sửa file cấu hình** (đối chiếu **SHA-256** file config trước và sau khi phục hồi).
- **TH5, TH6, TH6b, TH7, TH8**: Kiểm thử `CONTRACT_VIOLATION`, Queue lệch schema (`DEAD_LETTER attempts=1`) + `POST /events/replay`, Middleware sập & khôi phục từ file SQLite, và đối chứng **Phiên bản C (HTTP Loose)**.

### 4.2. Bảng tổng hợp kết quả thực nghiệm (Thành phần cần sửa – Lỗi phát sinh – Khả năng tiếp nhận)

| Tình huống | Phiên bản | Thành phần cần sửa | Các lỗi phát sinh thực tế | Khả năng tiếp nhận yêu cầu |
|---|---|---|---|---|
| **TH0. Baseline** *(Đơn `SV002` CLC, lab, học bổng 30%)* | **A** | Phải sửa công thức giá trong `academic_a.py` | Không lỗi HTTP nhưng **tính sai tiền**: `3,360,000 VND` (đúng phải là `5,155,000 VND`) | Tiếp nhận nhưng sai dữ liệu tài chính |
| | **B** | Không cần sửa | Không lỗi; `Finance B` tính đúng `5,155,000 VND` (`INV-B-EVT-2026-0002`) | Tiếp nhận `HTTP 202` → `DELIVERED` |
| **TH1. Đổi địa chỉ đích** *(Port Migration)* | **A** | Sửa mã nguồn `HARDCODED_FINANCE_A_URL` trong `academic_a.py` | `<urlopen error timed out>` / từ chối kết nối tới cổng cũ | **Không tiếp nhận** (`accepted=False`) |
| | **B** | Chỉ sửa `adapter.finance_url` trong file config; **0 dòng code** | Không phát sinh lỗi | **Tiếp nhận bình thường** (`DELIVERED`, `INV-B-EVT-LOC-001`) |
| **TH2. Đổi cấu trúc trường dữ liệu** *(`v1 → v2`)* | **A** | Sửa mã nguồn `academic_a.py` để đổi tên trường | `HTTP 400 SCHEMA_MISMATCH` | **Không tiếp nhận** (`accepted=False`) |
| | **B** | Sửa `finance_adapter.py` (ánh xạ `v2`) + `config`; `Academic B` và `Middleware`: **0 dòng** | Không lỗi ở `Academic B`/`Middleware`; xuất `INV-B-EVT-SCHEMA-002` (`schema=v2`) | **Tiếp nhận & xử lý bình thường** (`2,650,000 VND`) |
| **TH3. Độ trễ phản hồi cao** *(`1.5s > 0.6s`)* | **A** | Không khắc phục được ở mô hình đồng bộ hiện tại | `Academic A` timeout (`accepted=False`), nhưng **Finance A vẫn lập 1 hóa đơn "ma"**; gửi lại thành **2 hóa đơn** cho `SV001` | **Báo lỗi cho người dùng nhưng dữ liệu vẫn bị ghi 2 lần** |
| | **B** | Không cần sửa | `Academic B` nhận `HTTP 202` trong **`27ms`**; `Middleware` vào `RETRY_PENDING (attempts=1)`; khi hết nghẽn `Finance B` nhận `2` request nhưng chỉ lập **1 hóa đơn** (`INV-B-EVT-LATENCY-003`) | **Tiếp nhận tức thì 100%**, không trùng hóa đơn |
| **TH4. Trạng thái Finance** *(Tắt rồi bật lại đúng cổng)* | **A** | Không xử lý được khi tắt; bật lại đúng cổng có **`0` hóa đơn** (đơn lúc tắt bị mất) | `<urlopen error timed out>` | **Từ chối hoàn toàn**, mất đơn trong lúc tắt |
| | **B** | **Không cần sửa** (`Finance B` bật lại đúng cổng, SHA-256 config giữ nguyên: `58bec2e818c96373`) | Lúc tắt giữ `RETRY_PENDING (attempts=1)`; bật lại tự giao `DELIVERED` (`INV-B-EVT-OFFLINE-004`, `970,000 VND`) | **Tiếp nhận 100% trong ngưỡng retry (~50s)**; quá ngưỡng vào `DEAD_LETTER` và phát lại được |
| **TH5, TH6 & TH6b. Ngoại lệ & Replay DLQ** | **B** | Sửa dữ liệu gửi (`TH5`) hoặc sửa config Adapter (`TH6b`) | - `courses=[]` → `HTTP 400 CONTRACT_VIOLATION`<br/>- Queue lệch schema `v1→v2` → `DEAD_LETTER (attempts=1)`<br/>- Sửa config + `POST /events/replay` → `replayed=True` → `DELIVERED` (`INV-B-EVT-DLQ-006`) | Chặn lỗi hợp đồng tại biên; cách ly lỗi xử lý và phát lại không mất đơn |
| **TH7. Middleware sập & SQLite bền vững** | **B** | Khởi động lại `Middleware` (cùng file SQLite) | Khi `Middleware` sập: `Academic B` bị từ chối (`accepted=False`); bật lại `Middleware`: sự kiện `EVT-PERSIST-007` vẫn còn (`found=True`) và giao `DELIVERED` (`970,000 VND`) | Phụ thuộc Middleware khi tiếp nhận; hàng đợi bền vững qua restart |

**Bảng đối chứng tách tác động Giao thức vs Thiết kế (`TH8`: Phiên bản A vs C vs B):**

| Tình huống | A: HTTP chặt | C: HTTP + Config, Contract, Adapter | B: Middleware Store-and-Forward |
|---|---|---|---|
| **Quy tắc nghiệp vụ (`SV002`)** | Sai: `3,360,000 VND` | **Đúng: `5,155,000 VND`** | **Đúng: `5,155,000 VND`** |
| **Đổi địa chỉ đích** | Lỗi, phải sửa code | **OK, sửa config** | **OK, sửa config** |
| **Đổi cấu trúc dữ liệu (`v2`)** | Lỗi `HTTP 400` | **OK, sửa Adapter** | **OK, sửa Adapter** |
| **Độ trễ cao** | Timeout + 2 hóa đơn | Lỗi; gửi lại cùng `eventId` → **`IDEMPOTENT_OK` (1 hóa đơn)** | **`HTTP 202` ngay; tự `DELIVERED`, 1 hóa đơn** |
| **Finance tắt rồi bật** | Lỗi, mất yêu cầu | Lỗi (`HTTP 503`), mất yêu cầu | **`HTTP 202`; tự `DELIVERED` khi bật lại** |

### 4.3. Bằng chứng thực nghiệm trực tiếp trên Windows PowerShell
*Cổng động, thời gian phản hồi và mã SHA-256 thay đổi theo từng lần chạy; các giá trị trích trong báo cáo lấy theo ảnh Minh chứng 2.*


**Minh chứng 2 — Kết quả chạy `python experiments\run_4_scenarios.py` (`TH0–TH8`):**
![Minh chứng 2: Thực nghiệm TH0-TH8 Phiên bản A vs C vs B](../evidence/screenshots/02_4_scenarios_comparison.png)

**Minh chứng 2b — Kết quả `TH6–TH8` và Bảng tổng hợp đối chứng A / C / B:**
![Minh chứng 2b: TH6-TH8 và Bảng tổng hợp A vs C vs B](../evidence/screenshots/02b_summary_table_acb.png)

**Minh chứng 3 — Chuyển đổi dữ liệu `Canonical v1 → Internal v2` và `GET /events/status` (`DELIVERED` & `DEAD_LETTER attempts=1`):**
![Minh chứng 3: Adapter chuyển đổi v1->v2 và trạng thái Middleware](../evidence/screenshots/03_adapter_and_queue_status.png)

**Minh chứng 5 — Phát lại `DEAD_LETTER` bằng `POST /events/replay` và kiểm chứng qua `GET /events/status`:**
![Minh chứng 5: Phát lại DEAD_LETTER bằng POST /events/replay](../evidence/screenshots/05_replay_dead_letter.png)

### 4.4. Kiểm thử tự động (`unittest`) — 14/14 PASS và Ma trận yêu cầu – kiểm thử
Bộ kiểm thử [test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py) chạy lại sau cập nhật đạt **14/14 OK** (`31.323s` trong [test_results.txt](file:///d:/CK_THHT/evidence/test_results.txt) và `29.042s` trên Windows PowerShell):

| Mã YC | Yêu cầu kiểm chứng | Ca kiểm thử | Kết quả |
|---|---|---|---|
| `R01` | Sai lệch giá ở A (`3,360,000`) vs đúng ở B (`5,155,000`) | `test_01_baseline_business_rule_drift_in_a_vs_correct_in_b` | **PASS** |
| `R02` | Đổi địa chỉ đích làm gãy A, B vẫn chạy qua config | `test_02_location_change_breaks_a_but_not_b` | **PASS** |
| `R03` | Đổi schema `v2` làm gãy A (`400`), Adapter cô lập B | `test_03_schema_change_breaks_a_but_adapter_isolates_b` | **PASS** |
| `R04` | Độ trễ cao làm timeout A; B vào `RETRY_PENDING` rồi `DELIVERED` (`attempts >= 2`) | `test_04_high_latency_rejects_a_but_b_accepts_and_recovers` | **PASS** |
| `R05` | Finance B bật lại đúng cổng + 4 trường hợp vi phạm JSON Schema (`400`) + `409 EVENT_ID_CONFLICT` | `test_05_finance_offline_same_port_and_contract_validation` | **PASS** |
| `R06` | Queue lệch schema & mã miễn giảm sai (`HOC_BONG30`) → `DEAD_LETTER` | `test_06_queue_with_tight_schema_and_unknown_discount_dead_letter` | **PASS** |
| `R07` | Finance A chậm tạo hóa đơn "ma", gửi lại thành 2 hóa đơn | `test_07_version_a_ghost_invoice_and_duplicate_on_retry` | **PASS** |
| `R08` | Finance B chậm: `received_count >= 2` nhưng chỉ 1 hóa đơn | `test_08_version_b_slow_finance_delivers_once_with_idempotency` | **PASS** |
| `R09` | Finance B bật lại đúng cổng: `DELIVERED` `970,000`, SHA-256 config giữ nguyên | `test_09_finance_b_restart_same_port_config_sha_unchanged` | **PASS** |
| `R10` | Middleware SQLite: tắt thì từ chối Academic B, bật lại sự kiện cũ vẫn còn | `test_10_middleware_sqlite_persistence_across_restart` | **PASS** |
| `R11` | `DEAD_LETTER` ghi `attempts == 1`; `/events/replay` trả `400`, `404`, `200`, `409` | `test_11_dead_letter_attempts_and_replay_api` | **PASS** |
| `R12` | Phiên bản C (HTTP Loose): đúng `5,155,000`, port + `v2` OK, chậm/tắt lỗi `503` | `test_12_version_c_http_loose_dimensions_and_temporal_limit` | **PASS** |
| `R13` | 24 request đồng thời cùng `eventId` tới Finance B: `1 BILLED`, `23 IDEMPOTENT_OK` | `test_13_finance_b_concurrent_idempotency_24_requests` | **PASS** |
| `R14` | Exponential backoff ẩn sự kiện; worker không chết khi URL thiếu `http://` hoặc non-JSON | `test_14_queue_backoff_and_worker_resilience` | **PASS** |

**Minh chứng 4 — Kết quả chạy `python -m unittest discover -s tests -v` (`Ran 14 tests in 29.042s — OK`):**
![Minh chứng 4: Kết quả unittest 14/14 PASS trên Windows PowerShell](../evidence/screenshots/04_unittest_results.png)

### 4.5. Đánh giá từng loại phụ thuộc thực tế (kể cả phần phụ thuộc còn lại ở B)
Loose Coupling không xóa bỏ hoàn toàn mọi phụ thuộc mà **chuyển dịch phụ thuộc từ chỗ dễ biến động sang hợp đồng ổn định**:
- **Location Coupling**: `Academic B` không gắn cứng địa chỉ `Finance B`, nhưng **vẫn phải biết địa chỉ `Middleware Broker`** (qua file config hoặc biến môi trường).
- **Data & Interface Coupling**: Được cô lập khỏi schema nội bộ của `Finance B` nhờ Adapter, nhưng **phụ thuộc chuyển sang `Canonical Contract v1`** — nếu sửa hợp đồng chuẩn này thì cả `Academic B` và `Adapter` đều phải cập nhật cùng nhau.
- **Business Rule Coupling**: `Academic B` không còn tính tiền, nhưng **vẫn phải biết đúng các mã chính sách (`programType`, `discountCode`)** mà `Finance B` hiểu (gõ sai `HOC_BONG30` sẽ bị `Finance B` từ chối vào `DEAD_LETTER`).
- **Temporal Coupling**: `Academic B` tách rời khỏi thời điểm hoạt động của `Finance B`, nhưng **lại phụ thuộc vào tính sẵn sàng của `Middleware Broker`** (`TH7`, `test_10`).

---

## CHƯƠNG 5. ĐÁNH ĐỔI (TRADE-OFFS), VẬN HÀNH VÀ GIÁM SÁT PHIÊN BẢN B

### 5.1. Đánh đổi về độ phức tạp kiến trúc và vận hành
- **Số dòng code và thành phần tăng mạnh**: Phiên bản A chỉ gồm **2 file với `263` dòng code**, trong khi Phiên bản B gồm **4 file với `1,049` dòng code (gấp khoảng `4,0` lần)** kèm 2 file cấu hình/đặc tả JSON. Lưu ý: tệp `enrollment_event_v1.schema.json` đóng vai trò **đặc tả**, còn hàm `validate_canonical_event()` trong `middleware_broker.py` là **bản cài đặt** (đã đối chiếu bằng `test_05`).
- **Giám sát và gỡ lỗi phân tán**: Phải theo dõi `/health` (`worker_alive`), truy vết `eventId` qua `/events/status`, và vận hành **Runbook xử lý `DEAD_LETTER`**:
  1. Phát hiện sự kiện ở `DEAD_LETTER` qua `/events/status`.
  2. Đọc `last_error` để phân biệt lỗi dữ liệu nguồn (như `UNKNOWN_DISCOUNT_CODE` → báo Academic sửa) hay lỗi cấu hình/Adapter (như `INTERNAL_SCHEMA_MISMATCH` → sửa `version_b_config.json` / `finance_adapter.py`).
  3. Gọi **`POST /events/replay?eventId=<id>`** (đã kiểm chứng ở `TH6b` và Minh chứng 5) để đưa sự kiện về `RETRY_PENDING` và xác nhận `DELIVERED`.

### 5.2. Đánh đổi về tính nhất quán dữ liệu (Consistency)
- **Phiên bản A**: **Chỉ nhất quán khi gọi thành công**. Khi xảy ra timeout, `Academic A` không biết `Finance A` đã ghi hóa đơn hay chưa; thực nghiệm `TH3` (`test_07`) chứng minh `Academic A` báo lỗi cho sinh viên nhưng `Finance A` vẫn lập `1` hóa đơn "ma", và vì không có `eventId` nên khi sinh viên bấm gửi lại sẽ bị **tính tiền 2 lần**.
- **Phiên bản B**: Chấp nhận **nhất quán cuối cùng (Eventual Consistency)**: khi `Academic B` nhận `HTTP 202`, trạng thái tạm là `QUEUED`/`RETRY_PENDING` (giao diện hiển thị *"Đang cập nhật học phí"* qua `get_enrollment_status`), và chỉ chuyển `DELIVERED` khi Worker giao xong. Do có retry lặp lại, **bắt buộc phải cài đặt Idempotency** theo `eventId` tại `Finance B` (đã chứng minh trong `TH3` và `test_13` với 24 luồng đồng thời chỉ sinh 1 hóa đơn `BILLED`, 23 phản hồi `IDEMPOTENT_OK`) \[5\].

### 5.3. Khuyến nghị áp dụng thực tế
- **Dùng mô hình đơn giản hơn (như Phiên bản C)**: Khi hệ thống ít biến động về độ trễ, bắt buộc có kết quả tài chính tức thì, nhưng vẫn cần tách cấu hình, hợp đồng dữ liệu và công thức tính tiền.
- **Dùng kiến trúc Loose Coupling đầy đủ (Phiên bản B)**: Khi các phân hệ vận hành/triển khai độc lập, thường xuyên bảo trì lệch pha, cần chịu được nghẽn/tắt tạm thời mà không mất đơn đăng ký.

---

## TỔNG KẾT

### 1. Ma trận truy vết tổng hợp

| Nội dung | Yêu cầu của đề (Chủ đề 10) | Thành phần thực thi | Minh chứng |
|---|---|---|---|
| Chương 1 | Coupling, Cohesion, 5 chiều phụ thuộc, phản biện HTTP vs Queue | `version_a_tight/*`, `version_c_http_loose/*`, `version_b_loose/*` | MC #2b, #3 |
| Chương 2 | Dữ liệu giả lập, từ điển dữ liệu, ranh giới nghiệp vụ | `data/mock_enrollments.json`, `contracts/*`, `config/*` | MC #1 |
| Chương 3 | Phiên bản A vs C vs B (Contract, Config, Store-and-Forward, Adapter) | `middleware_broker.py`, `finance_adapter.py`, `finance_b.py` | MC #1, #3, #5 |
| Chương 4 | Thử 4 tình huống + ngoại lệ; Bảng thành phần cần sửa, lỗi, khả năng tiếp nhận | `experiments/run_4_scenarios.py`, `tests/test_coupling_comparison.py` | MC #2, #2b, #4 |
| Chương 5 | Đánh đổi độ phức tạp và nhất quán dữ liệu (Eventual Consistency, Idempotency) | `middleware_broker.py` (`/events/replay`), `finance_b.py` (`threading.Lock`) | MC #3, #5 |

### 2. Kết luận và hướng phát triển
- **Kết luận**: Dự án chứng minh bằng thực nghiệm chạy thật rằng Loose Coupling hiệu quả cần giải quyết đồng bộ cả 5 chiều phụ thuộc (Vị trí qua Config ngoài, Dữ liệu/Giao diện qua Canonical Contract & Adapter, Nghiệp vụ qua đúng chủ sở hữu dữ liệu, Thời điểm qua hàng đợi store-and-forward), đi kèm đánh đổi tăng gấp ~4 lần khối lượng mã nguồn và mô hình Eventual Consistency.
- **Hướng phát triển**:
  1. Lưu bền bảng hóa đơn và bảng idempotency của `Finance B` vào CSDL (MySQL/PostgreSQL) thay vì bộ nhớ RAM (tránh mất dữ liệu chống trùng khi khởi động lại Finance).
  2. Mở rộng Middleware thành mô hình **publish/subscribe nhiều subscriber** để gắn thêm dịch vụ `Notification` mà không sửa `Academic B`.
  3. Bổ sung cơ chế **tự động phát lại (auto-replay) có kiểm soát** cho một số mã lỗi cấu hình từ `DEAD_LETTER` (hiện tại đã có phát lại thủ công qua `POST /events/replay`), cùng xác thực JWT/mTLS.

---

## TÀI LIỆU THAM KHẢO

\[1\] W. P. Stevens, G. J. Myers, L. L. Constantine, “Structured design”, *IBM Systems Journal*, vol. 13, no. 2, pp. 115–139, 1974.

\[2\] E. Yourdon, L. L. Constantine, *Structured Design: Fundamentals of a Discipline of Computer Program and Systems Design*. Prentice-Hall, 1979.

\[3\] G. Hohpe, B. Woolf, *Enterprise Integration Patterns: Designing, Building, and Deploying Messaging Solutions*. Addison-Wesley, 2003.

\[4\] S. Newman, *Building Microservices*, 2nd ed. O’Reilly Media, 2021.

\[5\] M. Kleppmann, *Designing Data-Intensive Applications*. O’Reilly Media, 2017.

\[6\] R. Fielding, M. Nottingham, J. Reschke, *HTTP Semantics*, RFC 9110, IETF, 2022. https://www.rfc-editor.org/rfc/rfc9110

\[7\] JSON Schema, *Draft 2020-12 Specification*. https://json-schema.org/draft/2020-12

\[8\] Python Software Foundation, *The Python Standard Library: http.server, urllib.request, sqlite3, unittest*. https://docs.python.org/3/library/

---

## PHỤ LỤC A. HƯỚNG DẪN CÀI ĐẶT VÀ CHẠY LẠI DEMO (README)

### A.1. Yêu cầu môi trường và tải mã nguồn

Python 3.10 trở lên (đã kiểm thử trên Python 3.13.0), chỉ dùng thư viện chuẩn \[8\], không cần cài thư viện ngoài. Các lệnh dưới đây dùng Windows PowerShell và chạy tại thư mục gốc của repository.

```powershell
git clone https://github.com/DaoXuanHoang-PTIT/CK_THHT10.git
cd CK_THHT10
```

### A.2. Chạy toàn bộ thực nghiệm và kiểm thử

Chạy kịch bản TH0–TH8, lưu log UTF-8 rồi hiển thị lại chính log đó (khi chụp ảnh minh chứng, chụp từ kết quả hiển thị này để ảnh và log thuộc cùng một lần chạy):

```powershell
python experiments\run_4_scenarios.py | Out-File -Encoding utf8 evidence\scenario_results.txt
Get-Content -Encoding utf8 evidence\scenario_results.txt
```

Tái lập chuyển đổi dữ liệu tại Adapter và phát lại DEAD_LETTER:

```powershell
python experiments\show_adapter_and_status.py
python experiments\show_replay_dlq.py
```

Chạy bộ kiểm thử 14 ca và lưu log:

```powershell
python -m unittest discover -s tests -v 2>&1 | Out-File -Encoding utf8 evidence\test_results.txt
Get-Content -Encoding utf8 evidence\test_results.txt
```

### A.3. Chạy tách riêng Phiên bản A (2 terminal)

Terminal 1 – Finance A:

```powershell
python version_a_tight\finance_a.py --port 8101 --schema-mode v1 --delay 0.0
```

Terminal 2 – Academic A gửi đăng ký:

```powershell
python -c "import json; from version_a_tight.academic_a import submit_enrollment_tight; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][0]; print(submit_enrollment_tight(d))"
```

### A.4. Chạy tách riêng Phiên bản B (4 terminal)

Terminal 1 – Finance B:

```powershell
python version_b_loose\finance_b.py --port 8202 --schema-mode v1 --delay 0.0
```

Terminal 2 – Finance Adapter:

```powershell
python version_b_loose\finance_adapter.py
```

Terminal 3 – Middleware Broker:

```powershell
python version_b_loose\middleware_broker.py
```

Terminal 4 – Academic B gửi sự kiện và tra trạng thái:

```powershell
python -c "import json, time; from version_b_loose.academic_b import submit_enrollment_loose, get_enrollment_status; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][0]; print(submit_enrollment_loose(d)); time.sleep(1); print(get_enrollment_status(d['eventId']))"
```

Khi sự kiện ở trạng thái DEAD_LETTER, sau khi khắc phục nguyên nhân thì phát lại bằng lệnh:

```powershell
Invoke-RestMethod -Method Post "http://127.0.0.1:8200/events/replay?eventId=EVT-2026-0001"
```

Mô phỏng Finance B phản hồi chậm (đặt lại sec=0.0 để khôi phục):

```powershell
Invoke-RestMethod -Method Post "http://127.0.0.1:8202/admin/delay?sec=2.0"
```

### A.5. Chạy tách riêng Phiên bản C (3 terminal)

Terminal 1 – Finance B:

```powershell
python version_b_loose\finance_b.py --port 8302 --schema-mode v1
```

Terminal 2 – Finance Adapter dùng cấu hình C:

```powershell
python version_b_loose\finance_adapter.py --config config\version_c_config.json
```

Terminal 3 – Academic C gửi đăng ký:

```powershell
python -c "import json; from version_c_http_loose.academic_c import submit_enrollment_http_loose; d=json.load(open('data/mock_enrollments.json'))['sample_enrollments'][1]; print(submit_enrollment_http_loose(d))"
```

### A.6. Lưu ý khi chạy lại

- Dừng server bằng Ctrl+C. Trước khi chạy lại demo Phiên bản B từ đầu, dừng Middleware rồi xóa hàng đợi cũ bằng lệnh Remove-Item data\middleware_queue.db -ErrorAction SilentlyContinue.
- Muốn đổi địa chỉ đích hoặc schema nội bộ, sửa finance_url hoặc target_internal_schema trong config\version_b_config.json; Finance B phải chạy đúng cổng và --schema-mode tương ứng.
- Finance A và Finance B lưu hóa đơn trong bộ nhớ, khởi động lại sẽ mất dữ liệu hóa đơn và khóa chống trùng.
- Cổng động, thời gian phản hồi và mã SHA-256 trong kết quả thực nghiệm thay đổi theo từng lần chạy.

Chi tiết toàn bộ lệnh cài đặt, chạy 1 lệnh, chạy 4 terminal tách biệt, bảng 14 test và mục Giới hạn đã biết xem tại [README.md](file:///d:/CK_THHT/README.md).

---

## PHỤ LỤC B. DANH MỤC MÃ NGUỒN, CẤU HÌNH VÀ HỢP ĐỒNG

| Tệp | Vai trò |
|---|---|
| [data/mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json) | Dữ liệu giả lập 3 sinh viên và bảng giá Finance |
| [config/version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json) | Cấu hình Phiên bản B (`backoff_multiplier=2.0`, `max_retries=10`, adapter timeout `0.8s`) |
| [config/version_c_config.json](file:///d:/CK_THHT/config/version_c_config.json) | Cấu hình Phiên bản C (HTTP đồng bộ + Adapter) |
| [contracts/enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json) | Đặc tả JSON Schema cho `AcademicEnrollmentEvent_v1` |
| [version_a_tight/finance_a.py](file:///d:/CK_THHT/version_a_tight/finance_a.py), [academic_a.py](file:///d:/CK_THHT/version_a_tight/academic_a.py) | Phiên bản A (Tight Coupling) |
| [version_c_http_loose/academic_c.py](file:///d:/CK_THHT/version_c_http_loose/academic_c.py) | Phiên bản C (HTTP Loose) |
| [version_b_loose/academic_b.py](file:///d:/CK_THHT/version_b_loose/academic_b.py), [middleware_broker.py](file:///d:/CK_THHT/version_b_loose/middleware_broker.py), [finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py), [finance_b.py](file:///d:/CK_THHT/version_b_loose/finance_b.py) | Phiên bản B (Loose Coupling với hàng đợi store-and-forward SQLite & Adapter) |
| [experiments/run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py), [show_adapter_and_status.py](file:///d:/CK_THHT/experiments/show_adapter_and_status.py), [show_replay_dlq.py](file:///d:/CK_THHT/experiments/show_replay_dlq.py) | Các script thực nghiệm và tái lập ảnh minh chứng |
| [tests/test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py) | Bộ kiểm thử tự động `unittest` (14 ca, chạy ổn định 3 lần liên tiếp) |

---

## PHỤ LỤC C. DANH SÁCH MINH CHỨNG VÀ CÔNG CỤ HỖ TRỢ

| # | Minh chứng | Chương | Phụ trách | Trạng thái |
|---|---|---|---|---|
| 1 | `01_contract_and_config.png` — Cấu hình ngoài & `Canonical v1` | Chương 2 | Thành viên 2 | `[x]` |
| 2 | `02_4_scenarios_comparison.png` & `02b_summary_table_acb.png` — Thực nghiệm `TH0–TH8` & Bảng A/C/B | Chương 4 | Thành viên 3 | `[x]` |
| 3 | `03_adapter_and_queue_status.png` — Chuyển đổi `v1→v2` & `GET /events/status` (`attempts: 1`) | Chương 4, 5 | Thành viên 1 | `[x]` |
| 4 | `04_unittest_results.png` — Bộ kiểm thử tự động `14/14 OK` | Chương 4 | Thành viên 3 | `[x]` |
| 5 | `05_replay_dead_letter.png` — Phát lại `DEAD_LETTER` bằng `POST /events/replay` | Chương 4, 5 | Thành viên 1 | `[x]` |
| 6 | Log UTF-8 [scenario_results.txt](file:///d:/CK_THHT/evidence/scenario_results.txt) và [test_results.txt](file:///d:/CK_THHT/evidence/test_results.txt) | Chương 4 | Thành viên 3 | `[x]` |

**Công cụ AI hỗ trợ đã sử dụng**: Nhóm sử dụng trợ lý AI lập trình để hỗ trợ thiết kế kịch bản đối chứng A/C/B, sinh khung mã Python cho các phiên bản và bộ kiểm thử `unittest`, và rà soát trình bày báo cáo; toàn bộ mã nguồn, kết quả chạy thực tế và ảnh chụp màn hình đều đã được nhóm tự kiểm tra trực tiếp.

---
*Hà Nội, ngày 05 tháng 12 năm 2026*  
**Đại diện nhóm thực hiện** *(Nhóm trưởng)*: `Đào Xuân Hoàng – B24DCCC124`