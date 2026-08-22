import calendar
import re
from datetime import date

# Matches "từ ngày 1 đến ngày 15", "từ ngày 1 đến 15", "từ ngày 1 tới ngày 15",
# "từ ngày 1-15" — the common Vietnamese phrasings for a day range. Doesn't try to
# cover every possible phrasing — this is a best-effort backstop, not a general NLU
# date parser.
_DAY_RANGE_RE = re.compile(r"từ\s+ngày\s+(\d{1,2})\s*(?:đến|tới|-|–)\s*(?:ngày\s+)?(\d{1,2})", re.IGNORECASE)

# An explicit month the day range belongs to, if the user named one — "tháng 7",
# "tháng 7/2026", "tháng 07 năm 2026". Without this, the day range defaults to
# `today`'s month, which is wrong whenever the user actually meant a different month
# (e.g. "từ ngày 1 đến 15 trong tháng 7" while today is in August).
_EXPLICIT_MONTH_RE = re.compile(r"tháng\s+(\d{1,2})(?:\s*(?:/|-|năm)\s*(\d{4}))?", re.IGNORECASE)
_LAST_MONTH_RE = re.compile(r"tháng\s+trước", re.IGNORECASE)


def period_bounds(period: str) -> tuple[date, date]:
    """'YYYY-MM' -> (first day, last day) of that month."""
    year, month = (int(p) for p in period.split("-"))
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def shift_period(period: str, delta_months: int) -> str:
    """'2025-08' shifted by -2 -> '2025-06'."""
    year, month = (int(p) for p in period.split("-"))
    index = year * 12 + (month - 1) + delta_months
    year, month = index // 12, index % 12 + 1
    return f"{year:04d}-{month:02d}"


def infer_day_range_from_text(text: str, today: date) -> tuple[date, date] | None:
    """Best-effort extraction of a day range from a Vietnamese phrase like 'từ ngày 1
    đến ngày 15' — the month is `today`'s by default, but an explicit month mentioned
    anywhere in the same message ("trong tháng 7", "tháng 7/2026", "tháng trước")
    overrides that default instead of being silently ignored.

    Used as a deterministic backstop: a model can drift on translating a relative day
    range into the right tool-call arguments (or skip start_date/end_date entirely),
    but this regex always agrees with itself — so a transaction-list widget can be
    corrected to the range the user actually asked for regardless of what the model's
    tool call actually did. Returns None when the text doesn't contain the day-range
    phrasing, or the two numbers don't form a valid day-of-month pair for the resolved
    month."""
    match = _DAY_RANGE_RE.search(text)
    if not match:
        return None
    day_start, day_end = sorted((int(match.group(1)), int(match.group(2))))

    year, month = today.year, today.month
    if _LAST_MONTH_RE.search(text):
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    else:
        month_match = _EXPLICIT_MONTH_RE.search(text)
        if month_match:
            explicit_month = int(month_match.group(1))
            if not (1 <= explicit_month <= 12):
                return None
            month = explicit_month
            if month_match.group(2):
                year = int(month_match.group(2))

    last_day = calendar.monthrange(year, month)[1]
    if not (1 <= day_start <= last_day and 1 <= day_end <= last_day):
        return None
    return date(year, month, day_start), date(year, month, day_end)


# Deliberately loose substring checks rather than one rigid regex — Vietnamese word
# order for this varies a lot ("so sánh chi tiêu tháng này với tháng trước", "so sánh
# tháng trước và tháng này cho tôi", "tháng này so với tháng trước thế nào") and a
# fixed word order would miss most of them.
_COMPARE_WORDS = ("so sánh", "so với")


def is_this_vs_last_month_comparison(text: str) -> bool:
    """Whether the text is comparing 'tháng này' against 'tháng trước' — the one
    relative-month comparison common enough (and explicitly called out in product
    spec) to warrant a deterministic backstop, same reasoning as
    `infer_day_range_from_text`: a model can describe the comparison correctly in
    prose while still not reliably calling the chart tool for it."""
    lowered = text.lower()
    return any(w in lowered for w in _COMPARE_WORDS) and "tháng này" in lowered and "tháng trước" in lowered
