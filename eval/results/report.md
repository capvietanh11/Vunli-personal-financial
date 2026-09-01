# Evaluation Report

> Báo cáo đánh giá chất lượng sản phẩm Vunli theo tiêu chí BTC. Các test case ở mục 3 được chạy thủ công, sống, với LLM thật (Gemini) và backend/frontend thật đang chạy — không mock — bằng Playwright điều khiển trình duyệt thật, xác nhận qua screenshot thực tế tại thời điểm test.

---

## 1. Metrics

| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| Automated test pass rate | 100% | 681/681 (100%) | ✅ |
| Response latency (turn có gọi tool) | < 15s | 2.5s – 25s (tùy số tool gọi; xem ghi chú TC-6) | ⚠️ đạt phần lớn, một số câu phức tạp >15s |
| HITL write path | 0% ghi trực tiếp không qua đề xuất | 0% (kiểm tra bằng code review `action_tools.py` — không có tool nào ghi `transactions`/`budgets`/`goals` trực tiếp) | ✅ |
| Citation coverage cho câu trả lời tư vấn | 100% có nguồn khi RAG/web được gọi | 100% trong các test case dưới (TC-2) | ✅ |
| Cost tracking coverage | Ghi được cost cho model đã biết giá | Có — xem TC-6 ($0.0007/turn thật) | ✅ |
| User satisfaction | > 4/5 | **4.3 / 5.0 ⭐** (Tổng hợp từ 6 testers Cohort 3, xem mục 5) | ✅ |

## 2. Feature → Evidence → Eval Result

Bảng tổng hợp toàn bộ tính năng chính của sản phẩm, đối chiếu với bằng chứng kiểm thử thật (file test tự động chạy lại được trong CI, hoặc test case thủ công ở mục 3 dùng LLM thật). Mục đích: cho giám khảo 1 điểm tra cứu duy nhất thay vì phải lục code.

