# BÁO CÁO MÔ TẢ & CHÚ THÍCH DỮ LIỆU FEATURE (ML DATASET REPORT)

## 1. Tổng Quan Bài Toán & Cấu Trúc Dữ Liệu (Problem & Data Architecture)

- **Bài toán**: Phân loại rủi ro chi tiêu của khách hàng (Customer Spending Risk Classification).
- **Mục tiêu**: Tại một ngày lịch $D$ bất kỳ trong tháng, dự báo xem tổng chi tiêu của khách hàng đến cuối tháng đó có vượt quá ngưỡng chi tiêu quy định (`spending_limit`) hay không.
- **Biến mục tiêu (`target`)**:
  - `1`: Khách hàng vượt ngưỡng chi tiêu quy định ($final\_spending > spending\_limit$).
  - `0`: Khách hàng không vượt ngưỡng chi tiêu quy định.
  - **Công thức tính toán nhãn**:
    $$\text{final\_spending} = \text{spent\_so\_far}(D) + \text{future\_spending}(D+1 \rightarrow \text{cuối tháng})$$
- **Đơn vị quan sát (Granularity)**: Cấp độ **Khách hàng × Ngày** (`customer_id`, `date`). Mỗi dòng thể hiện snapshot hành vi chi tiêu và trạng thái tích lũy của một khách hàng tính đến hết ngày giao dịch $D$.
- **Nguồn dữ liệu đầu vào**: Bộ dữ liệu Online Retail II (Excel gồm 2 sheet cho 2 giai đoạn 2009–2010 và 2010–2011).

---

## 2. Tiền Xử Lý Dữ Liệu & Quy Tắc Làm Sạch (Data Cleaning & Quality Controls)

- **Chuẩn hóa tên cột**: Chuyển tất cả tên cột về dạng `snake_case` thống nhất.
- **Loại bỏ bản ghi thiếu định danh**: Xóa các dòng khuyết thiếu `customer_id` (giao dịch ẩn danh tại điểm bán hàng không định danh được khách hàng).
- **Loại bỏ dữ liệu thời gian không hợp lệ**: Xóa các dòng khuyết thiếu hoặc lỗi định dạng ngày `invoicedate`.
- **Lọc hàng hủy / trả hàng (Returns & Cancellations)**: Loại bỏ các giao dịch có `quantity <= 0` để tập trung vào hành vi chi tiêu mua hàng thực tế của khách hàng.
- **Lọc lỗi nhập liệu giá (Price Errors)**: Loại bỏ các bản ghi có `price <= 0`.
- **Tổng hợp mức ngày (Daily Aggregation)**:
  - Tính `transaction_amount` = `quantity` × `price`.
  - Gom nhóm các đơn hàng trong cùng một ngày lịch của từng khách hàng về 1 dòng duy nhất.

---

## 3. Nguyên Tắc Kiểm Soát Rò Rỉ Dữ Liệu (Data Leakage Prevention Rules)

1. **Cửa sổ thời gian nghiêm ngặt (Strict Temporal Scoping)**: Tất cả các đặc trưng (rolling windows, cumulative spending, expanding history) CHỈ được phép tính toán dựa trên dữ liệu phát sinh từ ngày $D$ trở về trước.
2. **Cửa sổ Rolling theo Ngày Lịch (Calendar-Day Windows)**: Sử dụng khoảng thời gian ngày lịch thực tế (7, 14, 30 ngày lịch) và điền 0 cho những ngày không có giao dịch, tránh lỗi lệch dữ liệu do tần suất mua hàng không đều giữa các khách hàng.
3. **Bảo mật thông tin tương lai (Future Information Masking)**:
   - Các biến tương lai như `future_spending`, `final_spending` và `spending_limit` chỉ dùng để tạo biến mục tiêu `target` và **tuyệt đối KHÔNG được lưu dưới dạng cột đặc trưng** trong file dữ liệu đầu ra (`ml_dataset.csv`).

---

## 4. Danh Mục & Chú Thích Chi Tiết Các Features (Data Feature Dictionary)

### 4.1. Định Danh & Thời Gian (Identifiers & Temporal Features)

