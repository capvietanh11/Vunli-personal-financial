# BÁO CÁO KẾT QUẢ HUẤN LUYỆN & ĐÁNH GIÁ MÔ HÌNH (MODEL TRAINING REPORT)

## 1. Tổng Quan Bài Toán & Cấu Trúc Thử Nghiệm

- **Bài toán**: Phân loại rủi ro chi tiêu khách hàng (Customer Spending Risk Classification).
- **Quy mô tập dữ liệu**: 33,107 bản ghi snapshot (Khách hàng × Ngày).
- **Phân chia dữ liệu theo Thời gian (Time-Based Split)**: Chặn rò rỉ dữ liệu (data leakage) theo mốc thời gian thực tế:
  - **Tập Train**: `2009-12-14` đến `2011-04-30` — 20,296 bản ghi (~61.3%, Tỷ lệ nhãn rủi ro: 44.75%).
  - **Tập Validation**: `2011-05-01` đến `2011-07-31` — 5,226 bản ghi (~15.8%, Tỷ lệ nhãn rủi ro: 45.41%). Dùng để tối ưu & cố định ngưỡng quyết định (Decision Threshold).
  - **Tập Final Test**: `2011-08-01` đến `2011-12-09` — 7,585 bản ghi (~22.9%, Tỷ lệ nhãn rủi ro: 42.86%). Dùng để kiểm thử độc lập mô hình cuối cùng.
- **Cấu hình thử nghiệm**: Đánh giá 4 thuật toán chính (**LightGBM, XGBoost, Random Forest, Logistic Regression**) dưới 2 chế độ dữ liệu:
  - **Standard**: Cấu hình mặc định.
  - **Class-Weighted**: Cân bằng dữ liệu bằng trọng số `scale_pos_weight` hoặc `class_weight='balanced'`.
- **Mô hình Cơ sở (Baseline Benchmark)**: Mô hình quy tắc nghiệp vụ dự báo chi tiêu ước tính ($\text{projected\_spend} = \frac{\text{spent\_so\_far}}{\text{days\_elapsed}} \times \text{days\_in\_month} > 500$).

---

## 2. Bảng Kết Quả Đánh Giá Tổng Hợp (Multi-Criteria Evaluation Summary)

| STT | Mô hình (Model) | Cấu hình (Data Mode) | CV-AUC | Test ROC-AUC | AUC Gap | KS Score | PSI | Capture@5% | Capture@10% | Capture@20% | Ranking Score |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 🥇 **1** | **LightGBM** | **Standard** | **0.9792** | **0.9743** | **0.0049** | **0.8573** | **0.0267** | **11.04%** | **22.07%** | **44.18%** | 🏆 **0.9504** |
| 🥈 **2** | **LightGBM** | **Class-Weighted** | 0.9794 | 0.9733 | 0.0061 | 0.8540 | 0.0295 | 11.04% | 22.07% | 44.18% | **0.9488** |
| 🥉 **3** | **XGBoost** | **Standard** | 0.9777 | 0.9728 | 0.0049 | 0.8505 | 0.0386 | 11.04% | 22.07% | 44.18% | **0.9478** |
| 4 | **XGBoost** | **Class-Weighted** | 0.9776 | 0.9719 | 0.0057 | 0.8537 | 0.0374 | 11.04% | 22.07% | 44.18% | **0.9477** |
| 5 | **Random Forest** | **Standard** | 0.9773 | 0.9692 | 0.0081 | 0.8470 | 0.2825 | 11.04% | 22.07% | 44.18% | **0.9440** |
| 6 | **Random Forest** | **Class-Weighted** | 0.9772 | 0.9694 | 0.0078 | 0.8460 | 0.2805 | 11.04% | 22.07% | 44.18% | **0.9439** |
| 7 | **Logistic Regression** | **Class-Weighted** | 0.9527 | 0.9390 | 0.0137 | 0.7447 | 0.0109 | 11.04% | 22.02% | 43.56% | **0.8988** |
| 8 | **Logistic Regression** | **Standard** | 0.9521 | 0.9388 | 0.0133 | 0.7420 | 0.0107 | 11.04% | 22.02% | 43.62% | **0.8981** |
| -- | **Baseline (Projected Spend)** | *Rule-based* | -- | **0.8654** | -- | **0.6512** | -- | -- | -- | -- | **0.8120** |

---

## 3. Phân Tích Chi Tiết Kết Quả Thực Nghiệm

