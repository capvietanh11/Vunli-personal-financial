from datetime import datetime

from langchain_core.messages import HumanMessage, SystemMessage

from src.agents.graph import VIETNAM_TIMEZONE, build_runtime_prompt


def test_runtime_prompt_contains_current_vietnam_period():
    user_message = HumanMessage(content="Tháng này tôi đã chi bao nhiêu?")
    messages = build_runtime_prompt({"messages": [user_message]})
    current_period = datetime.now(VIETNAM_TIMEZONE).strftime("%Y-%m")

    assert isinstance(messages[0], SystemMessage)
    assert f"Tháng hiện tại là {current_period}" in messages[0].content
    assert messages[1] is user_message
