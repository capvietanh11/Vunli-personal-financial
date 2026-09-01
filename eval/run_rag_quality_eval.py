"""RAG quality evaluation — Faithfulness / Answer Relevance / Context Precision /
Context Recall, per docs/guide/chapter-08.md mục 8.6 (RAGAS).

Not the `ragas` pip package: installing it (any recent release) pulls in an import
of `langchain_community.chat_models.vertexai`, a module `langchain-community` 0.4.x
(this project's pinned version) has removed — a real, live dependency conflict
found while wiring this up, not a style choice. Implements the same 4 metric
definitions directly as LLM-as-judge prompts instead, using this project's own
`get_llm()` (real LLM, no mock) and real retrieval (`search_knowledge_base`) against
the real `knowledge_base/` corpus — same evidence value, zero extra dependency risk.

Usage: .venv/Scripts/python.exe eval/run_rag_quality_eval.py
"""

import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.services.knowledge_base import search_knowledge_base
from src.services.llm import get_llm

TEST_CASES = [
    {
        "question": "Quy tắc ngân sách 50/30/20 chia thu nhập thành mấy nhóm, tỷ lệ bao nhiêu?",
        "ground_truth": "Chia thu nhập sau thuế thành 3 nhóm: 50% cho nhu cầu thiết yếu, 30% cho mong muốn cá nhân, 20% cho tiết kiệm/trả nợ.",
    },
    {
        "question": "Quỹ dự phòng khẩn cấp nên để dành bao nhiêu tháng chi phí?",
        "ground_truth": "Đa số khuyến nghị để dành từ 3 đến 6 tháng chi phí sinh hoạt thiết yếu, người thu nhập không ổn định nên để nhiều hơn.",
    },
    {
        "question": "Ngân sách zero-based (zero-based budgeting) nghĩa là gì?",
        "ground_truth": "Toàn bộ thu nhập trong kỳ được phân bổ hết vào các danh mục cụ thể (chi tiêu, tiết kiệm, trả nợ) cho đến khi thu nhập trừ tổng phân bổ bằng 0, không để phần dư tự do.",
    },
    {
        "question": "Mục tiêu tiết kiệm theo nguyên tắc SMART là viết tắt của những từ gì?",
        "ground_truth": "Specific (cụ thể), Measurable (đo lường được), Achievable (khả thi), và các chữ còn lại trong nguyên tắc SMART áp dụng cho việc đặt mục tiêu tiết kiệm.",
    },
    {
        "question": "Phương pháp trả nợ Avalanche hoạt động như thế nào?",
        "ground_truth": "Liệt kê các khoản nợ theo lãi suất giảm dần, trả mức tối thiểu cho tất cả, dồn tiền dư ra trả thêm cho khoản có lãi suất cao nhất trước; xong khoản đó thì chuyển sang khoản lãi suất cao thứ hai.",
    },
]

ANSWER_PROMPT = """Bạn là trợ lý tài chính cá nhân. Dựa CHỈ vào tài liệu tham khảo dưới đây, trả lời câu hỏi ngắn gọn, chính xác, bằng tiếng Việt. Không bịa thông tin ngoài tài liệu.

Tài liệu tham khảo:
{context}

Câu hỏi: {question}

Trả lời:"""

