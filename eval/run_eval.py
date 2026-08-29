"""Automated, re-runnable evaluation script — hits a LIVE backend with a REAL LLM.

This is deliberately separate from `pytest tests/`: the pytest suite monkeypatches
the agent with a fake/stub (see tests/conftest.py) so CI stays fast and free. This
script exists to give the manual test cases in eval/results/report.md (mục 3) a
re-runnable, scripted counterpart — it drives the same prompts through the real
`/chat` endpoint against a real LLM provider, then cross-checks the resulting
AgentLog row (admin-only) to confirm a real call happened and the expected tool
fired, instead of relying on a human reading a screenshot once.

Not wired into CI on purpose: it costs real LLM money and needs a live server
with real provider keys + seeded demo data. Run it by hand before a demo/release.

Usage:
    uvicorn src.main:app --reload          # in one terminal
    python eval/run_eval.py                # in another (defaults to localhost:8000)
    python eval/run_eval.py --base-url https://backend-production-8e93.up.railway.app
"""

from __future__ import annotations

import argparse
import calendar
import sys
import time

import httpx

DEMO_USER = ("user@finmate.vn", "user123")
DEMO_ADMIN = ("admin@finmate.vn", "admin123")

CASES = [
    {
        "id": "EVAL-1",
        "tc_ref": "TC-1",
        "prompt": "Cho toi xem tong quan tai chinh thang nay",
        "expected_tool": "request_dashboard_summary",
    },
    {
        "id": "EVAL-2",
        "tc_ref": "TC-2",
        "prompt": "Quỹ dự phòng khẩn cấp nên để dành bao nhiêu tháng chi phí?",
        "expected_tool": "search_knowledge",
    },
    {
        "id": "EVAL-3",
        "tc_ref": "TC-3",
        "prompt": "Nếu tôi giảm chi ăn uống 300k mỗi tháng thì bao lâu đạt được mục tiêu tiết kiệm?",
        "expected_tool": "simulate_scenario",
    },
]


def login(client: httpx.Client, base: str, email: str, password: str) -> dict:
    r = client.post(f"{base}/auth/login", json={"email": email, "password": password})
    r.raise_for_status()
    return r.json()


def find_agent_log(admin_client: httpx.Client, base: str, user_id: int, since: float) -> dict | None:
    r = admin_client.get(f"{base}/admin/agent-logs", params={"status": "success"})
    r.raise_for_status()
    for row in r.json():
        if row["user_id"] != user_id or row["request_type"] != "chat":
            continue
        # created_at is stored/serialized as UTC (datetime.utcnow()) — parse it as UTC,
        # not local time, or this comparison silently drifts by the local UTC offset.
        created = calendar.timegm(time.strptime(row["created_at"][:19], "%Y-%m-%dT%H:%M:%S"))
        if created >= since - 5:  # small clock-skew allowance
            return row
    return None


def run_case(
    user_client: httpx.Client, admin_client: httpx.Client, base: str, user_id: int, session_id: int, case: dict
) -> dict:
    t0 = time.time()
    started = time.perf_counter()
    r = user_client.post(f"{base}/chat", json={"message": case["prompt"], "session_id": session_id})
    latency_s = round(time.perf_counter() - started, 2)
    result = {"id": case["id"], "tc_ref": case["tc_ref"], "latency_s": latency_s}

    if r.status_code != 200:
        result["pass"] = False
        result["reason"] = f"HTTP {r.status_code}: {r.text[:200]}"
        return result

    body = r.json()
    time.sleep(1.5)  # let the AgentLog commit land before we read it back
    log_row = find_agent_log(admin_client, base, user_id, t0)

    checks = [("response non-empty", bool(body.get("response", "").strip()))]
    if log_row is None:
        checks.append(("matching AgentLog found", False))
    else:
        checks.append(("cost_usd tracked (real LLM call, not stub)", bool(log_row.get("cost_usd"))))
        checks.append((f"tool '{case['expected_tool']}' called", case["expected_tool"] in (log_row.get("tool_calls") or "")))

    result["checks"] = checks
    result["pass"] = all(ok for _, ok in checks)
    if not result["pass"]:
        result["reason"] = "; ".join(name for name, ok in checks if not ok)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:8000", help="Backend root URL (no trailing slash)")
    args = parser.parse_args()
    base = f"{args.base_url}/api/v1"

    user_client = httpx.Client(timeout=60.0)
    admin_client = httpx.Client(timeout=30.0)

    try:
        user = login(user_client, base, *DEMO_USER)
        login(admin_client, base, *DEMO_ADMIN)
    except httpx.HTTPStatusError as exc:
        print(f"Login failed against {base} — is the backend running with real LLM keys + seeded demo data? {exc}")
        sys.exit(1)
    except httpx.ConnectError as exc:
        print(f"Could not connect to {base}: {exc}")
        sys.exit(1)

    # Fresh, empty thread per run — otherwise a case's prompt can get answered from
    # chat history left over by a previous run instead of re-invoking its tool,
    # making pass/fail depend on what ran before instead of just this script.
    session = user_client.post(f"{base}/chat/sessions").json()

    results = []
    for case in CASES:
        print(f"Running {case['id']} ({case['tc_ref']})...")
        results.append(run_case(user_client, admin_client, base, user["id"], session["id"], case))

    print("\n" + "=" * 78)
    print(f"{'ID':<8}{'TC':<7}{'Result':<7}{'Latency':<9}Detail")
    print("=" * 78)
    n_pass = 0
    for r in results:
        status = "PASS" if r["pass"] else "FAIL"
        n_pass += int(r["pass"])
        detail = r.get("reason", "ok")
        print(f"{r['id']:<8}{r['tc_ref']:<7}{status:<7}{str(r.get('latency_s', '-')) + 's':<9}{detail}")
    print("=" * 78)
    print(f"{n_pass}/{len(results)} passed")
    sys.exit(0 if n_pass == len(results) else 1)


if __name__ == "__main__":
    main()
