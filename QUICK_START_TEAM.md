# FinMate — Hướng dẫn cài đặt và chạy cho thành viên nhóm

Hướng dẫn dành cho Windows PowerShell, chưa sử dụng Docker.

## Thông tin cần nhận từ trưởng nhóm

Trước khi bắt đầu, hãy xin:

- Tên nhánh chứa phiên bản FinMate mới nhất (hiện tại: `anh/google-phone-otp`).
- Google OAuth Client ID của FinMate.
- Xác nhận Gmail của bạn đã được thêm vào Google OAuth Test users.
- Gemini API key nếu cần chạy FinMate AI.

Không cần và không được chia sẻ Google Client Secret, mật khẩu Gmail hoặc token cá nhân qua GitHub.

## Bước 1: Lấy code đúng nhánh

Nếu chưa có nhánh local:

```powershell
git fetch origin
git switch -c anh/google-phone-otp --track origin/anh/google-phone-otp
```

Nếu đã có nhánh:

```powershell
git switch anh/google-phone-otp
git pull origin anh/google-phone-otp
```

## Bước 2: Cài backend

Chạy tại thư mục gốc `P-212`:

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Bước 3: Tạo `.env`

```powershell
Copy-Item .env.example .env
notepad .env
```

Trong `.env`, kiểm tra hoặc cập nhật:

```env
APP_ENV=development
DATABASE_URL=sqlite+aiosqlite:///./data/app.db
CORS_ORIGINS=http://localhost:3000,http://localhost:5173

SECRET_KEY=thay-bang-mot-chuoi-ngau-nhien
GOOGLE_CLIENT_ID=client-id-google-cua-team.apps.googleusercontent.com

OTP_DEBUG=true
```

Tạo `SECRET_KEY` bằng lệnh:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Sao chép chuỗi vừa tạo vào `SECRET_KEY`.

Với `OTP_DEBUG=true`, hệ thống không gửi email thật. Mã OTP sẽ hiển thị ngay trên màn hình xác minh để thành viên có thể chạy và demo mà chưa cần cấu hình SMTP.

Muốn nhận OTP thật qua email, bổ sung cấu hình SMTP vào `.env` và đổi `OTP_DEBUG=false`:

```env
OTP_DEBUG=false
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=email-gui-otp@gmail.com
SMTP_PASSWORD=mat-khau-ung-dung-google
SMTP_FROM_EMAIL=email-gui-otp@gmail.com
SMTP_USE_TLS=true
```

`SMTP_PASSWORD` phải là Google App Password, không sử dụng mật khẩu Gmail thông thường. Mỗi thành viên có thể để `OTP_DEBUG=true` nếu chỉ cần chạy local.

## Bước 4: Tạo cấu hình frontend

```powershell
New-Item -ItemType File -Path frontend\.env.local -Force
notepad frontend\.env.local
```

Điền nội dung:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_GOOGLE_CLIENT_ID=client-id-google-cua-team.apps.googleusercontent.com
```

`GOOGLE_CLIENT_ID` ở backend và `NEXT_PUBLIC_GOOGLE_CLIENT_ID` ở frontend phải giống nhau.

## Bước 5: Khởi tạo database

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Tùy chọn: thêm tài khoản/dữ liệu demo:

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_db
```

Mỗi thành viên có database `data/app.db` riêng. Tài khoản trên máy người khác không tự xuất hiện trên máy bạn.

## Bước 6: Cài frontend

```powershell
cd frontend
npm.cmd install
cd ..
```

## Bước 7: Chạy dự án

Mở hai cửa sổ PowerShell.

### Terminal 1 — Backend

```powershell
cd "đường-dẫn-tới-P-212"
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m uvicorn src.main:app --reload
```

Backend và Swagger:

```text
http://localhost:8000
http://localhost:8000/docs
```

### Terminal 2 — Frontend

```powershell
cd "đường-dẫn-tới-P-212\frontend"
npm.cmd run dev
```

Giao diện:

```text
http://localhost:3000
```

## Bước 8: Test nhanh

