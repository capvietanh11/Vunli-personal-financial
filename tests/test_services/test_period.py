from datetime import date

from src.services.period import (
    has_comparison_wording,
    infer_day_range_from_text,
    infer_top_expense_period,
    is_advice_seeking_query,
    is_this_vs_last_month_comparison,
    is_top_single_expense_query,
    period_bounds,
    shift_period,
)


def test_period_bounds_returns_first_and_last_day():
    assert period_bounds("2025-08") == (date(2025, 8, 1), date(2025, 8, 31))
    assert period_bounds("2024-02") == (date(2024, 2, 1), date(2024, 2, 29))  # leap year


def test_shift_period_across_year_boundary():
    assert shift_period("2025-08", -1) == "2025-07"
    assert shift_period("2025-01", -1) == "2024-12"
    assert shift_period("2025-08", 5) == "2026-01"


def test_infer_day_range_matches_common_phrasing():
    today = date(2026, 8, 22)
    for phrase in (
        "từ ngày 1 đến ngày 15 tôi đã có những chi tiêu nào",
        "từ ngày 1 đến 15 tháng này chi tiêu ra sao",
        "từ ngày 1 tới ngày 15",
        "Cho tôi xem từ ngày 1-15 tôi tiêu gì",
    ):
        assert infer_day_range_from_text(phrase, today) == (date(2026, 8, 1), date(2026, 8, 15))


def test_infer_day_range_normalizes_reversed_order():
    today = date(2026, 8, 22)
    assert infer_day_range_from_text("từ ngày 15 đến ngày 1", today) == (date(2026, 8, 1), date(2026, 8, 15))


def test_infer_day_range_returns_none_when_no_match():
    today = date(2026, 8, 22)
    assert infer_day_range_from_text("tháng này tôi chi bao nhiêu", today) is None
    assert infer_day_range_from_text("so sánh chi tiêu tháng này với tháng trước", today) is None


def test_infer_day_range_returns_none_for_invalid_day_of_month():
    today = date(2026, 2, 22)  # February
    assert infer_day_range_from_text("từ ngày 1 đến ngày 30", today) is None


def test_infer_day_range_honors_explicit_month_mentioned_in_text():
    """Regression test: 'từ ngày 1 đến 15' with an explicit different month named in
    the same message must use THAT month, not silently default to today's month."""
    today = date(2026, 8, 22)  # today is August
    assert infer_day_range_from_text(
        "từ ngày 1 đến ngày 15 có những chi tiêu nào lớn hơn 500k trong tháng 7", today
    ) == (date(2026, 7, 1), date(2026, 7, 15))
    assert infer_day_range_from_text("từ ngày 1 đến 15 tháng 7/2025", today) == (date(2025, 7, 1), date(2025, 7, 15))
    assert infer_day_range_from_text("từ ngày 1 đến 15 tháng 12 năm 2025", today) == (
        date(2025, 12, 1), date(2025, 12, 15),
    )


def test_infer_day_range_honors_last_month_wording():
    today = date(2026, 1, 22)  # January — "tháng trước" must roll back to prior year's December
    assert infer_day_range_from_text("từ ngày 1 đến 15 tháng trước", today) == (date(2025, 12, 1), date(2025, 12, 15))


def test_infer_day_range_matches_end_of_month_phrasing():
    """Regression test: 'từ ngày X đến hết/cuối tháng' names the end relatively
    ('hết tháng'/'cuối tháng') instead of an explicit day number — previously this
    didn't match _DAY_RANGE_RE at all, so the range/sort-order backstop silently
    never fired and the widget fell back to the tool's default newest-first order."""
    today = date(2026, 8, 22)
    assert infer_day_range_from_text("từ ngày 15 đến hết tháng có những chi tiêu nào thế?", today) == (
        date(2026, 8, 15), date(2026, 8, 31),
    )
    assert infer_day_range_from_text("từ ngày 15 đến cuối tháng chi tiêu ra sao", today) == (
        date(2026, 8, 15), date(2026, 8, 31),
    )


