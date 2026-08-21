# Worklog — Team [Tên Team]

> Ghi lại tất cả công việc đã làm theo ngày. Ai làm gì, kết quả gì.

---

## 2026-08-21

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Anh | Merge `origin/v0` (25 commit mới kể từ lần merge 2026-08-18) vào `anh/google-phone-otp` | ✅ Done | Commit `23df577` — 50 file, +1366/-131 dòng thực sự thay đổi (diff `d7ad47a..23df577`, không tính các commit merge/no-op trong 25 commit). Auto-merge sạch, không conflict thật (chỉ vướng `git commit` báo "Empty commit message" do editor mặc định không nhận input — chạy lại `git commit -m "..."` là xong). Nội dung mới đáng chú ý: **(1) Bảo mật** — vá IDOR ở cross-user category reference + bỏ default debug OTP không an toàn. **(2) Ngân hàng** — tự động đồng bộ số dư tài khoản, tự cập nhật giao dịch + phân loại danh mục khi user chuyển/nhận tiền qua ngân hàng đã liên kết (`bank_sync.py`); merchant detection ăn theo AI categorization có sẵn (`categorization.py` +74, migration `add_merchant_to_transactions`). **(3) Admin** — trang AI Oversight (RAG observability) nâng cấp lớn (+162 dòng), trang Ops (+99), bảng System Settings + Alert History mới (migration `db78e4703c55`). **(4) AI Agent** — cải thiện độ tin cậy web research + UX nguồn trích dẫn, chuyển sang model `gpt-4o-mini` cho web research. **(5) Giao dịch định kỳ** — cải tiến logic phát hiện recurring. **(6) Email service** — service + test mới hoàn toàn (`email.py`, +111 dòng test). **(7) Giao diện** — sửa tràn trang login, cập nhật trang Import CSV/Báo cáo/Giao dịch, **có logo.png thật lần đầu** (`frontend/public/logo.png`, trước đây chưa hề có file logo trong repo). **(8) Hạ tầng** — loại `src/ml` khỏi ruff lint (notebook, không phải backend code) | - |
| Anh | Verify sau merge: `tsc --noEmit` + `pytest` | ✅ Done | Frontend `tsc --noEmit` sạch. Backend `pytest` **402/402 pass** (lưu ý: lần đầu chạy nhầm Python hệ thống thay vì `.venv/Scripts/python.exe` → báo lỗi thiếu `pytest_asyncio`, chạy lại đúng venv thì pass) | - |
| Anh | Phát hiện lại lỗi **2 alembic head song song** sau merge (đúng pattern đã gặp 2026-08-19) | ✅ Done | `pytest` pass hết nhưng không bắt được lỗi này vì test không đi qua alembic. 2 head: `0142d29e7563` (migration merge Bank Hub+v0 lần trước) và `7ed75e35205d` "add merchant to transactions" (từ nhánh mình, song song với migration mới của `v0`). Đã chạy `alembic merge heads` → migration mới `dc12ce915fc8`, rồi `alembic upgrade head` — áp thành công lên DB dev local, còn đúng 1 head. Migration file chưa commit | - |
| Anh | Merge tiếp 5 commit mới của `origin/v0` (đổi tên hiển thị FinMate→Vunli, bỏ browsable list SePay đổi sang tra cứu theo số tài khoản) vào `anh/google-phone-otp` | ✅ Done | Commit `b4d9aab`. Đồng bộ tên "Vunli" vào toàn bộ landing page (copy cứng trong `frontend/components/landing/*`, `Logo.tsx` — v0 không đụng tới các file này nên phải tự sync tay). 2 conflict thật: `frontend/app/user/wallet/page.tsx` và `src/api/bank_accounts.py` — cả 2 đều lấy theo `origin/v0` vì khớp đúng quyết định bỏ Bank Hub tự liên kết (2026-08-20) | - |
| Anh | **Phát hiện + tự sửa lỗi nghiêm trọng do chính mình gây ra**: lấy nguyên `origin/v0`'s `bank_accounts.py` làm mất fix bảo mật account-takeover (`115f019`, 2026-08-18) | ✅ Done | `origin/v0` rẽ nhánh trước khi có fix soft-release, nên file của họ **unlink là hard-delete thật** (không phải soft-release) và **không có luồng reconnect** — nhưng git không báo conflict ở 2 hàm này (`link_bank_account`, `unlink_bank_account`) vì nằm ngoài vùng conflict do lịch sử phân kỳ, nên lệnh `git show origin/v0:file > file` (lấy nguyên cả file) đã âm thầm xoá mất fix bảo mật. Phát hiện qua `pytest` báo `test_unlink_is_a_soft_release_not_a_hard_delete` fail (row biến mất khỏi DB thay vì chuyển `disconnected`). Đã viết lại `bank_accounts.py` kết hợp đúng cả 2: giữ UX tra cứu theo số tài khoản mới của `v0`, khôi phục soft-release + reconnect + list chỉ hiện tài khoản `connected` của mình. Cũng sửa `lookup_sepay_account` để cho phép chủ tài khoản cũ (đã disconnect) tự tìm lại được tài khoản của chính mình — nếu không sẽ không bao giờ reconnect được qua UI. Commit `934df2a`. Verify lại: `tsc --noEmit` sạch, `pytest` **404/404 pass** | - |

