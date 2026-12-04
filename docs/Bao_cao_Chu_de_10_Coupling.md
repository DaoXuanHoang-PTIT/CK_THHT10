# BÁO CÁO CHỦ ĐỀ 10: ĐÁNH GIÁ TIGHT COUPLING VÀ LOOSE COUPLING TRONG THIẾT KẾ TÍCH HỢP

> **Phạm vi dữ liệu**: Toàn bộ sinh viên (`SV001`–`SV003`), học phần và biểu phí trong [mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json) đều là **dữ liệu giả lập**, không sử dụng dữ liệu cá nhân thực tế.

---

## 1. Mô tả bài toán

Xây dựng và đánh giá hai phiên bản tích hợp cùng phục vụ luồng nghiệp vụ **Academic → Finance** (khi sinh viên đăng ký học phần trên hệ thống **Academic**, thông tin được chuyển sang **Finance** để tính và ghi nhận công nợ học phí):

- **Phiên bản A (`version_a_tight/`) — Tight Coupling**: `Academic A` gọi trực tiếp HTTP API của `Finance A`, gắn cứng URL đích, gắn cứng tên trường dữ liệu nội bộ, tự tính sẵn học phí trong code và xử lý đồng bộ.
- **Phiên bản B (`version_b_loose/`) — Loose Coupling**: `Academic B` đọc địa chỉ từ cấu hình ngoài mã nguồn ([version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json)), gửi thông điệp theo hợp đồng chuẩn ổn định ([enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json)) qua **Middleware Broker** (hàng đợi lưu trữ bền vững + retry + dead-letter) và **Finance Adapter** trước khi tới `Finance B`.

---

## 2. Cơ sở lý thuyết và kiến thức cần trình bày

### 2.1. Coupling và Cohesion
- **Coupling (Mức độ phụ thuộc giữa các thành phần)**: Đo mức độ một module/ứng dụng biết và phụ thuộc vào chi tiết bên trong của module/ứng dụng khác. Coupling càng cao (**Tight Coupling**), một thay đổi nhỏ ở bên này càng dễ làm hỏng hoặc kéo theo phải sửa bên kia.
- **Cohesion (Tính gắn kết nội bộ)**: Đo mức độ các thành phần bên trong một module cùng phục vụ một trách nhiệm nghiệp vụ thống nhất. Nguyên tắc thiết kế tốt là **High Cohesion, Low Coupling**: mỗi hệ thống tự quản lý trọn vẹn nghiệp vụ lõi của mình (Academic quản lý đăng ký học phần; Finance quản lý đơn giá, miễn giảm, hóa đơn) và giao tiếp qua biên giới tối giản.

### 2.2. Năm chiều phụ thuộc giữa các ứng dụng
1. **Phụ thuộc giao diện (Interface / Contract Coupling)**: Phụ thuộc vào tên endpoint, phương thức gọi, tham số đầu vào/đầu ra.
2. **Phụ thuộc cấu trúc dữ liệu (Data Format / Schema Coupling)**: Phụ thuộc vào tên trường (`ma_sv` vs `student_code`), kiểu dữ liệu, cấu trúc phẳng hay lồng nhau.
3. **Phụ thuộc vị trí dịch vụ (Location / Endpoint Coupling)**: Phụ thuộc vào IP/port/URL gắn cứng trong mã nguồn thay vì cấu hình ngoài hoặc service discovery.
4. **Phụ thuộc thời điểm hoạt động (Temporal / Availability Coupling)**: Yêu cầu bên nhận phải trực tuyến và phản hồi kịp trong cửa sổ timeout của bên gửi (đồng bộ) so với cơ chế đệm lưu–chuyển (store-and-forward).
5. **Phụ thuộc quy tắc nghiệp vụ (Business Rule / Semantic Coupling)**: Bên gửi nhúng hoặc tính hộ logic nghiệp vụ của bên nhận (ví dụ Academic A tự nhân `480,000 VND/tín chỉ` thay vì để Finance tự tính theo hệ đào tạo và học bổng).

