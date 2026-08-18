# Worklog — Team [Tên Team]

> Ghi lại tất cả công việc đã làm theo ngày. Ai làm gì, kết quả gì.

---

## 2026-08-18

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Claude | Chẩn đoán lỗi webhook SePay trả 404 trên production | ✅ Done | Nguyên nhân: dashboard SePay trỏ webhook về URL ngrok cũ đã hết hạn thay vì domain Railway; đã đổi URL trên SePay dashboard sang `https://backend-production-8e93.up.railway.app/api/v1/integrations/sepay/webhook`, xác nhận đồng bộ giao dịch real-time hoạt động lại | - |
| Claude | Fix lỗi bảo mật: user unlink ngân hàng xong, user khác liên kết lại chiếm được tài khoản đó | ✅ Done | `src/api/bank_accounts.py`, `src/services/bank_sync.py`: unlink chuyển thành soft-release (`connection_status=disconnected`) thay vì hard delete; chặn hẳn user khác claim tài khoản đã có chủ; webhook bỏ qua giao dịch cho tài khoản disconnected. +4 test regression. Commit `115f019` | - |
| Claude | Research & tích hợp SePay Bank Hub — cho phép từng user tự liên kết tài khoản ngân hàng của chính họ (thay vì chỉ admin thêm tay) | ✅ Done | Backend: `src/services/bankhub_client.py`, `src/api/bankhub.py` (link-token, sync, webhook IPN), migration `a9c4e1f7b2d8`. Frontend: nút "+ Liên kết ngân hàng của bạn" ở trang Ví điện tử (nhúng iframe Bank Hub SDK). +9 test. Đang chạy ở môi trường Sandbox, chờ SePay duyệt Production | - |

**Tổng kết ngày:** Webhook production đã thông trở lại; đã vá lỗi bảo mật account-takeover khi unlink/relink ngân hàng; bắt đầu tích hợp SePay Bank Hub để user tự liên kết ngân hàng riêng (sandbox xong, chờ duyệt production).

---

## [YYYY-MM-DD]

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Tên] | [mô tả task] | ✅ Done | [link/kết quả] | 2h |
| [Tên] | [mô tả task] | 🔄 WIP | [mô tả tiến độ] | 1.5h |
| [Tên] | [mô tả task] | ❌ Blocked | [lý do block] | - |

**Tổng kết ngày:** [1-2 câu về tiến độ chung]

---