| Tên Feature | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- |
| `customer_id` | `String` | Mã định danh duy nhất của khách hàng. |
| `date` | `Datetime` | Ngày quan sát $D$ (đã chuẩn hóa về 00:00:00). |
| `day_of_month` | `Integer` | Ngày trong tháng của ngày quan sát $D$ (từ 1 đến 28/29/30/31). |
| `day_of_week` | `Integer` | Thứ trong tuần (0 = Thứ Hai, 1 = Thứ Ba, ..., 6 = Chủ Nhật). |
| `is_weekend` | `Integer` | Cờ nhị phân đánh dấu ngày cuối tuần (1: Thứ Bảy/Chủ Nhật, 0: Ngày thường). |
| `month` | `Integer` | Tháng của ngày quan sát $D$ (từ 1 đến 12). |
| `year` | `Integer` | Năm của ngày quan sát $D$ (2009, 2010, 2011). |
| `days_elapsed` | `Integer` | Số ngày lịch đã trôi qua trong tháng tính tới hết ngày $D$ (tương đương `day_of_month`). |
| `days_remaining` | `Integer` | Số ngày lịch còn lại trong tháng tính từ sau ngày $D$. |
| `month_progress` | `Float` | Tiến độ thời gian đã qua trong tháng ($\text{days\_elapsed} / \text{days\_in\_month}$), có giá trị trong khoảng $[0, 1]$. |

---

### 4.2. Chi Tiêu Tích Lũy Trong Tháng (Within-Month Cumulative Spending)

| Tên Feature | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- |
| `spent_so_far` | `Float` | Tổng số tiền (£) khách hàng đã chi tiêu tích lũy từ đầu tháng đến hết ngày $D$. |
| `avg_daily_spending` | `Float` | Mức chi tiêu trung bình mỗi ngày lịch từ đầu tháng ($\text{spent\_so\_far} / \text{days\_elapsed}$). |

---

### 4.3. Hành Vi Chi Tiêu Gần Đây theo Cửa Sổ Lịch (Recent Rolling Behavior)

| Tên Feature | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- |
| `spending_7d` | `Float` | Tổng tiền chi tiêu trong cửa sổ 7 ngày lịch gần nhất (từ $D-6$ đến $D$). |
| `spending_14d` | `Float` | Tổng tiền chi tiêu trong cửa sổ 14 ngày lịch gần nhất (từ $D-13$ đến $D$). |
| `spending_30d` | `Float` | Tổng tiền chi tiêu trong cửa sổ 30 ngày lịch gần nhất (từ $D-29$ đến $D$). |
| `transaction_count_7d` | `Float` | Tổng số hóa đơn (giao dịch phân biệt) phát sinh trong 7 ngày lịch gần nhất. |
| `transaction_count_14d` | `Float` | Tổng số hóa đơn (giao dịch phân biệt) phát sinh trong 14 ngày lịch gần nhất. |
| `transaction_count_30d` | `Float` | Tổng số hóa đơn (giao dịch phân biệt) phát sinh trong 30 ngày lịch gần nhất. |

---

### 4.4. Độ Biến Động & Tần Suất Chi Tiêu (Spending Volatility Features)

| Tên Feature | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- |
| `spending_std_7d` | `Float` | Độ lệch chuẩn chi tiêu hàng ngày trong cửa sổ 7 ngày lịch. |
| `spending_std_14d` | `Float` | Độ lệch chuẩn chi tiêu hàng ngày trong cửa sổ 14 ngày lịch. |
| `spending_std_30d` | `Float` | Độ lệch chuẩn chi tiêu hàng ngày trong cửa sổ 30 ngày lịch. |
| `spending_mean_7d` | `Float` | Chi tiêu trung bình hàng ngày trong cửa sổ 7 ngày lịch (tính cả ngày không giao dịch = 0). |
| `spending_mean_14d` | `Float` | Chi tiêu trung bình hàng ngày trong cửa sổ 14 ngày lịch. |
| `spending_mean_30d` | `Float` | Chi tiêu trung bình hàng ngày trong cửa sổ 30 ngày lịch. |
| `spending_cv_7d` | `Float` | Hệ số biến thiên chi tiêu ($\text{std} / \text{mean}$) trong 7 ngày lịch. Đo lường độ biến động tương đối độc lập với quy mô chi tiêu. |
| `spending_cv_14d` | `Float` | Hệ số biến thiên chi tiêu trong 14 ngày lịch. |
| `spending_cv_30d` | `Float` | Hệ số biến thiên chi tiêu trong 30 ngày lịch. |
| `transaction_volatility_7d` | `Float` | Độ lệch chuẩn số lượng giao dịch hàng ngày trong cửa sổ 7 ngày lịch. |
| `transaction_volatility_14d` | `Float` | Độ lệch chuẩn số lượng giao dịch hàng ngày trong cửa sổ 14 ngày lịch. |
| `transaction_volatility_30d` | `Float` | Độ lệch chuẩn số lượng giao dịch hàng ngày trong cửa sổ 30 ngày lịch. |

---

### 4.5. Độ Tươi Giao Dịch (Recency Features)

