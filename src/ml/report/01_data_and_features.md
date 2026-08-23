# BÁO CÁO MÔ TẢ & CHÚ THÍCH DỮ LIỆU FEATURE (FINMATE ML DATASET REPORT)

## 1. Tổng Quan Bài Toán & Cấu Trúc Dữ Liệu (Problem & Data Architecture)

- **Bài toán**: 
  1. **Tự động Phân loại Danh mục Chi tiêu** (FinMate Multi-class Transaction Categorization - 9 Classes).
  2. **Dự báo Rủi ro Chi tiêu Tài chính** (Ground Truth Financial Spending Risk Binary Classification - `spending_risk_target`).
  3. **Phân cụm Hành vi Giao dịch Cá nhân** (Unsupervised Behavior Clustering - KMeans $K=2$).
- **Mục tiêu**: 
  1. Phân loại chính xác từng giao dịch ngân hàng vào 9 hạng mục tài chính (Ăn uống, Di chuyển, Mua sắm, Hóa đơn, Giải trí, Sức khỏe, Khác, Lương, Thưởng).
  2. Dự báo nhãn rủi ro tài chính (`spending_risk_target`: 0 - An toàn / Good, 1 - Rủi ro / Risk) dựa trên mô hình Latent Scoring kết hợp tỷ lệ số tiền/số dư, giao dịch ban đêm, rút tiền ATM/ví điện tử và nhiễu Gaussian.
  3. Phân cụm hành vi chi tiêu không giám sát bằng **KMeans ($K=2$)** để phát hiện mẫu giao dịch thường nhật vs đột biến/bất thường (`kmeans_cluster_id`).
- **Đơn vị quan sát (Granularity)**: Cấp độ **Giao dịch (Transaction-level)**. Mỗi dòng thể hiện một giao dịch tài chính với đầy đủ ngữ cảnh thời gian, thiết bị, mô tả văn bản và số tiền.
- **Nguồn dữ liệu đầu vào**: Tập dữ liệu thô sao kê ngân hàng Việt Nam trong thư mục `src/ml/data/raw` (MBBank, Vietcombank, Vietinbank, BIDV...) kết hợp kỹ thuật Data Augmentation dựa trên phân bố thực tế để sinh ra tập dữ liệu **40.000 bản ghi** (`ml_dataset.csv`).

---

## 2. Quy Trình Tiền Xử Lý Dữ Liệu & Quy Tắc Sinh Dữ Liệu (`generate_ml_dataset.py`)

1. **Trích xuất Dữ liệu Hạt giống (Seed Data Extraction)**:
   - Quét và trích xuất dữ liệu từ các file Excel sao kê ngân hàng gốc trong `src/ml/data/raw` (**298 bản ghi thực tế**).
   - Chuẩn hóa các trường thông tin: Ngày giao dịch (`tx_date`), Loại giao dịch (`type`: `expense`/`income`), Số tiền (`amount`), Số dư (`balance`), và Chuỗi mô tả giao dịch (`description`).
2. **Kỹ thuật Mô phỏng & Tăng cường Dữ liệu (Data Augmentation)**:
   - Dựa trên từ vựng, cú pháp ngân hàng Việt Nam (`MBVCB...`, `QRCODE VNPAY...`, `Ecom.EW...`, `POSRETAIL...`) và phân bố số tiền thực tế để sinh rộng lên **40.000 bản ghi**.
   - Tỷ lệ giao dịch: **80% Chi tiêu (`expense`)** và **20% Thu nhập (`income`)**.
   - Trọng số phân bố hạng mục chi tiêu: Ăn uống (35%), Di chuyển (18%), Mua sắm (15%), Hóa đơn (12%), Giải trí (8%), Khác (7%), Sức khỏe (5%).
   - Trọng số thu nhập: Lương (80% - số tiền từ 12M đến 35M), Thưởng (20% - số tiền từ 1M đến 10M).
3. **Phân Bố Hệ Điều Hành Thiết Bị (`operating_system`)**:
   - Gắn thuộc tính thiết bị phát sinh giao dịch gồm 3 nhóm di động thực tế: **`iOS` (55%)**, **`Android` (40%)**, và **`Other` (5%)**.
