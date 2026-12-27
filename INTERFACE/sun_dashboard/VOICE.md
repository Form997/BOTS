# Hồ sơ giọng Mặt Trời · thử nghiệm

Mặt Trời là tên gọi tiếng Việt. Sun chỉ là định danh kỹ thuật. Chọn giọng nói **nam miền Nam trầm ấm, tự nhiên, có cách xưng hô Tây Nam Bộ**; chưa công nhận đạt giọng Tây Nam Bộ khi chưa có người bản địa nghe đánh giá.

## Nói, không tạo nhạc

DCL quyết định trạng thái và sự kiện. Bộ trình bày chuyển trạng thái thành câu nói ngắn, dùng từ đời thường, ví dụ “Tui nghỉ chút nghen. Khi đủ điều kiện, tui làm tiếp.” TTS chỉ phát âm câu đó khi người dùng bấm Nghe, không tạo bài hát, không phát mẫu thu cố định thay cho phản hồi, không gán cảm xúc/nhận thức thật.

### Cấu hình giọng cục bộ

Từ thư mục gốc:

```bash
python -m pip install -r INTERFACE/sun_dashboard/requirements-voice.txt
python -m INTERFACE.sun_dashboard.prepare_voice ./voice-model
python -m INTERFACE.sun_dashboard --interactive --voice-model-dir ./voice-model
```

Mở http://127.0.0.1:8765/, chào Mặt Trời rồi bấm Nghe. Sau bước tải model rõ ràng, vận hành bằng tệp local. Model (~153 MiB) không commit vào GitHub; script tải đúng 9 tệp ở revision cố định và xác minh SHA-256. Server xác minh lại trước khi khởi tạo, không gọi API TTS bên ngoài. Chỉ nhận văn bản lời phản hồi do server tạo, tối đa 240 ký tự, WAV ≤30 giây; token lời nói cũ hoặc yêu cầu văn bản tùy ý bị từ chối. Browser có giọng Việt local thì dùng làm phương án dự phòng, không gọi dịch vụ từ xa.

### Chỉnh dễ

Sửa một bản sao của [sun-voice-profile.json](sun-voice-profile.json) và chạy với `--voice-profile đường-dẫn.json`. Chỉ dùng preset tổng hợp nam miền Nam đã có xác nhận trong danh mục upstream. `preset` hiện là ứng viên `tuan-hao` được chọn sau các mẫu nghe thử (trầm hơn mẫu đầu); có thể thử `bach-dung`, `anh-trung`. `temperature` từ 0.3–1.2, `seed` từ 0–100000. Đây là thông số biến thiên của bộ TTS, không đảm bảo giọng địa phương hoặc nhịp nói cụ thể. Muốn chỉnh cách phát âm, nhịp ngắt, lựa chọn từ miền Tây thì sửa lời thoại trình bày ở `dialogue.py` (không thay quy luật DCL), rồi nghe và đánh giá.

Mẫu nghe đã chọn trên trang công khai là tệp thử giọng riêng, được ghi rõ là mẫu minh họa; không có tính năng giả phát mẫu này như một câu trả lời.

## Nguồn và mức độ kiểm chứng

- [DongLao-TTS](https://github.com/DongLaoAI/donglao-tts) (MIT) và [model ONNX](https://huggingface.co/DongLao/DongLao-TTS-v1-onnx) (MIT), preset nam thuộc vùng Nam. Theo model card, preset là giọng tổng hợp chứ không phải sử dụng giọng nhân vật thật.
- [Manifest tệp thực thi đã kiểm SHA-256](voice-manifest.json); revision `2208bf6ac92f4677afdfef1c64a14078ddcc7d54`, package `donglaotts[onnx]==1.1.1`.
- Đã tạo WAV thực cục bộ CPU 24 kHz mono, cả mẫu lời thoại mới và câu trả lời do DCL giao tiếp tạo. Không tuyên bố độ tự nhiên hoặc vùng phương ngữ đã được nghiệm thu.
- [VieNeu-TTS v3](https://github.com/pnnbao97/VieNeu-TTS) cũng có preset vùng Nam, local TTS và hỗ trợ fine-tune; chưa thử trong bản này. Không dùng dịch vụ v4 độc quyền.
- Muốn giọng riêng đúng Tây Nam Bộ, thu bộ câu có quyền sử dụng và có người nói bản địa đồng ý, có dữ liệu kiểm thử độc lập về thanh điệu, phát âm, nhịp và độ tự nhiên. Không tự nhân bản giọng người thật hoặc lấy bản thu bên ngoài làm mẫu. Chưa huấn luyện một mô hình mới hay tuyên bố chất giọng đạt độ chín.

Hình ảnh: chân dung minh họa Mặt Trời tạo từ mẫu nhân vật người dùng cung cấp, không phải ảnh một người thật hoặc hình chiếu trực tiếp; chỉ chuyển định dạng WebP để phục vụ trang.
