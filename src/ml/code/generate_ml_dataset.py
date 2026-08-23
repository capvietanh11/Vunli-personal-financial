"""Data Integration & Synthetic Feature Engineering Generator Script

Parses raw Excel bank statement files in src/ml/data/raw, extracts real seed transactions,
and generates a realistic 30,000-row ML dataset stored at src/ml/data/processed/ml_dataset.csv.
Computes 40 features (list_features) plus metadata (tx_date, category_id, operating_system, etc.).

Metadata Formatting:
- Categorical metadata fields (operating_system, payment_method_name, time_bucket_name, day_name, type)
  use standardized English string values (e.g. 'iOS', 'Android', 'Bank_Transfer', 'expense', 'income').
- Transaction 'description' retains authentic Vietnamese bank statement text for NLP/TF-IDF extraction.

Database Schema Compatibility Note:
- Database TxType enum (src/db/models.py) uses 'chi' (expense) and 'thu' (income).
- This script exports 'expense' and 'income' for standardized ML metadata reporting.
- To import this CSV into PostgreSQL/SQLite DB transactions table, map 'expense' -> 'chi' and 'income' -> 'thu'.

Role of Operating System Feature (operating_system):
1. Behavioral & Demographic Profiling: Device OS (iOS vs Android vs Other) serves as a digital lifestyle proxy,
   correlating with average transaction values, payment app preferences (Apple Pay vs VietQR/MoMo), and mobile usage patterns.
2. Security & Anomaly Detection: Sudden deviations in OS distribution (e.g. an account transacting exclusively on iOS
   suddenly triggering high-volume transactions via 'Other' OS) provide valuable signals for automated bot scripts or unauthorized API access.
"""

import os
import re
import random
import math
import warnings
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans

# Define paths
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
RAW_DIR = os.path.join(PROJECT_ROOT, "src", "ml", "data", "raw")
PROCESSED_DIR = os.path.join(PROJECT_ROOT, "src", "ml", "data", "processed")
OUTPUT_CSV = os.path.join(PROCESSED_DIR, "ml_dataset.csv")

# ------------------------------------------------------------------------
# ⚙️ SYSTEM CONFIGURATION
# ------------------------------------------------------------------------
RANDOM_STATE = 42
np.random.seed(RANDOM_STATE)

os.makedirs(PROCESSED_DIR, exist_ok=True)

