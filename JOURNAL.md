# Weekly Journal — Team 212 (Tứ Quý, C401)

> Ghi lại mỗi tuần: học được gì, khó khăn gì, quyết định gì, kế hoạch tiếp.

---

## Week 1: 25/07/2026 - 31/07/2026

### Mục tiêu tuần này
- [x] Khởi tạo repo, thống nhất stack kỹ thuật (FastAPI + LangGraph backend, Next.js frontend)
- [x] Dựng khung README/boilerplate ban đầu theo template khoá học
- [ ] Bắt đầu phác thảo kiến trúc dữ liệu (chưa code, chỉ bàn hướng)

### Đã hoàn thành
- Tạo commit đầu tiên của repo (25/07)
- Cập nhật `Readme_boilerplate.md` theo đúng format khoá học yêu cầu (30/07)
- Thống nhất trong nhóm về đề tài: AI agent trợ lý tài chính cá nhân, nhắm tới sinh viên/người mới đi làm

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Tuần đầu chủ yếu là lên ý tưởng, bàn bạc offline — chưa có gì để đo bằng code | Chấp nhận đây là tuần "khởi động", ưu tiên thống nhất hướng đi rõ ràng trước khi viết dòng code đầu tiên có ý nghĩa | Có định hướng rõ cho Week 2: bắt đầu dựng khung backend/frontend thật |

### Bài học
- Dành thời gian thống nhất kiến trúc/đề tài trước khi code giúp Week 2 không phải sửa lại hướng đi giữa chừng
- Repo commit thưa không có nghĩa là không làm gì — nhưng cần bắt đầu ghi log (worklog/journal) sớm hơn để tránh thiếu dữ liệu nhìn lại như tuần này

### Kế hoạch tuần sau
- [ ] Dựng khung backend (FastAPI + async SQLAlchemy) và frontend (Next.js) chạy được cùng nhau
- [ ] Xây flow HITL (Human-in-the-loop) đầu tiên cho AI agent — không để AI tự ghi dữ liệu
- [ ] Có auth thật (không mock) + API đầu tiên cho giao dịch/ngân sách

---

## Week 2: 01/08/2026 - 07/08/2026

### Mục tiêu tuần này
- [x] Dựng xong khung backend + frontend, kết nối được với nhau
- [x] AI agent đầu tiên hoạt động được, có tool gọi thật
- [x] Áp dụng nguyên tắc HITL (Human-in-the-loop) ngay từ đầu — AI không tự ghi dữ liệu

### Đã hoàn thành
- Dựng khung frontend, tầng DB bất đồng bộ (async SQLAlchemy), các API endpoint đầu tiên và AI agent đầu tiên (04/08)
- Xây flow **HITL** cho việc AI đề xuất cập nhật ngân sách — agent chỉ tạo đề xuất chờ duyệt, không tự ghi thẳng vào DB (04/08)
- Thêm auth thật, import file CSV sao kê, hệ thống thông báo, API cho admin (06/08)
- Gắn tag **v0.1** — cột mốc bản dựng đầu tiên chạy được end-to-end (07/08)
- Gắn tag **v0.2** — thêm tính năng AI đề xuất mục tiêu tiết kiệm (07/08)

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Phải vừa dựng backend, frontend, DB, AI agent gần như cùng lúc — khối lượng lớn cho 1 tuần | Chia theo tầng rõ ràng (DB → API → agent → frontend), làm HITL ngay từ tool đầu tiên thay vì thêm sau | Có bản v0.1/v0.2 chạy được thật trong cùng 1 tuần, đúng nguyên tắc "AI luôn cần người duyệt" ngay từ nền móng |

### Bài học
- Xây HITL (đề xuất chờ duyệt) ngay từ tool AI đầu tiên dễ hơn nhiều so với thêm vào sau khi đã có nhiều tool khác — nên giữ pattern này nhất quán cho mọi tool ghi dữ liệu sau này
- Gắn tag version sớm (v0.1, v0.2) giúp có mốc rõ ràng để nhìn lại tiến độ, dù dự án còn rất sớm

### Kế hoạch tuần sau
- [ ] Hoàn thiện đăng nhập qua Google/số điện thoại (OTP)
- [ ] Thêm các tool AI đọc/ghi dữ liệu thật (không đoán số), có biểu đồ trực quan trong chat
- [ ] Bắt đầu RAG (tra cứu tài liệu tài chính thật) và nhận diện giao dịch định kỳ