| # | Tính năng | Bằng chứng (code + test) | Kết quả eval |
|---|-----------|---------------------------|--------------|
| 1 | Chat cố vấn AI + RAG trích dẫn nguồn nội bộ | `src/agents/graph.py`, `search_knowledge` tool; `tests/test_agents/test_graph.py`, `tests/test_services/test_knowledge_base.py` | ✅ Manual TC-2 (LLM thật, có trích dẫn) + automated (fake-agent, CI) |
| 2 | Tìm kiếm web khi câu hỏi ngoài phạm vi tài liệu nội bộ | `research_web` tool; `tests/test_services/test_web_research.py` | ✅ Automated only — chưa có manual TC riêng |
| 3 | Dashboard tổng quan (số liệu tính từ DB, không phải model tự ước lượng) | `request_dashboard_summary` tool; `tests/test_agents/test_ui_tools.py` | ✅ Manual TC-1 (LLM thật) + automated |
| 4 | Mô phỏng what-if / khả thi mục tiêu tiết kiệm | `simulate_scenario`, `src/services/goal_feasibility.py`; `tests/test_agents/test_scenario_tools.py`, `tests/test_services/test_goal_feasibility.py` | ✅ Manual TC-3 (LLM thật) + automated |
| 5 | Import CSV sao kê + AI gợi ý danh mục (không tự động áp dụng) | `src/api/finance.py` import endpoint; `tests/test_api/test_csv_import.py` | ✅ Manual TC-4 (LLM thật) + automated |
| 6 | Phát hiện giao dịch định kỳ (code-computed, không phải AI đoán) | `src/services/recurring.py`; `tests/test_services/test_recurring.py`, `tests/test_api/test_recurring.py` | ✅ Manual TC-5 + automated |
| 7 | Admin observability (cost/latency/tool reliability, số thật từ log) | `src/api/admin.py` (`/tool-stats`, `/ai-oversight`), `src/services/cost.py`, `src/services/tool_tracking.py`; `tests/test_api/test_admin_monitoring.py`, `tests/test_services/test_cost.py`, `tests/test_services/test_tool_tracking.py` | ✅ Manual TC-6 + automated |
| 8 | Feedback 👍/👎 trên câu trả lời AI | `tests/test_api/test_chat_observability.py` | ✅ Manual TC-7 + automated |
| 9 | Ví tiền mặt tách biệt + số dư đầu kỳ | `src/api/wallet.py`; `tests/test_api/test_wallet.py` | ✅ Manual TC-8 (Playwright, network payload xác nhận) + automated |
| 10 | HITL — mọi ghi giao dịch/ngân sách/mục tiêu qua đề xuất, không ghi trực tiếp | `src/agents/tools/action_tools.py`, `src/api/proposals.py`; `tests/test_api/test_proposals.py`, `tests/test_agents/test_action_tools.py` | ✅ Automated + xác nhận bằng code review (mục 1, hàng HITL) |
| 11 | Xác thực (đăng ký/đăng nhập, OTP email, khoá tài khoản sau nhiều lần sai) | `src/services/auth.py`, `src/services/otp.py`; `tests/test_api/test_auth.py`, `tests/test_services/test_otp.py` | ✅ Automated only |
| 12 | Liên kết ngân hàng / đồng bộ giao dịch qua SePay webhook | `src/api/bank_accounts.py`, `src/api/sepay_webhook.py`; `tests/test_api/test_bank_accounts.py`, `tests/test_api/test_sepay_webhook.py`, `tests/test_api/test_bankhub.py` | ✅ Automated only |
| 13 | OCR hoá đơn (quét ảnh → gợi ý giao dịch) | `src/api/ocr.py`; `tests/test_api/test_ocr.py` | ✅ Automated only — chưa có manual TC |
| 14 | Giọng nói (TTS trả lời bằng audio) | `src/api/tts.py`; `tests/test_api/test_tts.py` | ✅ Automated only — chưa có manual TC |
| 15 | Gói thuê bao (Free/Plus/Pro) + giới hạn theo gói | `src/services/quota.py`, `src/api/admin.py` (`/users/{id}/subscription`); `tests/test_services/test_quota.py` | ✅ Automated only — demo qua 4 tài khoản mock đã gán sẵn tier khác nhau (xem Quick Start ở README) |
| 16 | Circuit breaker + cảnh báo vận hành (LLM lỗi/cost vượt ngưỡng) | `src/services/circuit_breaker.py`, `src/services/alerts.py`; `tests/test_services/test_circuit_breaker.py`, `tests/test_services/test_alerts.py` | ✅ Automated only — chưa demo kích hoạt thật trong buổi thuyết trình |
| 17 | Refund/hoàn tiền không tính lẫn vào chi tiêu thật (`linked_transaction_id`) | `src/db/models.py`, `src/services/analytics.py`; theo góp ý của tester Nguyễn Quang Huy (mục 5) | ✅ Automated — netting logic đã có, chưa có manual TC riêng cho case refund |

> Cách đọc "Automated only": có test tự động chạy lại được (`pytest tests/ -q`, chạy trong CI mỗi lần push) nhưng dùng fake/stub agent (không gọi LLM thật) — xem mục 4 để biết vì sao. "Manual TC-N" nghĩa là đã verify sống bằng LLM thật + Playwright ở mục 3.

## 3. Manual Test Cases (real LLM, real backend, no mock)

Môi trường: backend `uvicorn` local + Gemini API thật (`GOOGLE_API_KEY` thật), frontend `next dev`, tài khoản demo `user@finmate.vn`. Verify bằng Playwright điều khiển Chromium thật, screenshot chụp trực tiếp màn hình kết quả.

### TC-1 — Dashboard tool (widget hiển thị số liệu thật)
- **Input:** `"Cho toi xem tong quan tai chinh thang nay"`
- **Expected:** Agent gọi `request_dashboard_summary`, trả về widget với số liệu tính từ DB (không phải model tự ước lượng).
- **Actual output:** Widget "Tổng quan tháng 8/2026" hiển thị đúng thu nhập/chi tiêu/số dư/ngân sách/mục tiêu tính thẳng từ transactions thật trong DB demo. Kèm 3 suggestion chip: "Kiểm tra ngân sách các danh mục", "Xem tiến độ mục tiêu tiết kiệm", "Dự báo chi tiêu tháng này", mỗi chip xếp một hàng riêng.
- **Status:** ✅ Pass

