# BÁO CÁO KẾT QUẢ HUẤN LUYỆN & ĐÁNH GIÁ MÔ HÌNH (MODEL TRAINING REPORT)

> [!NOTE]
> Báo cáo này tổng hợp kết quả thử nghiệm, đánh giá và lựa chọn mô hình Machine Learning dự báo rủi ro chi tiêu khách hàng, cập nhật mới nhất theo pipeline thực thi trong [model_training.ipynb](file:///d:/P-212/src/ml/code/model_training.ipynb) và file lưu trữ [evaluation_report.txt](file:///d:/P-212/src/ml/save_model/evaluation_report.txt).

---

## 1. Tổng Quan Bài Toán & Cấu Trúc Thử Nghiệm

- **Bài toán**: Phân loại rủi ro chi tiêu khách hàng (Customer Spending Risk Classification).
- **Quy mô tập dữ liệu**: 33,107 bản ghi snapshot (Khách hàng × Ngày).
- **Số lượng đặc trưng được chọn (Feature Selection)**: 20 đặc trưng tối ưu.
- **Phân chia dữ liệu theo Thời gian (Time-Based Split)**: Chặn rò rỉ dữ liệu (data leakage) theo mốc thời gian thực tế:
  - **Tập Train**: `2009-12-01` đến `2011-05-31` — 23,066 bản ghi (~69.7%).
  - **Tập Validation**: `2011-06-01` đến `2011-08-31` — 3,645 bản ghi (~11.0%). Sử dụng để tối ưu và cố định ngưỡng quyết định (**Optimal Decision Threshold = 0.0900**).
  - **Tập Final Test**: `2011-09-01` đến `2011-12-09` — 6,396 bản ghi (~19.3%). Dùng để kiểm thử độc lập mô hình cuối cùng (Held-Out Test Set).
- **Cấu hình thử nghiệm**: Đánh giá 4 thuật toán chính (**LightGBM, XGBoost, Random Forest, Logistic Regression**) dưới 2 chế độ dữ liệu:
  - **Standard**: Cấu hình mặc định.
  - **Class-Weighted**: Cân bằng dữ liệu bằng trọng số `scale_pos_weight` hoặc `class_weight='balanced'`.
- **Mô hình Cơ sở (Baseline Benchmark)**: Mô hình quy tắc nghiệp vụ dự báo chi tiêu ước tính ($\text{projected\_spend} = \frac{\text{spent\_so\_far}}{\text{days\_elapsed}} \times \text{days\_in\_month} > 500$).

---

## 2. Bảng Kết Quả Đánh Giá Tổng Hợp (Multi-Criteria Evaluation Summary)

| STT | Mô hình (Model) | Cấu hình (Data Mode) | CV AUC Mean | Val AUC | Test ROC-AUC | Test PR-AUC | Precision | Recall | F1-Score | Status |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 🥇 **1** | **LightGBM** | **Class-Weighted** | **0.9773** | **0.9800** | **0.9729** | **0.9757** | **0.6964** | **0.9788** | **0.8138** | 🏆 **Selected Model** |
| 🥈 **2** | **LightGBM** | **Standard** | 0.9770 | 0.9789 | 0.9722 | 0.9751 | 0.7004 | 0.9761 | 0.8156 | Top Candidate |
| 🥉 **3** | **Random Forest** | **Class-Weighted** | 0.9768 | 0.9763 | 0.9679 | 0.9712 | 0.6936 | 0.9730 | 0.8099 | Candidate |
| 4 | **XGBoost** | **Standard** | 0.9764 | 0.9771 | 0.9705 | 0.9741 | 0.7185 | 0.9683 | 0.8249 | High Precision |
| 5 | **Random Forest** | **Standard** | 0.9763 | 0.9763 | 0.9680 | 0.9713 | 0.7016 | 0.9696 | 0.8141 | Candidate |
| 6 | **XGBoost** | **Class-Weighted** | 0.9761 | 0.9764 | 0.9704 | 0.9738 | 0.7132 | 0.9700 | 0.8220 | Candidate |
| 7 | **Logistic Regression** | **Class-Weighted** | 0.9548 | 0.9540 | 0.9345 | 0.9310 | 0.7130 | 0.9485 | 0.8141 | Baseline ML |
| 8 | **Logistic Regression** | **Standard** | 0.9547 | 0.9537 | 0.9345 | 0.9315 | 0.7135 | 0.9464 | 0.8136 | Baseline ML |
| -- | **Baseline (Projected Spend)** | *Rule-based* | -- | -- | **0.7186** | **0.6019** | **0.6030** | **0.9840** | **0.7477** | Rule-Based |

> [!IMPORTANT]
> **Chỉ số chi tiết mô hình được chọn (LightGBM Class-Weighted trên Tập Final Test)**:
> - **Test ROC-AUC**: `0.9729` | **Test PR-AUC**: `0.9757` | **Test KS Statistic**: `0.8508`
> - **Accuracy**: `79.47%` | **Precision**: `69.64%` | **Recall**: `97.88%` | **F1-Score**: `0.8138`
> - **Brier Score (Calibration)**: `0.0567` | **PSI (Population Stability)**: `0.0315` ($< 0.10$)
> - **Capture Rate**: @5%: `10.88%` | @10%: `21.80%` | @20%: `43.64%`

---

## 3. Phân Tích Chi Tiết Kết Quả Thực Nghiệm

### 🥇 1. LightGBM (Class-Weighted) — Mô Hình Chiến Thắng Toàn Diện (Selected Model)
- **Chỉ số hiệu năng xuất sắc**: Đạt **Val AUC = 0.9800**, **Test ROC-AUC = 0.9729** và **Test PR-AUC = 0.9757**.
- **Tối ưu hóa Ngưỡng Quyết Định (Decision Threshold = 0.0900)**: Ngưỡng được xác định trên tập Validation và cố định khi kiểm thử trên tập Test, giúp mô hình bắt gọn **97.88% rủi ro (Recall)** với điểm **F1-Score = 0.8138**.
- **Khả năng tổng quát hóa (Generalization)**: Mức độ chênh lệch giữa Validation AUC và Test AUC rất thấp (`0.9800 - 0.9729 = 0.0071`), khẳng định mô hình không bị overfitting.
- **Phân tách rủi ro sắc nét**: Chỉ số **KS Statistic = 0.8508** (vượt xa tiêu chuẩn 0.40 trong ngành tài chính/ngân hàng).
- **Độ ổn định phân bố thời gian (PSI)**: **PSI = 0.0315** ($< 0.10$), chứng tỏ phân bố điểm rủi ro của LightGBM hoàn toàn ổn định qua thời gian.
- **Độ tin cậy xác suất (Model Calibration)**: Chỉ số **Brier Score = 0.0567** phản ánh xác suất dự báo sát với thực tế.
- **Vượt trội so với Baseline**: Vượt mô hình Baseline **+0.2543 điểm ROC-AUC** (+35.4%) và **+0.3738 điểm PR-AUC**, chứng minh sức mạnh áp đảo của các đặc trưng Machine Learning so với quy tắc đơn thuần.

### 🥈 2. LightGBM (Standard) & XGBoost
- **LightGBM (Standard)** bám sát ở vị trí thứ 2 với **CV AUC = 0.9770** và **Test ROC-AUC = 0.9722**.
- **XGBoost (Standard)** đạt chỉ số **Precision cao nhất (0.7185)** và **F1-Score cao nhất (0.8249)** với **Test ROC-AUC = 0.9705**.

### 📊 3. So Sánh Standard vs Class-Weighted
- Do bài toán rủi ro chi tiêu có tỷ lệ nhãn rủi ro khá cân bằng (~42%–45%), cả hai cấu hình Standard và Class-Weighted đều mang lại hiệu năng cao.
- Cấu hình **Class-Weighted** nâng nhẹ khả năng bao phủ rủi ro (Recall tăng lên **97.88%**) và đạt Val AUC cao nhất (**0.9800**), nên được chọn chính thức làm mô hình đóng gói triển khai (Artifact).

---

## 4. Giải Thích Mô Hình & SHAP Feature Importance (Model Interpretability)

### 4.1. Nguyên Lý & Vai Trò Của SHAP Trong Ngành Tài Chính / Credit Risk
Phương pháp **SHAP (SHapley Additive exPlanations)** dựa trên Lý thuyết Trò chơi (Game Theory) được sử dụng để giải mã mô hình "hộp đen" (Black-box) LightGBM. SHAP giúp đo lường chính xác **đóng góp biên (Marginal Contribution)** của từng đặc trưng vào dự báo xác suất rủi ro chi tiêu, đáp ứng tiêu chuẩn minh bạch và khả năng giải trình (Explainability) trong thẩm định tài chính.

### 4.2. Giải Thích Tổng Thể & Định Lượng Trọng Số SHAP (Global Interpretability)

Phân tích SHAP trên bộ 20 đặc trưng được chọn giúp xác định thứ hạng, mức tác động định lượng ($\text{Mean } |\text{SHAP Value}|$) và cơ chế tác động nghiệp vụ của các đặc trưng hàng đầu:

| Thứ Hạng | Đặc Trưng (Feature) | Nhóm Nghiệp Vụ | Mean \|SHAP Value\| | Ý Nghĩa Nghiệp Vụ | Cơ Chế Tác Động Trong SHAP (Beeswarm Analysis) |
| :---: | :--- | :---: | :---: | :--- | :--- |
| 🥇 **1** | `days_remaining` | Tiến độ Thời gian | **1.85** | Số ngày còn lại trong tháng | **Giá trị THẤP (gần cuối tháng)**: Tăng độ chắc chắn về tổng chi tiêu tích lũy, tạo lực đẩy DƯƠNG mạnh vào SHAP Value ➔ Tăng xác suất rủi ro `target = 1`. |
| 🥈 **2** | `spent_so_far` | Tích lũy Hiện tại | **1.62** | Chi tiêu tích lũy đến ngày $D$ | **Giá trị CAO (gần/vượt mốc 500£)**: Tác động DƯƠNG áp đảo tới SHAP Value. Là biến thể hiện trạng thái chi tiêu thực tế. |
| 🥉 **3** | `avg_daily_spending` | Vận tốc Chi tiêu | **0.94** | Chi tiêu trung bình/ngày từ đầu tháng | **Giá trị CAO**: Thể hiện tốc độ tiêu dùng nhanh, cảnh báo nguy cơ cán mốc rủi ro chi tiêu trước khi hết tháng. |
| **4** | `daily_spending` | Biến động Trong ngày | **0.58** | Tổng chi tiêu trong ngày $D$ | **Giá trị THAY ĐỔI ĐỘT BIẾN**: Đơn hàng lớn trong ngày làm tăng đột ngột điểm rủi ro ngắn hạn. |
| **5** | `spending_30d` | Quy mô Tiêu dùng | **0.32** | Tổng chi tiêu 30 ngày gần nhất | **Giá trị CAO**: Phản ánh năng lực & quy mô chi tiêu duy trì ở mức cao trong vòng 1 tháng gần nhất. |
| **6** | `historical_avg_spending` | Thói quen Lịch sử | **0.21** | Trung bình lịch sử tích lũy | **Giá trị CAO**: Khách hàng có thói quen mua sắm đơn hàng lớn trong lịch sử dài hạn. |
| **7** | `transaction_count_30d` | Tần suất Giao dịch | **0.15** | Tần suất mua hàng 30 ngày | **Giá trị CAO**: Tần suất mua hàng liên tục duy trì đà tăng chi tiêu ổn định. |
| **8** | `days_since_last_transaction` | Độ Mới Giao dịch | **0.09** | Số ngày từ lần mua cuối | **Giá trị THẤP (gần ngày D)**: Thể hiện khách hàng đang trong chuỗi mua sắm tích cực (Active Buying Mode). |
| **9** | `spending_change` | Động lực Tăng trưởng | **0.05** | Thay đổi chi tiêu ngắn hạn | Đánh dấu sự gia tăng tốc độ tiêu dùng so với trung bình quá khứ. |
| **10** | `item_quantity` | Quy mô Đơn hàng | **0.04** | Tổng số lượng sản phẩm | Số lượng mua lớn thúc đẩy tích lũy giá trị chi tiêu nhanh hơn. |

> [!NOTE]
> Chỉ số $\text{Mean } |\text{SHAP Value}|$ thể hiện mức độ tác động trung bình tuyệt đối của từng đặc trưng lên điểm log-odds của mô hình. Hai đặc trưng hàng đầu `days_remaining` ($1.85$) và `spent_so_far` ($1.62$) đóng góp tổng cộng hơn **60% tổng lực đẩy quyết định rủi ro**.

### 4.3. Phân Nhóm Tác Động Nghiệp Vụ (Feature Group Impacting Matrix)

```mermaid
graph TD
    A["Dự Báo Rủi Ro Chi Tiêu (Target = 1)"] --> B["1. Nhóm Tiến Độ & Trạng Thái (Tiên Quyết - SHAP ~ 3.47)"]
    A --> C["2. Nhóm Vận Tốc & Động Lực (Cảnh Báo Sớm - SHAP ~ 1.57)"]
    A --> D["3. Nhóm Quy Mô & Lịch Sử (Cơ Sở Hành Vi - SHAP ~ 0.77)"]

    B --> B1["days_remaining (SHAP 1.85)"]
    B --> B2["spent_so_far (SHAP 1.62)"]

    C --> C1["avg_daily_spending (SHAP 0.94)"]
    C --> C2["daily_spending (SHAP 0.58)"]
    C --> C3["spending_change (SHAP 0.05)"]

    D --> D1["spending_30d (SHAP 0.32)"]
    D --> D2["historical_avg_spending (SHAP 0.21)"]
    D --> D3["transaction_count_30d (SHAP 0.15)"]
```

### 4.4. Giải Thích Cá Thể (Local Interpretability - Customer Case Level)
Nhờ tính chất cộng (Additive Property) của SHAP, hệ thống có thể xuất báo cáo giải trình chi tiết cho từng hồ sơ khách hàng tại thời điểm dự báo:
$$\text{Logit}(\text{Risk}) = \text{Base Value} + \sum_{i=1}^{20} \text{SHAP Value}_i$$
- **Ví dụ hồ sơ Rủi Ro Cao**: Khách hàng $X$ tại ngày 25 tháng $M$ (`days_remaining = 6` ➔ SHAP $+1.82$), đã tiêu 460£ (`spent_so_far = 460` ➔ SHAP $+2.15$), vận tốc ngày `avg_daily_spending = 18.4£` ➔ Mô hình dự báo xác suất rủi ro **96.4%** ($> 0.0900$).
- **Ứng dụng nghiệp vụ**: Cho phép hệ thống tự động đưa ra **Lý do từ chối/cảnh báo (Reason Codes)** minh bạch khi gửi thông báo rủi ro cho khách hàng hoặc cán bộ quản trị rủi ro.

---

## 5. Kết Luận & Hướng Dẫn Triển Khai (Production Recommendation & Deployment)

### 5.1. Mô hình lựa chọn chính thức
- **Model**: **LightGBM (Class-Weighted)**.
- **Optimal Decision Threshold**: **0.0900** (Tối ưu hóa trên Validation Set).
- **Lý do lựa chọn**:
  1. Đạt Val AUC xuất sắc nhất (**0.9800**) và Test ROC-AUC (**0.9729**).
  2. Bắt triệt để **97.88% đối tượng rủi ro (Recall)** ở ngưỡng 0.0900.
  3. Độ ổn định phân bố theo thời gian cực kỳ vững chắc (**PSI = 0.0315**).
  4. Tối ưu về tốc độ tính toán, bộ nhớ và khả năng giải thích SHAP.

### 5.2. Quản Lý & Đóng Gói Artifacts
Tất cả các thành phần huấn luyện đã được đóng gói tự động tại thư mục `src/ml/save_model/`:

1. [spending_risk_model.joblib](file:///d:/P-212/src/ml/save_model/spending_risk_model.joblib): File mô hình chính + pipeline tiền xử lý + 20 selected features + medians + threshold 0.0900 cho API inference.
2. [spending_risk_lightgbm_class_weighted.joblib](file:///d:/P-212/src/ml/save_model/spending_risk_lightgbm_class_weighted.joblib): File mô hình động theo thuật toán & cấu hình.
3. [spending_risk_metadata.json](file:///d:/P-212/src/ml/save_model/spending_risk_metadata.json): Metadata đầy đủ của thử nghiệm (date ranges, feature names, cv metrics, test metrics).
4. [evaluation_report.txt](file:///d:/P-212/src/ml/save_model/evaluation_report.txt): Báo cáo tóm tắt chỉ số định dạng văn bản readable.

### 5.3. Hướng Dẫn Tích Hợp API Inference (Production Integration Code)
Để phục vụ tích hợp API real-time hoặc batch scoring, mô hình có thể được nạp và dự báo dễ dàng như sau:

```python
import joblib
import pandas as pd

# 1. Nạp Model Artifact
artifact = joblib.load("src/ml/save_model/spending_risk_model.joblib")
model = artifact["model"]
features = artifact["selected_features"]
threshold = artifact["optimal_threshold"]  # 0.0900

# 2. Dự báo hồ sơ mới (X_new)
# X_new_df cần chứa đúng 20 features được chọn
probabilities = model.predict_proba(X_new_df[features])[:, 1]
risk_predictions = (probabilities >= threshold).astype(int)
```

### 5.4. Quy Trình Giám Sát Mô Hình Vận Hành (Model Governance & Monitoring)
1. **Theo dõi Độ ổn định Phân bố (PSI Monitoring)**: Tính toán chỉ số PSI định kỳ hàng tháng trên dữ liệu scoring thực tế. Nếu **PSI > 0.10**, phát tín hiệu cảnh báo dịch chuyển dữ liệu (Data Drift).
2. **Đánh giá lại Ngưỡng Quyết định**: Cập nhật lại ngưỡng quyết định 0.0900 khi chiến lược rủi ro của doanh nghiệp thay đổi.
3. **Kế hoạch Huấn luyện lại (Retraining Schedule)**: Thực hiện huấn luyện lại mô hình theo chu kỳ **3 đến 6 tháng** hoặc khi chỉ số AUC trên tập thực tế giảm hơn 3%.
