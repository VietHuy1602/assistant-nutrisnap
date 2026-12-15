# Hướng dẫn bật Đăng nhập bằng Google

Code đã sẵn sàng. Nút "Tiếp tục với Google" chỉ hiện khi cả app và máy chủ có **Client ID** do bạn tạo trên Google Cloud.

## 1. Tạo dự án và màn hình xin quyền
1. Vào https://console.cloud.google.com/ → tạo (hoặc chọn) một dự án.
2. **APIs & Services → OAuth consent screen**: chọn *External*, điền tên app (NutriSnap), email hỗ trợ.
   Phạm vi chỉ cần `openid`, `email`, `profile` (mặc định). Khi còn ở chế độ *Testing*, thêm email Google của những người thử vào *Test users*.

## 2. Tạo Client ID
Vào **APIs & Services → Credentials → Create credentials → OAuth client ID**:

| Loại | Điền | Dùng cho |
|---|---|---|
| **Web application** | *Authorized JavaScript origins*: `http://localhost:5173` (dev web), địa chỉ web khi deploy (nếu có) | Web, và là "serverClientId" cho Android |
| **Android** | Package name: `com.nutrisnap.app` · SHA-1: xem bên dưới | Bắt buộc để Credential Manager trên Android cho phép đăng nhập |

SHA-1 của khóa **debug** trên máy này (dùng cho bản chạy từ Android Studio / emulator):

```
4E:2B:79:B3:9C:65:F0:53:17:47:8C:CB:77:4E:EF:88:E2:D6:11:C8
```

Lấy lại bằng lệnh:
```
keytool -list -v -keystore %USERPROFILE%\.android\debug.keystore -alias androiddebugkey -storepass android -keypass android
```
Khi phát hành bản release ký bằng khóa khác, tạo thêm một Android client với SHA-1 của khóa đó.

## 3. Điền Client ID
Chỉ cần **Web client ID** (dạng `xxxxx.apps.googleusercontent.com`):

- Backend – file `.env` ở thư mục gốc (và biến môi trường trên Render):
  ```
  GOOGLE_CLIENT_IDS=xxxxx.apps.googleusercontent.com
  ```
- App – file `src/frontend/.env.local`:
  ```
  VITE_GOOGLE_WEB_CLIENT_ID=xxxxx.apps.googleusercontent.com
  ```

Khởi động lại backend, chạy lại `npm run android:lan` và build app. Trên emulator cần đăng nhập sẵn một tài khoản Google trong *Cài đặt → Tài khoản*.

## 4. Cách hoạt động (để kiểm tra / bảo mật)
- App nhận **ID token** từ Google → gửi `POST /api/v1/auth/google`.
- Backend xác minh chữ ký bằng khóa công khai của Google (thư viện `google-auth`), kiểm tra `aud` khớp `GOOGLE_CLIENT_IDS`, `iss`, hạn dùng, và chỉ nhận email đã được Google xác minh.
- Tài khoản: đã liên kết Google trước đó → đăng nhập; trùng email với tài khoản có sẵn → liên kết; chưa có → tạo tài khoản mới rồi vào khảo sát ban đầu.
- Phiên đăng nhập vẫn là JWT trong cookie HttpOnly như đăng nhập mật khẩu.
- Dữ liệu đăng nhập lưu ở 2 bảng: `auth_identities` (tài khoản Google liên kết) và `login_events` (mọi lần đăng nhập thành công/thất bại, phương thức, IP, thiết bị – không lưu mật khẩu hay token).
  Người dùng xem ở **menu → Bảo mật tài khoản**; quản trị viên xem ở **trang Quản trị → Nhật ký đăng nhập**.
