# Worklog — Team [Tên Team]

> Ghi lại tất cả công việc đã làm theo ngày. Ai làm gì, kết quả gì.

---

## 2026-08-18

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Claude | Chẩn đoán lỗi webhook SePay trả 404 trên production | ✅ Done | Nguyên nhân: dashboard SePay trỏ webhook về URL ngrok cũ đã hết hạn thay vì domain Railway; đã đổi URL trên SePay dashboard sang `https://backend-production-8e93.up.railway.app/api/v1/integrations/sepay/webhook`, xác nhận đồng bộ giao dịch real-time hoạt động lại | - |
| Claude | Fix lỗi bảo mật: user unlink ngân hàng xong, user khác liên kết lại chiếm được tài khoản đó | ✅ Done | `src/api/bank_accounts.py`, `src/services/bank_sync.py`: unlink chuyển thành soft-release (`connection_status=disconnected`) thay vì hard delete; chặn hẳn user khác claim tài khoản đã có chủ; webhook bỏ qua giao dịch cho tài khoản disconnected. +4 test regression. Commit `115f019` | - |
| Claude | Research & tích hợp SePay Bank Hub — cho phép từng user tự liên kết tài khoản ngân hàng của chính họ (thay vì chỉ admin thêm tay) | ✅ Done | Backend: `src/services/bankhub_client.py`, `src/api/bankhub.py` (link-token, sync, webhook IPN), migration `a9c4e1f7b2d8`. Frontend: nút "+ Liên kết ngân hàng của bạn" ở trang Ví điện tử (nhúng iframe Bank Hub SDK). +9 test. Commit `157fb21` | - |
| Claude | Fix bug + test local Bank Hub end-to-end | ✅ Done | `bankhub_client.py` coi HTTP 201 từ `/v1/token` là lỗi (SePay thực tế trả 201, không phải 200) — sửa điều kiện, +3 test regression (`tests/test_services/test_bankhub_client.py`). Test local: luồng liên kết chạy đúng tới bước OTP với tài khoản test Sandbox (`0123456789` / `0000000001` / OTP `12345678`). Muốn liên kết ngân hàng thật phải chờ SePay duyệt Production (cần mã số thuế — nhóm chưa có, đã hỏi phương án khác) | - |
| Claude | Phát hiện: Railway backend không gắn GitHub, deploy thủ công qua CLI từ máy 1 bạn trong nhóm | ⚠️ Cần lưu ý | `git push` **không** tự deploy lên production — code fix hôm nay (commit `115f019`, `157fb21`) vẫn CHƯA thực sự chạy trên production tới lúc ghi log này. Ai giữ quyền Railway CLI cần pull nhánh `anh/google-phone-otp` mới nhất và deploy lại thủ công. Production DB cũng đang ở migration `b7e2c1d4f890` — không tồn tại trong repo, cần đối chiếu trước khi migrate tiếp | - |
| Claude | Fix bug: bấm thông báo "Nhiều giao dịch nhỏ liên tiếp" / cảnh báo chi tiêu ngày lương không chuyển trang | ✅ Done | `frontend/components/UserSidebarLayout.tsx`: bảng `NOTIF_REF_HREF` thiếu 2 loại `ref_type` mới (`payday_spending_spike`, `small_purchase_streak`) do backend thêm ở `src/services/spending_pattern.py` nhưng frontend chưa cập nhật map — bấm vào rơi vào `href='#'`. Đã thêm cả 2 trỏ về `/user/reports` | - |
| Claude | Fix bug nghiêm trọng: "Đánh dấu đã đọc" thông báo (cả từng cái lẫn tất cả) luôn lỗi 500 | ✅ Done | `src/api/notifications.py`: ghi `datetime.now(UTC)` (có timezone) vào cột `read_at` kiểu `TIMESTAMP WITHOUT TIME ZONE` trên Postgres → asyncpg reject với `DataError: can't subtract offset-naive and offset-aware datetimes`, kèm lỗi CORS giả (do backend crash trước khi trả response). Tái hiện được lỗi bằng script chạy thẳng câu UPDATE, xác nhận nguyên nhân, rồi sửa theo đúng pattern đã dùng ở `src/api/auth.py` (`datetime.now(UTC).replace(tzinfo=None)`). Đã verify lại bằng script — không còn lỗi | - |
| Claude | Merge nhánh `v0` (16 commit, dashboard redesign + agent memory + payday + admin RBAC...) vào `anh/google-phone-otp`, không đụng gì tới `v0` | ✅ Done | Commit `6c56ef7`. 2 conflict git tự báo: `docs/sepay-team-setup.md` (giữ xoá — đã thay bằng `docs/user-flow-mau.md`), `frontend/app/user/wallet/page.tsx` (giữ import đầy đủ của nhánh mình). Ngoài ra phát hiện 2 lỗi merge **âm thầm** (git không báo conflict) qua khi chạy `tsc --noEmit` + `pytest`: (1) v0 xoá hẳn tính năng "chuyển ví → mục tiêu/người khác" (backend + agent tool) trong khi trang Wallet của mình vẫn gọi — theo quyết định của Anh, bỏ theo v0, dọn import chết trong `wallet/page.tsx`; (2) merge làm lạc khối config `sepay_bankhub_*` ra ngoài class `Settings` (rơi vào giữa hàm `validate_production_settings`) khiến Pydantic không nhận field — đưa lại đúng vị trí; (3) v0 đổi tên `sepay_classification_confidence_threshold` → `classification_confidence_threshold`, `tests/test_api/test_bankhub.py` chưa cập nhật theo — sửa lại. Sau fix: 380/380 test pass, `tsc --noEmit` sạch | - |

**Tổng kết ngày:** Webhook production đã thông trở lại; đã vá lỗi bảo mật account-takeover khi unlink/relink ngân hàng; tích hợp + test xong SePay Bank Hub ở Sandbox (chờ duyệt Production). Phát hiện quan trọng: quy trình deploy production hiện tại thủ công qua Railway CLI, không tự động từ GitHub — cần nhóm thống nhất lại cách deploy.

---

## [YYYY-MM-DD]

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Tên] | [mô tả task] | ✅ Done | [link/kết quả] | 2h |
| [Tên] | [mô tả task] | 🔄 WIP | [mô tả tiến độ] | 1.5h |
| [Tên] | [mô tả task] | ❌ Blocked | [lý do block] | - |

**Tổng kết ngày:** [1-2 câu về tiến độ chung]

---
