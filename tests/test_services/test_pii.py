from src.services.pii import mask_pii


def test_masks_long_digit_runs():
    assert mask_pii("FT23011234567 THANH TOAN NETFLIX.COM") == "FT[REDACTED-ID] THANH TOAN NETFLIX.COM"


def test_masks_phone_number():
    assert mask_pii("Chuyen tien cho 0912345678") == "Chuyen tien cho [REDACTED-ID]"


def test_masks_email():
    assert mask_pii("Lien he: user@example.com") == "Lien he: [EMAIL]"


def test_leaves_short_reference_codes_and_dates_alone():
    assert mask_pii("MBBANK.499384.CIRCLEK HCMC 19082026") == "MBBANK.499384.CIRCLEK HCMC 19082026"


def test_none_and_empty_pass_through():
    assert mask_pii(None) is None
    assert mask_pii("") == ""