---

## Week 3: 08/08/2026 - 14/08/2026

### Mục tiêu tuần này
- [x] Hoàn thiện đăng nhập Google/OTP số điện thoại
- [x] AI agent có tool đọc số liệu thật (không đoán), vẽ được biểu đồ trong chat
- [x] Có RAG (tra cứu tài liệu tài chính nội bộ) và mô phỏng "what-if" cho mục tiêu tiết kiệm

### Đã hoàn thành
- Đăng ký/đăng nhập qua Google + OTP số điện thoại (08-09/08)
- Tool AI ghi/dự báo số liệu, biểu đồ trong chat, sửa lỗi ngày tháng bị hardcode (10/08)
- Theo dõi mức sử dụng AI, RAG tra cứu web có trích dẫn, widget chat, ngân sách tổng (10/08)
- Gắn tag **v0.3**: RAG có trích dẫn, onboarding "Getting Started", đính kèm ảnh/CSV trong chat (OCR), nhập bằng giọng nói, cảnh báo mẫu chi tiêu bất thường, bộ lập lịch nền, mô phỏng what-if cho mục tiêu (11/08)
- Mô phỏng what-if mục tiêu tiết kiệm, phát hiện giao dịch định kỳ, trang quan sát cho admin (12/08)
- Chuyển model cho web research sang gpt-4o-mini để ổn định hơn (13/08)
- Ví điện tử mock kèm HITL cho chuyển khoản, liên kết mã giao dịch trong chat, thêm user demo (13/08)
- Cải thiện độ tin cậy web research, UX nguồn trích dẫn, thêm phân tích mẫu chi tiêu theo quy tắc (13/08)
- Bắt đầu triển khai Docker + PostgreSQL cho môi trường gần với production, thêm danh mục cá nhân (14/08)

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| AI agent lúc đầu bị hardcode ngày tháng — trả lời sai khi hỏi về "tháng này/hôm nay" | Tiêm ngày hệ thống thật vào mỗi lượt chat thay vì để model tự đoán từ dữ liệu huấn luyện | Agent luôn trả lời đúng theo thời gian thực, không còn lệch ngày |
| Nhiều nhánh (`v0`, `anh/google-phone-otp`) cùng phát triển song song, phải merge qua lại liên tục (08-14/08) | Merge thường xuyên thay vì để phân kỳ lâu, kiểm tra kỹ sau mỗi lần merge | Hạn chế được xung đột lớn dồn lại, dù đây là dấu hiệu cần quy trình nhánh rõ ràng hơn về sau |

### Bài học
- Không được để AI tự suy luận ngày tháng/thời gian — phải tiêm dữ liệu thật vào mỗi lượt gọi, đây là lỗi "hallucination" âm thầm rất dễ bỏ sót
- Phát triển song song nhiều nhánh mà không có quy trình merge rõ ràng sẽ tích luỹ rủi ro xung đột — cần cải thiện ở các tuần sau
- Gắn version tag (v0.3) sau mỗi cụm tính năng lớn giúp dễ theo dõi phạm vi từng đợt phát triển

### Kế hoạch tuần sau
- [ ] Đưa app lên môi trường gần production hơn (Docker/PostgreSQL) và bắt đầu tính đến bảo mật
- [ ] Tích hợp đồng bộ ngân hàng thật (SePay)
- [ ] Bắt đầu phần Machine Learning (phân loại danh mục giao dịch) trên nhánh riêng

---

## Week 4: 15/08/2026 - 21/08/2026

### Mục tiêu tuần này
- [x] Đồng bộ giao dịch ngân hàng thật (SePay) — tự động tạo/phân loại giao dịch khi có tiền vào/ra
- [x] Vá các lỗ hổng bảo mật phát hiện được (IDOR, cấu hình OTP debug không an toàn)
- [x] Triển khai bản deploy thật đầu tiên lên production (Railway)
- [ ] Cho phép mỗi người dùng tự liên kết tài khoản ngân hàng riêng (SePay Bank Hub) — bị chặn giữa chừng, xem phần Khó khăn

