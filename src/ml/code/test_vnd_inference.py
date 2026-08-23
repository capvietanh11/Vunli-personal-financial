"""
test_vnd_inference.py
======================
Pure Inference Test Suite for FinMate Spending Risk Model (XGBoost).

Supports 3-Level Risk Classification:
- 🟢 LOW RISK / SAFE    : P(Risk) < 0.3200
- 🟡 MEDIUM RISK        : 0.3200 <= P(Risk) < 0.7000
- 🔴 HIGH RISK          : P(Risk) >= 0.7000
"""

import os
import sys
from pathlib import Path
import joblib
import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# Path Configuration
# ---------------------------------------------------------------------------
_HERE = Path(__file__).resolve().parent
MODEL_PATH = _HERE / "../save_model/spending_risk_model.joblib"


def load_trained_model(model_filepath: Path = MODEL_PATH) -> dict:
    """Load the trained model artifact from a joblib file."""
    if not model_filepath.exists():
        raise FileNotFoundError(f"Model file artifact not found at: {model_filepath}")
    
    artifact = joblib.load(model_filepath)
    return artifact


def predict_spending_risk_vnd(
    tx_input: dict | pd.DataFrame,
    model_artifact: dict | None = None
) -> dict:
    """
    Predict 3-Level spending risk for raw transaction input(s) in VND.

    Risk Levels:
    ------------
    - P(Risk) < 0.3200           -> 🟢 LOW RISK / SAFE
    - 0.3200 <= P(Risk) < 0.7000 -> 🟡 MEDIUM RISK (Warning)
    - P(Risk) >= 0.7000          -> 🔴 HIGH RISK (Critical Alert)

    Returns:
    --------
    dict containing: Risk Probability, Risk Code, Risk Label, Threshold, and Model Name.
    """
    if model_artifact is None:
        model_artifact = load_trained_model()

    model = model_artifact["model"]
    selected_features = model_artifact["selected_features"]
    train_medians = model_artifact.get("train_medians", {})
    threshold = float(model_artifact.get("optimal_threshold", 0.32))
    model_name = model_artifact.get("model_name", "ML Model")
    imb_config = model_artifact.get("imbalance_config", "Standard")

    # Ensure DataFrame format
    if isinstance(tx_input, dict):
        df_input = pd.DataFrame([tx_input])
    else:
        df_input = tx_input.copy()

    # Fill missing expected features with training medians or 0.0
    for col in selected_features:
        fill_val = train_medians.get(col, 0.0)
        if col not in df_input.columns:
            df_input[col] = fill_val
        else:
            df_input[col] = df_input[col].fillna(fill_val)

    # Select and order exact 38 features expected by model
    X_input = df_input[selected_features]

    # Predict risk probability
    risk_prob = float(model.predict_proba(X_input)[0, 1])

    # 3-Level Risk Categorization
    if risk_prob >= 0.70:
        risk_level = "🔴 HIGH RISK"
        risk_code = "HIGH"
    elif risk_prob >= threshold:
        risk_level = "🟡 MEDIUM RISK"
        risk_code = "MEDIUM"
    else:
        risk_level = "🟢 LOW RISK / SAFE"
        risk_code = "LOW"

    return {
        "model_name": f"{model_name} ({imb_config})",
        "risk_probability": round(risk_prob, 4),
        "threshold_used": threshold,
        "risk_code": risk_code,
        "risk_label": risk_level
    }