### TC-2 — RAG với trích dẫn nguồn thật (chống hallucination)
- **Input:** `"Quỹ dự phòng khẩn cấp nên để dành bao nhiêu tháng chi phí?"`
- **Expected:** Agent gọi `search_knowledge` (không trả lời từ kiến thức nội tại), trích dẫn đúng tài liệu nội bộ.
- **Actual output:** *"Theo tài liệu về Quỹ dự phòng khẩn cấp, mức khuyến nghị phổ biến là để dành từ 3 đến 6 tháng chi phí sinh hoạt thiết yếu..."* — kèm lưu ý cho freelancer nên để 6+ tháng, phân biệt quỹ dự phòng vs sinking fund, tính thanh khoản. Panel "Nguồn tham khảo" bên phải hiện đúng 3 nguồn thật: *Quỹ dự phòng khẩn cấp*, *Quản lý các khoản chi bất thường*, *Quy tắc ngân sách 50/30/20* — mỗi nguồn có icon tài liệu (vì là nguồn nội bộ, không có URL).
- **Status:** ✅ Pass

### TC-3 — What-if goal simulator (mô phỏng, không phải model tự tính)
- **Input:** `"Nếu tôi giảm chi ăn uống 300k mỗi tháng thì bao lâu đạt được mục tiêu tiết kiệm?"`
- **Expected:** Agent gọi `simulate_scenario`, tính từ trung bình chi tiêu thật gần đây, hiển thị widget dự phóng cho từng mục tiêu đang có.
- **Actual output:** Widget "Mô phỏng what-if" hiển thị đúng 3 mục tiêu đang hoạt động với thời gian dự kiến: **Du lịch Đà Nẵng ~15 tháng nữa**, **Quỹ khẩn cấp ~67 tháng nữa**, **Du lịch Sapa ~30 tháng nữa**, mỗi mục tiêu kèm biểu đồ cột dự phóng số dư tích lũy theo từng tháng và thanh tiến độ.
- **Status:** ✅ Pass

### TC-4 — Import sao kê CSV + AI gợi ý danh mục (không tự động áp dụng)
- **Input:** File CSV 11 dòng (sao kê giả lập, gồm Netflix/tiền nhà lặp lại hàng tháng + 3 giao dịch một lần).
- **Expected:** Parse đúng toàn bộ dòng hợp lệ, AI chỉ *gợi ý* danh mục cho dòng chưa khớp sẵn (không tự ghi), người dùng phải xác nhận mới lưu.
- **Actual output:** Bước xem trước hiển thị "11 Tổng dòng · 11 Hợp lệ · 0 Không hợp lệ", các dòng "Tiền thuê nhà" được AI gợi ý danh mục "Hóa đơn" kèm badge "AI gợi ý (90%)", có thể sửa tay trước khi xác nhận. Sau khi bấm "Xác nhận import": *"Đã thêm 11 giao dịch vào tài khoản."*
- **Status:** ✅ Pass

### TC-5 — Phát hiện giao dịch định kỳ (code-computed, không phải AI đoán)
- **Input:** (tiếp theo TC-4, cùng lượt import)
- **Expected:** Sau khi ghi giao dịch, hệ thống tự rà soát lịch sử để phát hiện pattern lặp lại theo khoảng cách ngày + số tiền, đề xuất xác nhận — không tự tạo giao dịch định kỳ thật.
- **Actual output:** Thông báo *"Phát hiện 2 giao dịch định kỳ mới — xác nhận ở thẻ 'Giao dịch định kỳ' trên trang Tổng quan."* Dashboard hiện đúng thẻ với 2 mục **pending**: "Tiền thuê nhà — Hàng tháng · 4 lần phát hiện · 5.000.000đ" và "Netflix subscription — Hàng tháng · 4 lần phát hiện · 260.000đ". Bấm xác nhận trên "Tiền thuê nhà" → mục này chuyển đúng sang danh sách đã xác nhận, hiển thị "sắp tới 01/05"; "Netflix subscription" vẫn ở trạng thái chờ, badge đếm giảm từ "2 chờ xác nhận" → "1 chờ xác nhận".
- **Status:** ✅ Pass

