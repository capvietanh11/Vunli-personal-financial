# BÁO CÁO KẾT QUẢ HUẤN LUYỆN & ĐÁNH GIÁ MÔ HÌNH (MODEL TRAINING REPORT)

> [!NOTE]
> Báo cáo này tổng hợp kết quả thử nghiệm, đánh giá và lựa chọn mô hình Machine Learning phân loại rủi ro chi tiêu cá nhân FinMate, cập nhật mới nhất theo kết quả trong notebook [model_training.ipynb](file:///d:/P-212/src/ml/code/model_training.ipynb) và file lưu trữ [evaluation_report.txt](file:///d:/P-212/src/ml/save_model/evaluation_report.txt).

---

## 1. Tổng Quan Bài Toán & Phân Bố Dữ Liệu Thực Tế

- **Bài toán**: Phân loại rủi ro chi tiêu & cảnh báo bất thường tài chính (FinMate Spending Risk Classification).
- **Quy mô tập dữ liệu**: **40,000 bản ghi** giao dịch ngân hàng Việt Nam (`ml_dataset.csv`).
- **Đặc trưng ($X$)**: **38 đặc trưng tối ưu** (đã mã hóa One-Hot và tự động loại bỏ 19 đặc trưng tương quan dư thừa từ 57 đặc trưng ban đầu).
- **Phân chia dữ liệu theo Thời gian (Time-Based Split)**:
  - **Tập Train** (`tx_date < 2025-09-01`): Từ **`2025-01-01` đến `2025-08-31`** (**28,000 bản ghi** trong kịch bản Stratified / 17,940 bản ghi trong kịch bản Time-series).
  - **Tập Validation** (`2025-09-01` đến `2025-10-31`): Từ **`2025-09-01` đến `2025-10-31`** (**6,000 bản ghi**).
  - **Tập Final Test (Held-Out)** (`tx_date >= 2025-11-01`): Từ **`2025-11-01` đến `2026-08-19`** (**6,000 bản ghi**).

---

## 2. Bảng Kết Quả Đánh Giá Tổng Hợp (Multi-Criteria Leaderboard)

| STT | Mô hình (Model) | Cấu hình (Data Mode) | CV AUC Mean | Val AUC | Test ROC-AUC | Test PR-AUC | Precision | Recall | F1-Score | Brier | PSI | Threshold | Status |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 🥇 **1** | **XGBoost** | **Standard** | **0.9108** | **0.9146** | **0.9025** | **0.8608** | **0.8221** | **0.7722** | **0.7964** | **0.1008** | **0.0013** | **0.3200** | 🏆 **Selected Model** |
| 🥈 **2** | **LightGBM** | **Class-Weighted** | 0.9063 | 0.9127 | 0.9011 | 0.8571 | 0.8504 | 0.7491 | 0.7966 | 0.1004 | 0.0024 | 0.3500 | Top Candidate |
| 🥉 **3** | **XGBoost** | **Class-Weighted** | 0.9095 | 0.9121 | 0.9011 | 0.8559 | 0.8474 | 0.7565 | 0.7994 | 0.1008 | 0.0017 | 0.3400 | High Recall |
| 4 | **LightGBM** | **Standard** | 0.9063 | 0.9129 | 0.9003 | 0.8582 | 0.8525 | 0.7477 | 0.7967 | 0.1006 | 0.0019 | 0.3500 | Candidate |
| 5 | **Logistic Regression** | **Class-Weighted** | 0.9094 | 0.9115 | 0.9003 | 0.8558 | 0.8278 | 0.7585 | 0.7916 | 0.1070 | 0.0010 | 0.3600 | Linear Baseline |
| 6 | **Logistic Regression** | **Standard** | 0.9093 | 0.9114 | 0.9003 | 0.8551 | 0.8260 | 0.7604 | 0.7918 | 0.1070 | 0.0015 | 0.3600 | Linear Baseline |
| 7 | **Random Forest** | **Standard** | 0.9065 | 0.9100 | 0.8985 | 0.8504 | 0.8101 | 0.7776 | 0.7935 | 0.1042 | 0.0019 | 0.3400 | Tree Model |
| 8 | **Random Forest** | **Class-Weighted** | 0.9066 | 0.9098 | 0.8980 | 0.8460 | 0.8260 | 0.7697 | 0.7969 | 0.1039 | 0.0030 | 0.3500 | Tree Model |
| -- | **Baseline (Rule-based)** | *Benchmark* | -- | -- | **0.7189** | **0.5453** | **0.6078** | **0.6218** | **0.6147** | **0.2782** | -- | -- | Baseline Benchmark |

---

## 3. Phân Tích Đạt Mục Tiêu Kỹ Thuật

1. **Test ROC-AUC Vượt Trội ($0.9025$ vs Baseline $0.7189$)**: Mô hình được lựa chọn **XGBoost (Standard)** đạt **Test ROC-AUC = 0.9025** (tăng $+0.1836$ so với Baseline).
2. **Test PR-AUC Đạt $0.8608$ ($+0.3155$ vs Baseline)**: Điểm **PR-AUC = 0.8608**, Precision đạt `82.21%` và Recall đạt `77.22%`, bắt trúng đa số các giao dịch rủi ro tài chính cao.
3. **Brier Score Cực Thấp ($0.1008$ vs Baseline $0.2782$)**: Chỉ số **Brier Score = 0.1008** (giảm mạnh $-0.1774$ so với Baseline $0.2782$), chứng minh xác suất rủi ro đầu ra của mô hình được cân chỉnh rất tốt (Well-calibrated probabilities).
4. **Chỉ số Ổn Định Phân Bố PSI = 0.0013 ($< 0.10$)**: Đảm bảo phân bố dự đoán không bị Data Drift giữa các tập dữ liệu qua thời gian.

---

## 4. Hướng Dẫn Tích Hợp API Inference

```python
import joblib
import pandas as pd

# 1. Nạp Model Artifact từ file joblib đã lưu
artifact = joblib.load("src/ml/save_model/spending_risk_model.joblib")
model = artifact["model"]
selected_features = artifact["selected_features"]
optimal_threshold = artifact["optimal_threshold"]  # 0.3200

# 2. Chuẩn bị dữ liệu đầu vào (X_input) chứa 38 features tối ưu
# X_input = df_new[selected_features]

# 3. Dự báo xác suất rủi ro & nhãn dự đoán
probabilities = model.predict_proba(X_input)[:, 1]
risk_predictions = (probabilities >= optimal_threshold).astype(int)
```

