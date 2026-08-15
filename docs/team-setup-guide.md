# FinMate — Chạy project

## Setup lần đầu (chỉ làm 1 lần)

```powershell
git pull origin anh/google-phone-otp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env      # điền SECRET_KEY, GOOGLE_CLIENT_ID, OPENAI_API_KEY/GOOGLE_API_KEY, và khối SEPAY_* (xin admin nhóm)
notepad frontend\.env.local      # NEXT_PUBLIC_API_URL=http://localhost:8000 + NEXT_PUBLIC_GOOGLE_CLIENT_ID
cd frontend
npm install
cd ..
docker compose up -d postgres
.\.venv\Scripts\python.exe -m alembic upgrade head
```

## Chạy project (mỗi lần làm việc)

3 terminal riêng:

```powershell
# Terminal 1
docker compose up -d postgres
```
```powershell
# Terminal 2
.\.venv\Scripts\python.exe run_dev.py
```
```powershell
# Terminal 3
cd frontend
npm run dev
```

→ `http://localhost:3000`

## Test đồng bộ ngân hàng (SePay)

Điều kiện: đã có tài khoản ngân hàng liên kết (Ví điện tử → Liên kết tài khoản ngân hàng) — xem [docs/sepay-team-setup.md](sepay-team-setup.md) nếu chưa liên kết.

**Cách 1 — Giả lập, không cần chuyển khoản thật (dùng hằng ngày):**
```powershell
.\scripts\simulate_sepay_webhook.ps1 -Amount 50000 -Content "Test tien nuoc" -BankAccountXid "<id-ngan-hang-cua-ban>"
```

**Cách 2 — Chuyển khoản thật (test đầy đủ end-to-end):**
```powershell
# Terminal 4
& "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Ngrok.Ngrok_Microsoft.Winget.Source_8wekyb3d8bbwe\ngrok.exe" http 8000
```
Lấy URL ngrok → cập nhật (nếu đổi khác lần trước) trên SePay dashboard → Tích hợp WebHooks →
URL webhook = `https://<url-ngrok>/api/v1/integrations/sepay/webhook`. Sau đó chuyển khoản thật
vào tài khoản đã liên kết → kiểm tra trang **Giao dịch** trong FinMate, giao dịch sẽ tự hiện
kèm nhãn "SePay" trong ~30s.

---
Chi tiết đầy đủ hơn (Google OAuth, OTP, troubleshooting...): xem lịch sử hoặc hỏi lại nếu cần.