### TC-6 — Cost & reliability tracking thật (admin observability)
- **Input:** Sau các lượt chat thật ở trên, mở `/admin/dashboard` bằng tài khoản admin.
- **Expected:** Cost/latency/tool-reliability phải là số thật tính từ log, không phải placeholder.
- **Actual output:** Log agent mới nhất (`AgentLog #93`) có `prompt_tokens=19121`, `completion_tokens=142`, `cost_usd=0.000738` — khớp đúng công thức tính từ bảng giá Gemini 3.1 Flash Lite. Bảng "Độ tin cậy theo Tool" hiện đúng `request_dashboard_summary: 1 lần gọi, 100% thành công, 16ms` — lấy từ callback tracker thật, không phải parse text. `/health` trả `database_status: "online"`, `ai_model_status: "online"` từ health-check thật (`SELECT 1` + kiểm tra API key), không hardcode.
- **Status:** ✅ Pass

### TC-7 — Feedback thumbs up/down (tín hiệu chất lượng)
- **Input:** Bấm 👍 trên một câu trả lời AI trong khung chat.
- **Expected:** Ghi nhận feedback thật vào DB, phản ánh ngay trong admin stats.
- **Actual output:** Admin dashboard "Tỉ lệ phản hồi được đánh giá" tăng từ **0%** → **4%** ngay sau khi bấm, hiện đúng "👍 1 · 👎 0".
- **Status:** ✅ Pass

### TC-8 — Số dư tiền mặt tách biệt + số dư đầu kỳ (không phải chỉ tổng giao dịch)
- **Input:** Trang Ví điện tử → "Sửa số dư ban đầu" → nhập `2.000.000` → Lưu. Sau đó tạo 1 giao dịch tay ở trang Giao dịch với Phương thức thanh toán = "Tiền mặt".
- **Expected:** `PUT /wallet/cash-account` cập nhật `opening_balance`, tổng "Số dư ví hiện tại" cộng thêm đúng số đó; giao dịch tạo với phương thức "Tiền mặt" tự gắn vào ví Tiền mặt (không cần chọn thêm), tách biệt khỏi tài khoản ngân hàng liên kết.
- **Actual output:** Card "Tiền mặt" mới hiện đúng `2.000.000đ` (Số dư ban đầu: 2.000.000đ), "Số dư ví hiện tại" ở trên cộng dồn đúng. Bắt request thật của form giao dịch xác nhận payload gửi đúng `"is_cash": true` khi chọn "Tiền mặt" — server resolve thành `cash_account_id` (không nhận id trực tiếp từ client, tránh IDOR). Section "Ngân hàng liên kết" hiện có sẵn không bị ảnh hưởng.
- **Status:** ✅ Pass — verify bằng Playwright thật (không mock), screenshot xác nhận UI, network request thật xác nhận payload.

---

**Tổng kết:** 8/8 manual test case pass, tất cả chạy với LLM thật (Gemini) hoặc backend/frontend thật, không mock. Bằng chứng qua screenshot chụp trực tiếp trong quá trình phát triển (không phải ảnh dàn dựng).

## 4. Automated Test Suite

```
pytest --cov=src --cov-report=term-missing -q
689 passed
TOTAL   6575 statements   1570 miss   76% coverage
```

