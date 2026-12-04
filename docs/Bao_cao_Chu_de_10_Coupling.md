<div align="center">

**HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG**  
**HỌC PHẦN: TÍCH HỢP HỆ THỐNG**  
**BÀI TẬP LỚN CUỐI KỲ**

# HỒ SƠ PHÂN TÍCH, THIẾT KẾ VÀ THỰC NGHIỆM
## CHỦ ĐỀ 10: ĐÁNH GIÁ TIGHT COUPLING VÀ LOOSE COUPLING TRONG THIẾT KẾ TÍCH HỢP
**Bài toán đối chứng Academic → Finance qua hai phiên bản kiến trúc (Tight Coupling vs Loose Coupling)**

| Thông tin nhóm thực hiện | Chi tiết |
|---|---|
| **Nhóm thực hiện** | `[Nhóm ...]` |
| **Thành viên 1 (Nhóm trưởng — Đóng vai trò chính)** | `[Họ tên - MSSV]` |
| **Thành viên 2** | `[Họ tên - MSSV]` |
| **Thành viên 3** | `[Họ tên - MSSV]` |
| **Giảng viên hướng dẫn** | `[Họ tên Giảng viên]` |
| **Repository mã nguồn** | `https://github.com/DaoXuanHoang-PTIT/CK_THHT10.git` |

*Hà Nội, tháng 12/2026*

</div>

---

## MỤC LỤC