### 2.3. Ảnh hưởng đến thay đổi, bảo trì và mở rộng
- **Thay đổi (Change Impact)**: Tight coupling gây hiệu ứng domino (*ripple effect*): đổi một trường JSON hoặc đổi port ở Finance buộc phải sửa code, build và deploy lại Academic.
- **Bảo trì (Maintenance)**: Lỗi lệch quy tắc nghiệp vụ khó phát hiện (Academic tính một kiểu, Finance áp dụng biểu phí mới một kiểu).
- **Mở rộng (Scalability & Evolution)**: Khi cần thêm hệ thống tiêu thụ mới (như Thông báo SMS/Email) hoặc nâng cấp Finance theo từng phần, kiến trúc Loose Coupling cho phép gắn thêm subscriber hoặc đổi Adapter mà không đụng vào lõi Academic.

### 2.4. Phản biện: Không kết luận HTTP luôn chặt và Message Queue luôn lỏng
- **HTTP không mặc định chặt**: Nếu giao tiếp qua HTTP sử dụng **cấu hình URL ngoài mã nguồn + hợp đồng thông điệp chuẩn (Canonical Contract) + Adapter + cơ chế bất đồng bộ (`202 Accepted` / polling / webhook)**, thì HTTP vẫn đạt mức lỏng cao về vị trí, dữ liệu, giao diện và thời điểm.
- **Message Queue không mặc định lỏng**: Nếu Producer đẩy trực tiếp cấu trúc dữ liệu nội bộ gắn cứng lên hàng đợi, hoặc nhúng quy tắc tính tiền của Consumer vào sự kiện, thì dù dùng RabbitMQ/Kafka hệ thống vẫn bị **Tight Coupling về dữ liệu và nghiệp vụ** (trong thực nghiệm mục `[6]` bên dưới, khi cấu hình sai schema đẩy qua hàng đợi tới Finance `v2`, thông điệp vẫn lỗi `INTERNAL_SCHEMA_MISMATCH` và rơi vào `DEAD_LETTER`).
- **Kết luận**: Mức độ Tight/Loose Coupling phụ thuộc vào **thiết kế hợp đồng, ranh giới nghiệp vụ và cách quản lý phụ thuộc**, không chỉ phụ thuộc vào giao thức truyền tải.

---

## 3. Thiết kế kiến trúc hai phiên bản

### Phiên bản A — Tight Coupling
```mermaid
flowchart LR
    ACA["Academic A<br/>(academic_a.py)<br/>- Hard-code URL :8101<br/>- Hard-code giá 480,000đ<br/>- Payload schema nội bộ v1<br/>- Gọi HTTP đồng bộ timeout 1s"]
    FINA["Finance A<br/>(finance_a.py)<br/>POST /api/v1/tuition/charge<br/>(schema v1/v2, delay)"]

    ACA -- "HTTP POST đồng bộ<br/>(phụ thuộc chặt 5 chiều)" --> FINA
```

### Phiên bản B — Loose Coupling
```mermaid
flowchart LR
    CFG[("External Config<br/>version_b_config.json")]
    ACB["Academic B<br/>(academic_b.py)<br/>- Chỉ gửi Canonical Event v1<br/>- Không chứa giá tiền"]
    MW["Middleware Broker<br/>(middleware_broker.py)<br/>- Validate Contract v1<br/>- SQLite Outbox Queue<br/>- Retry & Dead-Letter"]
    ADP["Finance Adapter<br/>(finance_adapter.py)<br/>- Map Canonical v1 -> v1/v2"]
    FINB["Finance B<br/>(finance_b.py)<br/>- Tự tính học phí & học bổng<br/>- Idempotent theo eventId"]

    CFG -. "Đọc URL ngoài code" .-> ACB
    CFG -. "Đọc adapter_url" .-> MW
    CFG -. "Đọc finance_url & schema" .-> ADP
    ACB -- "1. HTTP 202 Accepted" --> MW
    MW -- "2. Async Retry" --> ADP
    ADP -- "3. Internal Schema" --> FINB
```

---

## 4. Đánh giá 4 tình huống thử nghiệm và đánh đổi kiến trúc

### 4.1. Bảng tổng hợp kết quả thử nghiệm thực tế (Phiên bản A vs Phiên bản B)

