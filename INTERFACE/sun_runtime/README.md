# Mặt Trời 0.4 · Lõi vận hành bền vững

**Mở rộng 0.5:** [Môi trường tổng hợp và kết nối MCP chung](ENVIRONMENT.md), giữ nguyên kho 0.4.

Phòng giao tiếp trên máy riêng nay có thể hoạt động theo đồng hồ mà không cần bấm nút; mỗi nhịp là một lần thực thi DCL có kiểm chứng và lưu SQLite. Không thay thế DCL bằng Python: Python chỉ đặt lịch, quản lý tiến trình, luồng đồng thời và lưu trữ.

## Chạy

Từ thư mục gốc (Python 3.11+; Windows, Linux):

```bash
python -m INTERFACE.sun_dashboard --interactive --state-db sun-state.sqlite --tick-seconds 60
```

Mở http://127.0.0.1:8765/. Dùng một tệp trạng thái riêng tư, không chia sẻ hay commit lên GitHub. Có thể thêm `--voice-model-dir ./voice-model` nếu đã cài mô hình giọng theo [hướng dẫn](../sun_dashboard/VOICE.md).

- Khi chương trình đang chạy, đồng hồ cấp một khung **không có mẫu cảm nhận** mỗi 60 giây (tùy chỉnh 1–3600 giây). Không tự bịa cảm biến, không có nhạc, video hay 3D.
- Tín hiệu thủ công được nhận và kiểm tra mã trạng thái trước khi chạy; cũ thì từ chối, tải trạng thái mới rồi thử lại. Chỉ một tiến trình chủ sở hữu truy cập kho trong chế độ này.
- Ctrl+C đóng chương trình và dừng đồng hồ, không thay đổi trạng thái đã cam kết. Khởi động lại cùng tệp tiếp tục **đúng danh tính, lịch sử và ký ức**. Thời gian tắt máy không tạo nhịp bù.
- Nút **Dừng phiên** là dừng DCL không đảo ngược, vẫn giữ dữ liệu. Không tự tạo lại nhân vật hay cấp thêm tài nguyên khi cạn. Giới hạn 64 khung hoạt động + một khung dừng; đây là giai đoạn thử nghiệm có giới hạn, không phải vận hành vô hạn.
- Khởi động lại có kiểm hash, chuỗi nhật ký và replay toàn bộ; lỗi kho, khác chương trình, khác hợp đồng hoặc một chủ khác đang chạy thì từ chối. Lỗi ghi khi chạy ngừng đồng hồ, không tiến trạng thái. Sao lưu tệp khi đã đóng tiến trình; không xóa tệp khóa trong lúc sử dụng.

## Tiêu chí nghiệm thu

| Yêu cầu nhân vật | Bằng chứng |
|---|---|
| Danh tính và trí nhớ | SQLite cùng ID sau crash/khởi động lại, biên nhận không nhân đôi, DCVM nhớ bước trước. |
| Đồng hồ và nhu cầu | Mỗi nhịp dùng DCL-Life; bảo toàn tài nguyên, nghỉ/cạn theo quy tắc, unknown nếu không có cảm nhận. |
| Nhiệm vụ được kiểm chứng | DCL-Mission thực hiện tiếp qua khởi động lại; so sánh biên nhận và tiêu chí, không báo hoàn thành nếu thiếu. |
| Quyền kiểm soát | Một chủ tiến trình, lệnh cũ bị từ chối, dừng vĩnh viễn, giới hạn thời gian và dữ liệu; không kết nối agent hoặc thiết bị ngoài. |
| Minh bạch giao diện | Trang cục bộ đọc trạng thái đang chạy; trạng thái lỗi/mất kết nối được hiển thị, replay vẫn tách riêng. |

```bash
python -m unittest TESTS.test_sun_runtime -v
```

Giới hạn: dấu thời gian dẫn lịch không được coi là bằng chứng cảm biến; đồng hồ chỉ chạy khi tiến trình sống. ID ở kho cục bộ không phải danh tính được xác thực trên mạng; hash phát hiện sai lệch, không chống người có quyền sửa toàn bộ kho. Mô phỏng nguồn lực không phải y học. Giọng tổng hợp không chứng minh ý thức. GitHub Pages vẫn chỉ xem lại; MCP mặc định vẫn phiên riêng; 0.5 có chế độ đọc chung cục bộ chọn rõ. Chưa triển khai máy chủ internet, nhận cảm biến thật, vận hành không giới hạn, nhận khách hoặc tự giao quyền. Các cổng production hiện hữu không được bỏ qua.