JUDGE_PROMPTS = {
    "faithfulness": """Bạn là giám khảo chấm chất lượng RAG. Cho điểm 0.0-1.0: trong CÂU TRẢ LỜI, bao nhiêu tỷ lệ các khẳng định (claims) THỰC SỰ được hỗ trợ bởi CONTEXT bên dưới (không phải suy diễn/bịa thêm)? 1.0 = mọi khẳng định đều có căn cứ trong context. 0.0 = hoàn toàn không có căn cứ.

CONTEXT:
{context}

CÂU TRẢ LỜI:
{answer}

Chỉ trả về 1 số thực từ 0.0 đến 1.0, không giải thích gì thêm.""",
    "answer_relevancy": """Bạn là giám khảo chấm chất lượng RAG. Cho điểm 0.0-1.0: CÂU TRẢ LỜI có thực sự trả lời đúng trọng tâm CÂU HỎI không (không lạc đề, không thiếu ý chính)? 1.0 = trả lời đúng và đủ trọng tâm câu hỏi. 0.0 = lạc đề hoàn toàn.

CÂU HỎI: {question}

CÂU TRẢ LỜI: {answer}

Chỉ trả về 1 số thực từ 0.0 đến 1.0, không giải thích gì thêm.""",
    "context_precision": """Bạn là giám khảo chấm chất lượng hệ thống retrieval. Cho điểm 0.0-1.0: trong các đoạn CONTEXT được truy xuất dưới đây, bao nhiêu tỷ lệ đoạn THỰC SỰ liên quan trực tiếp để trả lời CÂU HỎI (không phải tài liệu lạc chủ đề)? 1.0 = mọi đoạn đều liên quan. 0.0 = không đoạn nào liên quan.

CÂU HỎI: {question}

CONTEXT (mỗi đoạn cách nhau bằng ---):
{context}

Chỉ trả về 1 số thực từ 0.0 đến 1.0, không giải thích gì thêm.""",
    "context_recall": """Bạn là giám khảo chấm chất lượng hệ thống retrieval. Cho điểm 0.0-1.0: CONTEXT được truy xuất dưới đây có chứa ĐỦ thông tin để suy ra được GROUND TRUTH bên dưới không (không cần y hệt câu chữ, chỉ cần đủ ý)? 1.0 = context chứa đủ mọi ý trong ground truth. 0.0 = context không chứa ý nào của ground truth.

GROUND TRUTH: {ground_truth}

CONTEXT (mỗi đoạn cách nhau bằng ---):
{context}

Chỉ trả về 1 số thực từ 0.0 đến 1.0, không giải thích gì thêm.""",
}


def _extract_score(text: str) -> float:
    match = re.search(r"(\d+\.?\d*)", text.strip())
    if not match:
        return 0.0
    return max(0.0, min(1.0, float(match.group(1))))


async def _judge(llm, prompt_key: str, **kwargs) -> float:
    prompt = JUDGE_PROMPTS[prompt_key].format(**kwargs)
    resp = await llm.ainvoke(prompt)
    return _extract_score(resp.content)


async def run() -> list[dict]:
    llm = get_llm()
    results = []

    for i, case in enumerate(TEST_CASES):
        if i > 0:
            # The knowledge base's embedding provider (Gemini free tier) has a low
            # per-minute quota — back-to-back calls exhaust it after ~1 question and
            # the retriever fails soft (empty context) rather than raising, so this
            # spacing is required to get real (non-empty) retrieval on every question.
            await asyncio.sleep(20)
        question = case["question"]
        retrieved = await search_knowledge_base(question, k=3)
        context_joined = "\n---\n".join(f"[{title}]\n{content}" for title, content in retrieved)

        answer_resp = await llm.ainvoke(ANSWER_PROMPT.format(context=context_joined, question=question))
        answer = answer_resp.content

        faithfulness = await _judge(llm, "faithfulness", context=context_joined, answer=answer)
        answer_relevancy = await _judge(llm, "answer_relevancy", question=question, answer=answer)
        context_precision = await _judge(llm, "context_precision", question=question, context=context_joined)
        context_recall = await _judge(
            llm, "context_recall", ground_truth=case["ground_truth"], context=context_joined
        )

        results.append(
            {
                "question": question,
                "num_contexts_retrieved": len(retrieved),
                "answer": answer,
                "faithfulness": faithfulness,
                "answer_relevancy": answer_relevancy,
                "context_precision": context_precision,
                "context_recall": context_recall,
            }
        )
        print(f"done: {question[:50]}...")

    return results


def main():
    results = asyncio.run(run())

    print("\n=== RAG Quality Eval Results (per question) ===")
    for r in results:
        print(
            f"- {r['question'][:60]}\n"
            f"    faithfulness={r['faithfulness']:.2f}  answer_relevancy={r['answer_relevancy']:.2f}  "
            f"context_precision={r['context_precision']:.2f}  context_recall={r['context_recall']:.2f}"
        )

    n = len(results)
    avg = {
        metric: sum(r[metric] for r in results) / n
        for metric in ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
    }
    print("\n=== Averages ===")
    for metric, value in avg.items():
        status = "PASS" if value >= (0.6 if metric == "context_precision" or metric == "context_recall" else 0.7) else "FAIL"
        print(f"{metric}: {value:.3f} ({status})")

    out_path = Path(__file__).resolve().parent / "results" / "rag_quality_eval_raw.json"
    out_path.write_text(json.dumps({"results": results, "averages": avg}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nRaw results written to {out_path}")


if __name__ == "__main__":
    main()