- [PHẦN MỞ ĐẦU](#phần-mở-đầu)
  - [1. Giới thiệu bài toán](#1-giới-thiệu-bài-toán)
  - [2. Mục tiêu đề tài](#2-mục-tiêu-đề-tài)
  - [3. Kiến thức vận dụng](#3-kiến-thức-vận-dụng)
  - [4. Phạm vi và nguyên tắc thực hiện](#4-phạm-vi-và-nguyên-tắc-thực-hiện)
  - [5. Cấu trúc hồ sơ và đối chiếu yêu cầu đề bài](#5-cấu-trúc-hồ-sơ-và-đối-chiếu-yêu-cầu-đề-bài)
  - [6. Tổ chức nhóm 3 thành viên và phân công](#6-tổ-chức-nhóm-3-thành-viên-và-phân-công)
  - [7. Tổng quan hệ thống thử nghiệm](#7-tổng-quan-hệ-thống-thử-nghiệm)
- [CHƯƠNG 1. CƠ SỞ LÝ THUYẾT VỀ COUPLING, COHESION VÀ CÁC CHIỀU PHỤ THUỘC](#chương-1-cơ-sở-lý-thuyết-về-coupling-cohesion-và-các-chiều-phụ-thuộc)
- [CHƯƠNG 2. KHẢO SÁT DỮ LIỆU GIẢ LẬP VÀ RÀNG BUỘC NGHIỆP VỤ](#chương-2-khảo-sát-dữ-liệu-giả-lập-và-ràng-buộc-nghiệp-vụ)
- [CHƯƠNG 3. THIẾT KẾ KIẾN TRÚC, GIAO DIỆN VÀ CHUYỂN ĐỔI HAI PHIÊN BẢN](#chương-3-thiết-kế-kiến-trúc-giao-diện-và-chuyển-đổi-hai-phiên-bản)
- [CHƯƠNG 4. THỰC NGHIỆM 4 TÌNH HUỐNG, KIỂM THỬ VÀ ĐÁNH GIÁ PHỤ THUỘC](#chương-4-thực-nghiệm-4-tình-huống-kiểm-thử-và-đánh-giá-phụ-thuộc)
- [CHƯƠNG 5. ĐÁNH ĐỔI (TRADE-OFFS), VẬN HÀNH VÀ GIÁM SÁT PHIÊN BẢN B](#chương-5-đánh-đổi-trade-offs-vận-hành-và-giám-sát-phiên-bản-b)
- [TỔNG KẾT](#tổng-kết)
- [PHỤ LỤC A. HƯỚNG DẪN CÀI ĐẶT VÀ CHẠY LẠI DEMO (README)](#phụ-lục-a-hướng-dẫn-cài-đặt-và-chạy-lại-demo-readme)
- [PHỤ LỤC B. DANH MỤC MÃ NGUỒN, CẤU HÌNH VÀ HỢP ĐỒNG](#phụ-lục-b-danh-mục-mã-nguồn-cấu-hình-và-hợp-đồng)
- [PHỤ LỤC C. DANH SÁCH MINH CHỨNG VÀ CÔNG CỤ HỖ TRỢ](#phụ-lục-c-danh-sách-minh-chứng-và-công-cụ-hỗ-trợ)

---

## PHẦN MỞ ĐẦU

### 1. Giới thiệu bài toán
Trong hệ thống thông tin của một trường đại học (giả lập), phân hệ **Đào tạo (`Academic`)** quản lý hoạt động đăng ký học phần của sinh viên, còn phân hệ **Tài chính (`Finance`)** quản lý biểu phí, chính sách miễn giảm/học bổng và ghi nhận công nợ học phí. Khi sinh viên đăng ký học phần, thông tin cần được chuyển từ `Academic` sang `Finance` để tính tiền và xuất hóa đơn.

Nếu hai phân hệ tích hợp theo kiểu **Tight Coupling** (gắn cứng địa chỉ mạng, gọi trực tiếp cấu trúc dữ liệu nội bộ, nhúng công thức tính học phí của bên kia và chờ phản hồi đồng bộ), hệ thống chạy nhanh ở giai đoạn đầu nhưng trở nên cực kỳ mong manh trước mọi thay đổi hạ tầng, thay đổi lược đồ dữ liệu, nghẽn mạng hay bảo trì cục bộ.

Đề tài xây dựng **hai phiên bản chạy thực tế bằng Python chuẩn** cho cùng bài toán trao đổi thông tin `Academic → Finance`:
- **Phiên bản A (`version_a_tight/`) — Tight Coupling**: Gọi HTTP API trực tiếp, gắn cứng URL, gắn cứng schema nội bộ `v1`, tự tính học phí bằng đơn giá cố định trong `Academic A` và xử lý đồng bộ.
- **Phiên bản B (`version_b_loose/`) — Loose Coupling**: Sử dụng **hợp đồng thông điệp chuẩn (`Canonical Contract v1`)**, **cấu hình địa chỉ ngoài mã nguồn (`version_b_config.json`)**, **Middleware Broker** (hàng đợi Outbox bền vững trên SQLite, `HTTP 202 Accepted`, Retry, Dead-Letter) và **Finance Adapter** để tách biệt cấu trúc dữ liệu nội bộ.

### 2. Mục tiêu đề tài
1. Hệ thống hóa lý thuyết về **Coupling**, **Cohesion**, **5 chiều phụ thuộc** (giao diện, cấu trúc dữ liệu, vị trí dịch vụ, thời điểm hoạt động, quy tắc nghiệp vụ) và ảnh hưởng đến thay đổi, bảo trì, mở rộng.
2. Xây dựng mô hình thử nghiệm nhỏ, chạy lại được bằng một lệnh, có trao đổi thông điệp HTTP/JSON thực tế giữa các thành phần độc lập.
3. Thực nghiệm đối chứng trực tiếp trên **4 tình huống thay đổi/sự cố**: đổi địa chỉ đích, đổi cấu trúc một trường dữ liệu, độ trễ phản hồi cao, và trạng thái `Finance` tắt/bật lại; đồng thời kiểm thử tối thiểu một tình huống lỗi/ngoại lệ (`CONTRACT_VIOLATION`, `SCHEMA_MISMATCH`, `DEAD_LETTER`).
4. Lập bảng tổng hợp **thành phần cần sửa – lỗi phát sinh – khả năng tiếp nhận yêu cầu** ở từng tình huống, đánh giá từng loại phụ thuộc thực tế, phản biện quan điểm *"HTTP luôn chặt và Message Queue luôn lỏng"*, và phân tích **đánh đổi (trade-offs)** về độ phức tạp và nhất quán dữ liệu của Phiên bản B.

### 3. Kiến thức vận dụng

| Kiến thức học phần | Vận dụng trong đề tài | Chương |
|---|---|---|
| **Coupling & Cohesion** | Đánh giá mức phụ thuộc giữa `Academic` và `Finance` theo 5 chiều; gom quy tắc tài chính về đúng chủ sở hữu `Finance` | Chương 1, 2 |
| **Tích hợp dữ liệu** | Hợp đồng thông điệp chuẩn (`Canonical Contract v1`), bảng ánh xạ chuyển đổi `Adapter` (`v1 → v2`), loại trùng bằng `eventId` | Chương 2, 3 |
| **Tích hợp ứng dụng** | Giao tiếp REST/JSON bất đồng bộ (`HTTP 202`), xử lý lỗi hợp đồng (`HTTP 400 CONTRACT_VIOLATION`) | Chương 3, 4 |
| **Middleware & Kiến trúc** | Outbox Queue bền vững (SQLite), cơ chế Retry khi nghẽn/offline, Dead-Letter Queue (`DEAD_LETTER`), `Eventual Consistency` | Chương 3, 5 |
| **Kiểm thử & Đánh giá** | Kịch bản thực nghiệm 4 tình huống (`run_4_scenarios.py`), bộ kiểm thử tự động `unittest` (6 ca), ma trận truy vết | Chương 4, Tổng kết |

### 4. Phạm vi và nguyên tắc thực hiện
- **Trong phạm vi**: Trao đổi đăng ký học phần – tính học phí giữa `Academic` và `Finance` ở hai phiên bản A và B; thử nghiệm 4 tình huống biến động; kiểm thử lỗi/ngoại lệ; đánh giá trade-off.
- **Ngoài phạm vi**: Giao diện web người dùng, xác thực JWT/TLS, thanh toán cổng ngân hàng, hủy đăng ký học phần (nêu ở hướng mở rộng).
- **Nguyên tắc dữ liệu**: Toàn bộ thông tin sinh viên (`SV001`–`SV003`), học phần và đơn giá trong [mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json) đều là **dữ liệu giả lập**.

### 5. Cấu trúc hồ sơ và đối chiếu yêu cầu đề bài

| Yêu cầu của đề (Chủ đề 10 & Hướng dẫn chung) | Vị trí trong hồ sơ | Tệp mã nguồn / Minh chứng tương ứng |
|---|---|---|
| Coupling, Cohesion, 5 chiều phụ thuộc, tác động bảo trì/mở rộng | Chương 1 | [Bao_cao_Chu_de_10_Coupling.md](file:///d:/CK_THHT/docs/Bao_cao_Chu_de_10_Coupling.md) |
| Phiên bản A (HTTP gắn cứng cấu hình/định dạng) | Chương 3 (3.1) | [academic_a.py](file:///d:/CK_THHT/version_a_tight/academic_a.py), [finance_a.py](file:///d:/CK_THHT/version_a_tight/finance_a.py) |
| Phiên bản B (Contract ổn định, config ngoài, Middleware + Adapter) | Chương 3 (3.2–3.4) | [academic_b.py](file:///d:/CK_THHT/version_b_loose/academic_b.py), [middleware_broker.py](file:///d:/CK_THHT/version_b_loose/middleware_broker.py), [finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py), [finance_b.py](file:///d:/CK_THHT/version_b_loose/finance_b.py) |
| Thử 4 tình huống (địa chỉ, cấu trúc trường, độ trễ, trạng thái Finance) | Chương 4 (4.1–4.3) | [run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py), [scenario_results.txt](file:///d:/CK_THHT/evidence/scenario_results.txt) |
| Bảng chỉ rõ thành phần cần sửa, lỗi phát sinh, khả năng tiếp nhận | Chương 4 (4.2) | [01_4_scenarios_comparison.png](file:///d:/CK_THHT/evidence/screenshots/01_4_scenarios_comparison.png) |
| Kiểm thử tình huống lỗi/ngoại lệ & phản biện HTTP vs Queue | Chương 1 (1.4), Chương 4 (4.4) | [test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py), [04_adapter_and_queue_status.png](file:///d:/CK_THHT/evidence/screenshots/04_adapter_and_queue_status.png) |
| Đánh đổi về độ phức tạp và nhất quán dữ liệu của Phiên bản B | Chương 5 | [04_adapter_and_queue_status.png](file:///d:/CK_THHT/evidence/screenshots/04_adapter_and_queue_status.png) |
| Hướng dẫn cài đặt, chạy lại demo & Phân công nhóm | Phần Mở đầu (6), Phụ lục A–C | [README.md](file:///d:/CK_THHT/README.md) |

### 6. Tổ chức nhóm 3 thành viên và phân công

> **Nguyên tắc làm việc nhóm**: Dù phân chia theo mảng phụ trách, **cả 3 thành viên đều nắm rõ sơ đồ kiến trúc hai phiên bản, 5 chiều phụ thuộc, luồng dữ liệu qua Middleware/Adapter và có thể tự chạy lại toàn bộ thực nghiệm trước khi bảo vệ**.

| Thành viên | Vai trò | Phụ trách hồ sơ | Phụ trách mã nguồn & minh chứng |
|---|---|---|---|
| **Thành viên 1** *(Nhóm trưởng — Đóng vai trò chính)*<br/>`[Họ tên - MSSV]` | Kiến trúc sư tích hợp & Xây dựng Phiên bản B | - Phần Mở đầu, Chương 1 (Lý thuyết & phản biện HTTP/Queue), Chương 3 (Thiết kế Phiên bản B), Chương 5 (Đánh đổi & vận hành), Tổng kết.<br/>- Hợp nhất và kiểm tra tính nhất quán toàn bộ báo cáo. | - [enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json)<br/>- [version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json)<br/>- [middleware_broker.py](file:///d:/CK_THHT/version_b_loose/middleware_broker.py), [finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py), [finance_b.py](file:///d:/CK_THHT/version_b_loose/finance_b.py), [academic_b.py](file:///d:/CK_THHT/version_b_loose/academic_b.py)<br/>- Minh chứng #3, #4 |
| **Thành viên 2**<br/>`[Họ tên - MSSV]` | Phát triển Phiên bản A, Dữ liệu giả lập & Khảo sát | - Chương 2 (Khảo sát dữ liệu giả lập, từ điển dữ liệu, ranh giới sở hữu), Chương 3 (Mục 3.1 Phiên bản A), Phụ lục A (`README.md`). | - [mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json)<br/>- [academic_a.py](file:///d:/CK_THHT/version_a_tight/academic_a.py), [finance_a.py](file:///d:/CK_THHT/version_a_tight/finance_a.py)<br/>- [README.md](file:///d:/CK_THHT/README.md)<br/>- Kiểm chứng số tiền `SV002` |
| **Thành viên 3**<br/>`[Họ tên - MSSV]` | Thực nghiệm 4 tình huống, Kiểm thử & Bằng chứng | - Chương 4 (Kịch bản 4 tình huống, bảng tổng hợp, ma trận yêu cầu – kiểm thử), Phụ lục B & C.<br/>- Chạy demo trên Windows PowerShell và lưu ảnh minh chứng. | - [run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py)<br/>- [test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py)<br/>- [scenario_results.txt](file:///d:/CK_THHT/evidence/scenario_results.txt), [test_results.txt](file:///d:/CK_THHT/evidence/test_results.txt)<br/>- Minh chứng #1, #2 |

**Quy trình rà soát chéo**: Nhóm thực hiện theo vòng `Thành viên 1 chốt kiến trúc & contract → Thành viên 2 dựng dữ liệu & Phiên bản A → Thành viên 1 hoàn thiện Phiên bản B → Thành viên 3 chạy kiểm thử 4 tình huống & thu thập bằng chứng → Cả nhóm rà soát chéo số liệu báo cáo với log thực tế`.

### 7. Tổng quan hệ thống thử nghiệm

| Phiên bản | Thành phần | Công nghệ | Vai trò |
|---|---|---|---|
| **A (Tight)** | `academic_a.py` | Python `urllib.request` | Tự tính tiền (`480,000 VND/TC`), tạo payload nội bộ `v1`, gọi thẳng URL gắn cứng `8101` |
| **A (Tight)** | `finance_a.py` | `http.server.ThreadingHTTPServer` | Nhận `POST /api/v1/tuition/charge`, hỗ trợ đổi `schema_mode` (`v1`/`v2`) và `delay_sec` |
| **B (Loose)** | `academic_b.py` | Python `urllib.request` + JSON Config | Đọc `middleware_url` từ `version_b_config.json`, phát `AcademicEnrollmentEvent_v1` |
| **B (Loose)** | `middleware_broker.py` | `ThreadingHTTPServer` + `sqlite3` + Worker | Kiểm tra hợp đồng `v1`, lưu hàng đợi Outbox, trả `HTTP 202`, tự Retry và chuyển `DEAD_LETTER` |
| **B (Loose)** | `finance_adapter.py` | `ThreadingHTTPServer` + JSON Config | Đọc `finance_url` & `target_internal_schema`, chuyển đổi `Canonical v1 → Internal v1/v2` |
| **B (Loose)** | `finance_b.py` | `ThreadingHTTPServer` | Tự tính học phí theo hệ đào tạo/lab/học bổng, đảm bảo **idempotent** theo `eventId` |

---

## CHƯƠNG 1. CƠ SỞ LÝ THUYẾT VỀ COUPLING, COHESION VÀ CÁC CHIỀU PHỤ THUỘC

### 1.1. Coupling và Cohesion
- **Coupling (Liên kết phụ thuộc)**: Mức độ mà một thành phần (`Academic`) phụ thuộc vào giả định về cấu trúc, hành vi, vị trí hay trạng thái của thành phần khác (`Finance`).
  - **Tight Coupling (Liên kết chặt)**: Hai bên biết quá nhiều chi tiết nội bộ của nhau; một thay đổi ở bên này buộc bên kia phải sửa mã nguồn hoặc ngừng hoạt động theo.
  - **Loose Coupling (Liên kết lỏng)**: Hai bên chỉ giao tiếp qua **biên giới hợp đồng tối giản và ổn định**, giảm tối đa giả định về công nghệ, vị trí, thời điểm hay cấu trúc dữ liệu nội bộ.
- **Cohesion (Tính gắn kết nội bộ)**: Mức độ các chức năng trong cùng một thành phần tập trung vào một miền trách nhiệm duy nhất. Trong bài toán tích hợp, *High Cohesion* đòi hỏi toàn bộ quy tắc tính học phí, phụ thu thực hành và miễn giảm phải nằm trọn trong `Finance`, không rò rỉ sang `Academic`.

### 1.2. Năm chiều phụ thuộc giữa các ứng dụng

| Chiều phụ thuộc | Câu hỏi nhận diện | Biểu hiện Tight Coupling (Phiên bản A) | Giải pháp giảm phụ thuộc (Phiên bản B) |
|---|---|---|---|
| **1. Giao diện (Interface Coupling)** | Hai bên gọi nhau qua API/lệnh cụ thể nào? | Gọi thẳng endpoint nội bộ `/api/v1/tuition/charge` với tham số cố định | Giao tiếp qua endpoint hợp đồng chung `/events/enrollment` và `Adapter` che giấu giao diện nội bộ của `Finance` |
| **2. Cấu trúc dữ liệu (Data Schema Coupling)** | Hai bên dùng chung tên trường và định dạng nào? | Dùng trực tiếp tên trường nội bộ (`ma_sv`, `ho_ten`, `so_tin_chi`); đổi tên là lỗi `HTTP 400` | Dùng `AcademicEnrollmentEvent_v1` chuẩn hóa; `Finance Adapter` dịch sang `v1` hoặc `v2` (`learner_code`, `subjects`) |
| **3. Vị trí dịch vụ (Location Coupling)** | Bên gửi tìm bên nhận bằng cách nào? | Gắn cứng `HARDCODED_FINANCE_A_URL = "http://127.0.0.1:8101/..."` trong code | Đọc `middleware_url`, `adapter_url`, `finance_url` từ tệp cấu hình ngoài [version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json) / biến môi trường |
| **4. Thời điểm hoạt động (Temporal Coupling)** | Bên nhận có phải online và phản hồi ngay không? | Gọi HTTP đồng bộ (`timeout = 1.0s`); `Finance` chậm hoặc tắt thì `Academic` từ chối đơn | `Middleware Broker` nhận và lưu Outbox (`HTTP 202 Accepted`), xử lý bất đồng bộ + tự Retry khi `Finance` hồi phục |
| **5. Quy tắc nghiệp vụ (Business Rule Coupling)** | Bên gửi có biết và tính hộ logic bên nhận không? | `Academic A` tự nhân `480,000đ/TC`, bỏ sót hệ CLC/phí lab/học bổng | `Academic B` chỉ gửi sự kiện nghiệp vụ thô (`programType`, `discountCode`, `courses[]`); `Finance B` tự tính tiền |

### 1.3. Ảnh hưởng đến thay đổi, bảo trì và mở rộng
- **Thay đổi (Changeability)**: Ở hệ thống liên kết chặt, độ dài chuỗi lan truyền thay đổi (*change propagation*) cao: đổi cổng mạng hoặc đổi tên một trường JSON đều đòi hỏi sửa code ở nhiều đội ngũ và deploy đồng thời.
- **Bảo trì (Maintainability)**: Khi quy tắc nghiệp vụ nằm rải rác (Phiên bản A), cập nhật biểu phí mới rất dễ gây sai lệch dữ liệu im lặng (*silent data corruption*).
- **Mở rộng (Extensibility)**: Với hợp đồng sự kiện chuẩn ở Phiên bản B, nếu cần bổ sung hệ thống `Notification` hoặc `Thư viện`, chỉ cần đăng ký nhận bản sao sự kiện từ Middleware mà không sửa mã nguồn `Academic B`.

### 1.4. Phân tích phản biện: Không kết luận HTTP luôn chặt và Message Queue luôn lỏng
Một sai lầm phổ biến trong thiết kế tích hợp là đồng nhất *"HTTP = Tight Coupling"* và *"Message Queue = Loose Coupling"*. Thực tế phụ thuộc vào **thiết kế hợp đồng và tách biệt nghiệp vụ**, thể hiện qua ma trận 2×2 sau:

| Giao thức / Cơ chế | Thiết kế Tight Coupling | Thiết kế Loose Coupling |
|---|---|---|
| **HTTP / REST** | Gọi đồng bộ URL gắn cứng, gửi payload nội bộ không có Adapter, nhúng logic bên nhận *(Phiên bản A)*. | Đọc URL từ config/Service Registry, dùng Canonical Contract + Adapter, trả `HTTP 202 Accepted` kèm trạng thái polling *(như biên Academic B → Middleware)*. |
| **Message Queue / Broker** | Producer nhúng thẳng tên trường nội bộ của Consumer hoặc nhúng công thức tính tiền vào payload gửi lên queue. | Producer phát Canonical Event chuẩn hóa, Consumer dùng Adapter/versioning và idempotency. |

**Bằng chứng thực nghiệm tại mục `[6]` (`test_06_queue_with_tight_schema_still_fails_dead_letter`)**: Khi đẩy thông điệp qua hàng đợi Middleware nhưng `Adapter` cấu hình lệch schema (`v1` gửi tới `Finance B` đang chạy `v2`), hệ thống **vẫn thất bại** với `HTTP 400 INTERNAL_SCHEMA_MISMATCH` và đẩy thông điệp vào `DEAD_LETTER`. Điều này chứng minh **Message Queue chỉ tự động giảm Temporal Coupling, không tự động giải quyết Data Schema Coupling hay Business Rule Coupling**.

---

## CHƯƠNG 2. KHẢO SÁT DỮ LIỆU GIẢ LẬP VÀ RÀNG BUỘC NGHIỆP VỤ

### 2.1. Dữ liệu giả lập và chính sách học phí
Toàn bộ dữ liệu thử nghiệm được lưu tập trung tại [mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json):

**Bảng sinh viên & đơn đăng ký giả lập:**

| Mã sự kiện (`eventId`) | Mã SV | Họ tên (Giả lập) | Hệ đào tạo | Miễn giảm | Học phần đăng ký (Tín chỉ, Lab) | Học phí đúng (`Finance B`) |
|---|---|---|---|---|---|---|
| `EVT-2026-0001` | `SV001` | Nguyen Van An (Gia lap) | `CHINH_QUY` (`480,000đ/TC`) | `NONE` (0%) | `IT305` (3 TC, Lab), `GE102` (2 TC, No Lab) | `2,400,000 + 250,000 = 2,650,000 VND` |
| `EVT-2026-0002` | `SV002` | Tran Thi Binh (Gia lap) | `CHAT_LUONG_CAO` (`950,000đ/TC`) | `HOC_BONG_30` (30%) | `IT201` (4 TC, Lab), `IT301` (3 TC, Lab) | `6,650,000 - 1,995,000 + 500,000 = 5,155,000 VND` |
| `EVT-2026-0003` | `SV003` | Le Hoang Cuong (Gia lap) | `CHINH_QUY` (`480,000đ/TC`) | `CHINH_SACH_50` (50%) | `IT305` (3 TC, Lab) | `1,440,000 - 720,000 + 250,000 = 970,000 VND` |

*(Ghi chú: Phí thực hành là `250,000 VND`/môn có `hasLab = true`; tỷ lệ miễn giảm chỉ áp dụng trên học phí cơ bản `baseTuition`, không giảm phí thực hành.)*

### 2.2. Từ điển dữ liệu và khóa liên kết

**Hợp đồng thông điệp chuẩn `AcademicEnrollmentEvent_v1`** ([enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json)):

| Trường | Kiểu | Bắt buộc | Ý nghĩa & Vai trò liên kết |
|---|---|---|---|
| `schemaVersion` | `string` (`"1.0"`) | Có | Phiên bản hợp đồng để kiểm soát tiến hóa schema |
| `eventId` | `string` | Có | Khóa duy nhất của thông điệp; `Middleware` và `Finance B` dùng để **idempotency** |
| `studentId`, `studentName` | `string` | Có | Định danh sinh viên giả lập |
| `programType` | `enum` (`CHINH_QUY`, `CHAT_LUONG_CAO`) | Có | Thuộc tính nghiệp vụ để `Finance` tự tra đơn giá |
| `discountCode` | `string` | Có | Mã chính sách để `Finance` tự tính miễn giảm |
| `semester` | `string` | Có | Học kỳ đăng ký (`"2026-1"`) |
| `courses[]` | `array<object>` | Có (`minItems=1`) | Danh sách học phần gồm `courseCode`, `courseName`, `credits`, `hasLab` |

**Bảng lưu trạng thái hàng đợi SQLite (`events` trong `middleware_broker.py`):**
- `event_id (TEXT PK)`, `payload_json (TEXT)`, `status (QUEUED | RETRY_PENDING | DELIVERED | DEAD_LETTER)`, `attempts (INTEGER)`, `last_error (TEXT)`, `result_json (TEXT)`, `created_at`, `updated_at`.

### 2.3. So sánh ranh giới sở hữu dữ liệu (Business Rule Coupling)
- **Phiên bản A**: `Academic A` vi phạm ranh giới sở hữu khi tự tính `self_calculated_tuition = total_credits * 480000`. Với `SV002` (hệ `CHAT_LUONG_CAO`, 7 tín chỉ, có 2 môn lab và học bổng 30%), `Academic A` gửi sang `3,360,000 VND` — **sai lệch 1,795,000 VND** so với số đúng `5,155,000 VND`.
- **Phiên bản B**: `Academic B` hoàn toàn không chứa hằng số giá tiền nào; `Finance B` toàn quyền sở hữu chính sách giá và tính đúng `5,155,000 VND`.

### 2.4. Minh chứng hợp đồng thông điệp chuẩn và cấu hình ngoài mã nguồn
![Hợp đồng Canonical Contract v1 và Cấu hình ngoài mã nguồn](../evidence/screenshots/03_contract_and_config.png)

---

## CHƯƠNG 3. THIẾT KẾ KIẾN TRÚC, GIAO DIỆN VÀ CHUYỂN ĐỔI HAI PHIÊN BẢN

### 3.1. Kiến trúc và đặc tả Phiên bản A (Tight Coupling)
```mermaid
flowchart LR
    ACA["Academic A (academic_a.py)<br/>- HARDCODED_FINANCE_A_URL :8101<br/>- HARDCODED_PRICE_PER_CREDIT = 480000<br/>- SYNC_TIMEOUT_SEC = 1.0<br/>- Payload noi bo v1 (ma_sv, so_tin_chi)"]
    FINA["Finance A (finance_a.py)<br/>POST /api/v1/tuition/charge<br/>(schema v1/v2, delay_sec)"]

    ACA -- "HTTP POST dong bo" --> FINA
```
- **Giao diện duy nhất**: `POST http://127.0.0.1:8101/api/v1/tuition/charge` nhận `{"ma_sv", "ho_ten", "so_tin_chi", "he_dao_tao", "tong_tien_tu_tinh"}`.
- **Điểm yếu**: Không có tệp cấu hình ngoài, không có hàng đợi đệm, không có Adapter, và không hỗ trợ `idempotency`.

### 3.2. Kiến trúc và luồng tương tác Phiên bản B (Loose Coupling)
```mermaid
flowchart LR
    CFG[("version_b_config.json")]
    ACB["Academic B<br/>(academic_b.py)"]
    MW["Middleware Broker<br/>(middleware_broker.py)<br/>SQLite Outbox + Worker"]
    ADP["Finance Adapter<br/>(finance_adapter.py)"]
    FINB["Finance B<br/>(finance_b.py)"]

    CFG -. "middleware_url" .-> ACB
    CFG -. "adapter_url, timeout, retry" .-> MW
    CFG -. "finance_url, target_internal_schema" .-> ADP
    ACB -- "1. POST /events/enrollment (Canonical v1)" --> MW
    MW -- "2. HTTP 202 (QUEUED)" --> ACB
    MW -- "3. POST /adapter/charge (Retry loop)" --> ADP
    ADP -- "4. POST /finance/internal/bill (v1 hoac v2)" --> FINB
```

**Sequence diagram luồng xử lý khi Finance gặp sự cố rồi phục hồi (Tình huống 3 & 4):**
```mermaid
sequenceDiagram
    autonumber
    participant A as Academic B
    participant M as Middleware Broker (SQLite)
    participant D as Finance Adapter
    participant F as Finance B

    Note over F: Finance B đang nghẽn (delay 1.5s) hoặc tắt (Offline)
    A->>M: POST /events/enrollment (Canonical v1)
    M->>M: Validate Contract v1 & INSERT status='QUEUED'
    M-->>A: HTTP 202 Accepted (~28ms) - Đã tiếp nhận đơn!

    loop Worker Retry mỗi 0.15s - 0.3s
        M->>D: POST /adapter/charge
        D->>F: POST /finance/internal/bill
        F--xD: Timeout / ConnectionRefused
        D-->>M: HTTP 503 FINANCE_UNAVAILABLE
        M->>M: Cập nhật status='RETRY_PENDING', attempts++
    end

    Note over F: Finance B hết nghẽn / khởi động lại
    M->>D: Retry tự động
    D->>F: Chuyển đổi v1 -> v2 & gửi sang Finance B
    F-->>D: HTTP 200 BILLED (INV-B-001)
    D-->>M: HTTP 200
    M->>M: Cập nhật status='DELIVERED' (Eventual Consistency)
```

### 3.3. Đặc tả giao diện và kịch bản chuyển đổi dữ liệu (Adapter `v1 → v2`)
Khi `Finance B` nâng cấp lược đồ nội bộ sang `v2`, hàm `transform_canonical_to_internal` trong [finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py) thực hiện ánh xạ tại biên mà không ảnh hưởng `Academic B` hay `Middleware`:

| Trường từ `Canonical Contract v1` | Trường đích `Finance B (schema v2)` | Quy tắc chuyển đổi |
|---|---|---|
| `eventId` | `tx_ref` | Giữ nguyên làm khóa idempotency |
| `studentId` | `learner_code` | Đổi tên trường |
| `programType` | `study_track` | Đổi tên trường |
| `discountCode` | `waiver_code` | Đổi tên trường |
| `courses[].courseCode` | `subjects[].code` | Ánh xạ từng phần tử mảng |
| `courses[].credits` | `subjects[].credit_units` | Ép kiểu `int` |
| `courses[].hasLab` | `subjects[].practice_lab` | Ép kiểu `bool` |

### 3.4. Xử lý ngoại lệ, Retry, Idempotency và Dead-Letter Queue
- **Lỗi hợp đồng tại biên (`CONTRACT_VIOLATION`)**: `Middleware` kiểm tra bằng `validate_canonical_event()`; nếu thiếu trường hoặc `courses=[]`, trả ngay `HTTP 400` để chặn dữ liệu sai từ đầu.
- **Lỗi tạm thời (`RETRY_PENDING`)**: Khi `Adapter`/`Finance` trả `503` hoặc timeout, Worker giữ bản ghi trong SQLite và thử lại đến `max_retries`.
- **Lỗi schema vĩnh viễn (`DEAD_LETTER`)**: Khi `Finance` trả `HTTP 400` (`INTERNAL_SCHEMA_MISMATCH`), Worker không retry vô hạn mà chuyển bản ghi sang `DEAD_LETTER` kèm `last_error` để vận hành kiểm tra.
- **Chống tính tiền trùng (`Idempotency`)**: `Middleware` chống trùng theo `eventId` khi `enqueue`, và `Finance B` lưu `invoices_by_event[tx_id]` trả `IDEMPOTENT_OK` nếu nhận lại cùng `eventId`.

---

## CHƯƠNG 4. THỰC NGHIỆM 4 TÌNH HUỐNG, KIỂM THỬ VÀ ĐÁNH GIÁ PHỤ THUỘC

### 4.1. Thiết kế kịch bản thực nghiệm
Kịch bản chạy tự động trong [run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py) khởi tạo các HTTP server thật trên cổng loopback `127.0.0.1` và thực thi lần lượt:
- **Baseline**: Gửi đơn `SV002` để kiểm chứng **Business Rule Coupling**.
- **Tình huống 1 (Location Change)**: Chuyển `Finance A` và `Finance B` sang cổng mới; `Academic A` giữ code cũ, Phiên bản B chỉ cập nhật `finance_url` trong tệp cấu hình.
- **Tình huống 2 (Data Schema Change)**: Nâng cấp `Finance A` và `Finance B` từ `schema v1 → v2`; Phiên bản B chỉ đổi `target_internal_schema` của Adapter.
- **Tình huống 3 (Response Latency)**: Đặt độ trễ `delay = 1.5s > timeout = 0.6s`, sau đó khôi phục `delay = 0.0s`.
- **Tình huống 4 (Finance Offline → Recovery)**: Tắt hoàn toàn `Finance A` và `Finance B` khi `Academic` gửi đơn, sau đó bật lại `Finance B`.
- **Tình huống 5 & 6 (Ngoại lệ & Phản biện)**: Gửi đơn thiếu môn học (`courses=[]`) và gửi lệch schema qua hàng đợi để kiểm chứng `DEAD_LETTER`.

### 4.2. Bảng tổng hợp kết quả: Thành phần cần sửa – Lỗi phát sinh – Khả năng tiếp nhận

| Tình huống | Phiên bản | Thành phần cần sửa | Các lỗi phát sinh thực tế | Khả năng tiếp nhận yêu cầu | Đánh giá chiều phụ thuộc |
|---|---|---|---|---|---|
| **0. Baseline** *(Đơn `SV002` CLC, lab, học bổng 30%)* | **A** | Sửa logic tính giá trong `academic_a.py` nếu muốn đúng | Không lỗi HTTP nhưng **tính sai tiền**: `3,360,000 VND` (thực tế đúng là `5,155,000 VND`) | Tiếp nhận nhưng sai số liệu tài chính | **Business Rule Coupling cao** |
| | **B** | Không cần sửa | Không lỗi; `Finance B` tính đúng `5,155,000 VND` | Tiếp nhận `HTTP 202` → `DELIVERED` | **Tách biệt quy tắc nghiệp vụ** |
| **1. Thay đổi địa chỉ đích** *(Port Migration)* | **A** | **Sửa mã nguồn** `HARDCODED_FINANCE_A_URL` trong `academic_a.py` và triển khai lại | `<urlopen error timed out>` / từ chối kết nối cổng cũ | **Không tiếp nhận** (`accepted=False`) | **Location Coupling cao** |
| | **B** | Chỉ sửa `adapter.finance_url` trong **tệp cấu hình ngoài**; **0 dòng code** bị sửa | Không phát sinh lỗi | **Tiếp nhận bình thường** (`DELIVERED`, `INV-B-001`) | **Location Coupling thấp** |
| **2. Đổi cấu trúc trường dữ liệu** *(`v1 → v2`)* | **A** | **Sửa mã nguồn** `academic_a.py` để đổi tên trường theo `Finance A` | `HTTP 400 SCHEMA_MISMATCH` (thiếu `student_code`, `course_items`, ...) | **Không tiếp nhận** (`accepted=False`) | **Data Schema & Interface Coupling cao** |
| | **B** | Chỉ cập nhật **Adapter** (`target_internal_schema = "v2"`); `Academic B` & `Middleware` không đổi | Không lỗi ở `Academic`/`Middleware`; `Finance B` xuất hóa đơn với `internalSchemaUsed=v2` | **Tiếp nhận & xử lý bình thường** (`2,650,000 VND`) | **Data Schema Coupling được cô lập tại Adapter** |
| **3. Độ trễ phản hồi cao** *(`1.5s > 0.6s`)* | **A** | Không khắc phục được nếu giữ đồng bộ (tăng timeout làm treo sinh viên) | `TimeoutError: timed out` | **Từ chối yêu cầu** (`accepted=False`) | **Temporal Coupling cao** |
| | **B** | Không cần sửa | `Academic B` nhận `HTTP 202` trong `28ms`; Middleware giữ `RETRY_PENDING (attempts=1)` rồi tự chuyển `DELIVERED` | **Tiếp nhận tức thì 100%** | **Temporal Coupling thấp** |
| **4. Trạng thái Finance** *(Tắt rồi bật lại)* | **A** | Không hoạt động được khi `Finance A` tắt; mất yêu cầu trong thời gian tắt | `<urlopen error timed out>` | **Từ chối hoàn toàn** (`accepted=False`) | **Availability / Temporal Coupling cao** |
| | **B** | Không cần sửa | Giữ `RETRY_PENDING (attempts=1)` khi `Finance B` tắt; tự giao `DELIVERED` (`970,000 VND`) khi bật lại | **Tiếp nhận 100%** không mất đơn | **Chịu lỗi & Eventual Consistency** |
| **5 & 6. Ngoại lệ & Phản biện Queue** | **B** | Sửa dữ liệu gửi (`5`) hoặc sửa cấu hình Adapter (`6`) | - `courses=[]` → `HTTP 400 CONTRACT_VIOLATION`<br/>- Queue lệch schema `v1 → v2` → `DEAD_LETTER` (`INTERNAL_SCHEMA_MISMATCH`) | Chặn lỗi hợp đồng tại biên hoặc cách ly vào `DEAD_LETTER` | **Queue không mặc định lỏng nếu sai schema** |

### 4.3. Bằng chứng thực nghiệm trực tiếp trên Windows PowerShell

**Ảnh minh chứng 1 — Kết quả chạy thực tế `python experiments\run_4_scenarios.py`:**
![Thực nghiệm 4 tình huống Phiên bản A vs Phiên bản B trên Windows PowerShell](../evidence/screenshots/01_4_scenarios_comparison.png)

**Ảnh minh chứng 4 — Chuyển đổi dữ liệu `Canonical v1 → Internal v2` tại Adapter và truy vấn hàng đợi `GET /events/status` (`DELIVERED` & `DEAD_LETTER`):**
![Chuyển đổi dữ liệu Adapter và trạng thái hàng đợi Middleware](../evidence/screenshots/04_adapter_and_queue_status.png)

### 4.4. Kiểm thử tự động (`unittest`) và Ma trận yêu cầu – kiểm thử

| Mã YC | Yêu cầu kiểm chứng | Ca kiểm thử | Kết quả thực tế |
|---|---|---|---|
| `R01` | Quy tắc nghiệp vụ tính học phí đúng ở B so với lệch giá ở A | `test_01_baseline_business_rule_drift_in_a_vs_correct_in_b` | **PASS** (`3,360,000` vs `5,155,000`) |
| `R02` | Đổi địa chỉ đích làm gãy A nhưng không ảnh hưởng B | `test_02_location_change_breaks_a_but_not_b` | **PASS** |
| `R03` | Đổi cấu trúc trường `v2` làm gãy A (`400`) nhưng Adapter bảo vệ B | `test_03_schema_change_breaks_a_but_adapter_isolates_b` | **PASS** |
| `R04` | Độ trễ cao làm timeout A nhưng B nhận `HTTP 202` và tự phục hồi | `test_04_high_latency_rejects_a_but_b_accepts_and_recovers` | **PASS** |
| `R05` | `Finance` tắt rồi bật lại + kiểm thử ngoại lệ `CONTRACT_VIOLATION` | `test_05_finance_offline_and_recovery_plus_contract_error` | **PASS** |
| `R06` | Chứng minh Queue vẫn lỗi `DEAD_LETTER` nếu schema nội bộ sai | `test_06_queue_with_tight_schema_still_fails_dead_letter` | **PASS** |

**Ảnh minh chứng 2 — Kết quả chạy `python -m unittest discover -s tests -v` (`Ran 6 tests in 12.388s — OK`):**
![Kết quả unittest Chủ đề 10 trên Windows PowerShell](../evidence/screenshots/02_unittest_results.png)

### 4.5. Đánh giá tổng hợp từng loại phụ thuộc thực tế
- **Location Coupling**: Giảm hoàn toàn từ "sửa code + deploy lại" xuống "cập nhật JSON/biến môi trường".
- **Data Schema & Interface Coupling**: Được hấp thụ tại **Finance Adapter** nhờ **Canonical Contract v1** ổn định.
- **Business Rule Coupling**: Được triệt tiêu khi tách công thức học phí ra khỏi `Academic B`.
- **Temporal Coupling**: Được giải quyết nhờ **Middleware Outbox (`HTTP 202` + Retry)** giúp `Academic B` phản hồi trong `~28ms` ngay cả khi `Finance B` chậm `1.5s` hoặc tắt hoàn toàn.

---

## CHƯƠNG 5. ĐÁNH ĐỔI (TRADE-OFFS), VẬN HÀNH VÀ GIÁM SÁT PHIÊN BẢN B

### 5.1. Đánh đổi về độ phức tạp kiến trúc và vận hành
- **Số thành phần tăng gấp đôi**: Từ 2 thành phần (`Academic A`, `Finance A`) lên 4 thành phần (`Academic B`, `Middleware Broker`, `Finance Adapter`, `Finance B`) kèm kho lưu trữ hàng đợi SQLite, tệp cấu hình và hợp đồng JSON Schema.
- **Khó gỡ lỗi (Debugging) hơn**: Khi một yêu cầu không xuất hiện hóa đơn ngay, lập trình viên không thể chỉ nhìn vào một mã HTTP trả về mà phải truy vết qua `eventId` tại `/events/status` và log của cả Middleware lẫn Adapter.
- **Cần quy trình xử lý sự cố (Runbook `DEAD_LETTER`)**: Khi có thông điệp rơi vào `DEAD_LETTER` (như `EVT-DLQ-DEMO` ở Ảnh minh chứng 4), đội vận hành phải kiểm tra `last_error`, sửa cấu hình/schema rồi phát lại.

### 5.2. Đánh đổi về tính nhất quán dữ liệu (Consistency)
- **Phiên bản A — Nhất quán tức thời (Immediate / Strong Consistency)**: Khi `Academic A` nhận `HTTP 200`, dữ liệu hóa đơn đã chắc chắn nằm trong `Finance A`. Nhược điểm là phải đánh đổi bằng **Tính sẵn sàng (Availability)** khi `Finance` chậm hoặc tắt.
- **Phiên bản B — Nhất quán cuối cùng (Eventual Consistency)**: Khi `Academic B` nhận `HTTP 202 Accepted`, đơn đăng ký đã được tiếp nhận, nhưng khoản học phí có thể ở trạng thái `QUEUED` hoặc `RETRY_PENDING` trong một khoảng thời gian trước khi chuyển `DELIVERED`.
  - **Hệ quả thiết kế**: Phải xử lý giao diện sinh viên theo trạng thái *"Đã ghi nhận đăng ký, đang cập nhật học phí"* và **bắt buộc cài đặt Idempotency** theo `eventId` tại cả Middleware và `Finance B` để tránh thu tiền 2 lần khi cơ chế Retry chạy lại.

### 5.3. Khuyến nghị áp dụng thực tế
- **Nên dùng tích hợp đơn giản (gần Phiên bản A nhưng tách config ngoài)**: Khi hai module thuộc cùng một nhóm phát triển, lưu lượng nhỏ, nghiệp vụ bắt buộc biết kết quả tài chính tức thì trước khi đi tiếp.
- **Nên dùng kiến trúc Loose Coupling (Phiên bản B)**: Khi các hệ thống do nhiều đội ngũ độc lập vận hành, cần khả năng chịu lỗi khi bảo trì cục bộ, biểu phí/schema nội bộ thay đổi thường xuyên, hoặc cần mở rộng thêm nhiều bên tiêu thụ sự kiện.

---

## TỔNG KẾT

### 1. Ma trận truy vết tổng hợp

| Nội dung hồ sơ | Yêu cầu của đề (Chủ đề 10) | Thành phần thực thi | Minh chứng |
|---|---|---|---|
| Chương 1 | Coupling, Cohesion, 5 chiều phụ thuộc, không kết luận HTTP chặt / MQ lỏng | `version_a_tight/*`, `version_b_loose/*` | Ảnh MC #1, #4 |
| Chương 2 | Dữ liệu giả lập, ranh giới nghiệp vụ | `data/mock_enrollments.json`, `contracts/*`, `config/*` | Ảnh MC #3 |
| Chương 3 | Thiết kế Phiên bản A vs Phiên bản B (Contract, Config, Middleware, Adapter) | `middleware_broker.py`, `finance_adapter.py`, `finance_b.py` | Ảnh MC #3, #4 |
| Chương 4 | Thử 4 tình huống + ngoại lệ; Bảng thành phần cần sửa, lỗi, khả năng tiếp nhận | `experiments/run_4_scenarios.py`, `tests/test_coupling_comparison.py` | Ảnh MC #1, #2 |
| Chương 5 | Đánh đổi về độ phức tạp và nhất quán dữ liệu của Phiên bản B | `middleware_broker.py` (`DEAD_LETTER`, `RETRY_PENDING`), `finance_b.py` (Idempotent) | Ảnh MC #4 |

### 2. Kết luận và hướng phát triển
- **Kết luận**: Dự án đã chứng minh bằng cả lý thuyết lẫn thực nghiệm chạy thật trên Windows PowerShell rằng việc giảm Coupling cần giải quyết đồng bộ cả **5 chiều phụ thuộc** (Vị trí qua Config ngoài, Dữ liệu/Giao diện qua Canonical Contract & Adapter, Nghiệp vụ qua tách chủ sở hữu dữ liệu, Thời điểm qua Middleware Outbox), đồng thời làm rõ các đánh đổi về độ phức tạp vận hành và Eventual Consistency.
- **Hướng phát triển**: Thay hàng đợi SQLite bằng RabbitMQ/Kafka trong môi trường phân tán, bổ sung xác thực JWT/mTLS giữa các thành phần, hỗ trợ luồng hủy đăng ký học phần và tự động phát lại bản tin từ `DEAD_LETTER`.

---

## PHỤ LỤC A. HƯỚNG DẪN CÀI ĐẶT VÀ CHẠY LẠI DEMO (README)

### 1. Yêu cầu môi trường
- Python 3.10 trở lên (đã kiểm thử trên Python 3.13.0). Không cần cài thư viện ngoài (`pip install` không bắt buộc).

### 2. Chạy thực nghiệm 4 tình huống (1 lệnh)
```powershell
python experiments\run_4_scenarios.py
```

### 3. Chạy bộ kiểm thử tự động (`unittest`)
```powershell
python -m unittest discover -s tests -v
```

### 4. Chạy tách riêng từng thành phần (nhiều Terminal)
Xem hướng dẫn chi tiết các lệnh từng cửa sổ Terminal tại [README.md](file:///d:/CK_THHT/README.md).

---

## PHỤ LỤC B. DANH MỤC MÃ NGUỒN, CẤU HÌNH VÀ HỢP ĐỒNG

| Tệp | Vai trò |
|---|---|
| [data/mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json) | Dữ liệu giả lập 3 sinh viên và chính sách đơn giá/miễn giảm/phí lab |
| [config/version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json) | Cấu hình địa chỉ ngoài mã nguồn cho Academic B, Middleware, Adapter, Finance B |
| [contracts/enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json) | JSON Schema đặc tả hợp đồng `AcademicEnrollmentEvent_v1` |
| [version_a_tight/finance_a.py](file:///d:/CK_THHT/version_a_tight/finance_a.py) | Finance A hỗ trợ `--schema-mode v1/v2` và `--delay` |
| [version_a_tight/academic_a.py](file:///d:/CK_THHT/version_a_tight/academic_a.py) | Academic A gắn cứng URL, đơn giá `480,000đ`, schema `v1` và gọi đồng bộ |
| [version_b_loose/academic_b.py](file:///d:/CK_THHT/version_b_loose/academic_b.py) | Academic B đọc config ngoài và phát sự kiện chuẩn `v1` |
| [version_b_loose/middleware_broker.py](file:///d:/CK_THHT/version_b_loose/middleware_broker.py) | Middleware Outbox trên SQLite, `HTTP 202`, Retry & `DEAD_LETTER` |
| [version_b_loose/finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py) | Adapter chuyển đổi `Canonical v1 → Internal v1/v2` |
| [version_b_loose/finance_b.py](file:///d:/CK_THHT/version_b_loose/finance_b.py) | Finance B tự tính học phí đúng quy tắc và đảm bảo idempotent |
| [experiments/run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py) | Script chạy đối chứng 4 tình huống + Baseline + Ngoại lệ |
| [tests/test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py) | Bộ kiểm thử tích hợp `unittest` gồm 6 test cases |

---

## PHỤ LỤC C. DANH SÁCH MINH CHỨNG VÀ CÔNG CỤ HỖ TRỢ

| # | Minh chứng | Chương | Phụ trách | Trạng thái |
|---|---|---|---|---|
| 1 | Ảnh Windows PowerShell chạy thực nghiệm 4 tình huống (`01_4_scenarios_comparison.png`) | Chương 4 | Thành viên 3 | `[x]` |
| 2 | Ảnh Windows PowerShell chạy `unittest` 6/6 PASS (`02_unittest_results.png`) | Chương 4 | Thành viên 3 | `[x]` |
| 3 | Ảnh Windows PowerShell hiển thị `version_b_config.json` & `Canonical v1` (`03_contract_and_config.png`) | Chương 2 | Thành viên 1 | `[x]` |
| 4 | Ảnh Windows PowerShell chuyển đổi `Adapter v1→v2` & `GET /events/status` (`04_adapter_and_queue_status.png`) | Chương 4, 5 | Thành viên 1 | `[x]` |
| 5 | Log thực nghiệm [scenario_results.txt](file:///d:/CK_THHT/evidence/scenario_results.txt) và [test_results.txt](file:///d:/CK_THHT/evidence/test_results.txt) | Chương 4 | Thành viên 3 | `[x]` |

**Công cụ AI hỗ trợ đã sử dụng**: Nhóm sử dụng trợ lý AI lập trình để tham khảo cấu trúc báo cáo 12 bước, hỗ trợ sinh khung mã Python cho Phiên bản A/B, kịch bản thử 4 tình huống và bộ kiểm thử `unittest`; toàn bộ mã nguồn, dữ liệu giả lập, kết quả chạy thực tế và ảnh chụp màn hình đều đã được nhóm kiểm chứng trực tiếp.