**Tổng kết ngày:** Đồng bộ xong với nhánh `v0` mới nhất (25 commit, gồm cả IDOR security fix và tính năng đồng bộ số dư ngân hàng), verify code không vỡ gì (tsc + 402 test pass), và vá lại đúng kiểu lỗi alembic 2-head đã từng gặp — lần này bắt được sớm hơn nhờ chủ động kiểm tra `alembic heads` ngay sau merge thay vì đợi login local báo lỗi.

---

## 2026-08-18

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Anh | Chẩn đoán lỗi webhook SePay trả 404 trên production | ✅ Done | Nguyên nhân: dashboard SePay trỏ webhook về URL ngrok cũ đã hết hạn thay vì domain Railway; đã đổi URL trên SePay dashboard sang `https://backend-production-8e93.up.railway.app/api/v1/integrations/sepay/webhook`, xác nhận đồng bộ giao dịch real-time hoạt động lại | - |
| Anh | Fix lỗi bảo mật: user unlink ngân hàng xong, user khác liên kết lại chiếm được tài khoản đó | ✅ Done | `src/api/bank_accounts.py`, `src/services/bank_sync.py`: unlink chuyển thành soft-release (`connection_status=disconnected`) thay vì hard delete; chặn hẳn user khác claim tài khoản đã có chủ; webhook bỏ qua giao dịch cho tài khoản disconnected. +4 test regression. Commit `115f019` | - |
| Anh | Research & tích hợp SePay Bank Hub — cho phép từng user tự liên kết tài khoản ngân hàng của chính họ (thay vì chỉ admin thêm tay) | ✅ Done | Backend: `src/services/bankhub_client.py`, `src/api/bankhub.py` (link-token, sync, webhook IPN), migration `a9c4e1f7b2d8`. Frontend: nút "+ Liên kết ngân hàng của bạn" ở trang Ví điện tử (nhúng iframe Bank Hub SDK). +9 test. Commit `157fb21` | - |
| Anh | Fix bug + test local Bank Hub end-to-end | ✅ Done | `bankhub_client.py` coi HTTP 201 từ `/v1/token` là lỗi (SePay thực tế trả 201, không phải 200) — sửa điều kiện, +3 test regression (`tests/test_services/test_bankhub_client.py`). Test local: luồng liên kết chạy đúng tới bước OTP với tài khoản test Sandbox (`0123456789` / `0000000001` / OTP `12345678`). Muốn liên kết ngân hàng thật phải chờ SePay duyệt Production (cần mã số thuế — nhóm chưa có, đã hỏi phương án khác) | - |
| Anh | Phát hiện: Railway backend không gắn GitHub, deploy thủ công qua CLI từ máy 1 bạn trong nhóm | ⚠️ Cần lưu ý | `git push` **không** tự deploy lên production — code fix hôm nay (commit `115f019`, `157fb21`) vẫn CHƯA thực sự chạy trên production tới lúc ghi log này. Ai giữ quyền Railway CLI cần pull nhánh `anh/google-phone-otp` mới nhất và deploy lại thủ công. Production DB cũng đang ở migration `b7e2c1d4f890` — không tồn tại trong repo, cần đối chiếu trước khi migrate tiếp | - |
| Anh | Fix bug: bấm thông báo "Nhiều giao dịch nhỏ liên tiếp" / cảnh báo chi tiêu ngày lương không chuyển trang | ✅ Done | `frontend/components/UserSidebarLayout.tsx`: bảng `NOTIF_REF_HREF` thiếu 2 loại `ref_type` mới (`payday_spending_spike`, `small_purchase_streak`) do backend thêm ở `src/services/spending_pattern.py` nhưng frontend chưa cập nhật map — bấm vào rơi vào `href='#'`. Đã thêm cả 2 trỏ về `/user/reports` | - |
| Anh | Fix bug nghiêm trọng: "Đánh dấu đã đọc" thông báo (cả từng cái lẫn tất cả) luôn lỗi 500 | ✅ Done | `src/api/notifications.py`: ghi `datetime.now(UTC)` (có timezone) vào cột `read_at` kiểu `TIMESTAMP WITHOUT TIME ZONE` trên Postgres → asyncpg reject với `DataError: can't subtract offset-naive and offset-aware datetimes`, kèm lỗi CORS giả (do backend crash trước khi trả response). Tái hiện được lỗi bằng script chạy thẳng câu UPDATE, xác nhận nguyên nhân, rồi sửa theo đúng pattern đã dùng ở `src/api/auth.py` (`datetime.now(UTC).replace(tzinfo=None)`). Đã verify lại bằng script — không còn lỗi | - |
| Anh | Merge nhánh `v0` (16 commit, dashboard redesign + agent memory + payday + admin RBAC...) vào `anh/google-phone-otp`, không đụng gì tới `v0` | ✅ Done | Commit `6c56ef7`. 2 conflict git tự báo: `docs/sepay-team-setup.md` (giữ xoá — đã thay bằng `docs/user-flow-mau.md`), `frontend/app/user/wallet/page.tsx` (giữ import đầy đủ của nhánh mình). Ngoài ra phát hiện 2 lỗi merge **âm thầm** (git không báo conflict) qua khi chạy `tsc --noEmit` + `pytest`: (1) v0 xoá hẳn tính năng "chuyển ví → mục tiêu/người khác" (backend + agent tool) trong khi trang Wallet của mình vẫn gọi — theo quyết định của Anh, bỏ theo v0, dọn import chết trong `wallet/page.tsx`; (2) merge làm lạc khối config `sepay_bankhub_*` ra ngoài class `Settings` (rơi vào giữa hàm `validate_production_settings`) khiến Pydantic không nhận field — đưa lại đúng vị trí; (3) v0 đổi tên `sepay_classification_confidence_threshold` → `classification_confidence_threshold`, `tests/test_api/test_bankhub.py` chưa cập nhật theo — sửa lại. Sau fix: 380/380 test pass, `tsc --noEmit` sạch | - |