### 🥇 1. LightGBM — Mô Hình Chiến Thắng Toàn Diện (Best Model)
- **Chỉ số hiệu năng xuất sắc**: Đạt điểm **Ranking Score = 0.9504** với **CV-AUC = 0.9792** và **Test ROC-AUC = 0.9743**.
- **Không bị Overfitting**: Độ chênh lệch giữa Cross-Validation và Test vô cùng nhỏ (`auc_gap = 0.0049` hay **0.49%**), chứng tỏ mô hình có khả năng tổng quát hóa (generalization) cực kỳ vững chắc khi gặp dữ liệu thực tế.
- **Khả năng phân tách rủi ro sắc nét**: Chỉ số **KS Score = 0.8573** (vượt xa ngưỡng tiêu chuẩn 0.40 của ngành ngân hàng/tín dụng).
- **Độ ổn định phân bố thời gian (PSI)**: **PSI = 0.0267** ($< 0.10$), khẳng định phân bố dự báo của LightGBM hoàn toàn ổn định qua thời gian.
- **Vượt trội so với Baseline**: Vượt mô hình Baseline **+0.1089 điểm ROC-AUC** (+12.6%), chứng minh sức mạnh của các đặc trưng Machine Learning so với quy tắc đơn thuần.

### 🥈 2. XGBoost — Đối Thủ Bám Sát Ngay Sau
- Đạt **Ranking Score = 0.9478** với **ROC-AUC = 0.9728** và **KS Score = 0.8505**.
- Chứng minh cả LightGBM và XGBoost đều là 2 giải pháp Gradient Boosting tối ưu nhất cho bài toán bảng dữ liệu hành vi chi tiêu này.

### ⚠️ 3. Random Forest — Điểm Trừ Về Độ Ổn Định (PSI High Risk)
- Mặc dù đạt ROC-AUC rất cao (0.9692), nhưng chỉ số **PSI = 0.2825** ($> 0.25$).
- *Đánh giá rủi ro*: Phân bố xác suất của Random Forest bị dịch chuyển đáng kể giữa tập Train và Test, dễ gây biến động điểm số tín dụng khi vận hành thực tế.

### 📊 4. So Sánh Standard vs Class-Weighted
- Do tỷ lệ nhãn tiêu chuẩn trong tập dữ liệu đạt xấp xỉ **44.42% (Lớp 1)** và **55.58% (Lớp 0)**, tập dữ liệu không bị mất cân bằng quá mức. Vì vậy, hiệu năng giữa 2 cấu hình **Standard** và **Class-Weighted** rất đồng đều.

---

## 4. Giải Thích Mô Hình & SHAP Feature Importance (Model Interpretability)

Đánh giá SHAP (SHapley Additive exPlanations) cho mô hình **LightGBM (Standard)** giúp giải mã đóng góp của từng đặc trưng vào dự báo rủi ro:

| Thứ Hạng | Đặc Trưng (Feature) | Mô Tả Nghiệp Vụ | Cơ Chế Tác Động Trong SHAP |
| :---: | :--- | :--- | :--- |
| 🥇 1 | `days_remaining` | Số ngày còn lại trong tháng | **Giá trị thấp (cuối tháng)**: Độ chắc chắn về tích lũy cao, đẩy tăng giá trị SHAP dương. |
| 🥈 2 | `spent_so_far` | Chi tiêu tích lũy đến ngày $D$ | **Giá trị cao (gần/vượt 500£)**: Đẩy mạnh xác suất rủi ro `target = 1`. |
| 🥉 3 | `month_progress` | Tiến độ thời gian đã qua ($0 \rightarrow 1$) | Tương tác trực tiếp với tích lũy chi tiêu `spent_so_far`. |
| 4 | `avg_daily_spending` | Vận tốc chi tiêu trung bình ngày | Vận tốc cao cảnh báo nguy cơ cán mốc rủi ro nhanh chóng. |
| 5 | `spending_14d` | Tổng chi tiêu 14 ngày gần nhất | Phản ánh đà chi tiêu ngắn-trung hạn đang diễn ra dồn dập. |
| 6 | `spending_30d` | Tổng chi tiêu 30 ngày gần nhất | Quy mô tiêu dùng tháng gần nhất của khách hàng. |
| 7 | `historical_avg_spending` | Trung bình lịch sử tích lũy (Expanding) | Cơ sở thói quen mua sắm quá khứ dài hạn. |
| 8 | `transaction_count_30d` | Tần suất giao dịch 30 ngày | Tần suất mua hàng liên tục duy trì đà tăng chi tiêu. |
| 9 | `spending_std_30d` | Độ lệch chuẩn chi tiêu 30 ngày | Biến động lớn dễ có đơn hàng đột biến làm tăng đột ngột chi tiêu. |
| 10 | `days_since_last_transaction` | Số ngày từ lần giao dịch cuối | Số ngày ngắn (giao dịch mới đây) thể hiện khách hàng đang active. |

---

## 5. Kết Luận & Khuyến Nghị Triển Khai (Production Recommendation)

- **Mô hình lựa chọn cho Production**: **LightGBM (Standard)**.
- **Lý do**:
  1. Đạt điểm xếp hạng tổng hợp cao nhất (**0.9504**).
  2. Tối ưu về tốc độ tính toán & bộ nhớ.
  3. Kiểm soát sai số chênh lệch cực thấp (`auc_gap = 0.0049`).
  4. Độ ổn định phân bố thời gian tuyệt đối (`PSI = 0.0267`).
  5. Có khả năng giải thích rõ ràng qua phân tích SHAP Feature Importance.