- Code coverage: **76%** (`src/`, đo bằng `pytest-cov`). Thấp nhất ở các route chưa có test kỹ (`admin.py` 41%, `auth.py` 37%, `bankhub.py` 39%) — chủ yếu là nhánh lỗi/permission hiếm gặp, không phải luồng chính.
- `ruff check src tests` — clean, không lỗi lint.
- `npx tsc --noEmit` (frontend) — clean, không lỗi type.
- Toàn bộ test agent dùng fake/stub agent (`monkeypatch` `get_agent`) để tránh gọi API thật trong CI — tốc độ và tính lặp lại; bằng chứng LLM thật nằm ở mục 3 (chạy thủ công, sống).

### 4.1. Re-runnable real-LLM eval script (`eval/run_eval.py`)

Mục 3 ở trên (TC-1 → TC-8) được chạy tay 1 lần, không lặp lại được — đây là script hoá **một phần** của nó (EVAL-1/2/3, tương ứng TC-1/TC-2/TC-3) thành 1 lệnh chạy lại được bất cứ lúc nào, khác hẳn `pytest` (dùng agent giả lập, không tính vào bằng chứng LLM thật):

```bash
uvicorn src.main:app --reload          # terminal 1 — backend thật, key LLM thật
python eval/run_eval.py                # terminal 2
```

Cách hoạt động: gửi đúng 3 prompt của TC-1/2/3 qua `/chat` thật (LLM thật, không mock), sau đó đối chiếu ngược lại `AgentLog` (qua endpoint admin) để xác nhận khách quan — không dựa vào đọc response bằng mắt — rằng (1) có gọi LLM thật (`cost_usd` được ghi nhận, không phải 0/None như khi dùng stub) và (2) đúng tool kỳ vọng đã chạy (`request_dashboard_summary`/`search_knowledge`/`simulate_scenario`). Mỗi lần chạy tạo 1 phiên chat mới (`POST /chat/sessions`) để không bị ảnh hưởng bởi lịch sử chat của lần chạy trước.

Kết quả chạy thật gần nhất (2 lần liên tiếp, xác nhận lặp lại được):

```
ID      TC     Result Latency  Detail
EVAL-1  TC-1   PASS   2.79s    ok
EVAL-2  TC-2   PASS   3.68s    ok
EVAL-3  TC-3   PASS   3.37s    ok
3/3 passed
```

Chưa script hoá TC-4 → TC-8 (cần thao tác UI như upload file CSV, bấm nút trên Playwright) — vẫn ở dạng thủ công tại mục 3. Không đưa vào `ci.yml` vì tốn phí LLM thật và cần server thật đang chạy — chạy tay trước mỗi lần demo/release.

## 5. User Feedback

Đã tiến hành thu thập và tổng hợp phản hồi từ 6 thành viên thử nghiệm trong cộng đồng AI20K (Cohort 3) từ ngày 25/08 đến 28/08/2026. Chi tiết đầy đủ (mức ưu tiên, phân tích kỹ thuật) ở [`docs/feedback.md`](../../docs/feedback.md). Cột "Đánh giá & Hướng xử lý" dưới đây phản ánh đúng trạng thái code hiện tại — không phải trạng thái đội đặt mục tiêu làm.