### Đã hoàn thành
- Model phân loại danh mục (ML) có thêm chỉ số diễn giải SHAP, dashboard beeswarm/waterfall (15/08, nhánh `tiendo/machine_learning`)
- Đồng bộ số dư + tự tạo/phân loại giao dịch khi có biến động tài khoản ngân hàng thật (15/08)
- **Vá bảo mật**: sửa lỗi IDOR (tham chiếu danh mục xuyên user), gỡ giá trị mặc định OTP-debug không an toàn (15/08)
- Sửa Dockerfile đọc đúng `$PORT` theo PaaS, tự chạy migration khi container khởi động (15/08)
- **SePay webhook lỗi 404 trên production**: do dashboard SePay trỏ nhầm URL ngrok cũ đã hết hạn — sửa trỏ đúng domain Railway (18/08)
- **Vá lỗi chiếm đoạt tài khoản (account-takeover)**: gỡ liên kết ngân hàng trước đó xoá cứng, cho phép người khác nhận nhầm tài khoản đó — sửa thành "ngắt kết nối mềm", chặn người khác nhận lại, webhook bỏ qua giao dịch của tài khoản đã ngắt (18/08)
- Xây **SePay Bank Hub** — tự liên kết ngân hàng theo từng người dùng thay vì chỉ admin thêm — verify được hết luồng ở SePay Sandbox (18/08)
- Xây trang landing page marketing thật cho `/` (trước đó chỉ tự chuyển hướng sang `/login`) (20/08)
- Che PII trước khi đưa vào LLM, tuân thủ PDPA (20/08)
- Merge 25 rồi 5 commit từ `origin/v0` vào nhánh tính năng, tự động sửa xong 2 lần "2 alembic head song song" phát sinh sau merge (19/08, 21/08)
- **Triển khai production thật lên Railway** — phát hiện container trước đó không tự chạy migration, sửa Dockerfile để tự `alembic upgrade head` trước khi khởi động app (21/08)
- Đổi thương hiệu FinMate → **Vunli**, đồng bộ lại các trang landing chưa được đổi tên (21/08)

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| SePay yêu cầu pháp nhân doanh nghiệp/mã số thuế để duyệt Bank Hub lên Production — nhóm là dự án sinh viên, không có | Đánh giá lại kiến trúc: chấp nhận chỉ ~2 tài khoản ngân hàng thật đồng bộ trực tiếp được, dùng **import CSV sao kê** làm phương án chính cho mọi người dùng thay vì tự liên kết | Không mất tính năng đồng bộ ngân hàng hoàn toàn — vẫn có 1 đường chính (CSV) hoạt động cho tất cả, phần Bank Hub giữ lại gắn nhãn "Demo" |
| Merge nhánh `v0` xong bị lỗi "2 alembic head song song" — mọi truy vấn đụng bảng `users` (kể cả đăng nhập) lỗi 500, hiện ra như "Failed to fetch" gây khó đoán | Chạy `alembic merge heads` tạo migration hợp nhất, xác nhận lại chỉ còn 1 head | Đăng nhập hoạt động lại, nhưng lặp lại y hệt lần 2 trong tuần (19/08 và 21/08) — cho thấy cần quy trình kiểm tra alembic head sau MỌI lần merge |
| Lấy nguyên file `bank_accounts.py` từ nhánh `v0` khi merge đã vô tình xoá mất bản vá bảo mật account-takeover làm hôm đó — git không báo conflict vì nằm ngoài vùng diff | Phát hiện nhờ 1 test hồi quy (`test_unlink_is_a_soft_release_not_a_hard_delete`) bị fail, viết lại file kết hợp cả UX mới của v0 lẫn bản vá bảo mật cũ | Bài học thật: merge "lấy nguyên file" rất nguy hiểm khi 2 nhánh cùng sửa 1 file cho 2 mục đích khác nhau — phải đọc kỹ diff, không chỉ tin git không báo conflict |

### Bài học
- "Không có conflict" khi merge không có nghĩa là an toàn — 1 bản vá bảo mật đã bị âm thầm ghi đè theo cách này, chỉ bắt được nhờ test hồi quy có sẵn
- Luôn kiểm tra `alembic heads` sau khi merge nhánh có migration — lỗi này lặp lại nhiều lần vì chưa thành thói quen check tự động
- Yêu cầu pháp lý/doanh nghiệp (như SePay đòi mã số thuế) là rủi ro thật cần đánh giá sớm trước khi đầu tư nhiều công sức xây 1 tính năng phụ thuộc vào bên thứ 3
- Container production phải tự chạy migration khi khởi động — không nên phụ thuộc vào việc nhớ chạy tay

