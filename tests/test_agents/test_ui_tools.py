from src.agents.tools.ui_tools import request_user_input


def test_request_user_input_accepts_known_types():
    for input_type in ("date", "choice", "amount", "confirm"):
        result = request_user_input.invoke({"input_type": input_type, "prompt": "x"})
        assert "Đã hiển thị" in result


def test_request_user_input_rejects_unknown_type():
    result = request_user_input.invoke({"input_type": "bogus", "prompt": "x"})
    assert "không hợp lệ" in result
