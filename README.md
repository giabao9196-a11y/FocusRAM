# FocusRAM — Smart Game & Work RAM Guard

Phần mềm desktop Windows tối ưu RAM thông minh theo ngữ cảnh: **tự động đóng an toàn các tiến trình ngầm** (trình duyệt, Spotify, Slack, OneDrive, Notion...) để giải phóng RAM ngay khi người dùng mở game hoặc phần mềm nặng (Premiere, Blender, Unreal, Cyberpunk 2077, Valorant...), và **tự động mở lại** chúng khi người dùng thoát game/app nặng.

## Tính năng chính
- **Giám sát RAM & tiến trình thời gian thực**: Đồng hồ đo RAM trực quan, biểu đồ lịch sử RAM, danh sách Top tiến trình ngốn RAM nhất (tự gom nhóm đa tiến trình như Chrome/Edge/Discord).
- **Tự động kích hoạt theo Game / App nặng**: Hỗ trợ sẵn danh sách game & phần mềm đồ họa phổ biến + cho phép chọn trực tiếp từ ứng dụng đang chạy.
- **Đóng an toàn (Graceful Close `WM_CLOSE`)**: Gửi tín hiệu đóng cửa sổ chuẩn trước khi buộc dừng tiến trình nền để tránh mất dữ liệu.
- **Tự động khôi phục (Auto-Relaunch)**: Ghi nhớ đường dẫn ứng dụng đã đóng và mở lại tự động khi bạn thoát game/app nặng.
- **Chế độ mô phỏng (Dry-Run)**: Xem trước ứng dụng nào sẽ bị đóng và dung lượng RAM dự kiến giải phóng mà không đóng thật.
- **Bảo vệ hệ thống chuẩn Microsoft Store**: Danh sách bảo vệ cứng hơn 40 tiến trình cốt lõi Windows & Anti-Cheat.
- **Chạy ngầm ở khay hệ thống (System Tray)** + hỗ trợ **Tiếng Việt & English**.

## Chạy thử trên máy
```powershell
.\.venv\Scripts\python.exe main.py
```

## Chạy bộ kiểm thử (Unit Tests)
```powershell
.\.venv\Scripts\pytest.exe -v
```

## Đóng gói đăng bán Microsoft Store (MSIX)
Xem hướng dẫn chi tiết tại [msix/STORE_SUBMISSION.md](msix/STORE_SUBMISSION.md).