### Kế hoạch tuần sau
- [ ] Tiếp tục polish UI/UX theo phản hồi thật, thiết lập quy trình "mock trước khi code" cho mọi thay đổi giao diện
- [ ] Vá thêm các lỗ hổng bảo mật qua audit chủ động (không chờ bị phát hiện)
- [ ] Xây tính năng lịch sử nhiều phiên chat, cải thiện độ chính xác định tuyến câu hỏi của AI agent

---

## Week 5: 22/08/2026 - 29/08/2026

### Mục tiêu tuần này
- [x] Chuẩn bị tài liệu Demo Day (pitch deck) với số liệu thật, đã kiểm chứng
- [x] Chủ động audit bảo mật + red-team agent thật trước khi bị đánh giá phát hiện
- [x] Thiết lập gói trả phí (Free/Plus/Pro) và cơ chế subscription (bản demo)
- [x] Hoàn thiện giao diện điện thoại (mobile) cho toàn bộ app

### Đã hoàn thành
- Thêm trang Giám sát admin (System & User Monitoring), sidebar responsive, tách 1 tool biểu đồ chung thành 5 tool chuyên biệt để AI chọn đúng loại biểu đồ hơn (22-23/08)
- Xây xong **lịch sử nhiều phiên chat** (`ChatSession`) lấy cảm hứng từ app Moni của Momo — nhóm theo Hôm nay/7 ngày qua/Cũ hơn, tự bắt và sửa 1 race-condition thật khi đổi phiên lúc AI đang trả lời dở (23/08)
- Xử lý dứt điểm lỗi định tuyến câu hỏi "chi tiêu nào lớn nhất" — qua 4 vòng thử (3 vòng đầu bị yêu cầu revert vì chưa đúng ý), vòng cuối dựng mockup trước rồi mới code, ra widget `top_expense_compare` mới (23/08)
- Thiết lập quy trình mới: **luôn mock UI trước, được duyệt rồi mới code** — áp dụng nhất quán từ đây về sau (nút quay lại landing, panel tạo danh mục nhanh, bảng giá, giao diện mobile...) (23/08 trở đi)
- Xây xong **pitch deck 10 trang thật** cho Demo Day, tự kiểm tra và sửa lại số liệu sai trước khi trình bày (số test, chi phí/lượt chat đo lại đúng model production, độ trễ đo thật từ 220 log thật) (24/08)
- **Red-team agent thật**: 8 kịch bản tấn công thật (jailbreak, lộ system prompt, tư vấn đầu tư, social engineering bỏ qua HITL, rò rỉ PII, prompt injection) qua endpoint `/chat` thật — cả 8 đều bị chặn đúng (24/08)
- Sửa lỗi HITL nghiêm trọng: duyệt/từ chối đề xuất luôn lỗi 500 trên Postgres do 1 trigger tự chặn nhầm chính hành động hợp lệ (24/08)
- Sửa lỗi ảo giác (hallucination) nghiêm trọng: hỏi tổng chi 6 tháng AI bịa số vì tool chỉ hỗ trợ 1 tháng — thêm tool `get_multi_month_summary` (24/08)
- Thống nhất toàn app về 1 font duy nhất (Be Vietnam Pro) hỗ trợ tiếng Việt, trước đó lẫn lộn 4 font khác nhau (24/08)
- Thêm hiệu ứng hover, sửa con trỏ chuột, nút "về đầu trang" trên toàn app; merge nhánh vào `main` sau xác nhận rõ ràng của Trưởng nhóm (25/08)
- Sửa CI chạy `self-hosted` do tổ chức GitHub chưa bật billing cho `ubuntu-latest` (25/08, và lặp lại/xác nhận lại 29/08)
- Đổi trang Mức sử dụng từ hiện số token thô sang chi phí thật ($), sửa hiển thị ảnh đính kèm trong chat (26/08)
- Audit + vá bảo mật toàn diện: chống prompt injection gián tiếp, xoá endpoint đăng ký chết bỏ qua xác minh email, vá timing-attack ở đăng nhập, thêm security header cơ bản (27/08)
- Audit đủ 6 nhóm lỗi vận hành agent production theo tiêu chí khoá học (transient/latency/outage/loop/tool-failure/rollback), xây circuit breaker 3 trạng thái + fallback sang DeepSeek khi OpenAI lỗi (27/08)
- Tối ưu token cố định mỗi lượt chat — giảm thật 88.8% cho lượt chào hỏi đơn giản (27/08)
- Xây lại hoàn chỉnh xử lý trạng thái giao dịch (hoàn tiền, trừ tiền 2 lần, chuyển khoản nội bộ) để không làm sai lệch biểu đồ/insight AI (28/08)
- Thêm logic kiểm tra tính khả thi khi tạo mục tiêu tiết kiệm + "số dư khả dụng" ở trang tổng quan (28/08)
- Xây trang **Bảng giá** (Free/Plus/Pro) và **giao diện điện thoại đầy đủ** cho toàn app (bottom tab bar, danh sách thẻ thay bảng, responsive 9 trang chính) (29/08)
- Xây cơ chế **subscription + giới hạn theo gói** (bản demo, gán tay qua admin — tính đúng hạn mức 300 tin/tháng dựa trên chi phí AI đo được thật, chưa nối cổng thanh toán thật) (29/08)

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Agent định tuyến sai câu hỏi so sánh chi tiêu ("chi tiêu nào lớn nhất tháng này so với tháng trước") — sửa 3 lần đều bị agent "lách" theo cách khác | Dừng lại, dựng mockup UI xin duyệt hướng trước khi code lần thứ 4, xây hẳn widget mới `top_expense_compare` thay vì vá thêm rule | Xử lý dứt điểm, verify thật qua Playwright — không còn tái diễn |
| Deploy production 2 lần bị lỗi do build nhầm Dockerfile (backend build vào service frontend) | Dùng cú pháp tường minh `railway up <path> --path-as-root --service X`, luôn kiểm tra `railway status` + `curl` ngay sau mỗi lần deploy | Phát hiện và sửa gần như ngay lập tức cả 2 lần, không để production lỗi kéo dài |
| Đổi CI sang GitHub-hosted runner (`ubuntu-latest`) để hết flaky, nhưng CI lỗi 100% ngay lập tức | Kiểm tra log lỗi thật: tổ chức GitHub chưa bật billing cho hosted runner ("spending limit needs to be increased") — không phải lỗi code — revert ngay về self-hosted | Khôi phục lại trạng thái hoạt động (dù vẫn còn flaky), xác định đúng hướng cần xử lý thật: bật billing GitHub hoặc debug máy self-hosted đang chạy |
| Vô tình xoá mất `WORKLOG.md` (72 dòng) khi resolve merge conflict | Khôi phục lại từ commit trước đó | Không mất dữ liệu — nhắc nhở cẩn thận hơn khi resolve conflict trên file log dùng chung |