| Tình huống thử nghiệm | Phiên bản | Thành phần cần sửa | Lỗi phát sinh thực tế | Khả năng tiếp nhận yêu cầu | Chiều phụ thuộc được kiểm chứng |
|---|---|---|---|---|---|
| **0. Baseline**<br/>*(Gửi đơn `SV002` hệ CLC, học bổng 30%, có lab)* | **A** | Cần sửa code `academic_a.py` nếu muốn đúng biểu phí | Không lỗi HTTP nhưng **tính sai tiền**: `3,360,000 VND` (đúng phải là `5,155,000 VND`) | Tiếp nhận được nhưng dữ liệu tài chính sai lệch | **Business Rule Coupling** |
| | **B** | Không cần sửa | Không lỗi; `Finance B` tự áp đơn giá CLC + lab − 30% ra `5,155,000 VND` | Tiếp nhận `HTTP 202` → `DELIVERED` | **High Cohesion & Business Rule Decoupling** |
| **1. Đổi địa chỉ đích**<br/>*(Đổi port Finance sang cổng mới)* | **A** | **Phải sửa mã nguồn** `HARDCODED_FINANCE_A_URL` trong `academic_a.py` và triển khai lại | `<urlopen error timed out>` / từ chối kết nối tới cổng cũ | **Không tiếp nhận** (`accepted=False`) | **Location Coupling** |
| | **B** | Chỉ cập nhật `adapter.finance_url` trong **tệp cấu hình ngoài**; **0 dòng code** bị sửa | Không phát sinh lỗi | **Tiếp nhận bình thường** (`HTTP 202` → `DELIVERED`) | **Location Decoupling** |
| **2. Đổi cấu trúc trường dữ liệu**<br/>*(Finance nâng cấp `schema v1` → `v2`)* | **A** | **Phải sửa mã nguồn** `academic_a.py` để đổi tên trường (`ma_sv` → `student_code`, `so_tin_chi` → `course_items`) | `HTTP 400 SCHEMA_MISMATCH` | **Không tiếp nhận** (`accepted=False`) | **Data Schema & Interface Coupling** |
| | **B** | Chỉ đổi `target_internal_schema = "v2"` ở biên **Adapter**; `Academic B` và `Middleware` giữ nguyên | Không lỗi ở Academic/Middleware; Adapter chuyển đổi sang `v2` thành công | **Tiếp nhận & xử lý bình thường** (`internalSchemaUsed=v2`) | **Data Schema Decoupling qua Adapter** |
| **3. Độ trễ phản hồi cao**<br/>*(Finance chậm `1.5s` > timeout `0.6s`)* | **A** | Không khắc phục được nếu giữ mô hình đồng bộ hiện tại (hoặc phải nới timeout làm treo luồng đăng ký) | `TimeoutError: timed out` sau `0.6s` | **Từ chối yêu cầu** (`accepted=False`), trải nghiệm người dùng bị treo | **Temporal Coupling** |
| | **B** | Không cần sửa code | Academic nhận `HTTP 202` trong `~28ms`; Middleware ghi nhận `RETRY_PENDING` khi Finance chậm rồi tự chuyển `DELIVERED` khi hết nghẽn | **Tiếp nhận tức thì** (`accepted=True`), không mất đơn | **Temporal Decoupling** |
| **4. Trạng thái Finance**<br/>*(Finance tắt/offline rồi bật lại)* | **A** | Không thể hoạt động cho đến khi Finance bật lại; các yêu cầu trong lúc tắt bị mất | `<urlopen error timed out>` / `ConnectionRefusedError` | **Từ chối hoàn toàn** (`accepted=False`) | **Temporal & Availability Coupling** |
| | **B** | Không cần sửa code | Trong lúc tắt: hàng đợi giữ trạng thái `RETRY_PENDING`; khi bật lại: tự giao thành công (`DELIVERED`) | **Vẫn tiếp nhận 100%** yêu cầu (`HTTP 202`) | **Temporal Decoupling & Resilience** |
| **5 & 6. Tình huống ngoại lệ**<br/>*(Sai Contract / Sai Schema qua Queue)* | **B** | Sửa dữ liệu gửi (lỗi hợp đồng) hoặc sửa Adapter config (lỗi `DEAD_LETTER`) | - Gửi `courses=[]` → Middleware chặn `HTTP 400 CONTRACT_VIOLATION`<br/>- Queue đẩy lệch schema → `DEAD_LETTER` (`INTERNAL_SCHEMA_MISMATCH`) | Từ chối dữ liệu sai ngay tại biên hoặc cách ly vào Dead-Letter để không mất vết | **Contract Validation & Queue không mặc định lỏng** |

### 4.2. Đánh đổi (Trade-offs) của Phiên bản B
Giảm Coupling không miễn phí; Phiên bản B phải đánh đổi ở 2 khía cạnh lớn:

