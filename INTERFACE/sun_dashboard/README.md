# Không gian Mặt Trời (Sun · định danh kỹ thuật)

Các chế độ tách biệt, không kết nối môi trường thật:

| Chế độ | Thực thi |
|---|---|
| GitHub Pages | Trình xem tương tác ba kịch bản tổng hợp đã chạy bằng DCL-Life, Mission và DCVM. Phát lại, tạm dừng, tua khung, xem tài nguyên, nhiệm vụ, ký ức và nhật ký. Không chạy Python trên GitHub Pages. |
| Cục bộ (phát lại) | `python -m INTERFACE.sun_dashboard` từ thư mục gốc; mở `http://127.0.0.1:8765/`. Nút **Chạy lại VM cục bộ** thực thi lại kịch bản bằng compiler/VM hiện có và kho SQLite tạm. Sau đó giao diện xem kết quả vừa chạy. Không phải vòng đời nền liên tục. |
| Cục bộ (giao tiếp) | `python -m INTERFACE.sun_dashboard --interactive` cho phép tín hiệu chào, môi trường dịu/nóng/chưa biết và dừng. Phản hồi tiếng Việt lấy từ trạng thái SunSession/DCL của phiên cục bộ riêng, không phải phát lại. |
| Cục bộ (vận hành 0.4) | `python -m INTERFACE.sun_dashboard --interactive --state-db sun-state.sqlite --tick-seconds 60` · chạy đồng hồ, lưu và tiếp tục cùng một ID. Xem [lõi vận hành](../sun_runtime/README.md). |
| Cục bộ (môi trường 0.5) | Thêm `--environment recovery` để chạy lịch cảm nhận tổng hợp; tùy chọn `--mcp-token-file sun-read.token` cho client cục bộ đọc cùng ID. [Hướng dẫn](../sun_runtime/ENVIRONMENT.md). |

## Gặp Mặt Trời

Hình chân dung minh họa do AI tạo từ mẫu nhân vật người dùng cung cấp; chuyển WebP để tải nhanh. Đây không phải thân thể, video hay nhận dạng của người thật. Trang public giải thích trạng thái replay bằng câu tiếng Việt, hỗ trợ hỏi vài ý định có sẵn; không nhận cảm biến hoặc làm thay đổi VM. Phòng giao tiếp cục bộ khởi tạo một phiên DCL thật, có định danh trong tiến trình, lời chào tạo sự kiện `acknowledge_greeting`, dừng không tiếp tục. Các câu trả lời được soạn theo trạng thái, không dùng LLM, không tự suy diễn. Phần kỹ thuật phía dưới vẫn là bản phát lại riêng.

Nút Nghe dùng giọng Việt **cục bộ** trên thiết bị nếu có; không xác nhận vùng giọng. Có thể bật [giọng nam Nam Bộ tổng hợp ứng viên](VOICE.md) chạy offline bằng TTS thực, không nhạc và không đoạn MP3 cố định.

## Kịch bản kiểm thử

- Phục hồi: quan sát 90 tại tick 1, nghỉ nhiệm vụ từ tick 5 đến 16, quan sát 50 và hoàn thành ở tick 17. Vòng đời tiếp tục đến tick 20.
- Không biết cảm nhận: không tạo biên nhận, hết ngân sách ở tick 20.
- Manager dừng: dừng sau tick 7, không hoàn thành. Khung dừng không tăng tick.

Tất cả số liệu là đơn vị mô phỏng, không phải nhiệt độ, chỉ số sinh học hay dữ liệu bệnh nhân. SQLite tạm được xóa sau khi xuất kết quả; giao diện dùng tên bước để liên kết ký ức, không xuất định danh ngẫu nhiên của DB. Các quy tắc tồn tại, phạm vi và tiêu chí vẫn nằm ở DCL nguồn; JavaScript chỉ trình bày kết quả. Quan sát giữ observed; chỉ replay được verified.

## Kiểm chứng và bảo mật

```bash
python -m INTERFACE.sun_dashboard.export --check
python -m unittest -v TESTS.test_sun_dashboard
```

Nếu sửa DCL hay fixture, chạy `python -m INTERFACE.sun_dashboard.export` để tái tạo dữ liệu. Trace SHA là hash của bản ghi đầy đủ được VM xác minh ở bước tạo, không phải chữ ký hoặc hash của dữ liệu JSON chiếu rút gọn.

Máy chủ chỉ lắng nghe loopback, chỉ cho phép các tệp tĩnh và API thử nghiệm đã khai báo; POST chỉ nhận tên kịch bản, ý định cố định và mã trace/lời nói từ cùng origin. Không nhận mã nguồn tùy ý, đường dẫn dữ liệu, bí mật hay tác vụ ngoài. Không dùng máy chủ này để triển khai public. Không 3D, video hoặc agent khách thật.
