# Mặt Trời 0.5 · Môi trường và một danh tính

**Mục tiêu:** Nhân vật thực thi trạng thái DCL theo tín hiệu môi trường, không phải đoạn phim hoặc chỉ là hình ảnh. Đây vẫn là môi trường số tổng hợp có ngân sách, không phải sự sống sinh học, nhận thức chủ quan hay phép đo ngoài đời.

## 1. Vận hành trên máy riêng

```bash
python -m INTERFACE.sun_dashboard --interactive --state-db sun-state.sqlite --tick-seconds 60 --environment recovery --mcp-token-file sun-read.token
```

Mở http://127.0.0.1:8765/. Cùng tệp SQLite từ bản 0.4 tiếp tục đúng định danh và trace; **không đổi** mã DCL-Life, DCL-Mission, hợp đồng đã cấp hay nhãn kho. Không sửa kho bằng tay. Đóng chương trình rồi dùng đúng lệnh để tiếp tục.

| Chế độ | Nguồn tín hiệu tại mỗi nhịp |
|---|---|
| `unknown` (mặc định) | Không cấp số đo; cảm nhận unknown, nhiệm vụ không tự hoàn thành. |
| `recovery` (chọn rõ) | 8 nhịp đầu độ ấm trừu tượng 90, sau đó 50; có nguồn thức ăn và nước ảo. Không phải °C hay dữ liệu khí tượng. |

Lịch dùng **nhịp DCL đã commit**, không lấy thời gian tắt máy hay phát lại một kết quả dựng sẵn. Logic ăn, uống, nghỉ, nhiệm vụ và lưu ký ức do DCL quyết định. Tín hiệu người dùng cũng mang nguồn tổng hợp, không được gắn nhãn hồi tố là tín hiệu tự động. Chế độ môi trường là cấu hình của lần chạy hiện tại, không phải bằng chứng về nguồn từng khung cũ.

Ngân sách vẫn 64 khung hoạt động + lệnh dừng, có cạn nguồn lực và dừng không đảo ngược. Không tự đổi danh tính, không bù offline. Muốn thí nghiệm đối chứng dùng **tệp riêng** (ví dụ `control.sqlite`) và chế độ unknown; tuyệt đối không gọi đó là cùng nhân vật.

## 2. Cho MCP đọc đúng Mặt Trời đang chạy

Cài SDK một lần trong thư mục dự án:

```bash
python -m pip install -r INTERFACE/sun_mcp/requirements.txt
python -m INTERFACE.sun_mcp.config codex --runtime-port 8765 --runtime-token-file sun-read.token
```

In cấu hình để chủ máy xem và tự thêm. Có thể thay `codex` bằng `claude-desktop`, `claude-code`, `gemini-cli`, `antigravity`, `deepseek-harness` hoặc `vscode`. Cấu hình này chỉ cho client **trên cùng máy**; GitHub Copilot cloud/ChatGPT web và các API web không truy cập loopback của máy cá nhân. Không tự cấu hình tài khoản, không nhận khách hoặc cấp quyền gửi lệnh.

Mỗi tiến trình client đọc cùng một runtime đang sở hữu kho, không tạo bản sao Mặt Trời. `sun_snapshot` trả trạng thái, hình chiếu và ký ức đã xác minh cùng hash trace, tại một lần đọc nguyên tử. `sun_status`, `sun_memory`, `sun_projection` và `sun_describe` cũng chỉ đọc; nếu đồng hồ chạy giữa hai lần đọc, hash có thể khác. Không có công cụ `sun_receive_signal`, `sun_stop` hay chạy kịch bản độc lập trong chế độ chia sẻ.

Cổng HTTP chỉ loopback, kiểm Host. MCP dùng token ngẫu nhiên 256 bit đọc từ file, không ghi giá trị token vào cấu hình, không proxy hay redirect. File chỉ chủ máy đọc (POSIX mode 0600; trên Windows đặt trong thư mục riêng tư có ACL phù hợp). Không tải tệp token/SQLite lên GitHub hoặc gửi cho agent; token đã có được tái sử dụng khi restart. Để thu hồi: đóng runtime, xóa file token do mình sở hữu, mở lại để cấp mới; client cũ không tự đọc token mới, cần khởi động lại và kiểm quyền. Mỗi client pin ID và khung đã đọc; ID khác hoặc lùi revision bị từ chối. Người có token đọc được ký ức tổng hợp và ID; đây không phải MFA, xác thực Manager, KMS hay bảo mật production. Nếu mất runtime, MCP báo lỗi, **không** tự chuyển sang nhân vật mẫu.

## 3. Kiểm thử chấp nhận

```bash
python -m unittest TESTS.test_sun_environment -v
python -m TESTS.sun_mcp_roundtrip
```

- Nhịp đồng hồ thật phát tín hiệu, không có người bấm nút.
- Đối chứng unknown không có biên nhận, hết thời gian; feed phục hồi đạt hai biên nhận 90 và 50; cùng tổng tài nguyên và bằng chứng replay.
- Tắt giữa nhiệm vụ, mở lại đúng ID/hash, hoàn thành nhờ các nhịp mới. Từng biên nhận là observed tổng hợp, chỉ tính nhất quán replay được verified.
- Hai MCP client STDIO độc lập trên cùng máy đọc đúng ID và hash của HTTP browser. Không có quyền ghi, không nhận token sai, mất chủ sở hữu thì báo lỗi. Kiểm dừng/khôi phục dùng kho thử riêng.
- GitHub Pages vẫn là bản xem lại. Để hoạt động trên mạng cần chọn hạ tầng, xác thực và vòng đời nguồn lực thực; không tăng ngân sách hoặc tự reset để giả vờ sống 24/7.
