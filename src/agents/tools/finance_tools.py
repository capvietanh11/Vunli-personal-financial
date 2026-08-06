import ast
import operator

from langchain_core.tools import tool

from src.services.knowledge_base import search_knowledge_base

# Safe operator mapping for calculator
_SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


@tool
async def search_knowledge(query: str) -> str:
    """Tra cứu tài liệu kiến thức tài chính cá nhân thật (RAG) để trả lời các câu hỏi tư vấn
    chung về lập ngân sách, tiết kiệm, trả nợ (KHÔNG phải để tra dữ liệu giao dịch/ngân sách
    riêng của người dùng — dùng get_transactions/get_budget_status/get_goals cho việc đó).

    LUÔN gọi công cụ này trước khi đưa ra lời khuyên tài chính chung, thay vì tự bịa lời
    khuyên. Kết quả trả về ghi rõ [Nguồn: <tên tài liệu>] cho từng đoạn — khi trả lời, PHẢI
    trích dẫn tên tài liệu đó để người dùng có thể kiểm chứng, và nếu không tìm thấy tài liệu
    phù hợp thì nói rõ là không có tài liệu, không tự suy diễn.

    Args:
        query: Câu hỏi hoặc chủ đề cần tra cứu (ví dụ: "quỹ dự phòng khẩn cấp nên để bao nhiêu")
    """
    results = await search_knowledge_base(query, k=3)
    if not results:
        return "Không tìm thấy tài liệu nào phù hợp trong cơ sở kiến thức cho câu hỏi này."
    return "\n\n".join(f"[Nguồn: {title}]\n{content}" for title, content in results)


@tool
def calculate(expression: str) -> str:
    """Tính toán biểu thức toán học an toàn (không dùng eval).

    Hỗ trợ: +, -, *, /, //, %, ** và dấu ngoặc.

    Args:
        expression: Biểu thức cần tính (ví dụ: "2 + 3 * 4")

    Returns:
        Kết quả tính toán
    """
    try:
        tree = ast.parse(expression, mode="eval")
        result = _eval_node(tree.body)
        return str(result)
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError) as e:
        return f"Lỗi tính toán: {e}"


def _eval_node(node: ast.AST) -> float:
    """Recursively evaluate AST node using safe operators only."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError(f"Unsupported constant type: {type(node.value)}")
    elif isinstance(node, ast.UnaryOp):
        op_func = _SAFE_OPERATORS.get(type(node.op))
        if op_func is None:
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
        return op_func(_eval_node(node.operand))
    elif isinstance(node, ast.BinOp):
        op_func = _SAFE_OPERATORS.get(type(node.op))
        if op_func is None:
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
        return op_func(_eval_node(node.left), _eval_node(node.right))
    else:
        raise ValueError(f"Unsupported expression: {type(node).__name__}")
