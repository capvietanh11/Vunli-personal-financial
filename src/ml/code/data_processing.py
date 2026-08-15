"""
data_processing.py
==================
ML data pipeline for the customer spending risk classification project.

Problem statement
-----------------
At a given day D within a month, predict whether a customer's total spending
by the end of that month will exceed a pre-defined spending limit.

    Binary target:
        1  →  final_spending > spending_limit
        0  →  otherwise

    final_spending = spent_so_far (up to and including D)
                   + future_spending (D+1 through end of month)

IMPORTANT — business rule gap
------------------------------
The Online Retail II dataset does NOT contain a `spending_limit` column.
The limit used in `create_target()` must be supplied externally via
SPENDING_LIMIT_CONFIG or the `spending_limit` argument.

Before production:
    A business owner must define the rule, e.g.:
        • Fixed threshold per customer tier
        • Percentile of historical monthly spending
        • Credit-limit sourced from a CRM system

Leakage controls
----------------
    • future_spending is computed ONLY for target construction and is DROPPED
      before the final CSV is written.
    • spending_limit is NOT written as a feature column.
    • All rolling / cumulative features look only at data up to and including D.
    • Calendar-day rolling windows are used (not row-count windows) to avoid
      bias from sparse transaction days.

Python  : 3.11.5
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
# Resolve relative to this script's location so the pipeline works regardless
# of the working directory from which it is invoked.
_HERE = Path(__file__).resolve().parent
DATA_RAW = _HERE / "../data/raw/online_retail_II.xlsx"
DATA_OUT = _HERE / "../data/processed/ml_dataset.csv"

# ---------------------------------------------------------------------------
# Business rule — MUST be configured before production use
# ---------------------------------------------------------------------------
# Options:
#   • A fixed scalar, e.g. 500.0
#   • A per-customer dict loaded from an external source
#   • A callable that derives the limit from historical data
#
# ⚠  WARNING: Do NOT derive this from the same month's future_spending — that
#             would be target leakage.
#
# The current default (500.0) is a placeholder for development / testing ONLY.
SPENDING_LIMIT_CONFIG: float = 500.0

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)


# ===========================================================================
# 1. Data loading
# ===========================================================================

def load_data(path: Path = DATA_RAW) -> pd.DataFrame:
    """
    Read both sheets from the Online Retail II Excel file and concatenate them.

    Returns a single raw DataFrame with original column names preserved.
    A `_source_sheet` column is added for provenance tracking during debugging.
    """
    log.info("Loading data from: %s", path)
    sheet_names = ["Year 2009-2010", "Year 2010-2011"]

    frames: list[pd.DataFrame] = []
    for sheet in sheet_names:
        log.info("  Reading sheet: %s", sheet)
        chunk = pd.read_excel(path, sheet_name=sheet)
        chunk["_source_sheet"] = sheet
        frames.append(chunk)

    raw = pd.concat(frames, axis=0, ignore_index=True)
    log.info("Loaded %d total rows from %d sheets.", len(raw), len(sheet_names))
    return raw


# ===========================================================================
# 2. Data cleaning
# ===========================================================================

def clean_data(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Standardise column names, parse dates, and remove invalid records.

    Cleaning decisions (each justified):
    -------------------------------------
    snake_case columns
        Consistent access pattern downstream; avoids case/space errors.

    Drop null customer_id
        We cannot build a customer-level model without a customer identifier.
        These are likely anonymous POS transactions not relevant to the task.

    Drop null invoicedate / unparseable dates
        Temporal features cannot be computed without a valid date.

    Drop null quantity / price
        transaction_amount = quantity × price; either null makes it unusable.

    Filter quantity <= 0 (returns / cancellations)
        Negative quantities represent product returns.  The business question
        is about positive purchase spending.  Returns are excluded here; if a
        future version needs net-spending semantics, returns should be modelled
        explicitly (e.g., as a separate `return_amount` feature).

    Filter price <= 0 (data entry errors / internal adjustments)
        Zero or negative prices do not represent real economic transactions.
    """
    df = raw.copy()

    # --- Normalise column names to snake_case ---
    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(r"\s+", "_", regex=True)
        .str.replace(r"[^\w]", "_", regex=True)
    )
    log.info("Normalised column names: %s", list(df.columns))

    # --- Parse InvoiceDate ---
    df["invoicedate"] = pd.to_datetime(df["invoicedate"], errors="coerce")

    # --- Drop rows missing mandatory fields ---
    mandatory = ["customer_id", "invoicedate", "quantity", "price"]
    n_before = len(df)
    df = df.dropna(subset=mandatory)
    log.info(
        "Dropped %d rows with null mandatory fields. Remaining: %d",
        n_before - len(df), len(df),
    )

    # --- Remove returns / cancellations ---
    n_before = len(df)
    df = df[df["quantity"] > 0]
    log.info(
        "Dropped %d rows with quantity <= 0 (returns/cancellations). Remaining: %d",
        n_before - len(df), len(df),
    )

    # --- Remove data-entry errors (zero / negative price) ---
    n_before = len(df)
    df = df[df["price"] > 0]
    log.info(
        "Dropped %d rows with price <= 0 (data entry errors). Remaining: %d",
        n_before - len(df), len(df),
    )

    # Cast customer_id to string for consistent groupby behaviour
    df["customer_id"] = df["customer_id"].astype(str).str.strip()

    return df


