from src.config import Settings


def test_otp_debug_defaults_to_false():
    """Shipped default must be safe: otp_debug=True skips real OTP delivery and
    returns the raw code straight in the API response — a full unauthenticated
    account-takeover primitive if it's ever true on a real deployment. It must stay
    an explicit per-environment opt-in (e.g. a local-only .env), never something a
    forgotten env var silently turns on."""
    assert Settings.model_fields["otp_debug"].default is False
