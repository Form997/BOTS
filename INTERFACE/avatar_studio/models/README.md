# Thư mục chứa Mô hình 3D thật (`.glb` / `.vrm`) cho HAI ĐẤT DOTS Studio

Đặt file mô hình 3D thật của nhân vật (tạo từ ảnh thật bằng Tripo3D, Meshy, Hyper3D Rodin, Avaturn hoặc VRoid Studio) vào thư mục này — ví dụ `avatar.glb` hoặc `avatar.vrm`.

1. Khởi động cầu nối cục bộ:
   ```powershell
   python INTERFACE/avatar_bridge.py
   ```
2. Mở `http://127.0.0.1:8765/`:
   - Studio sẽ tự động liệt kê các file `.glb`/`.vrm` có trong thư mục này, **hoặc**
   - Bạn có thể bấm nút **`Nạp 3D (.glb/.vrm)`** (hoặc kéo-thả trực tiếp file vào màn hình nhân vật) để hiển thị ngay bằng **WebGL 3D (Three.js)** xoay 360° thật!