def test_infer_day_range_end_of_month_honors_explicit_and_last_month():
    today = date(2026, 8, 22)
    assert infer_day_range_from_text("từ ngày 15 đến cuối tháng 7 chi tiêu gì", today) == (
        date(2026, 7, 15), date(2026, 7, 31),
    )
    assert infer_day_range_from_text("từ ngày 15 đến hết tháng trước", today) == (
        date(2026, 7, 15), date(2026, 7, 31),
    )


def test_is_this_vs_last_month_comparison_matches_common_phrasing():
    for phrase in (
        "so sánh chi tiêu tháng này với tháng trước",
        "so sánh tháng trước và tháng này cho tôi",
        "tháng này so với tháng trước thế nào",
        "So Sánh Thu Chi Tháng Này Và Tháng Trước",  # case-insensitive
    ):
        assert is_this_vs_last_month_comparison(phrase) is True


def test_is_this_vs_last_month_comparison_requires_both_months_and_a_compare_word():
    assert is_this_vs_last_month_comparison("chi tiêu tháng này thế nào") is False  # only one month
    assert is_this_vs_last_month_comparison("tháng này với tháng trước") is False  # no compare word
    assert is_this_vs_last_month_comparison("so sánh tháng 6 với tháng 7") is False  # not this/last month


def test_has_comparison_wording():
    assert has_comparison_wording("so với tháng trước thì tháng này chi tiêu nào lớn nhất") is True
    assert has_comparison_wording("so sánh chi tiêu tháng 6 với tháng 7") is True
    assert has_comparison_wording("tháng này chi tiêu nào lớn nhất") is False  # no compare word at all


def test_is_top_single_expense_query_matches_common_phrasing():
    for phrase in (
        "so với tháng trước thì tháng này chi tiêu nào lớn nhất",
        "khoản chi nào nhiều nhất tháng này",
        "giao dịch nào cao nhất",
    ):
        assert is_top_single_expense_query(phrase) is True


def test_is_top_single_expense_query_excludes_category_breakdown():
    # "danh mục nào" is a per-category question (chart_spending_by_category), not a
    # single-transaction one.
    assert is_top_single_expense_query("danh mục nào chi nhiều nhất tháng này") is False
    assert is_top_single_expense_query("tháng này tôi chi bao nhiêu") is False  # no "lớn/nhiều/cao nhất"


def test_infer_top_expense_period_prioritizes_tháng_này_over_tháng_trước_mention():
    today = date(2025, 8, 22)
    # "tháng trước" appears only as a comparison reference — the actual question is
    # about "tháng này".
    assert infer_top_expense_period("so với tháng trước thì tháng này chi tiêu nào lớn nhất", today) == "2025-08"


def test_infer_top_expense_period_uses_tháng_trước_when_no_tháng_này_mentioned():
    today = date(2025, 8, 22)
    assert infer_top_expense_period("tháng trước chi tiêu nào lớn nhất", today) == "2025-07"


def test_infer_top_expense_period_uses_explicit_month():
    today = date(2025, 8, 22)
    assert infer_top_expense_period("chi tiêu nào lớn nhất trong tháng 6", today) == "2025-06"


def test_infer_top_expense_period_defaults_to_today_when_no_month_mentioned():
    today = date(2025, 8, 22)
    assert infer_top_expense_period("khoản chi nào lớn nhất", today) == "2025-08"


def test_is_advice_seeking_query_matches_common_phrasing():
    for phrase in (
        "Vì sao chi tiêu tháng này tăng 35% so với tháng trước? Tôi nên làm gì để tối ưu hơn?",
        "làm sao để tiết kiệm hơn",
        "tôi cần làm gì để không vượt ngân sách",
        "có cách nào để giảm chi tiêu ăn uống không",
    ):
        assert is_advice_seeking_query(phrase) is True


def test_is_advice_seeking_query_false_for_plain_comparison():
    assert is_advice_seeking_query("so sánh chi tiêu tháng này với tháng trước") is False