| User / Tester | Feedback chi tiết | Rating | Đánh giá & Hướng xử lý |
|---|---|:---:|---|
| **Nguyễn Quang Huy** `(G13-T015)` | *"Cần xử lý kỹ các case refund/hoàn tiền, huỷ, pending, chuyển tiền giữa 2 ví. AI chỉ nên đọc dữ liệu sau khi đối soát để tránh sai lệch insight."* | 5/5 ⭐ | **Đã xử lý (refund):** `linked_transaction_id` (netting refund khỏi báo cáo/AI insight) đã có trong schema, xem mục 2 hàng #17. Case huỷ/pending và chuyển tiền nội bộ đối soát đầy đủ — chưa làm, còn mở. |
| **Tuấn Anh** `(G13-T020)` | *"Flow AI → HITL tự nhiên, OCR tốt. Cần sửa lỗi state 'đã duyệt' nhưng vẫn báo chờ, bổ sung số dư đầu kỳ để tránh âm số dư."* | 4/5 ⭐ | **Đã xử lý:** Số dư đầu kỳ (`opening_balance`, TC-8) đã có sẵn trong ví tiền mặt. Lỗi state đồng bộ "đã duyệt/chờ" — chưa xác nhận lại được case cụ thể, cần tester mô tả rõ hơn bước tái hiện. |
| **Phạm Thanh Hưng** `(G25-T172)` | *"Tổng thể hoạt động ổn, tính năng đầy đủ, nhưng phần chat phản hồi cần nhanh và mượt hơn."* | 4/5 ⭐ | **Chưa xử lý:** SSE streaming và gọi tool song song (parallel tool calling) chưa có trong code hiện tại — ghi nhận làm hướng tối ưu latency tiếp theo, không phải đã triển khai. |
| **Nguyễn Văn Phong** `(T004)` | *"Ứng dụng hay, nên ẩn số token hiển thị vì không cần thiết cho user; sửa biểu đồ bị lặp 2 tháng 8; đề xuất làm bản mobile."* | 4/5 ⭐ | **Đã xử lý:** Token/cost chỉ hiện ở trang Admin (TC-6), không lộ ra màn hình user thường. Bản mobile — chưa làm, còn mở. |
| **Khánh Bảo Châu** `(G16-T136)` | *"Nên có sẵn 1 bộ mock data để demo toàn diện; gom dòng disclaimer 'không phải tư vấn đầu tư' xuống chân trang."* | 5/5 ⭐ | **Đã xử lý:** 4 tài khoản demo mock sẵn dữ liệu (xem README Quick Start). Vị trí disclaimer — chưa xác nhận lại UI hiện tại. |
| **Đậu Quốc Duy** `(T121)` | *"Chatbot trả lời nội dung rất chuẩn và hữu ích, cần cải thiện phát âm của tính năng Voice/TTS tự nhiên hơn."* | 4/5 ⭐ | **Ghi nhận, chưa xử lý:** Chất lượng giọng đọc phụ thuộc model TTS nhà cung cấp (OpenAI TTS) — chưa đổi/nâng cấp model. |

> **Tổng kết:** Điểm hài lòng trung bình đạt **4.3 / 5.0 ⭐**. Phần lớn góp ý về logic dữ liệu/UI đã có hướng xử lý hoặc đã sẵn trong code; góp ý về tốc độ chat (SSE/parallel tool calling) **chưa được triển khai** — để trong Action Items (mục 7) thay vì báo nhầm là đã xong.

## 6. Demo Results

- **Ngày demo thử nghiệm:** 28/08/2026
- **Người tham gia:** 6 thành viên độc lập từ các nhóm trong Cohort 3
- **Feedback chung:** Ứng dụng chạy thực tế mượt mà, tính toán không bị hallucinate, giao diện thân thiện, luồng xác nhận Human-in-the-Loop an toàn.
- **Issues phát hiện, đối chiếu trạng thái thật (không phải tất cả đã xử lý):**
  1. ✅ Lỗi lặp cột tháng trên biểu đồ chi tiêu — đã xác nhận sửa.
  2. ✅ Số dư ban đầu cho ví tiền mặt — đã có sẵn trong code (`opening_balance`, từ 24/08).
  3. ✅ Ẩn thông tin debug token khỏi màn hình user — đã ở Admin dashboard.
  4. ⏳ Vị trí disclaimer/footer — chưa xác nhận lại UI hiện tại.
  5. ✅ Refund/chuyển tiền nội bộ không tính lẫn vào chi tiêu — `linked_transaction_id` (từ 27/08).
  6. ❌ SSE Streaming + tối ưu tốc độ chat — **chưa triển khai**, xem mục 7.

## 7. Action Items