# ===========================================================================
# 3. Transaction amount
# ===========================================================================

def create_transaction_amount(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add `transaction_amount` (quantity × price) and a normalised `date` column.

    `date` strips the intra-day time component so that all transactions within
    a calendar day map to a single key for the customer-day aggregation.
    """
    df = df.copy()
    df["transaction_amount"] = df["quantity"] * df["price"]
    df["date"] = df["invoicedate"].dt.normalize()
    return df


# ===========================================================================
# 4. Aggregate to customer × day
# ===========================================================================

def aggregate_customer_day(df: pd.DataFrame) -> pd.DataFrame:
    """
    Collapse transaction-level records to one row per (customer_id, date).

    Aggregations:
        daily_spending          — total £ spent on that calendar day
        transaction_count       — distinct invoice count (not line-item count)
        item_quantity           — total units purchased
        avg_transaction_amount  — mean £ per invoice (not per line item)
        max_transaction_amount  — largest single invoice on that day
    """
    daily = (
        df.groupby(["customer_id", "date"])
        .agg(
            daily_spending=("transaction_amount", "sum"),
            transaction_count=("invoice", "nunique"),
            item_quantity=("quantity", "sum"),
            avg_transaction_amount=("transaction_amount", "mean"),
            max_transaction_amount=("transaction_amount", "max"),
        )
        .reset_index()
        .sort_values(["customer_id", "date"])
        .reset_index(drop=True)
    )
    log.info(
        "Aggregated to %d (customer, day) rows — %d unique customers.",
        len(daily), daily["customer_id"].nunique(),
    )
    return daily


# ===========================================================================
# 5. Temporal features
# ===========================================================================

def create_temporal_features(daily: pd.DataFrame) -> pd.DataFrame:
    """
    Derive calendar features from the observation date D.

    All features are computed from date D only — no look-ahead.

    days_elapsed:
        Equivalent to day_of_month (the D-th day of the month).
        Kept as a separate column for semantic clarity when referenced in
        downstream feature engineering (e.g. avg_daily_spending denominator).

    days_remaining:
        Calendar days left in the month after D (not counting D itself).
        Gives the model information about how much time is left for spending.

    month_progress:
        Fraction of the month elapsed = days_elapsed / days_in_month.
        Scale-invariant across months with different lengths.
    """
    df = daily.copy()
    dt = df["date"].dt

    df["day_of_month"]   = dt.day
    df["day_of_week"]    = dt.dayofweek       # 0 = Monday … 6 = Sunday
    df["is_weekend"]     = (dt.dayofweek >= 5).astype(int)
    df["month"]          = dt.month
    df["year"]           = dt.year
    df["days_elapsed"]   = dt.day             # 1-indexed day within the month
    df["days_remaining"] = dt.days_in_month - dt.day
    df["month_progress"] = dt.day / dt.days_in_month

    return df


# ===========================================================================
# 6. Spending features (within-month cumulative)
# ===========================================================================

def create_spending_features(daily: pd.DataFrame) -> pd.DataFrame:
    """
    Compute cumulative within-month spending up to and including day D.

    spent_so_far:
        Running total of daily_spending for the customer within the current
        calendar month.  Includes the current day D — at prediction time, the
        current day's spending is known.

    avg_daily_spending:
        spent_so_far / days_elapsed.
        Average spend per *calendar* day (not per active transaction day),
        making it comparable across customers with different visit frequencies.

    Note: `spending_rate` is intentionally NOT created.  It would be identical
    to avg_daily_spending, adding noise without information.
    """
    df = daily.copy()

    # cumsum resets each month via the (customer_id, period_M) group key
    month_key = df["date"].dt.to_period("M")
    df["spent_so_far"] = (
        df.groupby(["customer_id", month_key], group_keys=False)["daily_spending"]
        .apply(lambda s: s.cumsum())
    )

    # days_elapsed is always >= 1 here (first day of month = 1)
    df["avg_daily_spending"] = df["spent_so_far"] / df["days_elapsed"].replace(0, np.nan)

    return df


# ===========================================================================
# Helper: calendar-day rolling aggregation
# ===========================================================================

def _calendar_rolling(group: pd.DataFrame, value_col: str, window_days: int, agg: str,) -> pd.Series:
    """
    Compute a rolling aggregation over a *calendar-day* window for one customer.

    Why calendar days instead of row count?
    ----------------------------------------
    Customers do not transact every day.  A row-count window of 7 rows could
    span weeks for an infrequent buyer, making "spending_7d" meaningless.
    We instead fill missing days with 0 (no spending), apply a true calendar-
    day window, then project the result back onto the sparse transaction days.

    Parameters
    ----------
    group       : single-customer sub-DataFrame with columns [date, value_col]
    value_col   : the column to aggregate
    window_days : calendar-day window length
    agg         : 'sum', 'mean', or 'std'
    """
    if group.empty:
        return pd.Series(dtype=float, index=group.index)

    # Build a complete daily calendar for this customer's date range
    full_idx = pd.date_range(group["date"].min(), group["date"].max(), freq="D")

    # Reindex to full calendar; non-transaction days get 0 (no spending)
    reindexed = (
        group.set_index("date")[value_col]
        .reindex(full_idx, fill_value=0.0)
    )

    if agg == "sum":
        rolled = reindexed.rolling(window=window_days, min_periods=1).sum()
    elif agg == "mean":
        rolled = reindexed.rolling(window=window_days, min_periods=1).mean()
    elif agg == "std":
        rolled = reindexed.rolling(window=window_days, min_periods=2).std()
    else:
        raise ValueError(f"Unsupported aggregation: {agg!r}")

    # Project back onto the sparse original transaction dates
    values = rolled.reindex(group["date"]).values
    return pd.Series(values, index=group.index)


# ===========================================================================
# 7. Recent spending and transaction-count features
# ===========================================================================

def create_recent_behavior_features(daily: pd.DataFrame) -> pd.DataFrame:
    """
    Rolling spending totals and transaction counts over 7, 14, and 30
    calendar-day windows ending at (and including) day D.

    spending_Xd:
        Total daily_spending across X calendar days up to and including D.
        Example: spending_7d at D = sum of daily_spending from D-6 through D.
        Non-transaction days within the window contribute 0.

    transaction_count_Xd:
        Total number of distinct invoices in the X-day window.
        Named with the `_count_` infix to be unambiguous (it is a SUM of
        invoice counts, not a mean or rate).
    """
    df = daily.copy()

    for window in [7, 14, 30]:
        df[f"spending_{window}d"] = (
            df.groupby("customer_id", group_keys=False)
            .apply(lambda g: _calendar_rolling(g, "daily_spending", window, "sum"))
        )
        # Total transaction count (sum) over the calendar window
        df[f"transaction_count_{window}d"] = (
            df.groupby("customer_id", group_keys=False)
            .apply(lambda g: _calendar_rolling(g, "transaction_count", window, "sum"))
        )

    return df


# ===========================================================================
# 8. Volatility features
# ===========================================================================

def create_volatility_features(daily: pd.DataFrame) -> pd.DataFrame:
    """
    Spending volatility metrics over 7, 14, and 30 calendar-day windows.

    spending_std_Xd:
        Standard deviation of daily spending within the window.
        Measures absolute variability of daily spend.

    spending_mean_Xd:
        Mean daily spending within the window.
        Computed separately from spending_Xd / window_days to make the
        mean-vs-total distinction explicit (non-transaction days = 0).

    spending_cv_Xd:
        Coefficient of variation = std / mean.
        Scale-invariant volatility metric; NaN when mean == 0.

    transaction_volatility_Xd:
        Standard deviation of daily transaction count within the window.
        Captures irregularity in shopping frequency.

    All computations use calendar-day windows (see _calendar_rolling) and
    look only at data up to and including D — no look-ahead.
    """
    df = daily.copy()

    for window in [7, 14, 30]:
        std_col  = f"spending_std_{window}d"
        mean_col = f"spending_mean_{window}d"
        cv_col   = f"spending_cv_{window}d"
        tvol_col = f"transaction_volatility_{window}d"

        df[std_col] = (
            df.groupby("customer_id", group_keys=False)
            .apply(lambda g: _calendar_rolling(g, "daily_spending", window, "std"))
        )
        df[mean_col] = (
            df.groupby("customer_id", group_keys=False)
            .apply(lambda g: _calendar_rolling(g, "daily_spending", window, "mean"))
        )
        # Guard: CV is undefined when mean spending is 0
        df[cv_col] = df[std_col] / df[mean_col].replace(0, np.nan)

        df[tvol_col] = (
            df.groupby("customer_id", group_keys=False)
            .apply(lambda g: _calendar_rolling(g, "transaction_count", window, "std"))
        )

    return df


# ===========================================================================
# 9. Recency features
# ===========================================================================

def create_recency_features(daily: pd.DataFrame) -> pd.DataFrame:
    """
    Compute days elapsed since the customer's previous transaction day.

    days_since_last_transaction:
        Calendar days between current date D and the customer's immediately
        preceding transaction date (previous row in sorted order).

        Sentinel value -1 is used for the customer's very first observation
        (no prior transaction in the dataset).  Tree-based models can treat
        -1 as "unknown"; for linear models consider adding a separate boolean
        flag `is_first_transaction`.

    The intermediate `_last_tx_date` column is prefixed with `_` and dropped
    before returning — it must NOT appear in the final ML feature set.
    """
    df = daily.copy()

    df["_last_tx_date"] = df.groupby("customer_id")["date"].shift(1)

    df["days_since_last_transaction"] = (
        (df["date"] - df["_last_tx_date"]).dt.days
        .fillna(-1)
        .astype(float)
    )

    df = df.drop(columns=["_last_tx_date"])
    return df


# ===========================================================================
# 10. Trend features
# ===========================================================================

def create_trend_features(daily: pd.DataFrame) -> pd.DataFrame:
    """
    Compute spending momentum relative to the customer's previous transaction.

    previous_transaction_spending:
        daily_spending on the customer's immediately preceding transaction day
        (not necessarily the calendar day D-1 — the customer may not transact
        every day).  Named explicitly to avoid confusion with a calendar-day
        lag; use `previous_transaction_spending` consistently throughout.

    spending_change:
        daily_spending(D) − previous_transaction_spending.
        Positive → spending increased vs. prior transaction.

    spending_growth_rate:
        spending_change / previous_transaction_spending.
        Relative growth rate; scale-invariant across customers with very
        different absolute spending levels.  NaN when previous spending is 0.
    """
    df = daily.copy()

    df["previous_transaction_spending"] = (
        df.groupby("customer_id")["daily_spending"].shift(1)
    )

    df["spending_change"] = df["daily_spending"] - df["previous_transaction_spending"]

    df["spending_growth_rate"] = (
        df["spending_change"]
        / df["previous_transaction_spending"].replace(0, np.nan)
    )

    return df


# ===========================================================================
# 11. Historical features
# ===========================================================================

def create_historical_features(daily: pd.DataFrame) -> pd.DataFrame:
    """
    Compute long-run historical average spending per transaction day.

    historical_avg_spending:
        Expanding mean of daily_spending using only data STRICTLY BEFORE day D
        (shift(1) ensures D is excluded).  Represents the customer's baseline
        spending behaviour accumulated over their entire history prior to D.

        NaN for a customer's very first transaction (no prior history).
        Models should handle NaN explicitly (tree methods can naturally;
        linear/neural models should impute or add an `is_new_customer` flag).
    """
    df = daily.copy()

    df["historical_avg_spending"] = (
        df.groupby("customer_id", group_keys=False)["daily_spending"]
        .apply(lambda s: s.shift(1).expanding().mean())
    )

    return df


# ===========================================================================
# 12. Target construction
# ===========================================================================

def create_target(
    daily: pd.DataFrame,
    df_clean: pd.DataFrame,
    spending_limit: float | None = None,
) -> pd.DataFrame:
    """
    Construct the binary classification target without leaking future data
    into the ML feature set.

    Algorithm (per customer, per calendar month, per observation day D)
    -------------------------------------------------------------------
    1. monthly_total   = total spending for that customer in that month
                         (all days, past + future) — from clean transaction data
    2. future_spending = monthly_total − spent_so_far(D)    [clipped ≥ 0]
    3. final_spending  = spent_so_far(D) + future_spending
    4. target          = 1 if final_spending > spending_limit else 0

    Leakage controls
    ----------------
    • future_spending and all intermediate columns are prefixed with `_` and
      are DROPPED before this function returns.
    • spending_limit is a scalar config value — NOT written as a feature column.
    • This function must be called AFTER all feature engineering is complete
      so that no target-derived information can influence feature construction.

    Parameters
    ----------
    daily         : feature DataFrame with `spent_so_far` populated.
    df_clean      : cleaned, transaction-level DataFrame used to compute monthly
                    totals (includes all days in the month, including future).
    spending_limit: monetary threshold.  Falls back to SPENDING_LIMIT_CONFIG
                    if None.  Must be set to a meaningful business value before
                    running in production.

    ⚠  WARNING: SPENDING_LIMIT_CONFIG = 500.0 is a placeholder.
       Replace with the actual business-defined rule before production.
    """
    if spending_limit is None:
        spending_limit = SPENDING_LIMIT_CONFIG

    if spending_limit is None:
        raise ValueError(
            "spending_limit is None.  Configure SPENDING_LIMIT_CONFIG or pass "
            "spending_limit= to create_target() before running the pipeline."
        )

    log.info("Building target with spending_limit = %.2f", spending_limit)

    df = daily.copy()

    # --- Monthly total spending per customer (uses ALL days, including future) ---
    # This is used ONLY for target construction — never written to the feature set.
    monthly_total = (
        df_clean.assign(_ym=df_clean["date"].dt.to_period("M"))
        .groupby(["customer_id", "_ym"])["transaction_amount"]
        .sum()
        .rename("_monthly_total")
        .reset_index()
    )

    # Attach monthly total to each (customer, day) snapshot row
    df["_ym"] = df["date"].dt.to_period("M")
    df = df.merge(
        monthly_total,
        on=["customer_id", "_ym"],
        how="left",
    )

    # future_spending = spending that will occur after D (D+1 through month-end)
    # clip(lower=0) guards against floating-point edge cases where cumsum
    # slightly exceeds the monthly total on the last transaction day.
    df["_future_spending"] = (df["_monthly_total"] - df["spent_so_far"]).clip(lower=0)
    df["_final_spending"]  = df["spent_so_far"] + df["_future_spending"]

    # Binary classification target
    df["target"] = (df["_final_spending"] > spending_limit).astype(int)

    # --- Drop ALL future-leaking intermediate columns ---
    leaking_cols = ["_ym", "_monthly_total", "_future_spending", "_final_spending"]
    df = df.drop(columns=[c for c in leaking_cols if c in df.columns])

    log.info(
        "Target distribution — 1 (over-limit): %d (%.1f%%)  |  0 (under-limit): %d (%.1f%%)",
        df["target"].sum(), 100 * df["target"].mean(),
        (df["target"] == 0).sum(), 100 * (1 - df["target"].mean()),
    )
    return df


# ===========================================================================
# 13. Validation
# ===========================================================================

def validate_dataset(df: pd.DataFrame) -> None:
    """
    Run pre-save validation checks and print a concise summary.

    Checks
    ------
     1  Duplicate rows
     2  Missing values per column
     3  Infinite values
     4  Target distribution and class imbalance warning
     5  Number of unique customers
     6  Total number of observations
     7  Date range
     8  Feature data types
     9  Impossible values (negative spending, month_progress outside [0,1])
    10  Leakage guard — forbidden columns must not be present
    11  Mandatory columns (customer_id, date, target)
    """
    SEP = "=" * 65
    log.info(SEP)
    log.info("DATASET VALIDATION SUMMARY")
    log.info(SEP)

    # 1 Shape
    log.info("[01] Shape: %d rows x %d columns", *df.shape)

    # 2 Duplicate rows
    n_dup = df.duplicated().sum()
    if n_dup:
        log.warning("[02] Duplicate rows: %d  <- INVESTIGATE", n_dup)
    else:
        log.info("[02] Duplicate rows: 0  [OK]")

    # 3 Missing values
    null_counts = df.isnull().sum()
    null_cols   = null_counts[null_counts > 0]
    if null_cols.empty:
        log.info("[03] Missing values: none  [OK]")
    else:
        log.warning("[03] Missing values:")
        for col, cnt in null_cols.items():
            log.warning("     %-42s %6d  (%.2f%%)", col, cnt, 100 * cnt / len(df))

    # 4 Infinite values
    num_cols  = df.select_dtypes(include=[np.number])
    inf_count = np.isinf(num_cols).sum()
    inf_cols  = inf_count[inf_count > 0]
    if inf_cols.empty:
        log.info("[04] Infinite values: none  [OK]")
    else:
        log.warning("[04] Infinite values:")
        for col, cnt in inf_cols.items():
            log.warning("     %-42s %6d", col, cnt)

    # 5 Target distribution
    if "target" in df.columns:
        rate = df["target"].mean()
        log.info(
            "[05] Target: 1->%d (%.1f%%)  0->%d (%.1f%%)",
            df["target"].sum(), 100 * rate,
            (df["target"] == 0).sum(), 100 * (1 - rate),
        )
        if rate < 0.05 or rate > 0.95:
            log.warning(
                "     [WARN]  Severe class imbalance (rate=%.3f). "
                "Consider stratified sampling or cost-sensitive learning.", rate,
            )
    else:
        log.error("[05] 'target' column NOT FOUND.")

    # 6 Unique customers
    log.info("[06] Unique customers: %d", df["customer_id"].nunique())

    # 7 Observations
    log.info("[07] Total observations: %d", len(df))

    # 8 Date range
    if "date" in df.columns:
        log.info(
            "[08] Date range: %s -> %s",
            df["date"].min().date(), df["date"].max().date(),
        )

    # 9 Data types
    log.info("[09] Column dtypes:")
    for col, dtype in df.dtypes.items():
        log.info("     %-42s %s", col, dtype)

    # 10 Impossible values
    sanity_issues: list[str] = []
    non_negative_cols = [
        "daily_spending", "spent_so_far", "spending_7d",
        "spending_14d", "spending_30d", "avg_daily_spending",
        "transaction_count", "item_quantity",
    ]
    for col in non_negative_cols:
        if col in df.columns and (df[col] < 0).any():
            sanity_issues.append(f"{col}: negative values present")
    if "month_progress" in df.columns:
        if (df["month_progress"] < 0).any() or (df["month_progress"] > 1).any():
            sanity_issues.append("month_progress: values outside [0, 1]")

    if sanity_issues:
        log.warning("[10] Impossible values:")
        for iss in sanity_issues:
            log.warning("     [WARN]  %s", iss)
    else:
        log.info("[10] Impossible values: none detected  [OK]")

    # 11 Leakage guard
    forbidden = [
        "future_spending", "_future_spending", "_final_spending",
        "_monthly_total", "monthly_total_spending",
        "spending_limit", "year_month", "_ym", "_last_tx_date",
    ]
    leaked = [c for c in forbidden if c in df.columns]
    if leaked:
        log.error("[11] LEAKAGE RISK — forbidden columns found: %s", leaked)
    else:
        log.info("[11] Leakage guard: no forbidden columns  [OK]")

    # 12 Mandatory columns
    mandatory = ["customer_id", "date", "target"]
    missing_m = [c for c in mandatory if c not in df.columns]
    if missing_m:
        log.error("[12] Missing mandatory columns: %s", missing_m)
    else:
        log.info("[12] Mandatory columns present  [OK]")

    log.info(SEP)


# ===========================================================================
# 14. Save
# ===========================================================================

def save_dataset(df: pd.DataFrame, path: Path = DATA_OUT) -> None:
    """
    Write the final ML dataset to CSV with a deterministic column order.

    Column order: customer_id | date | <features, alphabetical> | target
    """
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    id_cols      = ["customer_id", "date"]
    target_col   = ["target"]
    feature_cols = sorted(
        c for c in df.columns if c not in id_cols + target_col
    )
    final_cols = [c for c in id_cols + feature_cols + target_col if c in df.columns]

    df[final_cols].to_csv(out_path, index=False)
    log.info(
        "Saved: %s  (%d rows × %d columns)",
        out_path, len(df), len(final_cols),
    )


# ===========================================================================
# 15. Main pipeline
# ===========================================================================

def main(
    data_path: Path = DATA_RAW,
    out_path: Path = DATA_OUT,
    spending_limit: float | None = None,
) -> pd.DataFrame:
    """
    Orchestrate the full data processing pipeline end-to-end.

    Pipeline steps
    --------------
    1   load_data                 — read both Excel sheets, concatenate
    2   clean_data                — normalise columns, parse dates, filter invalids
    3   create_transaction_amount — compute transaction_amount and normalise date
    4   aggregate_customer_day    — collapse to (customer_id, date) granularity
    5   create_temporal_features  — calendar-derived features from D
    6   create_spending_features  — cumulative within-month spending
    7   create_recent_behavior_features
                                  — calendar-day rolling spending & tx counts
    8   create_volatility_features— std, mean, CV over rolling windows
    9   create_recency_features   — days since last transaction
    10  create_trend_features     — spending change and growth rate
    11  create_historical_features— expanding historical avg (pre-D only)
    12  create_target             — binary target from future outcome
    13  validate_dataset          — comprehensive pre-save checks
    14  save_dataset              — write final CSV

    Returns
    -------
    pd.DataFrame : the final ML dataset (also saved to out_path)
    """
    raw      = load_data(data_path)
    df_clean = clean_data(raw)
    df_clean = create_transaction_amount(df_clean)

    daily = aggregate_customer_day(df_clean)
    daily = create_temporal_features(daily)
    daily = create_spending_features(daily)
    daily = create_recent_behavior_features(daily)
    daily = create_volatility_features(daily)
    daily = create_recency_features(daily)
    daily = create_trend_features(daily)
    daily = create_historical_features(daily)

    # Target is built last to guarantee no forward leakage into any feature
    daily = create_target(daily, df_clean, spending_limit=spending_limit)

    validate_dataset(daily)
    save_dataset(daily, out_path)

    return daily


# ===========================================================================
# Entry point
# ===========================================================================

if __name__ == "__main__":
    result = main()
    log.info("Pipeline complete. Final dataset shape: %s", result.shape)