**Tổng kết ngày:** Webhook production đã thông trở lại; đã vá lỗi bảo mật account-takeover khi unlink/relink ngân hàng; tích hợp + test xong SePay Bank Hub ở Sandbox (chờ duyệt Production). Phát hiện quan trọng: quy trình deploy production hiện tại thủ công qua Railway CLI, không tự động từ GitHub — cần nhóm thống nhất lại cách deploy.

---

## 2026-08-20

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Anh | SePay từ chối đăng ký Production cho Bank Hub | ❌ Blocked | Lý do nêu rõ: bắt buộc phải có giấy phép kinh doanh/pháp nhân công ty, không chấp nhận mã số thuế cá nhân hay dự án sinh viên. Vậy tính năng "mỗi user tự liên kết ngân hàng riêng" không triển khai được ở quy mô hiện tại | - |
| Anh | Đánh giá lại kiến trúc liên kết ngân hàng sau khi Bank Hub bế tắc | ✅ Done | Kết luận: hệ thống hiện chỉ có 2 tài khoản ngân hàng thật (cá nhân Anh, thêm tay qua SePay webhook thường) — tối đa 2 user có đồng bộ real-time, user thứ 3 trở đi không có gì để liên kết, đây là giới hạn cứng chứ không phải bug. Đề xuất "mỗi user tự mang API token SePay riêng" bị bác vì quá nhiều bước thủ công, không thực tế cho user thường. Đường thay thế không cần đối tác ngân hàng nào: tính năng **Import sao kê** (`src/services/csv_import.py`) đã có sẵn, dùng được cho mọi user/mọi ngân hàng, chỉ là không real-time. Anh quyết định tạm dừng, chưa sửa UX ngay, sẽ bàn lại với nhóm | - |
| Anh | Triển khai landing page marketing thật cho `/` (nhóm đã chốt design demo) | ✅ Done | Trước đó `frontend/app/page.tsx` chỉ redirect thẳng, chưa có landing page. Đã tạo `frontend/components/landing/` (Header, Hero, FeatureGrid, HowItWorks, TrustApprove, TrustChat, Faq, FinalCta, Footer, Logo — dùng lại đúng brand mark của trang login) và sửa `page.tsx`: chỉ auto-redirect khi đã đăng nhập (`role === 'admin'/'user'`), còn lại render landing page thay vì ép về `/login`. Thêm font Plus Jakarta Sans + 2 class `.font-landing-body`/`.font-landing-heading` scoped riêng cho landing page trong `globals.css` (không đụng font Inter/DM Sans toàn app). Card "Kết nối ngân hàng an toàn" có nhãn "Demo" vì Bank Hub chưa lên Production (xem entry phía trên). Đã verify: `tsc --noEmit` sạch, `next build` pass, chạy dev server + Playwright screenshot xác nhận render đúng như bản demo đã chốt | - |