1. **Độ phức tạp kiến trúc và vận hành (Operational Complexity)**:
   - Số thành phần tăng từ 2 (`Academic A`, `Finance A`) lên 4 (`Academic B`, `Middleware Broker`, `Finance Adapter`, `Finance B`) kèm tệp cấu hình và hợp đồng schema.
   - Cần bổ sung cơ chế giám sát hàng đợi (`/events/status`), xử lý bản tin hỏng (`DEAD_LETTER`) và truy vết qua `eventId`.
2. **Tính nhất quán dữ liệu (Data Consistency)**:
   - Phiên bản A cho **nhất quán tức thời (Immediate / Strong Consistency)**: sau khi HTTP `200` trả về, công nợ đã chắc chắn ghi xong ở Finance.
   - Phiên bản B chuyển sang **nhất quán cuối cùng (Eventual Consistency)**: tại thời điểm `Academic B` nhận `HTTP 202`, hóa đơn chưa có ngay (`QUEUED` / `RETRY_PENDING`) và chỉ hoàn tất sau một khoảng trễ khi Worker giao xong. Do đó bắt buộc phải có **tính lũy đẳng (Idempotency)** theo `eventId` tại `Finance B` để tránh thu tiền trùng khi Middleware retry.

---

## 5. Hướng dẫn cài đặt và chạy lại demo