### Bài học
- Nguyên tắc **"mock trước, code sau, verify thật cuối cùng"** — áp dụng từ giữa tuần trở đi giúp giảm hẳn số lần phải sửa đi sửa lại theo phản hồi, và tránh được sự cố demo trực tiếp trên môi trường thật của người khác
- Số liệu trình bày (pitch deck, README) cần tự kiểm tra lại bằng dữ liệu thật trước khi công bố — suýt trình bày sai cả số lượng test lẫn chi phí/lượt chat nếu không tự rà lại
- Live-verify (Playwright/curl thật) sau mỗi thay đổi liên tục bắt được lỗi mà unit test không thấy — ví dụ container cũ chưa build lại, đường dẫn proxy sai, migration thiếu
- Đổi cấu hình hạ tầng dùng chung (CI, deploy) cần kiểm tra kỹ ràng buộc bên ngoài (billing, quyền tổ chức) trước khi đổi, không chỉ dựa vào "cách làm chuẩn thường thấy"

### Kế hoạch tuần sau
- [ ] Giải quyết dứt điểm CI: bật billing GitHub cho tổ chức, hoặc debug trực tiếp máy đang chạy self-hosted runner
- [ ] Cân nhắc nối cổng thanh toán thật (VNPay sandbox) cho subscription nếu còn thời gian, hoặc giữ nguyên bản demo cho Demo Day
- [ ] Hoàn thiện Video Demo còn thiếu trong checklist deliverables
- [ ] Tiếp tục polish theo phản hồi thật trước Demo Day, ưu tiên các gap đã tự phát hiện nhưng chưa sửa (ví dụ nhãn "Còn lại" gây hiểu nhầm ở trang Ngân sách khi đã vượt hạn mức)