**Tổng kết ngày:** Bank Hub (liên kết ngân hàng tự phục vụ) chính thức không khả thi ở giai đoạn hiện tại do thiếu pháp nhân — nhóm cần thống nhất hướng đi tiếp theo (chấp nhận giới hạn 2 tài khoản thật, đẩy mạnh Import sao kê cho user thường, hoặc để dành khi có pháp nhân công ty). Landing page marketing cho `/` đã lên code thật, thay cho việc chỉ redirect thẳng vào `/login`.

---

## 2026-08-19

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Anh | Fix "Failed to fetch" khi đăng nhập, sau khi merge `v0` xong (local dev) | ✅ Done | Nguyên nhân: merge `v0` để lại **2 alembic head song song** — nhánh mình có migration `a9c4e1f7b2d8` (Bank Hub), nhánh `v0` có chuỗi 5 migration khác (payday, admin RBAC, RAG logs...), cả 2 tách từ cùng điểm `e7b2f5a9c3d1` nhưng chưa gộp. DB dev chỉ mới áp migration của mình, thiếu cột/bảng mới của v0 → mọi query đụng bảng `users` (kể cả login) đều crash 500 (không có CORS header nên browser báo "Failed to fetch"). Đã chạy `alembic merge heads` (tạo migration `0142d29e7563`) rồi `alembic upgrade head` — còn đúng 1 head, login lại 401/200 bình thường. **Lưu ý:** production DB đang ở migration `b7e2c1d4f890` (ghi log hôm qua là "không tồn tại trong repo") — giờ migration đó đã có trong repo (đến từ `v0`), khi deploy production nhớ chạy `alembic upgrade head` để áp cả 2 nhánh, không chỉ riêng migration Bank Hub | - |

**Tổng kết ngày:** Merge xong nhánh `v0` vào `anh/google-phone-otp` từ hôm qua nhưng còn sót vấn đề alembic 2-head khiến local dev không đăng nhập được — đã fix và verify lại toàn bộ (test + login) chạy được.

---

## [YYYY-MM-DD]

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Tên] | [mô tả task] | ✅ Done | [link/kết quả] | 2h |
| [Tên] | [mô tả task] | 🔄 WIP | [mô tả tiến độ] | 1.5h |
| [Tên] | [mô tả task] | ❌ Blocked | [lý do block] | - |

**Tổng kết ngày:** [1-2 câu về tiến độ chung]

---