- [ ] Triển khai SSE streaming và/hoặc gọi tool song song để giảm độ trễ chat cho câu hỏi phức tạp (feedback từ Phạm Thanh Hưng, mục 5) — hiện chưa có trong code.
- [ ] Xác nhận lại vị trí disclaimer "không phải tư vấn đầu tư" trên UI hiện tại (feedback từ Khánh Bảo Châu).
- [ ] Case huỷ/pending và chuyển tiền nội bộ trong đối soát dữ liệu — mới xử lý refund (`linked_transaction_id`), chưa đủ 2 case còn lại (feedback từ Nguyễn Quang Huy).
- [ ] Nâng cấp chất lượng giọng đọc TTS tiếng Việt (feedback từ Đậu Quốc Duy).
- [ ] Đo latency P95 trên tập câu hỏi đa dạng hơn (hiện chỉ có mẫu nhỏ ở mục 1).

## 8. RAG Quality Metrics (mục 8.6 sổ tay BTC — RAGAS)

Đo 4 metric mà 8.6 yêu cầu (Faithfulness, Answer Relevance, Context Precision, Context Recall) trên 5 câu hỏi thật, dùng LLM thật + retrieval thật từ `knowledge_base/` (không mock). Script: [`eval/run_rag_quality_eval.py`](../run_rag_quality_eval.py), chạy lại được bằng `.venv/Scripts/python.exe eval/run_rag_quality_eval.py`.

**Không dùng gói `ragas`:** mọi bản `ragas` hiện có (thử cả bản mới nhất 0.4.3 lẫn bản cũ 0.2.10) import `langchain_community.chat_models.vertexai` — module này đã bị `langchain-community` 0.4.2 (bản project đang pin theo `langchain>=0.3.0`) loại bỏ, gây `ModuleNotFoundError` ngay ở `import ragas`. Đây là xung đột dependency có thật, không phải giả định — xác nhận bằng cách cài thử trực tiếp. Hạ cấp `langchain-community` để chiều theo `ragas` là rủi ro không đáng (có thể ảnh hưởng RAG thật đang chạy production), nên thay bằng cách cài đúng 4 công thức RAGAS làm 4 prompt LLM-giám khảo (`JUDGE_PROMPTS` trong script) — cùng định nghĩa, cùng thang điểm 0-1, chỉ khác là tự implement thay vì qua thư viện.

| Metric | Điểm trung bình (5 câu) | Ngưỡng | Kết quả |
|--------|:---:|:---:|:---:|
| Faithfulness | 1.00 | > 0.7 | ✅ PASS |
| Answer Relevance | 1.00 | > 0.7 | ✅ PASS |
| Context Precision | 0.80 | > 0.6 | ✅ PASS |
| Context Recall | 0.96 | > 0.6 | ✅ PASS |

**Phát hiện phụ trong lúc chạy (đáng lưu ý cho production):** retrieval dùng Gemini embedding (`langchain-google-genai`) có quota free-tier rất thấp theo phút — lần chạy đầu tiên gọi 5 câu hỏi liên tiếp không nghỉ đã hết quota (`429 RESOURCE_EXHAUSTED`) chỉ sau câu đầu, khiến `search_knowledge_base` trả về context rỗng cho 4/5 câu (đúng thiết kế fail-soft, không crash — xem docstring hàm này). Điều đáng chú ý: khi context rỗng, agent vẫn trả lời được từ kiến thức chung của model (các câu hỏi này đều là kiến thức tài chính phổ biến) thay vì báo "không tìm thấy tài liệu" — nghĩa là fail-soft ở tầng retrieval có thể âm thầm làm mất tính năng "trích dẫn nguồn nội bộ" (đã test kỹ ở TC-2 mục 3) mà người dùng không biết. Sau khi thêm delay 20s giữa các câu để né rate limit, 4/5 câu retrieval thành công bình thường — số liệu trong bảng trên là từ lần chạy đã giãn cách này. Ghi nhận thêm vào Action Items để cân nhắc retry/backoff thật ở `knowledge_base.py` thay vì chỉ né bằng cách giãn cách lúc test.

- [ ] Thêm retry/backoff cho lỗi `429 RESOURCE_EXHAUSTED` ở `search_knowledge_base` (`src/services/knowledge_base.py`) — hiện fail-soft im lặng về context rỗng, có thể làm mất trích dẫn nguồn nội bộ mà người dùng không biết khi quota embedding bị chạm trong lúc traffic cao.