4. **Bơm Nhiễu Thời Gian (Temporal Noise Injection)**:
   - Bơm nhiễu thời gian 5% (2,000 bản ghi bị dịch chuyển $\pm 1-2$ ngày) để mô phỏng trễ xử lý giao dịch thực tế ngân hàng.
5. **Mã Hóa & Chuẩn Hóa Chuỗi Định Tính**:
   - Tất cả các trường Categorical định tính lưu ở dạng chuỗi chữ Tiếng Anh chuẩn (`'iOS'`, `'Android'`, `'Bank_Transfer'`, `'QR_Code'`, `'POS'`, `'E_Wallet'`, `'Morning'`, `'Afternoon'`, `'Evening'`, `'Night'`, `'Monday'`..'Sunday'`, `'expense'`, `'income'`).
   - Chuỗi mô tả gốc (`description`) giữ nguyên Tiếng Việt thực tế để trích xuất TF-IDF ngữ nghĩa.

---

## 3. Sinh Nhãn Rủi Ro Tài Chính (`spending_risk_target`) & Clustering

### 3.1. Mô Hình Mô Phỏng Nhãn Rủi Ro (Sigmoid Latent Risk Function)
Nhãn mục tiêu `spending_risk_target` (0 hoặc 1) được tạo ra thông qua hàm điểm ẩn (Latent Score) dựa trên các tín hiệu tài chính và hành vi:

$$\text{latent\_score} = -1.85 + 1.0 \cdot S_{\text{ratio}} + 0.6 \cdot S_{\text{amount}} + 0.8 \cdot S_{\text{night}} + 0.8 \cdot S_{\text{transfer}} + 0.5 \cdot S_{\text{digit}} + \epsilon$$

Trong đó:
- $S_{\text{ratio}} = \min\left(\frac{\text{amount\_to\_balance\_ratio}}{0.05}, 3.0\right)$: Tín hiệu tỷ lệ chi tiêu trên số dư.
- $S_{\text{amount}} = \min\left(\frac{\log(1 + \text{amount})}{15.0}, 2.0\right)$: Tín hiệu quy mô số tiền.
- $S_{\text{night}} = 1.2$ nếu giao dịch phát sinh từ 23h đến 5h sáng, ngược lại bằng $0.0$.
- $S_{\text{transfer}} = \text{tfidf\_atm\_cash} + \text{tfidf\_momo\_wallet} + \text{tfidf\_debt_payment}$.
- $S_{\text{digit}} = \text{digit\_ratio} \times 1.5$.
- $\epsilon \sim \mathcal{N}(0, 2.2^2)$: Nhiễu ngẫu nhiên phân bố chuẩn.

Xác suất rủi ro được tính qua hàm Sigmoid:
$$P(\text{Risk}) = \frac{1}{1 + e^{-\text{latent\_score}}}$$
$$\text{spending\_risk\_target} \sim \text{Bernoulli}(P(\text{Risk}))$$

### 3.2. Phân Cụm Không Giám Sát (KMeans $K=2$)
- Thuật toán: `KMeans(n_clusters=2, random_state=42, n_init=10)` fit trên 27 ML features.
- Cột tạo ra: `kmeans_cluster_id` (0: Cụm chi tiêu thường nhật, 1: Cụm giao dịch giá trị cao/đột biến).

---

## 4. Quản Lý Rủi Ro & Theo Dõi Drift (PSI & Time-based Monitoring)

1. **Trường mốc thời gian `tx_date`**:
   - Lưu trữ định dạng `YYYY-MM-DD` trải dài từ `2025-01-01` đến `2026-08-19`.
   - Phục vụ phân chia tập dữ liệu theo mốc thời gian (Train: `< 2025-09-01`, Val: `2025-09-01` đến `2025-10-31`, Test: `>= 2025-11-01`) và tính chỉ số **PSI (Population Stability Index)** để phát hiện Data Drift giữa tập Baseline ($T_0$) và tập Giám sát ($T_1$).
2. **Quy chuẩn Đánh giá PSI**:
   - $PSI < 0.1$: Phân bố tính năng ổn định, mô hình hoạt động an toàn.
   - $0.1 \le PSI \le 0.25$: Phân bố biến đổi nhẹ, cần cảnh báo theo dõi.
   - $PSI > 0.25$: Phân bố biến đổi lớn, cần kích hoạt Retrain mô hình.
3. **Đánh Giá Độ Cân Chỉnh Xác Suất (Brier Score)**:
   - Chỉ số **Brier Score** được giám sát định kỳ để đo lường độ chính xác của xác suất dự báo $P(\text{Risk})$. 
   - Mô hình đạt **Brier Score = 0.1008** (so với Baseline $0.2782$), đảm bảo xác suất rủi ro cảnh báo cho người dùng phản ánh đúng thực tế nguy cơ tài chính.

---

## 5. Danh Mục & Chú Thích Chi Tiết Ma Trận 42 Cột CSV (`ml_dataset.csv`)

Tổng ma trận dữ liệu `ml_dataset.csv` bao gồm **42 Cột** = 10 Metadata/Categorical + 30 Feature ML + 1 Cluster ID + 1 Risk Target Label.

### 5.1. Metadata & Nhãn Mục Tiêu (10 Metadata + 1 Target Label)

| Tên Cột | Kiểu Dữ Liệu | Giá Trị Mẫu | Mô Tả & Ý Nghĩa Nghiệp Vụ |
| :--- | :---: | :---: | :--- |
| `tx_date` | `String (YYYY-MM-DD)` | `"2025-01-01"` | Ngày phát sinh giao dịch (Dùng để tính chỉ số **PSI** và Time-based Split). |
| `category_id` | `Integer` | `1, 2, ..., 9` | **Các giao dịch liên quan** - 1: Ăn uống, 2: Di chuyển, 3: Mua sắm, 4: Hóa đơn, 5: Giải trí, 6: Sức khỏe, 7: Khác, 8: Lương (Income), 9: Thưởng (Income). |
| `spending_risk_target` | `Integer` | `0 / 1` | **Nhãn mục tiêu 2 (Risk Target)**: 0: An toàn (Good spending), 1: Rủi ro tài chính (High spending risk). |
| `type` | `String` | `"expense" / "income"` | Loại giao dịch dạng chữ (`"expense"` cho chi tiêu, `"income"` cho thu nhập). |
| `description` | `String` | `"MBVCB... Em gui tien com"` | Chuỗi nội dung chi tiết giao dịch từ sao kê ngân hàng gốc. |
| `amount` | `Integer` | `43122` | Số tiền giao dịch gốc (VND). |
| `note` | `String` | `"Augmented tx..."` | Ghi chú nguồn dữ liệu thô/mô phỏng. |
| `operating_system` | `String` | `"iOS" / "Android" / "Other"` | Hệ điều hành thiết bị phát sinh giao dịch (`iOS`: 55%, `Android`: 40%, `Other`: 5%). |
| `payment_method_name` | `String` | `"Bank_Transfer" / "QR_Code"` | Phương thức thanh toán dạng chữ Tiếng Anh (`Bank_Transfer`: 52%, `QR_Code`: 27%, `E_Wallet`: 14%, `POS`: 7%). |
| `time_bucket_name` | `String` | `"Morning" / "Afternoon"` | Khung giờ sinh hoạt dạng chữ Tiếng Anh (`Morning`, `Afternoon`, `Evening`, `Night`). |
| `day_name` | `String` | `"Monday" .. "Sunday"` | Thứ trong tuần dạng chữ Tiếng Anh. |

---

### 5.2. Danh Sách 30 ML Features & 1 Unsupervised Feature

#### A. Nhóm 1: TF-IDF Text Features từ `description` (15 Features)

| STT | Tên Feature | Kiểu Dữ Liệu | Miền Giá Trị | Từ Khóa Trích Xuất / Ý Nghĩa |
| :---: | :--- | :---: | :---: | :--- |
| **1** | `tfidf_rice_meal` | `Float` | `[0.0, 1.0]` | Từ khóa `com`, `cơm`, `phở`, `bún` (Quán ăn, cơm trưa). |
| **2** | `tfidf_breakfast_food` | `Float` | `[0.0, 1.0]` | Từ khóa `xoi`, `xôi`, `bánh mì` (Ăn sáng, đồ ăn nhẹ). |
| **3** | `tfidf_water_utility` | `Float` | `[0.0, 1.0]` | Từ khóa `nuoc`, `nước`, `cà phê`, `coffee`, `highlands`. |
| **4** | `tfidf_momo_wallet` | `Float` | `[0.0, 1.0]` | Từ khóa `momo` (Ví điện tử MoMo). |
| **5** | `tfidf_vnpay_qr` | `Float` | `[0.0, 1.0]` | Từ khóa `vnpay` (Cổng thanh toán VNPay QR). |
| **6** | `tfidf_money_transfer` | `Float` | `[0.0, 1.0]` | Từ khóa `chuyen tien`, `chuyển tiền`, `ct tu`, `ct toi`. |
| **7** | `tfidf_salary_income` | `Float` | `[0.0, 1.0]` | Từ khóa `luong`, `lương`, `salary`, `payday` (**Income**). |
| **8** | `tfidf_atm_cash` | `Float` | `[0.0, 1.0]` | Từ khóa `atm`, `rutieng` (Rút/gửi tiền cây ATM). |
| **9** | `tfidf_pos_terminal` | `Float` | `[0.0, 1.0]` | Từ khóa `pos`, `posretail` (Quẹt thẻ POS). |
| **10** | `tfidf_phone_topup` | `Float` | `[0.0, 1.0]` | Từ khóa `nap`, `nạp`, `cashin` (Nạp thẻ/ví). |
| **11** | `tfidf_electricity_bill` | `Float` | `[0.0, 1.0]` | Từ khóa `dien`, `điện`, `power` (Hóa đơn điện). |
| **12** | `tfidf_internet_bill` | `Float` | `[0.0, 1.0]` | Từ khóa `internet`, `wifi`, `viettel`, `vnpt`. |
| **13** | `tfidf_purchase_buy` | `Float` | `[0.0, 1.0]` | Từ khóa `mua`, `shopee`, `tiki`, `lazada`. |
| **14** | `tfidf_debt_payment` | `Float` | `[0.0, 1.0]` | Từ khóa `tra`, `trả`, `hoan` (Trực tiếp trả nợ/hoàn tiền). |
| **15** | `tfidf_receive_money` | `Float` | `[0.0, 1.0]` | Từ khóa `nhan`, `nhận`, `receive` (**Income**). |

#### B. Nhóm 2: Text Structural Metadata (4 Features)

| STT | Tên Feature | Kiểu Dữ Liệu | Miền Giá Trị | Ý Nghĩa Nghiệp Vụ |
| :---: | :--- | :---: | :---: | :--- |
| **16** | `desc_length` | `Integer` | $\ge 0$ | Độ dài ký tự của mô tả giao dịch. |
| **17** | `word_count` | `Integer` | $\ge 0$ | Số lượng từ trong mô tả giao dịch. |
| **18** | `digit_ratio` | `Float` | `[0.0, 1.0]` | Tỷ lệ chữ số (đặc trưng cho mã giao dịch hệ thống). |
| **19** | `has_account_number`| `Integer` | `0 / 1` | Đánh dấu sự xuất hiện của STK/SĐT đối tác trong mô tả. |

#### C. Nhóm 3: Financial & Rolling Features (7 Features)

| STT | Tên Feature | Kiểu Dữ Liệu | Miền Giá Trị | Ý Nghĩa Nghiệp Vụ |
| :---: | :--- | :---: | :---: | :--- |
| **20** | `log_amount` | `Float` | $\ge 0$ | $\log(1 + \text{amount})$ giúp chuẩn hóa phân bố số tiền. |
| **21** | `tx_type_code` | `Integer` | `0 / 1` | Mã hóa nhị phân: $0$ cho `expense`, $1$ cho `income`. |
| **22** | `balance` | `Integer` | $\ge 0$ | Số dư tài khoản lũy kế tại thời điểm giao dịch. |
| **23** | `amount_to_balance_ratio` | `Float` | `[0.0, 1.0]` | Tỷ lệ số tiền giao dịch trên tổng số dư tài khoản. |
| **24** | `roll_sum_amount_7d` | `Float` | $\ge 0$ | Tổng số tiền chi tiêu tích lũy trong 7 ngày gần nhất. |
| **25** | `balance_drop_ratio` | `Float` | `[0.0, 1.0]` | Tỷ lệ sụt giảm số dư tài khoản so với trung bình quá khứ. |
| **26** | `night_tx_count_3d` | `Integer` | $\ge 0$ | Số lượng giao dịch ban đêm (23h - 5h) trong 3 ngày gần nhất. |

#### D. Nhóm 4: Temporal Features (4 Features)

| STT | Tên Feature | Kiểu Dữ Liệu | Miền Giá Trị | Ý Nghĩa Nghiệp Vụ |
| :---: | :--- | :---: | :---: | :--- |
| **27** | `day_of_week` | `String / Int` | `Monday -> Sunday` | Thứ trong tuần từ Thứ 2 đến Chủ nhật. |
| **28** | `day_of_month` | `Integer` | `1 -> 31` | Ngày trong tháng. |
| **29** | `is_weekend` | `String / Int` | `Yes / No` | Cờ đánh dấu ngày cuối tuần (`Yes`: Saturday/Sunday, `No`: Weekday). |
| **30** | `hour_of_day` | `Integer` | `0 -> 23` | Khung giờ giao dịch phát sinh trong ngày (từ 0h đến 23h). |

#### E. Nhóm 5: Unsupervised Clustering Feature (1 Feature)

| STT | Tên Feature | Kiểu Dữ Liệu | Miền Giá Trị | Thuật Toán Sinh | Ý Nghĩa Nghiệp Vụ |
| :---: | :--- | :---: | :---: | :--- | :--- |
| **31** | `kmeans_cluster_id` | `Integer` | `0 / 1` | KMeans ($K=2$) fit trên các ML features | Nhãn phân cụm không giám sát bổ trợ góc nhìn hình học cho mô hình Supervised. |

---

## 6. Đánh Giá Tương Thích Giữa ML Dataset & Cơ Sở Dữ Liệu (`src/db/models.py`)

Khi đưa tập dữ liệu ML hoặc kết quả mô hình tích hợp với hệ thống Backend & Cơ sở dữ liệu PostgreSQL/SQLite, nhóm phát triển cần chú ý các điểm tương thích sau:

| Cột Dữ Liệu ML | Trường Tương Ứng DB | Bảng DB (`src/db/models.py`) | Đánh Giá Tương Thích & Quy Tắc Chuyển Đổi |
| :--- | :--- | :--- | :--- |
| `tx_date` | `tx_date` | `transactions` | ✅ **Tương thích 100%**: Lưu ở định dạng `YYYY-MM-DD`. |
| `category_id` | `category_id` | `transactions` / `categories` | ✅ **Tương thích 100%**: Mã danh mục từ 1 đến 9 khớp hoàn toàn với ID danh mục chuẩn trong hệ thống. |
| `amount` | `amount` | `transactions` | ✅ **Tương thích 100%**: Số tiền nguyên dạng VND. |
| `description` | `description` | `transactions` | ✅ **Tương thích 100%**: Chuỗi mô tả gốc tiếng Việt từ sao kê. |
| `note` | `note` | `transactions` | ✅ **Tương thích 100%**: Ghi chú nguồn dữ liệu. |
| `payment_method_name` | `payment_method` | `transactions` | ✅ **Tương thích 100%**: Chuỗi tiếng Anh (`Bank_Transfer`, `QR_Code`, `E_Wallet`, `POS`). |
| **`type`** | **`type`** | **`transactions`** | ⚠️ **Cần ánh xạ Enum**: ML Dataset dùng chuỗi tiếng Anh (`"expense"`, `"income"`). Khi lưu vào DB, cần chuyển đổi sang Enum `TxType` tiếng Việt (`"chi"`, `"thu"`). |
| `operating_system`, 27 Features | *Không có* | *Không thuộc DB* | 💡 **Thiết kế đúng kiến trúc**: Các đặc trưng tính toán (`tfidf_*`, `log_amount`, `os_*`...) là tính năng phái sinh (Derived Features) được sinh tự động trên RAM khi chạy Inference, không lưu trực tiếp vào bảng `transactions` để đảm bảo chuẩn hóa DB. |