| Tên Feature | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- |
| `days_since_last_transaction` | `Float` | Số ngày lịch trôi qua từ lần giao dịch gần nhất trước đó đến ngày $D$. Giá trị đặc biệt `-1.0` đại diện cho lần giao dịch đầu tiên của khách hàng. |

---

### 4.6. Xu Hướng & Đà Chi Tiêu (Trend & Momentum Features)

| Tên Feature | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- |
| `previous_transaction_spending` | `Float` | Tổng số tiền chi tiêu ở ngày giao dịch liền trước đó của khách hàng. |
| `spending_change` | `Float` | Chênh lệch chi tiêu giữa ngày $D$ và ngày giao dịch liền trước đó ($\text{daily\_spending}(D) - \text{previous\_transaction\_spending}$). |
| `spending_growth_rate` | `Float` | Tốc độ tăng trưởng chi tiêu tương đối ($\text{spending\_change} / \text{previous\_transaction\_spending}$). |

---

### 4.7. Lịch Sử Lâu Dài (Expanding History Baseline)

| Tên Feature | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- |
| `historical_avg_spending` | `Float` | Trung bình chi tiêu ngày mở rộng (expanding mean) của khách hàng trên toàn bộ lịch sử TRƯỚC ngày $D$ (sử dụng `shift(1)` để không rò rỉ ngày $D$). Mang giá trị `NaN` ở giao dịch đầu tiên. |

---

### 4.8. Đặc Trưng Cơ Sở Tại Ngày Quan Sát $D$ (Base Daily Aggregations)

| Tên Feature | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- |
| `daily_spending` | `Float` | Tổng số tiền (£) khách hàng chi tiêu phát sinh trong đúng ngày $D$. |
| `transaction_count` | `Integer` | Số lượng hóa đơn (giao dịch phân biệt) phát sinh trong ngày $D$. |
| `item_quantity` | `Integer` | Tổng số lượng đơn vị sản phẩm mua trong ngày $D$. |
| `avg_transaction_amount` | `Float` | Giá trị chi tiêu trung bình trên mỗi hóa đơn trong ngày $D$. |
| `max_transaction_amount` | `Float` | Giá trị hóa đơn cao nhất phát sinh trong ngày $D$. |

---

### 4.9. Biến Mục Tiêu (Target Variable)

| Tên Cột | Kiểu Dữ Liệu | Mô Tả & Ý Nghĩa |
| :--- | :--- | :--- |
| `target` | `Integer (0/1)` | Nhãn phân loại nhị phân (`1`: tổng chi tiêu tháng vượt ngưỡng `spending_limit`, `0`: trong ngưỡng an toàn). |

---

## 5. Quy Trình Tổng Hợp Dữ Liệu & Kiểm Thử (Pipeline Steps)

1. **`load_data`**: Đọc và hợp nhất 2 sheet dữ liệu từ file Excel gốc `online_retail_II.xlsx`.
2. **`clean_data`**: Chuẩn hóa tên cột, chuyển đổi kiểu dữ liệu ngày tháng, lọc bỏ các dòng thiếu định danh, các đơn hàng hủy (`quantity <= 0`) và lỗi giá (`price <= 0`).
3. **`create_transaction_amount`**: Tính `transaction_amount` và chuẩn hóa ngày về 00:00:00.
4. **`aggregate_customer_day`**: Gom nhóm dữ liệu về cấp độ quan sát (Khách hàng × Ngày).
5. **Trích xuất Đặc trưng (Feature Engineering)**:
   - Đặc trưng thời gian (`create_temporal_features`).
   - Đặc trưng chi tiêu tích lũy tháng (`create_spending_features`).
   - Đặc trưng hành vi rolling window 7d, 14d, 30d (`create_recent_behavior_features`).
   - Đặc trưng biến động chi tiêu & giao dịch (`create_volatility_features`).
   - Đặc trưng khoảng thời gian giao dịch (`create_recency_features`).
   - Đặc trưng xu hướng & đà tăng trưởng (`create_trend_features`).
   - Đặc trưng trung bình lịch sử tích lũy (`create_historical_features`).
6. **`create_target`**: Tính tổng chi tiêu thực tế của cả tháng và gán nhãn nhị phân `target`, sau đó xóa bỏ tất cả các cột trung gian mang thông tin tương lai.
7. **`validate_dataset`**: Kiểm tra tính toàn vẹn của dữ liệu (kiểm tra dòng trùng, giá trị khuyết thiếu, giá trị vô cực, phân bố lớp target, khoảng thời gian và kiểm tra rò rỉ dữ liệu).
8. **`save_dataset`**: Xuất tập dữ liệu hoàn chỉnh ra file CSV (`src/ml/data/processed/ml_dataset.csv`).
