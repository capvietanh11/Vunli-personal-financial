# Hướng dẫn thành viên nhóm liên kết ngân hàng qua SePay

Tài liệu này dành cho **thành viên trong nhóm** muốn tự liên kết tài khoản ngân hàng của mình
vào FinMate để test tính năng đồng bộ giao dịch tự động qua SePay — chạy độc lập trên máy
riêng, không ảnh hưởng dữ liệu của người khác trong nhóm.

## Vì sao cần làm theo các bước dưới đây (bối cảnh nhanh)

FinMate dùng **1 tài khoản SePay chung** cho cả nhóm (không phải mỗi người một tài khoản SePay
riêng). Tài khoản ngân hàng của bạn cần được thêm vào tài khoản SePay chung đó thì FinMate mới
"nhìn thấy" để bạn liên kết được. Quản trị viên nhóm (người tạo tài khoản SePay) sẽ mời bạn làm
thành viên trên SePay — bạn tự thêm ngân hàng của mình bằng tài khoản riêng, **không cần đưa
thông tin đăng nhập ngân hàng cho ai cả**.

## Bước 1 — Nhận thông tin đăng nhập SePay

Quản trị viên nhóm gửi cho bạn:
- Email + mật khẩu tạm để đăng nhập [my.sepay.vn](https://my.sepay.vn)
- Khối biến môi trường `SEPAY_*` (xem Bước 3) — nhận qua kênh riêng tư (Zalo/Discord nội bộ),
  **không lấy từ git**.

## Bước 2 — Tự thêm tài khoản ngân hàng của bạn vào SePay

1. Đăng nhập [my.sepay.vn](https://my.sepay.vn) bằng tài khoản vừa được cấp.
2. Vào **Ngân hàng → + Kết nối tài khoản**.
3. Chọn ngân hàng của bạn, chọn phương thức kết nối SePay đưa ra (qua API ngân hàng — đăng
   nhập/ủy quyền ngay trong SePay, hoặc qua SMS Banking — cần cài app SePay trên điện thoại
   Android nhận SMS báo biến động số dư).
4. Hoàn tất theo hướng dẫn riêng của ngân hàng đó (thường có bước xác thực OTP).
5. (Tùy chọn) Ở bước "Thử một giao dịch", bạn có thể chuyển khoản thử một khoản nhỏ để xác
   nhận SePay đã nhận được giao dịch — không bắt buộc, có thể bỏ qua.

## Bước 3 — Cấu hình máy bạn để chạy FinMate

```powershell
git pull
```

Copy `.env.example` thành `.env`, điền các biến bình thường của bạn (database, `OPENAI_API_KEY`/
`GOOGLE_API_KEY`...), **cộng thêm** đúng khối sau (giá trị lấy từ quản trị viên nhóm ở Bước 1 —
dùng chung với cả nhóm, không tự tạo mới):

```env
SEPAY_API_BASE_URL=https://userapi.sepay.vn
SEPAY_API_TOKEN=<giá trị được cấp>
SEPAY_MODE=test
SEPAY_WEBHOOK_AUTH_METHOD=hmac
SEPAY_WEBHOOK_SECRET=<giá trị được cấp>
SEPAY_ACCOUNT_HASH_SECRET=<giá trị được cấp>
SEPAY_CLASSIFICATION_CONFIDENCE_THRESHOLD=0.6
```

> `SEPAY_WEBHOOK_SECRET` ở đây chỉ cần **giống nhau giữa file `.env` và script giả lập trên
> chính máy bạn** — không cần khớp với máy người khác. Nếu sau này bạn tự tạo Webhook riêng
> (Bước 5, Cách 2), giá trị này sẽ **đổi thành secret riêng của webhook đó**, không dùng giá
> trị chung nữa.

Sau đó chạy migration và khởi động app như bình thường:

```powershell
docker compose up -d postgres
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe run_dev.py       # terminal 1 — backend
```

```powershell
cd frontend
npm run dev                                  # terminal 2 — frontend
```

## Bước 4 — Liên kết ngân hàng của bạn vào FinMate

1. Đăng nhập FinMate (`localhost:3000`) bằng tài khoản FinMate của bạn.
2. Vào **Ví điện tử** → **"Liên kết tài khoản ngân hàng"**.
3. Danh sách hiện ra sẽ có cả ngân hàng của quản trị viên nhóm lẫn ngân hàng bạn vừa thêm ở
   Bước 2 — chọn đúng ngân hàng **của bạn**.
4. Xong — từ giờ giao dịch chuyển khoản vào tài khoản đó sẽ tự động ghi nhận vào **tài khoản
   FinMate của bạn**, độc lập hoàn toàn với người khác trong nhóm (mỗi người chạy database
   riêng trên máy mình).

## Bước 5 — Test tính năng

### Cách 1 — Giả lập, không cần chuyển khoản thật (dùng hằng ngày, khuyến nghị)

```powershell
.\scripts\simulate_sepay_webhook.ps1 -Amount 50000 -Content "Test tien nuoc" -BankAccountXid "<id-ngan-hang-cua-ban>"
```

`<id-ngan-hang-cua-ban>` lấy trong SePay dashboard → **Ngân hàng** → bấm vào tài khoản bạn vừa
thêm → xem `id` (dạng UUID) trong chi tiết tài khoản. Script tự ký HMAC bằng `SEPAY_WEBHOOK_SECRET`
trong `.env` của chính bạn, gửi thẳng tới backend trên máy bạn — **không cần ngrok, không cần
đụng gì trên SePay dashboard**.

### Cách 2 — Chuyển khoản thật (chỉ làm nếu muốn, cấu hình 1 lần duy nhất)

**5.1 — Cài và chạy ngrok trên máy bạn**
```powershell
winget install ngrok.ngrok
ngrok config add-authtoken <token từ dashboard.ngrok.com/get-started/your-authtoken của chính bạn>
ngrok http 8000
```
Ghi lại URL hiện ra (dạng `https://xxxx.ngrok-free.dev`). Muốn URL không đổi mỗi lần mở lại
ngrok, claim 1 domain cố định miễn phí tại [dashboard.ngrok.com/domains](https://dashboard.ngrok.com/domains)
rồi chạy `ngrok http --domain=<domain-của-bạn> 8000` thay vì lệnh trên.

**5.2 — Tự tạo Webhook riêng trên SePay** (không sửa webhook có sẵn của quản trị viên nhóm)
1. Đăng nhập `my.sepay.vn` → **Tích hợp WebHooks** → **+ Thêm Webhook**.
2. **Bước "Cơ bản"**: đặt tên bất kỳ (vd tên của bạn); URL nhận webhook =
   `https://<url-ngrok-của-bạn>/api/v1/integrations/sepay/webhook`; Loại giao dịch = **Tất cả**;
   Định dạng dữ liệu = **JSON**; bật **"Tự động gửi lại khi server trả lỗi"**.
3. **Bước "Tài khoản"**: chọn **"Tất cả tài khoản"** (hoặc chỉ định đúng tài khoản của bạn nếu
   có tùy chọn); để tắt "Dùng để xác thực thanh toán".
4. **Bước "Bảo mật"**: chọn **HMAC-SHA256** → bấm mắt 👁 để hiện **Secret Key** → copy lại.
5. Bước "Cảnh báo" — bỏ qua, bấm lưu/hoàn tất.

**5.3 — Cập nhật `.env` với secret của webhook riêng này**
```env
SEPAY_WEBHOOK_SECRET=<secret key vừa copy ở bước 5.2.4 — KHÔNG phải giá trị chung admin đưa nữa>
```
Khởi động lại backend (`run_dev.py`) để nạp `.env` mới.

**5.4 — Chuyển khoản thật**
Chuyển khoản vào tài khoản ngân hàng bạn đã liên kết ở Bước 2/4 → kiểm tra trang **Giao dịch**
trong FinMate, giao dịch sẽ tự hiện kèm nhãn "SePay" trong khoảng 30 giây.

> Toàn bộ Bước 5.1–5.3 chỉ cần làm **1 lần**. Những lần sau chỉ cần mở lại ngrok (nếu dùng
> domain cố định thì URL không đổi, không cần sửa lại gì trên SePay) rồi chuyển khoản test bình
> thường.

## Câu hỏi thường gặp

**Tôi có cần tự đăng ký tài khoản SePay riêng không?**
Không — dùng chung tài khoản SePay của nhóm (được mời làm thành viên), không cần đăng ký gì
thêm.

**Giao dịch của tôi có bị lẫn với người khác trong nhóm không?**
Không — mỗi người chạy database riêng trên máy mình, và mỗi tài khoản ngân hàng chỉ gán được
cho đúng 1 tài khoản FinMate (của người đã liên kết nó).

**Tôi có thấy được giao dịch ngân hàng của thành viên khác không?**
Không — quản trị viên nhóm đã giới hạn quyền của bạn trên SePay dashboard chỉ trong phạm vi
ngân hàng bạn tự thêm, không thấy được ngân hàng của người khác trong nhóm.

**Tôi không tự tạo được Webhook ở Bước 5.2, nút "+ Thêm Webhook" bị mờ/không bấm được?**
Báo quản trị viên nhóm cấp thêm quyền **"Thêm webhooks"** và **"Xem danh sách webhooks"** ở
mục Phân quyền nâng cao cho tài khoản của bạn (không cần lên Admin).