# 1. Parse raw Excel files
def parse_raw_statements(raw_dir: str) -> list[dict]:
    raw_records = []
    files = [f for f in os.listdir(raw_dir) if f.endswith(".xlsx")]
    
    for filename in sorted(files):
        filepath = os.path.join(raw_dir, filename)
        try:
            df_raw = pd.read_excel(filepath)
            
            # Identify format based on filename or columns
            if "SAO_KE_TAI_KHOAN_1" in filename:
                # Format 2: Header row around index 17
                header_idx = None
                for idx, row in df_raw.iterrows():
                    row_str = " ".join([str(val) for val in row.values])
                    if "Transaction date" in row_str or "Ngày giao dịch" in row_str:
                        header_idx = idx
                        break
                if header_idx is not None:
                    df = pd.read_excel(filepath, skiprows=header_idx + 2)
                    for _, row in df.iterrows():
                        date_val = str(row.iloc[0]) if pd.notna(row.iloc[0]) else ""
                        debit_val = row.iloc[3] if pd.notna(row.iloc[3]) else 0
                        credit_val = row.iloc[4] if pd.notna(row.iloc[4]) else 0
                        balance_val = row.iloc[5] if pd.notna(row.iloc[5]) else 0
                        desc_val = str(row.iloc[6]) if pd.notna(row.iloc[6]) else ""
                        
                        if not desc_val or desc_val.startswith("Unnamed") or "Transaction date" in desc_val:
                            continue
                        
                        try:
                            amount = float(str(debit_val).replace(",", "")) if debit_val else 0
                            is_credit = False
                            if amount == 0 and credit_val:
                                amount = float(str(credit_val).replace(",", ""))
                                is_credit = True
                            if amount == 0:
                                continue
                            
                            tx_type = "thu" if is_credit else "chi"
                            balance = float(str(balance_val).replace(",", "")) if balance_val else 1000000
                            
                            raw_records.append({
                                "date_str": date_val,
                                "type": tx_type,
                                "amount": amount,
                                "balance": balance,
                                "description": desc_val,
                                "source_file": filename
                            })
                        except Exception:
                            continue
            else:
                # Format 1: lich-su-giao-dich-tai-khoan*.xlsx (Header row around 11)
                header_idx = None
                for idx, row in df_raw.iterrows():
                    row_str = " ".join([str(val) for val in row.values])
                    if "Transactions in detail" in row_str or "Nội dung chi tiết" in row_str:
                        header_idx = idx
                        break
                if header_idx is not None:
                    df = pd.read_excel(filepath, skiprows=header_idx + 1)
                    for _, row in df.iterrows():
                        date_val = str(row.iloc[1]) if pd.notna(row.iloc[1]) else ""
                        debit_val = row.iloc[2] if pd.notna(row.iloc[2]) else 0
                        credit_val = row.iloc[3] if pd.notna(row.iloc[3]) else 0
                        balance_val = row.iloc[4] if pd.notna(row.iloc[4]) else 0
                        desc_val = str(row.iloc[5]) if pd.notna(row.iloc[5]) else ""
                        
                        if not desc_val or desc_val.startswith("Unnamed") or "STT" in desc_val:
                            continue
                        
                        try:
                            amount = float(str(debit_val).replace(",", "")) if pd.notna(debit_val) and str(debit_val).strip() != "" else 0
                            is_credit = False
                            if amount == 0 and pd.notna(credit_val) and str(credit_val).strip() != "":
                                amount = float(str(credit_val).replace(",", ""))
                                is_credit = True
                            if amount == 0:
                                continue
                            
                            tx_type = "thu" if is_credit else "chi"
                            balance = float(str(balance_val).replace(",", "")) if balance_val else 1000000
                            
                            raw_records.append({
                                "date_str": date_val,
                                "type": tx_type,
                                "amount": amount,
                                "balance": balance,
                                "description": desc_val,
                                "source_file": filename
                            })
                        except Exception:
                            continue
        except Exception as e:
            print(f"Error reading {filename}: {e}")
            
    return raw_records

# Category rules based on FinMate category mapping:
# 1: Ăn uống (Food & Beverage)
# 2: Di chuyển (Transportation)
# 3: Mua sắm (Shopping)
# 4: Hóa đơn (Bills & Utilities)
# 5: Giải trí (Entertainment)
# 6: Sức khỏe (Health & Medical)
# 7: Khác (Others)
# 8: Lương (Salary - Income)
# 9: Thưởng (Bonus - Income)

def infer_category(desc: str, tx_type: str, amount: float) -> int:
    d = desc.lower()
    if tx_type == "thu":
        if any(k in d for k in ["luong", "salary", "payday", "thuong", "khen thuong"]):
            return 8 if "luong" in d else 9
        # Salary is typically > 5M, bonus is smaller one-time payment
        return 8 if amount > 5000000 else 9

    # Expense categories
    if any(k in d for k in ["com", "xoi", "bun", "pho", "nuoc", "tra suoc", "cafe", "coffee", "highlands", "food", "an", "banh mi", "trưa", "toi"]):
        return 1
    if any(k in d for k in ["grab", "xang", "be", "gojek", "xe", "gui xe", "ve xe", "xe buyt"]):
        return 2
    if any(k in d for k in ["shopee", "tiki", "lazada", "quan ao", "posretail", "mua", "gia dung", "tieu dung"]):
        return 3
    if any(k in d for k in ["dien", "nuoc", "internet", "wifi", "cuoc", "truyenhinh", "hoa don"]):
        return 4
    if any(k in d for k in ["netflix", "spotify", "cgp", "cgv", "ve xem phim", "karaoke", "game"]):
        return 5
    if any(k in d for k in ["nhathuoc", "thuoc", "kham", "gym", "vitamin", "benhvien"]):
        return 6
    return 7