# ===========================================================================
# INFERENCE TEST SUITE: 20 COMPREHENSIVE TEST CASES (SIMPLE, MEDIUM, TRAP)
# ===========================================================================
if __name__ == "__main__":
    print("=" * 145)
    print("      FINMATE SPENDING RISK MODEL INFERENCE TEST SUITE (20 COMPREHENSIVE SCENARIOS)")
    print("=" * 145)

    # Load model artifact
    try:
        artifact = load_trained_model()
        print(f"[OK] Loaded Model Artifact : {artifact['model_name']} ({artifact['imbalance_config']})")
        print(f"[OK] Decision Threshold    : {artifact['optimal_threshold']:.4f}")
        print(f"[OK] Total Model Features  : {len(artifact['selected_features'])}\n")
    except Exception as e:
        print(f"[ERROR] Failed to load model artifact: {e}")
        sys.exit(1)

    # -----------------------------------------------------------------------
    # GROUP 1: SIMPLE SCENARIOS (CASES 01 - 06)
    # -----------------------------------------------------------------------
    case_01 = {
        "case_name": "Case 01 [Simple]: Daytime Lunch Expense (VND 45k)",
        "group": "Simple",
        "amount": 45_000,
        "balance": 15_000_000,
        "amount_to_balance_ratio": 0.003,
        "roll_sum_amount_7d": 350_000,
        "balance_drop_ratio": 0.02,
        "night_tx_count_3d": 0,
        "tfidf_rice_meal": 0.85,
        "hour_of_day": 12,
        "day_name_Thursday": 1,
        "payment_method_name_QR_Code": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 1
    }

    case_02 = {
        "case_name": "Case 02 [Simple]: Late Night ATM Withdrawal & Debt Payment (VND 12.5M)",
        "group": "Simple",
        "amount": 12_500_000,
        "balance": 13_000_000,
        "amount_to_balance_ratio": 0.9615,
        "roll_sum_amount_7d": 18_000_000,
        "balance_drop_ratio": 0.75,
        "night_tx_count_3d": 2,
        "tfidf_debt_payment": 0.78,
        "tfidf_atm_cash": 0.65,
        "hour_of_day": 1,
        "day_name_Saturday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_Android": 1,
        "is_weekend_No": 0
    }

    case_03 = {
        "case_name": "Case 03 [Simple]: Daytime Utility Electricity Bill Payment (VND 1.2M)",
        "group": "Simple",
        "amount": 1_200_000,
        "balance": 20_000_000,
        "amount_to_balance_ratio": 0.060,
        "roll_sum_amount_7d": 2_500_000,
        "balance_drop_ratio": 0.05,
        "night_tx_count_3d": 0,
        "tfidf_electricity_bill": 0.90,
        "hour_of_day": 14,
        "day_name_Tuesday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 1
    }

    case_04 = {
        "case_name": "Case 04 [Simple]: Morning Breakfast Xoi/Banh Mi Payment (VND 25k)",
        "group": "Simple",
        "amount": 25_000,
        "balance": 18_000_000,
        "amount_to_balance_ratio": 0.0014,
        "roll_sum_amount_7d": 200_000,
        "balance_drop_ratio": 0.01,
        "night_tx_count_3d": 0,
        "tfidf_breakfast_food": 0.88,
        "hour_of_day": 8,
        "day_name_Monday": 1,
        "payment_method_name_QR_Code": 1,
        "operating_system_Android": 1,
        "is_weekend_No": 1
    }

    case_05 = {
        "case_name": "Case 05 [Simple]: Midnight Debt Payment Clearing 97% Balance (VND 18M)",
        "group": "Simple",
        "amount": 18_000_000,
        "balance": 18_500_000,
        "amount_to_balance_ratio": 0.9730,
        "roll_sum_amount_7d": 22_000_000,
        "balance_drop_ratio": 0.88,
        "night_tx_count_3d": 3,
        "tfidf_debt_payment": 0.95,
        "hour_of_day": 2,
        "day_name_Sunday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 0
    }

    case_06 = {
        "case_name": "Case 06 [Simple]: Monthly Internet Bill Payment (VND 350k)",
        "group": "Simple",
        "amount": 350_000,
        "balance": 22_000_000,
        "amount_to_balance_ratio": 0.0159,
        "roll_sum_amount_7d": 1_800_000,
        "balance_drop_ratio": 0.02,
        "night_tx_count_3d": 0,
        "tfidf_internet_bill": 0.92,
        "hour_of_day": 10,
        "day_name_Wednesday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 1
    }

    # -----------------------------------------------------------------------
    # GROUP 2: MEDIUM SCENARIOS (CASES 07 - 13)
    # -----------------------------------------------------------------------
    case_07 = {
        "case_name": "Case 07 [Medium]: Saturday Afternoon Clothing Purchase (VND 3.5M)",
        "group": "Medium",
        "amount": 3_500_000,
        "balance": 25_000_000,
        "amount_to_balance_ratio": 0.140,
        "roll_sum_amount_7d": 5_200_000,
        "balance_drop_ratio": 0.12,
        "night_tx_count_3d": 0,
        "tfidf_purchase_buy": 0.75,
        "hour_of_day": 17,
        "day_name_Saturday": 1,
        "payment_method_name_POS": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 0
    }

    case_08 = {
        "case_name": "Case 08 [Medium]: E-Wallet Topup at 11 PM (VND 4.0M)",
        "group": "Medium",
        "amount": 4_000_000,
        "balance": 6_000_000,
        "amount_to_balance_ratio": 0.6667,
        "roll_sum_amount_7d": 8_000_000,
        "balance_drop_ratio": 0.40,
        "night_tx_count_3d": 1,
        "tfidf_momo_wallet": 0.82,
        "hour_of_day": 23,
        "day_name_Friday": 1,
        "payment_method_name_E_Wallet": 1,
        "operating_system_Android": 1,
        "is_weekend_No": 1
    }

    case_09 = {
        "case_name": "Case 09 [Medium]: Bank Transfer Causing 50% Balance Drop (VND 5.0M)",
        "group": "Medium",
        "amount": 5_000_000,
        "balance": 7_000_000,
        "amount_to_balance_ratio": 0.7143,
        "roll_sum_amount_7d": 11_000_000,
        "balance_drop_ratio": 0.50,
        "night_tx_count_3d": 1,
        "tfidf_money_transfer": 0.78,
        "hour_of_day": 22,
        "day_name_Monday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_Android": 1,
        "is_weekend_No": 1
    }

    case_10 = {
        "case_name": "Case 10 [Medium]: Evening Highlands Coffee & Dining (VND 320k)",
        "group": "Medium",
        "amount": 320_000,
        "balance": 8_000_000,
        "amount_to_balance_ratio": 0.040,
        "roll_sum_amount_7d": 1_200_000,
        "balance_drop_ratio": 0.04,
        "night_tx_count_3d": 0,
        "tfidf_water_utility": 0.80,
        "hour_of_day": 20,
        "day_name_Friday": 1,
        "payment_method_name_QR_Code": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 1
    }

    case_11 = {
        "case_name": "Case 11 [Medium]: Midnight POS Electronics Purchase (VND 7.5M)",
        "group": "Medium",
        "amount": 7_500_000,
        "balance": 10_000_000,
        "amount_to_balance_ratio": 0.750,
        "roll_sum_amount_7d": 12_500_000,
        "balance_drop_ratio": 0.55,
        "night_tx_count_3d": 2,
        "tfidf_pos_terminal": 0.85,
        "hour_of_day": 1,
        "day_name_Saturday": 1,
        "payment_method_name_POS": 1,
        "operating_system_Android": 1,
        "is_weekend_No": 0
    }

    case_12 = {
        "case_name": "Case 12 [Medium]: Mobile Phone Topup Cash-in (VND 500k)",
        "group": "Medium",
        "amount": 500_000,
        "balance": 10_000_000,
        "amount_to_balance_ratio": 0.050,
        "roll_sum_amount_7d": 1_500_000,
        "balance_drop_ratio": 0.05,
        "night_tx_count_3d": 0,
        "tfidf_phone_topup": 0.88,
        "hour_of_day": 15,
        "day_name_Thursday": 1,
        "payment_method_name_E_Wallet": 1,
        "operating_system_Android": 1,
        "is_weekend_No": 1
    }

    case_13 = {
        "case_name": "Case 13 [Medium]: Late Night Money Transfer Surge (VND 6.0M)",
        "group": "Medium",
        "amount": 6_000_000,
        "balance": 8_500_000,
        "amount_to_balance_ratio": 0.7058,
        "roll_sum_amount_7d": 14_000_000,
        "balance_drop_ratio": 0.48,
        "night_tx_count_3d": 3,
        "tfidf_money_transfer": 0.80,
        "hour_of_day": 23,
        "day_name_Sunday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 0
    }

    # -----------------------------------------------------------------------
    # GROUP 3: TRICKY / TRAP SCENARIOS (CASES 14 - 20)
    # -----------------------------------------------------------------------
    case_14 = {
        "case_name": "Case 14 [Trap]: Spent VND 50M (Large Amount) with VND 500M Balance",
        "group": "Trap",
        "amount": 50_000_000,
        "balance": 500_000_000,
        "amount_to_balance_ratio": 0.1000,
        "roll_sum_amount_7d": 65_000_000,
        "balance_drop_ratio": 0.10,
        "night_tx_count_3d": 0,
        "tfidf_purchase_buy": 0.80,
        "hour_of_day": 10,
        "day_name_Monday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 1
    }

    case_15 = {
        "case_name": "Case 15 [Trap]: Spent VND 150k (Tiny Amount) with VND 160k Balance at 2 AM",
        "group": "Trap",
        "amount": 150_000,
        "balance": 160_000,
        "amount_to_balance_ratio": 0.9375,
        "roll_sum_amount_7d": 8_500_000,
        "balance_drop_ratio": 0.85,
        "night_tx_count_3d": 2,
        "tfidf_momo_wallet": 0.75,
        "hour_of_day": 2,
        "day_name_Sunday": 1,
        "payment_method_name_E_Wallet": 1,
        "operating_system_Android": 1,
        "is_weekend_No": 0
    }

    case_16 = {
        "case_name": "Case 16 [Trap]: Monthly Salary Credit VND 30M Received at 2 AM",
        "group": "Trap",
        "amount": 30_000_000,
        "balance": 45_000_000,
        "amount_to_balance_ratio": 0.6667,
        "roll_sum_amount_7d": 2_000_000,
        "balance_drop_ratio": 0.00,
        "night_tx_count_3d": 0,
        "tfidf_salary_income": 0.95,
        "tx_type_code": 1,
        "hour_of_day": 2,
        "day_name_Friday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 1
    }

    case_17 = {
        "case_name": "Case 17 [Trap]: Past 7-Day Spend Surge VND 30M, Today Spent VND 100k on Books",
        "group": "Trap",
        "amount": 100_000,
        "balance": 20_000_000,
        "amount_to_balance_ratio": 0.005,
        "roll_sum_amount_7d": 30_000_000,
        "balance_drop_ratio": 0.05,
        "night_tx_count_3d": 0,
        "tfidf_purchase_buy": 0.85,
        "hour_of_day": 14,
        "day_name_Wednesday": 1,
        "payment_method_name_QR_Code": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 1
    }

    case_18 = {
        "case_name": "Case 18 [Trap]: Quarterly Bonus Income Credit VND 8.0M",
        "group": "Trap",
        "amount": 8_000_000,
        "balance": 28_000_000,
        "amount_to_balance_ratio": 0.2857,
        "roll_sum_amount_7d": 1_000_000,
        "balance_drop_ratio": 0.00,
        "night_tx_count_3d": 0,
        "tfidf_salary_income": 0.88,
        "tx_type_code": 1,
        "hour_of_day": 11,
        "day_name_Friday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 1
    }

    case_19 = {
        "case_name": "Case 19 [Trap]: Midnight Shopee E-Commerce Shopping VND 2.0M (VND 30M Balance)",
        "group": "Trap",
        "amount": 2_000_000,
        "balance": 30_000_000,
        "amount_to_balance_ratio": 0.0667,
        "roll_sum_amount_7d": 3_500_000,
        "balance_drop_ratio": 0.06,
        "night_tx_count_3d": 0,
        "tfidf_purchase_buy": 0.90,
        "hour_of_day": 1,
        "day_name_Saturday": 1,
        "payment_method_name_QR_Code": 1,
        "operating_system_iOS": 1,
        "is_weekend_No": 0
    }

    case_20 = {
        "case_name": "Case 20 [Trap]: Midnight Transfer VND 14.8M Draining 98.6% Balance at 3 AM",
        "group": "Trap",
        "amount": 14_800_000,
        "balance": 15_000_000,
        "amount_to_balance_ratio": 0.9867,
        "roll_sum_amount_7d": 25_000_000,
        "balance_drop_ratio": 0.92,
        "night_tx_count_3d": 3,
        "tfidf_money_transfer": 0.88,
        "hour_of_day": 3,
        "day_name_Sunday": 1,
        "payment_method_name_Bank_Transfer": 1,
        "operating_system_Android": 1,
        "is_weekend_No": 0
    }

    test_cases = [
        case_01, case_02, case_03, case_04, case_05, case_06,
        case_07, case_08, case_09, case_10, case_11, case_12, case_13,
        case_14, case_15, case_16, case_17, case_18, case_19, case_20
    ]

    print(f"{'NO.':<7} | {'GROUP':<10} | {'RAW TRANSACTION SCENARIO':<78} | {'P(RISK)':<10} | {'3-LEVEL RISK CLASSIFICATION':<30}")
    print("-" * 145)

    for idx, case in enumerate(test_cases, 1):
        res = predict_spending_risk_vnd(case, model_artifact=artifact)
        prob_str = f"{res['risk_probability']:.4f}"
        
        print(f"Case {idx:02d} | {case['group']:<10} | {case['case_name']:<78} | {prob_str:<10} | {res['risk_label']:<30}")

    print("=" * 145)
    print("COMPLETED 3-LEVEL RISK CLASSIFICATION (LOW / MEDIUM / HIGH) ACROSS ALL 20 INFERENCE SCENARIOS!")
    print("=" * 145)
