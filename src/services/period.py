import calendar
from datetime import date


def period_bounds(period: str) -> tuple[date, date]:
    """'YYYY-MM' -> (first day, last day) of that month."""
    year, month = (int(p) for p in period.split("-"))
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)
