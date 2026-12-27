# Giao diện Sun 0.3

Hai chế độ, cùng dữ liệu thử nghiệm, không kết nối môi trường thật:

| Chế độ | Thực thi |
|---|---|
| GitHub Pages | Trình xem tương tác ba kịch bản tổng hợp đã chạy bằng DCL-Life, Mission và DCVM. Phát lại, tạm dừng, tua khung, xem tài nguyên, nhiệm vụ, ký ức và nhật ký. Không chạy Python trên GitHub Pages. |
| Cục bộ | `python -m INTERFACE.sun_dashboard` từ thư mục gốc; mở `http://127.0.0.1:8765/`. Nút **Chạy lại VM cục bộ** thực thi lại kịch bản bằng compiler/VM hiện có và kho SQLite tạm. Sau đó giao diện xem kết quả vừa chạy. Không phải vòng đời nền liên tục. |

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

Máy chủ chỉ lắng nghe loopback, cho phép đúng năm tệp tĩnh và hai API thử nghiệm; POST chỉ nhận tên kịch bản cố định từ cùng origin. Không nhận mã nguồn tùy ý, đường dẫn dữ liệu, bí mật hay tác vụ ngoài. Không dùng máy chủ này để triển khai public. Không 3D, video hoặc agent khách thật.
