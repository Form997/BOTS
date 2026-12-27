# DOTS – hiện thân dạng video chân thực (đề xuất V3)

Theo yêu cầu HAI ĐẤT, mặc định tại `http://127.0.0.1:8765/` là **nhân vật video kiểu camera**, không sử dụng mesh/WebGL/3D để hiển thị. Giao diện 3D lịch sử vẫn ở `/studio-3d/` để không xóa công việc cũ; không bắt buộc dùng và không tích hợp PR mesh riêng.

## Những gì hoạt động
- Mặt chính dùng ảnh thiết kế tạo sinh của nhân vật hư cấu (áo bà ba tím), và video mẫu thật đã dựng bằng mạng học máy theo lời nói, không phải mặt phẳng ảnh chuyển động giả. Mẫu là đoạn ngắn 1,216 giây, 1254×1254, 25fps, H.264/AAC. Bắt đầu bằng nhãn **ẢNH TĨNH**; người dùng chủ động chọn phát mẫu. Video có thể hơi mờ ở vùng mặt và ghép lại vùng tóc; chưa phải chất lượng điện ảnh.
- Hội thoại text kết nối DCVM/SQLite sẵn có; nút nghe chọn **giọng tiếng Việt cục bộ** nếu hệ điều hành có giọng. Không tự mở micro. Nếu optional model gateway DCL đã cấu hình thì hệ thống hội thoại vẫn tuân cấu hình đó; tầng dựng chân dung không gửi ảnh/audio/text tới mạng.
- Bộ dựng video riêng: Piper phát sinh WAV cục bộ từ câu trả lời; SadTalker tạo từng frame video, FFmpeg chuyển H.264 để phát trên trình duyệt. Chỉ chạy khi người quản lý cấu hình opt-in và người dùng bấm dựng video. Mỗi lượt tối đa 240 ký tự và 12 giây audio, 32 MiB video, một job tại một thời điểm. Không tự tải model. Dừng khẩn cấp hủy process, vô hiệu hóa video job; khôi phục thủ công. Trên Windows hủy tiến trình cha và không cho công bố kết quả job đã hủy; tiến trình con hệ điều hành có thể cần cleanup riêng.
- Lõi nhận thức, bộ nhớ, quyền và thông tin/cảm xúc vẫn theo DCL. Body simulator thuộc nhánh nền tảng riêng; video hiện chưa nhận từng frame cơ thể hay cung cấp điều khiển toàn thân.

## Kết quả thực nghiệm
Trên Linux CPU, SadTalker 256 sinh 30 frame cho đoạn WAV 1,219 giây, tổng thời gian ghi nhận trong pipeline **89,525 giây**, chưa kể cài model; chậm hơn thời gian thực. Giọng tổng hợp từ Piper voice `vi_VN-vais1000-medium`, lời mẫu mới “Chào cậu, mình là Hai Đất.” Không dùng giọng người dùng hoặc một người cụ thể để giả danh. Có kiểm tra codec, số khung, hình và âm thanh từ WAV; không tuyên bố khẩu hình chuẩn âm vị hoặc giọng Nam Bộ hoàn chỉnh.