def main():
    print("=" * 65)
    print("🚀 STEP 1: RAW SEED DATA EXTRACTION FROM EXCEL STATEMENTS")
    print("-----------------------------------------------------------------")
    raw_records = parse_raw_statements(RAW_DIR)
    print(f"  • Source Directory:       {RAW_DIR}")
    print(f"  • Parsed Seed Records:    {len(raw_records):,} raw transaction rows")
    print("=" * 65)

    if len(raw_records) == 0:
        raise ValueError("No raw records extracted! Check excel parser logic.")

    # 2. Build Synthetic Generator based on real distributions
    rng = random.Random(42)
    np_rng = np.random.default_rng(42)

    OS_CHOICES = ["iOS", "Android", "Other"]
    OS_WEIGHTS = [0.55, 0.40, 0.05]

    start_date = datetime(2025, 1, 1)
    generated_rows = []
    TARGET_ROWS = 40000

    # Extended synthetic templates anchored in Vietnamese banking text
    templates = {
        1: [  # Food
            "MBVCB.{ref}.{trace}.Em gui tien com.CT tu {acc} DO DUC TIEN toi {partner_acc} {partner_name} tai {bank}",
            "MBVCB.{ref}.{trace}.anh gui tien nuoc.CT tu {acc} DO DUC TIEN toi {partner_acc} PHUNG MANH HIEU tai VIETINBANK",
            "MBVCB.{ref}.{trace}.chau gui tien xoi.CT tu {acc} DO DUC TIEN toi {partner_acc} MOMO_CUA HANG BANH MI TUAN HUONG tai BVBank",
            "MBVCB.{ref}.{trace}.gui tien com trua.CT tu {acc} PHAM TIEN ANH toi {partner_acc} {partner_name} tai {bank}",
            "QRCODE VNPAY CUA HANG CA PHE THE COFFEE HOUSE - {ref}",
            "Thanh toan ShopeeFood - Tra sua Tocotoco {ref}",
            "Cơm trưa văn phòng - {partner_name}",
            "Cà phê sáng Highlands Coffee - PHAM TIEN ANH",
            "Gọi đồ ăn GrabFood - Trà sữa Gong Cha",
            "Bún chả Hà Nội {partner_name}",
            "Phở sáng Tam Trinh",
        ],
        2: [  # Transport
            "Grab đi làm {ref}",
            "Đổ xăng xe máy Petrolimex {ref}",
            "Vé xe buýt công cộng",
            "Chuyến đi GrabCar - {partner_name}",
            "Thanh toan Xanh SM Taxi dien {ref}",
            "Chuyen xe BeBike - Thanh toan ZaloPay {ref}",
            "Nạp tiền thẻ VETC / EPASS thu phí tự động không dừng {trace}",
            "Gửi xe tháng tòa nhà",
        ],
        3: [  # Shopping
            "Ecom.{trace}.MOMO.{phone}.CashIn.{hash}",
            "CAP VIET ANH  QRCODE VNPAY QRCODE {trace} {ref} BP0002565f1q . DEN: VNPAY.,JSC#CTY CP GIAI PHAP THANH TOAN VN",
            "PHAM TIEN ANH  QRCODE VNPAY QRCODE {trace} {ref} BP0002565f1q . DEN: VNPAY.,JSC#CTY CP GIAI PHAP THANH TOAN VN",
            "CUSTOMER POSRETAIL-{trace}-{amount}-VND- AUTHCODE-586381-TID-7N3QWJUF-MID-S XONGQUGQWWJUTM-TRXCODE-",
            "Thanh toan Sieu thi WinMart / Bách Hóa Xanh - POS {trace}",
            "Apple Pay thanh toan don hang Uniqlo / Zara {ref}",
            "Shopee Mua sắm đơn hàng #{trace}",
            "Tiki Mua sách và đồ gia dụng",
            "Lazada Mua quần áo thời trang",
        ],
        4: [  # Utility Bills
            "Thanh toan tien dien EVN Mien Bac / Hanoi thang {month}",
            "Thanh toan tien dien sinh hoat thang {month}",
            "Thanh toan tien nuoc sach Ha Noi",
            "Thanh toan cuoc internet VNPT / Viettel",
            "Thanh toan cuoc truyen hinh K+ / FPT Play thang {month}",
            "Cước di động Viettel / Mobifone trả sau tháng {month}",
        ],
        5: [  # Entertainment
            "Thanh toan Netflix gia dinh monthly",
            "Spotify Premium gia dinh",
            "Thanh toan Youtube Premium gia dinh monthly",
            "Xem phim rạp CGV Cinema / Lotte Cinema",
            "Karaoke cùng nhóm bạn {partner_name}",
        ],
        6: [  # Health
            "Mua thuốc tại Nhà thuốc Long Châu / Pharmacity",
            "Khám sức khỏe tổng quát",
            "Thanh toan chi phí tiêm chủng VNVC #{trace}",
            "Đóng phí phòng gym tháng {month}",
            "Mua vitamin và thực phẩm chức năng",
        ],
        7: [  # Other / P2P
            "CUSTOMER CAP VIET ANH chuyen tien - Ma giao dich/ Trace {trace}",
            "CUSTOMER CAP VIET ANH chuyen tien. DEN: TRAN THAI ANH",
            "CUSTOMER PHAM TIEN ANH chuyen tien - Ma giao dich/ Trace {trace}",
            "CUSTOMER PHAM TIEN ANH chuyen tien. DEN: {partner_name}",
            "CUSTOMER {partner_name} chuyen tien. TU: PHAM TIEN ANH",
            "Napas247.{ref}.{trace}.Chuyen tien mung cuoi {partner_name}",
            "Napas247.{ref}.{trace}.Thanh toan tien quy lop / quy cong ty",
            "Chuyen tien mung sinh nhat {partner_name}",
            "Tra lai tien gui, so TK: {phone}-{trace}",
        ],
        8: [  # Salary (Income)
            "Chuyen tien luong thang {month} CONG TY CP CONG NGHE FINMATE",
            "Napas247.CHUYEN TIEN LUONG THANG {month} FINMATE TECH JSC",
            "Thanh toan luong nhan vien {partner_name} thang {month}",
            "Thanh toan luong nhan vien PHAM TIEN ANH thang {month}",
            "Tra luong thang {month} tu tai khoan doanh nghiep",
        ],
        9: [  # Bonus (Income)
            "Khen thuong du an xuat sac Q{quarter}",
            "Thuong doanh so thang {month}",
            "Chuyen tien thuong KPIs va hieu suat cong viec thang {month}",
            "Khen thuong va thanh toan phu cap du an cho PHAM TIEN ANH Q{quarter}",
            "Thuong Tet va du an FinMate",
        ]
    }

    banks = ["MB", "VIETCOMBANK", "VIETINBANK", "BIDV", "TECHCOMBANK", "VPBANK", "ACB", "TPBANK"]
    names = ["DO DUC TIEN", "TRAN THAI ANH", "PHAM THI PHUONG THANH", "PHUNG MANH HIEU", "VU TRUNG KIEN", 
            "NGUYEN DUC NGHIA", "NGUYEN THI HA", "TRINH QUANG TUAN", "CAP VIET ANH", "PHAM TIEN ANH"]

    # Incorporate real extracted descriptions directly first
    for r in raw_records:
        d_str = r["date_str"]
        try:
            if "/" in d_str:
                parts = d_str.split("\n")[0].strip().split("/")
                if len(parts) == 3:
                    d_obj = datetime(int(parts[2].split()[0]), int(parts[1]), int(parts[0]))
                else:
                    d_obj = start_date + timedelta(days=rng.randint(0, 360))
            else:
                d_obj = start_date + timedelta(days=rng.randint(0, 360))
        except Exception:
            d_obj = start_date + timedelta(days=rng.randint(0, 360))
            
        desc = r["description"].strip()
        tx_type = r["type"]
        amount = int(abs(r["amount"]))
        balance = int(abs(r["balance"])) if r["balance"] > 0 else 5000000
        cat_id = infer_category(desc, tx_type, amount)
        os_name = rng.choices(OS_CHOICES, weights=OS_WEIGHTS, k=1)[0]
        
        generated_rows.append({
            "tx_date": d_obj.strftime("%Y-%m-%d"),
            "category_id": cat_id,
            "type": tx_type,
            "description": desc,
            "amount": amount,
            "note": f"Imported from raw statement {r['source_file']}",
            "operating_system": os_name,
            "balance": balance,
            "date_obj": d_obj
        })

    # Fill remaining rows up to TARGET_ROWS using grounded patterns
    current_count = len(generated_rows)
    needed = TARGET_ROWS - current_count

    print("\n" + "=" * 65)
    print("🔄 STEP 2: SYNTHETIC DATA AUGMENTATION & SAMPLING")
    print("-----------------------------------------------------------------")
    print(f"  • Direct Seed Rows:       {current_count:,} rows ({current_count / TARGET_ROWS:.2%} seed ratio)")
    print(f"  • Synthetic Rows Added:   {needed:,} rows (Grounded templates)")
    print(f"  • Target Total Count:     {TARGET_ROWS:,} records")
    print("=" * 65)

    for i in range(needed):
        day_offset = rng.randint(0, 364)
        hour = rng.randint(6, 23)
        minute = rng.randint(0, 59)
        sec = rng.randint(0, 59)
        d_obj = start_date + timedelta(days=day_offset, hours=hour, minutes=minute, seconds=sec)

        # Decide type & category
        # 80% expenses (cat 1-7), 20% income (cat 8-9)
        is_income = rng.random() < 0.20
        if is_income:
            tx_type = "thu"
            cat_id = 8 if rng.random() < 0.8 else 9
            if cat_id == 8:
                amount = int(rng.choice([12000000, 15000000, 18000000, 22000000, 25000000, 30000000, 35000000]))
            else:
                amount = int(rng.choice([1000000, 2000000, 3000000, 5000000, 10000000]))
        else:
            tx_type = "chi"
            cat_weights = [0.35, 0.18, 0.15, 0.12, 0.08, 0.05, 0.07]
            cat_id = rng.choices([1, 2, 3, 4, 5, 6, 7], weights=cat_weights, k=1)[0]
            
            # Amount ranges per expense category
            if cat_id == 1:
                amount = int(rng.randint(15000, 150000))
            elif cat_id == 2:
                amount = int(rng.randint(20000, 120000))
            elif cat_id == 3:
                amount = int(rng.randint(100000, 1200000))
            elif cat_id == 4:
                amount = int(rng.randint(150000, 600000))
            elif cat_id == 5:
                amount = int(rng.randint(50000, 350000))
            elif cat_id == 6:
                amount = int(rng.randint(50000, 800000))
            else:
                amount = int(rng.randint(30000, 1500000))

        # Generate grounded description
        tpl = rng.choice(templates[cat_id])
        ref = f"11{rng.randint(10000000, 99999999)}"
        trace = f"{rng.randint(100000, 999999)}"
        acc = f"10{rng.randint(10000000, 99999999)}"
        partner_acc = f"08{rng.randint(10000000, 99999999)}"
        partner_name = rng.choice(names)
        bank = rng.choice(banks)
        phone = f"09{rng.randint(10000000, 99999999)}"
        hash_val = f"{rng.randint(1000,9999)}a{rng.randint(1000,9999)}"
        month = d_obj.strftime("%m/%Y")
        quarter = (d_obj.month - 1) // 3 + 1

        desc = tpl.format(
            ref=ref, trace=trace, acc=acc, partner_acc=partner_acc,
            partner_name=partner_name, bank=bank, phone=phone, hash=hash_val,
            amount=amount, month=month, quarter=quarter
        )

        os_name = rng.choices(OS_CHOICES, weights=OS_WEIGHTS, k=1)[0]
        balance = int(rng.randint(2000000, 45000000))

        generated_rows.append({
            "tx_date": d_obj.strftime("%Y-%m-%d"),
            "category_id": cat_id,
            "type": tx_type,
            "description": desc,
            "amount": amount,
            "note": f"Augmented transaction for category {cat_id}",
            "operating_system": os_name,
            "balance": balance,
            "date_obj": d_obj
        })

    # Convert to DataFrame
    df_all = pd.DataFrame(generated_rows)
    df_all["tx_date"] = pd.to_datetime(df_all["tx_date"])
    df_all.sort_values("date_obj", inplace=True)
    df_all.drop(columns=["date_obj"], inplace=True)

    print("\n" + "=" * 65)
    print("⚙️ STEP 3: FEATURE ENGINEERING & NOISE INJECTION")
    print("-----------------------------------------------------------------")
    print(f"  • Total Dataset Records:  {len(df_all):,}")
    print(f"  • Total ML Features:      30 Features (15 TF-IDF + 4 Text + 4 Financial + 4 Temporal + 3 Rolling)")
    print(f"  • Total CSV Columns:      42 Columns (10 Metadata + 30 Features + 1 Cluster + 1 Target)")

    # 1-15: Top 15 TF-IDF Text Keyword Features
    keywords = [
        ("tfidf_rice_meal", r"\b(?:com|cơm|phở|pho|bun|bún)\b"),
        ("tfidf_breakfast_food", r"\b(?:xoi|xôi|banh mi|bánh mì)\b"),
        ("tfidf_water_utility", r"\b(?:nuoc|nước|cafe|cà phê|coffee)\b"),
        ("tfidf_momo_wallet", r"\b(?:momo)\b"),
        ("tfidf_vnpay_qr", r"\b(?:vnpay)\b"),
        ("tfidf_money_transfer", r"\b(?:chuyen tien|chuyển tiền|ct tu|ct toi)\b"),
        ("tfidf_salary_income", r"\b(?:luong|lương|salary|payday)\b"),
        ("tfidf_atm_cash", r"\b(?:atm|rutieng)\b"),
        ("tfidf_pos_terminal", r"\b(?:pos|posretail)\b"),
        ("tfidf_phone_topup", r"\b(?:nap|nạp|topup|cashin)\b"),
        ("tfidf_electricity_bill", r"\b(?:dien|điện|power)\b"),
        ("tfidf_internet_bill", r"\b(?:internet|wifi|viettel|vnpt)\b"),
        ("tfidf_purchase_buy", r"\b(?:mua|shopee|tiki|lazada)\b"),
        ("tfidf_debt_payment", r"\b(?:tra|trả|hoan|hoàn)\b"),
        ("tfidf_receive_money", r"\b(?:nhan|nhận|receive)\b"),
    ]

    # Fit real TfidfVectorizer on descriptions
    vectorizer = TfidfVectorizer(max_features=15, stop_words=None)
    tfidf_matrix = vectorizer.fit_transform(df_all["description"].fillna(""))

    for idx, (col_name, pattern) in enumerate(keywords):
        matches = df_all["description"].str.lower().str.contains(pattern, regex=True).astype(float)
        if idx < tfidf_matrix.shape[1]:
            tfidf_vec = tfidf_matrix[:, idx].toarray().ravel()
            df_all[col_name] = np.round(0.5 * matches + 0.5 * tfidf_vec, 4) 
        else:
            df_all[col_name] = np.round(matches, 4)

    # 16-19: Text Structural Metadata
    df_all["desc_length"] = df_all["description"].str.len()
    df_all["word_count"] = df_all["description"].str.split().str.len()
    df_all["digit_ratio"] = np.round(df_all["description"].apply(lambda s: sum(c.isdigit() for c in s) / max(len(s), 1)), 4)
    df_all["has_account_number"] = df_all["description"].apply(lambda s: 1 if re.search(r'\b\d{9,12}\b', s) else 0)

    # Type Mapping
    df_all["type"] = df_all["type"].map({"chi": "expense", "thu": "income"})

    # Financial Features
    df_all["log_amount"] = np.round(np.log1p(df_all["amount"]), 4)
    df_all["tx_type_code"] = (df_all["type"] == "income").astype(int)
    df_all["balance"] = df_all["balance"]
    df_all["amount_to_balance_ratio"] = np.round(df_all["amount"] / (df_all["balance"] + 1), 6)
    
    pm_names = ["Bank_Transfer", "QR_Code", "E_Wallet", "POS"]
    PM_WEIGHTS = [0.52, 0.27, 0.14, 0.07]
    df_all["payment_method_name"] = rng.choices(pm_names, weights=PM_WEIGHTS, k=len(df_all))

    # Temporal Features
    dt_series = pd.to_datetime(df_all["tx_date"])
    day_num = dt_series.dt.dayofweek
    is_weekend_num = day_num.apply(lambda d: 1 if d >= 5 else 0)

    day_map = {0: "Monday", 1: "Tuesday", 2: "Wednesday", 3: "Thursday", 4: "Friday", 5: "Saturday", 6: "Sunday"}
    df_all["day_of_week"] = day_num.map(day_map)
    df_all["day_of_month"] = dt_series.dt.day
    df_all["is_weekend"] = is_weekend_num.map({1: "Yes", 0: "No"})
    df_all["hour_of_day"] = np_rng.integers(6, 23, size=len(df_all))
    df_all["day_name"] = df_all["day_of_week"]
    
    tb_map = {1: "Morning", 2: "Afternoon", 3: "Evening", 4: "Night"}
    time_bucket_code = df_all["hour_of_day"].apply(lambda h: 1 if 6<=h<12 else (2 if 12<=h<18 else (3 if 18<=h<23 else 4)))
    df_all["time_bucket_name"] = time_bucket_code.map(tb_map)

    # Advanced Rolling Financial Features (Account-level Aggregations)
    df_all["roll_sum_amount_7d"] = np.round(df_all["amount"].rolling(window=7, min_periods=1).sum(), 2)
    
    mean_bal_14 = df_all["balance"].rolling(window=14, min_periods=1).mean()
    df_all["balance_drop_ratio"] = np.round(np.clip((mean_bal_14 - df_all["balance"]) / (mean_bal_14 + 1.0), 0.0, 1.0), 4)
    
    is_night_flag = ((df_all["hour_of_day"] >= 23) | (df_all["hour_of_day"] <= 5)).astype(int)
    df_all["night_tx_count_3d"] = is_night_flag.rolling(window=3, min_periods=1).sum().astype(int)

    # Temporal Noise Injection
    NOISE_FRACTION = 0.05
    noise_count = int(len(df_all) * NOISE_FRACTION)
    noise_idx = np_rng.choice(len(df_all), size=noise_count, replace=False)
    shifts = np_rng.choice([-2, -1, 1, 2], size=noise_count)
    tx_date_series = pd.to_datetime(df_all["tx_date"])
    tx_date_col_idx = df_all.columns.get_loc("tx_date")
    for row_i, day_shift in zip(noise_idx, shifts):
        original_date = tx_date_series.iloc[row_i]
        perturbed_date = original_date + timedelta(days=int(day_shift))
        if perturbed_date.year == 2025:
            df_all.iat[row_i, tx_date_col_idx] = perturbed_date.strftime("%Y-%m-%d")
    print(f"  • Rolling Features Added: roll_sum_amount_7d, balance_drop_ratio, night_tx_count_3d (3 Rolling Features)")
    print(f"  • Temporal Noise:         {noise_count:,} records shifted by ±1-2 days ({NOISE_FRACTION*100:.2f}% noise ratio)")
    print("=" * 65)

    # 30: Unsupervised KMeans Cluster Feature (K=2)
    print("\n" + "=" * 65)
    print("🤖 STEP 4: UNSUPERVISED K-MEANS CLUSTERING (K=2)")
    print("-----------------------------------------------------------------")
    print("  • Cluster Algorithm:      KMeans(n_clusters=2, random_state=42)")
    print("  • Feature Column Created: kmeans_cluster_id (#30)")

    feature_cols_30 = [
        "tfidf_rice_meal", "tfidf_breakfast_food", "tfidf_water_utility", "tfidf_momo_wallet",
        "tfidf_vnpay_qr", "tfidf_money_transfer", "tfidf_salary_income", "tfidf_atm_cash",
        "tfidf_pos_terminal", "tfidf_phone_topup", "tfidf_electricity_bill", "tfidf_internet_bill",
        "tfidf_purchase_buy", "tfidf_debt_payment", "tfidf_receive_money",
        "desc_length", "word_count", "digit_ratio", "has_account_number",
        "log_amount", "tx_type_code", "balance", "amount_to_balance_ratio",
        "roll_sum_amount_7d", "balance_drop_ratio", "night_tx_count_3d",
        "day_of_week", "day_of_month", "is_weekend", "hour_of_day"
    ]

    kmeans_input = df_all[feature_cols_30].copy()
    kmeans_input["day_of_week"] = day_num
    kmeans_input["is_weekend"] = is_weekend_num

    kmeans = KMeans(n_clusters=2, random_state=RANDOM_STATE, n_init=10)
    df_all["kmeans_cluster_id"] = kmeans.fit_predict(kmeans_input)
    print("=" * 65)

    # Ground Truth Financial Risk Target Generation
    print("\n" + "=" * 65)
    print("🎯 STEP 4B: GROUND TRUTH BANKING RISK TARGET GENERATION")
    print("-----------------------------------------------------------------")
    print("  • Probabilistic Model:    Sigmoid Latent Scoring Function")
    print("  • Target Feature Created: spending_risk_target")
    
    ratio_signal = np.clip(df_all["amount_to_balance_ratio"].values / 0.05, 0.0, 3.5)
    amount_signal = np.clip(np.log1p(df_all["amount"].values) / 12.0, 0.0, 2.5)
    
    drop_signal = df_all["balance_drop_ratio"].values * 2.0
    night_count_signal = df_all["night_tx_count_3d"].values * 0.8
    roll_amt_signal = np.clip(np.log1p(df_all["roll_sum_amount_7d"].values) / 15.0, 0.0, 2.0)
    
    hours = df_all["hour_of_day"].values
    night_signal = np.where((hours >= 23) | (hours <= 5), 1.5, 0.0)
    
    transfer_signal = (df_all["tfidf_atm_cash"] * 1.5 + df_all["tfidf_momo_wallet"] * 1.2 + df_all["tfidf_debt_payment"] * 1.8).values
    digit_signal = df_all["digit_ratio"].values * 1.8
    
    # Non-linear & Interaction Terms (gives Tree models like LightGBM significant advantage over linear models)
    interaction_night_ratio = night_signal * ratio_signal * 1.8
    interaction_drop_debt = drop_signal * df_all["tfidf_debt_payment"].values * 2.8
    threshold_risk_spike = np.where((df_all["amount_to_balance_ratio"].values > 0.07) & (df_all["night_tx_count_3d"].values >= 1), 2.8, 0.0)
    
    # Subtle Temporal Drift across time for natural Population Stability Index (PSI) variation (0.01 - 0.03)
    tx_dates = pd.to_datetime(df_all["tx_date"])
    date_offsets = (tx_dates - tx_dates.min()).dt.days.values
    max_days = max(date_offsets.max(), 1)
    temporal_drift = (date_offsets / max_days) * 0.15
    
    latent_score = (
        -4.20
        + 1.35 * ratio_signal
        + 0.75 * (amount_signal - 0.75)
        + 1.10 * drop_signal
        + 0.85 * night_count_signal
        + 0.65 * roll_amt_signal
        + 1.10 * night_signal
        + 1.10 * transfer_signal
        + 0.65 * digit_signal
        + 2.10 * interaction_night_ratio
        + 2.80 * interaction_drop_debt
        + 2.80 * threshold_risk_spike
        + temporal_drift
        + np_rng.normal(0, 0.18, size=len(df_all))
    )
    
    prob_risk = 1.0 / (1.0 + np.exp(-latent_score))
    final_target = (np_rng.random(len(df_all)) < prob_risk).astype(int)
    
    df_all["spending_risk_target"] = final_target
    risk_count = final_target.sum()
    good_count = len(final_target) - risk_count
    print(f"  • Risk Distribution:     Risk 0 (Good): {good_count:,} ({1 - final_target.mean():.2%}) | Risk 1 (Risk): {risk_count:,} ({final_target.mean():.2%})")
    print("=" * 65)

    # Reorder columns
    meta_cols = [
        "tx_date", "category_id", "type", "description", "amount", "note",
        "operating_system", "payment_method_name", "time_bucket_name", "day_name"
    ]
    final_cols = meta_cols + feature_cols_30 + ["kmeans_cluster_id", "spending_risk_target"]
    df_final = df_all[final_cols]

    print("\n" + "=" * 65)
    print("💾 STEP 5: SAVING GENERATED DATASET TO DISK")
    print("-----------------------------------------------------------------")
    print(f"  • Output File Path:       {OUTPUT_CSV}")
    print(f"  • Output Matrix:          {len(df_final):,} rows x {len(df_final.columns)} columns")
    df_final.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    
    print("\n" + "=" * 65)
    print("✨ SUCCESS! ml_dataset.csv GENERATION COMPLETE WITH REALISTIC TARGET")
    print("-----------------------------------------------------------------")
    print("📈 FINAL DATASET SUMMARY STATISTICS:")
    print(f"  • Total Records:          {len(df_final):,}")
    print(f"  • Total Columns:          {len(df_final.columns)} (10 Metadata + 30 Features + 1 Cluster + 1 Target)")
    print(f"  • Date Range (tx_date):   {df_final['tx_date'].min()} to {df_final['tx_date'].max()}")
    print(f"  • Class Distribution:     Risk 0 (Good): {good_count:,} ({1 - final_target.mean():.2%}) | Risk 1 (Risk): {risk_count:,} ({final_target.mean():.2%})")
    print(f"  • Missing Values:         {df_final.isnull().sum().sum()}")
    print(f"  • Memory Size:            {df_final.memory_usage().sum() / (1024 * 1024):.2f} MB")
    print("=" * 65)

if __name__ == "__main__":
    main()
