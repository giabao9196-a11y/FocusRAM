# Hướng dẫn đóng gói & đăng bán FocusRAM trên Microsoft Store

## 1. Kiến trúc tuân thủ chính sách Microsoft Store (Store Certification)
Các phần mềm tối ưu hệ thống rất dễ bị Microsoft từ chối nếu giống "scareware" hoặc can thiệp nguy hiểm vào Windows. **FocusRAM** đã được thiết kế sẵn để vượt qua vòng duyệt:
- **Danh sách bảo vệ cứng (Hardcoded Safelist)**: Không bao giờ cho phép đóng hơn 40 tiến trình cốt lõi của Windows (`svchost.exe`, `explorer.exe`, `dwm.exe`, `MsMpEng.exe`...) và các dịch vụ Anti-Cheat (`vgc.exe`, `EasyAntiCheat.exe`, `BEService.exe`).
- **Minh bạch 100%**: Người dùng tự bật/tắt từng ứng dụng nền được phép đóng, có chế độ **Dry-Run (Chạy thử)** và **Lịch sử tối ưu** chi tiết.
- **Đóng êm ái (`WM_CLOSE`) + Tự mở lại**: Gửi tín hiệu đóng cửa sổ chuẩn trước khi buộc dừng để không mất dữ liệu, và tự động mở lại ứng dụng nền sau khi thoát game/app nặng.
- **Lưu dữ liệu chuẩn MSIX**: Toàn bộ file cấu hình (`config.json`) và log (`history.jsonl`) được lưu trong `%LOCALAPPDATA%\FocusRAM`, không ghi vào thư mục cài đặt (`WindowsApps` là read-only).

---

## 2. Chuẩn bị tài khoản & Identity trên Microsoft Partner Center
1. Đăng ký tài khoản **Microsoft Partner Center** (gói Individual khoảng \$19 thanh toán 1 lần duy nhất).
2. Vào **Apps and games -> New product -> Reserve app name** (ví dụ: `FocusRAM`).
3. Vào **Product management -> Product identity** để lấy 2 giá trị chính xác:
   - `Package/Identity/Name`
   - `Package/Identity/Publisher` (dạng `CN=XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX`)
4. Mở file `msix/AppxManifest.xml` và thay thế `Name`, `Publisher`, `PublisherDisplayName` bằng đúng giá trị trên.

---

## 3. Đóng gói file `.msix`
1. Cài **Windows 10/11 SDK** (chỉ cần chọn thành phần *Windows SDK Signing Tools for Desktop Apps* để có `MakeAppx.exe`).
2. Chạy script đóng gói:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\msix\build_msix.ps1
   ```
3. File thành phẩm sẽ nằm tại `dist\FocusRAM_1.0.0.0_x64.msix`.
4. (Khuyến nghị) Chạy **Windows App Certification Kit (WACK)** đi kèm Windows SDK để kiểm tra pass 100% trước khi upload.

---

## 4. Mẫu giải trình quyền `runFullTrust` khi nộp Store (Submission Notes)
Vì FocusRAM là ứng dụng Desktop Win32 cần đọc danh sách tiến trình và gửi `WM_CLOSE` tới các ứng dụng nền do người dùng chỉ định, file manifest có khai báo `<rescap:Capability Name="runFullTrust" />`.
Trong mục **Notes for certification** trên Partner Center, bạn điền đoạn giải trình sau:

> FocusRAM requires `runFullTrust` capability to monitor running desktop processes (to detect user-selected games or heavy creative apps) and gracefully close user-selected background applications (`WM_CLOSE`) to reclaim physical RAM. Core Windows system processes and security/anti-cheat services are strictly protected via a hardcoded safelist and can never be modified or terminated. No elevated administrator privileges are required.

---

## 5. Gợi ý mô hình bán hàng trên Microsoft Store
- **Bán trực tiếp (Paid App)**: Đặt giá từ **\$3.99 – \$6.99** (hoặc 99.000đ – 149.000đ tại VN).
- **Bật Free Trial của Microsoft Store**: Trong phần *Pricing and availability*, chọn **7-day free trial**. Microsoft Store sẽ tự quản lý bản quyền dùng thử và mua đứt giúp bạn mà không cần tự xây server thanh toán hay license key!