### Nguồn kỹ thuật đã kiểm tra
- [SadTalker](https://github.com/OpenTalker/SadTalker), code đã chạy tại commit `ede53c597821f74383b1e5d4d217b1a18d36197d`. [Code license Apache-2.0](https://github.com/OpenTalker/SadTalker/blob/main/LICENSE). Mô hình sử dụng hệ số chuyển động nội bộ nhưng **đầu ra là khung hình video neural**, không hiển thị mesh 3D. Chủ sở hữu cần rà quyền checkpoint và module bên thứ ba trước khi dùng thương mại; không phân phối weight trong repo.
- [Piper TTS](https://github.com/OHF-Voice/piper1-gpl), chạy ngoài tiến trình DOTS; [model card Vietnamese](https://huggingface.co/rhasspy/piper-voices/blob/3d796cc2f2c884b3517c527507e084f7bb245aea/vi/vi_VN/vais1000/medium/MODEL_CARD), dataset VAIS-1000 CC BY 4.0; voice GitHub/HF bản pin `3d796cc2f2c884b3517c527507e084f7bb245aea`. [VAIS-1000](https://ieee-dataport.org/documents/vais-1000-vietnamese-speech-synthesis-corpus). Nội dung video dùng câu do dự án viết.
- Khi tiến tới tương tác thời gian thực: đánh giá [Ditto](https://github.com/antgroup/ditto-talkinghead) và [MuseTalk](https://github.com/TMElyralab/MuseTalk), các dự án công bố cơ chế video/khẩu hình tốc độ cao với GPU. Chưa thực nghiệm trên phần cứng của HAI ĐẤT; MuseTalk cần clip nền và kiểm tra giấy phép model/NOTICE, không chỉ license code. Nguyên mẫu hiện tại là batch.

## Thiết lập và chạy
```sh
python INTERFACE/avatar_bridge.py
```
Chạy bản ảnh tĩnh + video mẫu + chat không cần model ngoài. Bộ dựng video tùy chọn cài độc lập trong môi trường Python (không nhúng vào runtime DCL), theo tài liệu chính thức của từng dự án. Cần FFmpeg/ffprobe trên PATH và các file sau:
- `<engine>/inference.py`
- `<engine>/checkpoints/SadTalker_V0.0.2_256.safetensors`
- `<engine>/checkpoints/mapping_00109-model.pth.tar`
- `<engine>/gfpgan/weights/alignment_WFLW_4HG.pth`, `detection_Resnet50_Final.pth`
- voice Piper `.onnx` và `.onnx.json`; Python thực thi phải dùng đúng virtualenv có cả hai engine.

Bật rõ ràng:
```sh
export DOTS_PORTRAIT_ENABLE=1
export DOTS_PORTRAIT_PYTHON=/path/to/venv/bin/python
export DOTS_PORTRAIT_ENGINE=/path/to/SadTalker
export DOTS_PORTRAIT_VOICE=/path/to/vi_VN-vais1000-medium.onnx
# GPU is optional, only enable if installed and checked:
# export DOTS_PORTRAIT_GPU=1
python INTERFACE/avatar_bridge.py
```

Trên Windows dùng `$env:DOTS_PORTRAIT_ENABLE = "1"` và các đường dẫn tương ứng tới `python.exe`, engine, voice trong PowerShell. Chưa nghiệm thu Windows/TensorRT. Nếu cấu hình thiếu, UI chỉ hiển thị ảnh tĩnh và mẫu đã dựng, không giả vờ phát video trực tiếp.

Input job không ghi vào source control. MP4 sinh trong `build/portrait_jobs/`, lưu cục bộ, không công khai. Subprocess chỉ nhận allowlist biến môi trường (không truyền khóa LLM), path cố định; không dùng shell. Cầu nối bind 127.0.0.1, kiểm Host/Origin/JSON khi yêu cầu render; quá trình local engine phải do Manager cài từ nguồn tin cậy. Adapter không gửi dữ liệu ra mạng; để đòi bảo đảm offline mạnh, cấu hình firewall/sandbox egress trên máy vận hành và kiểm thử trước. Không mở cổng ra LAN/Internet.

## Cổng nghiệm thu tiếp theo
Đo GPU thật: độ trễ từ cuối câu hỏi tới khung hình đầu tiên, FPS, jitter, sync giọng–hình, so giữ mặt qua thời gian và đánh giá chủ quan. Nối ASR–DCL–TTS–neural video theo dòng thời gian thật, có pause/stop, giới hạn chi phí, quyền mic và nhãn AI. Không gọi “sống thực” theo nghĩa sinh học hoặc tự trị hoàn chỉnh.
