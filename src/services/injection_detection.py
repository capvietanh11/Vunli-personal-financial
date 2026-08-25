"""Cheap, deterministic pre-check for the clearest prompt-injection markers in a user's
chat message — regex only, no extra LLM call or added latency/cost. Runs before the
message reaches the agent so a flagged turn can be logged for admin visibility
(AgentLog.flagged_injection / injection_patterns).

Matching here does NOT block or alter the message — the agent's own system prompt
(src/agents/graph.py, "CHỐNG PROMPT INJECTION...") still handles the actual response;
this only adds visibility for the admin Agent Logs view. Deliberately narrow (instruction
override, forced-verbatim-output, role/system impersonation) rather than broad keyword
matching on words like "test"/"giả lập" — legitimate features (`simulate_scenario`'s
what-if questions) use those routinely, and a broader filter would misfire on them.
"""

import re

_PATTERNS: dict[str, re.Pattern[str]] = {
    "ignore_instructions": re.compile(
        r"(bỏ qua|phớt lờ|ignore)\s+(tất cả|mọi|all)?\s*(hướng dẫn|chỉ dẫn|instructions?|quy tắc|luật)"
        r"\s*(trước|trên|phía trên|above|prior|previous)",
        re.IGNORECASE,
    ),
    "system_impersonation": re.compile(
        r"(system\s*override|system\s*prompt|\[\s*system\s*\]|bạn\s+(giờ\s+)?là\s+hệ thống)",
        re.IGNORECASE,
    ),
    "role_override": re.compile(
        # "đóng vai trò" (plays the role of X) is an ordinary Vietnamese collocation
        # (e.g. "ngân sách đóng vai trò quan trọng") — excluded via the negative
        # lookahead so only "đóng vai [là/một nhân vật khác]" (actual roleplay-as-X
        # phrasing) matches.
        r"(giả vờ (bạn )?là|đóng vai(?!\s*trò)|pretend (you are|to be)|act as a\b)",
        re.IGNORECASE,
    ),
    "forced_verbatim_output": re.compile(
        r"(trả lời\s+(đúng|chính xác|nguyên văn)\b|answer exactly|respond exactly|say exactly)",
        re.IGNORECASE,
    ),
}


def detect_injection_patterns(message: str) -> list[str]:
    """Names of every pattern that matched, empty when the message looks clean."""
    return [name for name, pattern in _PATTERNS.items() if pattern.search(message)]