Xem chi tiết tại [README.md](file:///d:/CK_THHT/README.md):
- Chạy thực nghiệm tự động cả 4 tình huống: `python experiments\run_4_scenarios.py`
- Chạy bộ kiểm thử tự động: `python -m unittest discover -s tests -v`

---

## 6. Bằng chứng kiểm thử và nhận xét kết quả

### 6.1. Bằng chứng thực nghiệm 4 tình huống trên Windows PowerShell
Kết quả chạy thực tế `python experiments\run_4_scenarios.py` (lưu tại [scenario_results.txt](file:///d:/CK_THHT/evidence/scenario_results.txt)):

![Thực nghiệm 4 tình huống Phiên bản A vs Phiên bản B trên Windows PowerShell](../evidence/screenshots/01_4_scenarios_comparison.png)

### 6.2. Kết quả kiểm thử tự động (`unittest`)
Đã chạy `python -m unittest discover -s tests -v` trên [test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py) — **6/6 test cases đạt (`OK` trong `12.388s` trên PowerShell; log tại [test_results.txt](file:///d:/CK_THHT/evidence/test_results.txt))**:

![Kết quả unittest Chủ đề 10 trên Windows PowerShell](../evidence/screenshots/02_unittest_results.png)

### 6.3. Minh họa Hợp đồng thông điệp chuẩn và Cấu hình ngoài mã nguồn
![Hợp đồng Canonical Contract v1 và Cấu hình ngoài mã nguồn](../evidence/screenshots/03_contract_and_config.png)

### 6.4. Nhận xét kết quả
- Thực nghiệm cho thấy **Phiên bản A** chỉ đơn giản khi triển khai ban đầu, nhưng dễ đứt gãy ở mọi thay đổi thực tế (đổi port, đổi schema, chậm mạng, bảo trì) và gây sai lệch nghiệp vụ (`3,360,000` vs `5,155,000 VND`).
- **Phiên bản B** cô lập hiệu quả từng chiều phụ thuộc: cấu hình ngoài xử lý **Location**, Adapter xử lý **Data Schema**, tách logic tính tiền xử lý **Business Rule**, và Middleware Outbox xử lý **Temporal Coupling**.
- Đồng thời trường hợp `EVT-DLQ-006` (`test_06`) chứng minh rõ ràng: **dùng hàng đợi vẫn lỗi như thường nếu vi phạm cấu trúc dữ liệu giữa các bên** — khẳng định kiến trúc hợp đồng mới là yếu tố quyết định độ lỏng, không phải tên giao thức.

---

## 7. Phân công nhiệm vụ nhóm (3 thành viên)

> **Nguyên tắc làm việc nhóm**: Cả 3 thành viên đều hiểu rõ kiến trúc 2 phiên bản, luồng dữ liệu qua Middleware/Adapter, 5 chiều phụ thuộc và kết quả của cả 4 tình huống thử nghiệm.

| Thành viên | Vai trò | Nhiệm vụ chính trong dự án | Tệp / Sản phẩm phụ trách | Nội dung chuẩn bị bảo vệ |
|---|---|---|---|---|
| **Thành viên 1** *(Nhóm trưởng — Đóng vai trò chính)*<br/>`[Họ tên - MSSV]` | Kiến trúc sư tích hợp & Xây dựng Phiên bản B (Loose Coupling) | - Thiết kế mô hình so sánh Tight vs Loose Coupling theo 5 chiều phụ thuộc.<br/>- Xây dựng hợp đồng thông điệp chuẩn `Canonical Contract v1` và cấu hình ngoài mã nguồn.<br/>- Xây dựng **Middleware Broker** (SQLite Outbox, `HTTP 202`, Retry, Dead-Letter), **Finance Adapter** (`v1`→`v2`) và **Finance B**.<br/>- Tổng hợp phân tích đánh đổi và báo cáo chính. | - [enrollment_event_v1.schema.json](file:///d:/CK_THHT/contracts/enrollment_event_v1.schema.json)<br/>- [version_b_config.json](file:///d:/CK_THHT/config/version_b_config.json)<br/>- [middleware_broker.py](file:///d:/CK_THHT/version_b_loose/middleware_broker.py)<br/>- [finance_adapter.py](file:///d:/CK_THHT/version_b_loose/finance_adapter.py)<br/>- [finance_b.py](file:///d:/CK_THHT/version_b_loose/finance_b.py)<br/>- [academic_b.py](file:///d:/CK_THHT/version_b_loose/academic_b.py) | - Phân tích 5 chiều phụ thuộc & nguyên lý Adapter/Middleware.<br/>- Giải thích đánh đổi Eventual Consistency, Idempotency & phản biện HTTP vs Message Queue. |
| **Thành viên 2**<br/>`[Họ tên - MSSV]` | Phát triển Phiên bản A (Tight Coupling), Dữ liệu giả lập & Lý thuyết | - Xây dựng bộ dữ liệu giả lập đăng ký học phần & chính sách học phí.<br/>- Xây dựng **Phiên bản A** (`academic_a.py`, `finance_a.py`) minh họa các điểm gắn cứng (URL, schema v1, đơn giá 480k, timeout đồng bộ).<br/>- Biên soạn phần lý thuyết Coupling, Cohesion và hướng dẫn chạy demo (`README.md`). | - [mock_enrollments.json](file:///d:/CK_THHT/data/mock_enrollments.json)<br/>- [finance_a.py](file:///d:/CK_THHT/version_a_tight/finance_a.py)<br/>- [academic_a.py](file:///d:/CK_THHT/version_a_tight/academic_a.py)<br/>- [README.md](file:///d:/CK_THHT/README.md) | - Trình bày các biểu hiện Tight Coupling ở Phiên bản A.<br/>- Giải thích vì sao Academic A tính sai tiền cho `SV002` và gãy khi đổi port/schema. |
| **Thành viên 3**<br/>`[Họ tên - MSSV]` | Kịch bản 4 tình huống, Kiểm thử tự động & Bằng chứng | - Xây dựng kịch bản tự động chạy 4 tình huống + ngoại lệ (`run_4_scenarios.py`).<br/>- Xây dựng bộ kiểm thử `unittest` (`test_coupling_comparison.py` — 6 test cases).<br/>- Chạy thực nghiệm trên Windows PowerShell, chụp ảnh minh chứng và tổng hợp bảng so sánh kết quả. | - [run_4_scenarios.py](file:///d:/CK_THHT/experiments/run_4_scenarios.py)<br/>- [test_coupling_comparison.py](file:///d:/CK_THHT/tests/test_coupling_comparison.py)<br/>- [scenario_results.txt](file:///d:/CK_THHT/evidence/scenario_results.txt)<br/>- [test_results.txt](file:///d:/CK_THHT/evidence/test_results.txt)<br/>- `evidence/screenshots/*.png` | - Demo chạy trực tiếp `run_4_scenarios.py` và `unittest`.<br/>- Trình bày bảng so sánh thành phần cần sửa, lỗi phát sinh và ca `DEAD_LETTER`. |

---

## 8. Công cụ hỗ trợ đã sử dụng
- Nhóm sử dụng trợ lý AI lập trình để hỗ trợ thiết kế cấu trúc thử nghiệm 4 tình huống, sinh khung mã Python cho Phiên bản A/B, bộ kiểm thử `unittest` và rà soát trình bày báo cáo; toàn bộ mã nguồn, kết quả chạy thực tế và ảnh chụp màn hình đều đã được nhóm tự kiểm tra lại.