1. Truy cập `http://localhost:3000/register`.
2. Đăng ký bằng email + mật khẩu. Nếu `OTP_DEBUG=true`, lấy mã OTP hiển thị trên màn hình; nếu `OTP_DEBUG=false`, kiểm tra hộp thư email.
3. Hoặc bấm **Tiếp tục với Google** và chọn tài khoản đã được thêm vào OAuth Test users.
4. Google sẽ tự tạo tài khoản lần đầu và chuyển thẳng tới Dashboard, không cần OTP.
5. Đăng xuất rồi đăng nhập lại bằng đúng phương thức đã đăng ký để kiểm tra.
6. Tạo một giao dịch thu nhập và một giao dịch chi tiêu.
7. Kiểm tra Dashboard, Báo cáo và Ngân sách.

Nút **Tiếp tục với Google** dùng chung cho cả đăng ký lần đầu và đăng nhập các lần sau. Tài khoản Google không cần OTP và không có mật khẩu FinMate. Không nhập mật khẩu Gmail vào FinMate. Tài khoản đăng ký bằng email + mật khẩu cần OTP email một lần khi đăng ký; các lần đăng nhập sau không cần OTP.

## Phân biệt hai phương thức tài khoản

| Phương thức | Đăng ký lần đầu | Đăng nhập lần sau | Quên mật khẩu |
|---|---|---|---|
| Email + mật khẩu | Nhập form và xác minh OTP email | Nhập email và mật khẩu, không cần OTP | Nhận OTP email để tạo mật khẩu mới |
| Tiếp tục với Google | Chọn tài khoản Google, không cần OTP | Bấm Tiếp tục với Google | Không dùng chức năng này; khôi phục tài khoản tại Google |

Không phân biệt phương thức bằng đuôi `@gmail.com`. Một địa chỉ Gmail vẫn có thể là tài khoản email + mật khẩu nếu người dùng đăng ký bằng form. Hệ thống xác định phương thức bằng dữ liệu `auth_provider`.

Nếu nhập email/mật khẩu cho một tài khoản đã tạo bằng Google, hệ thống sẽ yêu cầu sử dụng nút **Tiếp tục với Google**.

## Lệnh chạy vào những lần sau

Backend:

```powershell
git pull origin anh/google-phone-otp
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn src.main:app --reload
```

Frontend ở terminal khác:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

## Nếu Google Login không hoạt động

Kiểm tra:

1. Hai Google Client ID có giống nhau không.
2. Gmail đã được thêm vào OAuth Test users chưa.
3. Google Cloud đã có origin `http://localhost:3000` chưa.
4. Đã khởi động lại frontend/backend sau khi sửa env chưa.
5. Đồng hồ Windows đã được đồng bộ chưa.

Đồng bộ đồng hồ tại:

```text
Settings → Time & language → Date & time → Sync now
```

## Nếu đăng ký email/OTP không hoạt động

1. Kiểm tra backend đang chạy tại `http://localhost:8000`.
2. Kiểm tra `NEXT_PUBLIC_API_URL=http://localhost:8000` trong `frontend/.env.local`.
3. Nếu chạy local không có SMTP, đặt `APP_ENV=development` và `OTP_DEBUG=true`, sau đó khởi động lại backend.
4. Nếu gửi email thật, kiểm tra `SMTP_USERNAME`, `SMTP_FROM_EMAIL` và Google App Password.
5. Nếu vừa yêu cầu OTP, chờ hết thời gian chống gửi lại trước khi yêu cầu mã mới.

## Kiểm tra code trước khi làm tiếp

Chạy backend tests tại thư mục gốc:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests
```

Kiểm tra frontend:

```powershell
cd frontend
npm.cmd run build
```

## Cấu hình tùy chọn

- FinMate AI: cần đặt `GOOGLE_API_KEY` trong `.env`.

Không commit `.env`, `frontend/.env.local`, database hoặc bất kỳ khóa bí mật nào.

Nếu thành viên gặp lỗi, hãy gửi lại nội dung terminal backend, terminal frontend và thao tác gây lỗi; không gửi `.env` hoặc khóa bí mật.
