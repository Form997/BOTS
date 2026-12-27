# Mô hình nhân vật ảo DOTS

## Living Avatar — nguyên mẫu 3D tương tác

- **living_avatar.glb** chứa hình học glTF 2.0 thật, texture chân dung nhân vật hư cấu AI-generated (`living_face.jpg`), 84 nút, 68 mesh và 4 morph mục tiêu khuôn mặt: `blinkLeft`, `blinkRight`, `jawOpen`, `smile`.
- Chuỗi khớp cục bộ `ChestPivot → Shoulder_R → Elbow_R → Wrist_R`, `HeadPivot`, hai tay, chân, tóc và nón lá. Chuyển động thực tế được cập nhật trên mesh bằng WebGL, không phải đổi ảnh.
- Phản ứng thị giác con trỏ chuột (không dùng camera), gật đầu, vẫy tay, chớp mắt, hô hấp mô phỏng và đóng/mở hàm. Khẩu hình giọng nói gần đúng theo sự kiện SpeechSynthesis, **không** phải khớp từng âm vị.
- Giới hạn khớp nguyên mẫu: đầu yaw ±17°, pitch ±13°; vai vẫy ≤70°, khuỷu ≤110°, cổ tay ±18°. Giới hạn vận tốc mặc định đầu ≤60°/s, tay ≤100°/s; nếu API body/policy có sẵn và đúng hợp đồng display_only, chỉ thu hẹp giới hạn bằng dữ liệu đọc. Không nhận frame nhận thức/sức khỏe. Đây không phải mô hình giải phẫu chính xác, mô phỏng cơ/sinh lý hay người thật. Không có cảm giác/ý thức hay chẩn đoán sức khỏe.
- Trình duyệt chỉ dùng giọng tổng hợp có `localService === true`. Nhận dạng giọng nói chỉ khi hỗ trợ `processLocally`, sau thao tác bật micro rõ ràng; nếu không có, nhập chữ. Dừng khẩn cấp hủy giọng nói, micro, phản ứng chờ và cân bằng lại khớp/morph. Không tự bật cảm biến.
- **Mẫu này là hình học thủ tục, không phải scan người thật hay photogrammetry.** Kết quả nhìn giống nhân vật kỹ thuật có khớp, chưa đạt độ chân thực của ảnh mẫu. GLB chỉ có rig cứng/morph chứ chưa có skin-weight skeleton/IK, blendshape cơ giải phẫu hay VRM extension. Có thể thay bằng asset tự sở hữu chất lượng cao sau.

## Chạy

```sh
python INTERFACE/avatar_bridge.py
```

Mở `http://127.0.0.1:8765/`. Mô hình 3D mới được nạp mặc định. Kéo xoay 360°, cuộn/zoom, dùng các phím mũi tên; chọn tab áo bà ba để đổi góc, cận cảnh/toàn thân, trang phục, nguồn sáng. Có thể nhập GLB/VRM tự chứa để hiển thị hình học; không đảm bảo mọi skeleton/phần mở rộng VRM có tương tác.

Three.js 0.170.0 vẫn dùng CDN đã có từ Studio V3. Nếu thư viện hoặc WebGL không khả dụng, chuyển về ảnh/Canvas với nhãn rõ ràng, không giả mạo hoạt động 3D. Cảm biến không được tự bật. Chế độ VR Stereo cũ là Canvas minh họa, không phải WebXR thật.

## Tái tạo asset

```sh
python INTERFACE/avatar_studio/build_living_avatar.py
```

Tệp mẫu `living_face.jpg` là ảnh chân dung nhân vật hư cấu do AI tạo dành cho dự án, không là ảnh người thật. Bộ dựng dùng Python standard library, không gửi ảnh ra dịch vụ 3D. Mô hình cũ `mekong_avatar.glb` và ảnh tham chiếu hiện có được giữ nguyên.

## Kiểm thử

```sh
python -m unittest discover -s TESTS -v
```

Kiểm thử trình duyệt tùy chọn: cài Playwright + Three.js 0.170.0 trong môi trường thử, chạy bridge và đặt `DOTS_URL`, `CHROMIUM_PATH`, `DOTS_THREE_DIR` nếu dùng thư viện cục bộ (thay CDN trong test).

```sh
npm install --no-save playwright@1.49.1 three@0.170.0
npx playwright install chromium
node TESTS/avatar_living_browser.cjs
```

`DOTS_THREE_DIR` có thể trỏ đến `node_modules/three` để bắt request CDN tới bản pin cục bộ. TTS/micro thật phụ thuộc thiết bị; không dùng micro/camera thực trong CI.
