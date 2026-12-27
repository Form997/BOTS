# Sun MCP · Cổng giao tiếp thử nghiệm 0.1

MCP là **lớp giao tiếp** giữa client và công cụ Sun. DCL-Life, DCL-Mission và DCVM vẫn quyết định trạng thái. Đây không phải chatbot tổng quát, thực thể sinh học, đường truyền đến mọi agent, hay đồng hồ chạy nền liên tục.

[**Bộ cấu hình ChatGPT/Codex, Claude, Gemini, Antigravity, DeepSeek Harness, Copilot và VS Code**](CLIENTS.md)

## 1. Dùng với GitHub Copilot

[GitHub: cấu hình MCP của kho](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/configure-mcp-servers).

Sau khi mã và [workflow setup](../../.github/workflows/copilot-setup-steps.yml) vào **main**, người quản trị mở [Settings → MCP](https://github.com/Form997/BOTS/settings) của repo và chép nội dung [`.github/mcp.json`](../../.github/mcp.json) vào cấu hình MCP (giữ các server đã có nếu có). GitHub cloud agent dùng tiến trình local của môi trường đã checkout dự án. Trường `tools` chỉ cho phép năm công cụ đọc bên dưới. Cấu hình dự án cho CLI không tự đồng nghĩa cấu hình cloud đã bật. Không có token, mật khẩu, máy chủ mạng, quyền shell, sửa tệp hay agent thật.

Copilot có thể gọi các công cụ đã được bật tự động, vì vậy **không** đưa `--interactive` vào cấu hình cloud. Không công khai cổng HTTP. Chỉ kiểm chứng kết nối bằng SDK; GitHub Copilot phải được kích hoạt và kiểm tra riêng sau khi lưu cấu hình.

## 2. Client MCP cục bộ

Từ thư mục gốc:

```bash
python -m pip install -r INTERFACE/sun_mcp/requirements.txt
python -m INTERFACE.sun_mcp
```

Tiến trình đọc/ghi thông điệp MCP qua stdio, nên không có URL web để mở. Client phải chạy lệnh này từ thư mục repo hoặc dùng đường dẫn làm việc đúng. Cấu hình client chuẩn (Windows có thể dùng `python` thay `python3`):

```json
{"mcpServers":{"sun":{"command":"python","args":["-m","INTERFACE.sun_mcp"]}}}
```

| Công cụ | Kết quả |
|---|---|
| `sun_describe` | Phạm vi, chế độ, khả năng giao tiếp |
| `sun_status` | Vòng đời, nhiệm vụ, hash trace |
| `sun_memory` | Biên nhận observed, kiểm chứng replay, liên kết ký ức |
| `sun_projection` | JSON tối thiểu để HOLO-3D hiển thị, không điều khiển |
| `sun_inspect_scenario` | Kịch bản recovery, unknown hoặc stop độc lập; không đổi phiên |

## 3. Đọc cùng một Mặt Trời bền vững (0.5)

Chạy chủ runtime với `--state-db sun-state.sqlite --environment recovery --mcp-token-file sun-read.token` trong phòng giao tiếp cục bộ; dùng `--runtime-port 8765 --runtime-token-file sun-read.token` khi tạo cấu hình MCP. Không dùng `--interactive` cho client chung. Công cụ `sun_snapshot` trả cùng ID và hash trace với giao diện, không có lệnh ghi hoặc kịch bản tạo bản sao. [Cách chạy, quyền truy cập và kiểm thử](../sun_runtime/ENVIRONMENT.md).

## 4. Nhận và trả tín hiệu hai chiều phiên thử riêng (chỉ cục bộ)

Khởi động một client riêng với đối số `--interactive`. Phiên bắt đầu ở tick 0, một thực thể số có định danh giữ nguyên trong tiến trình, ngân sách 64 khung. Từ client đọc `sun_status` và dùng đúng `trace_sha256` hiện tại làm `expected_trace_sha256` trong mỗi yêu cầu. Gửi tín hiệu tổng hợp `warmth` 0–100, `food_near`, `water_near`, `greeting` là 0/1 hoặc null. Ví dụ greeting = 1 kích hoạt quy tắc DCL thật và trả sự kiện `acknowledge_greeting`; không phải một câu trả lời do mô hình ngôn ngữ sáng tạo. Tín hiệu thiếu là unknown. Yêu cầu lặp có hash cũ bị từ chối.

`sun_stop` dùng hash hiện tại để chốt dừng không thể tiếp tục trong phiên. Hai công cụ thay đổi trạng thái này không được đăng ký ở chế độ mặc định. Không phải xác thực Manager/KMS, không có mạng, không tự tạo nhiệm vụ hoặc chuyển dữ liệu thật. SQLite tạm và định danh được duy trì **trong phiên**, không tuyên bố tồn tại sau khi tiến trình tắt.

## 5. Kết nối HOLO-3D

`sun_projection` trả hợp đồng `sun-projection/0.1` gồm nguồn synthetic_environment, entity, tick, stopped, resting, reserve, hydration, warmth (null nếu chưa biết), task_phase và trace_sha256. Phối cảnh chỉ phản ánh kịch bản số. Không có quyền lệnh ngược, không phải hình chiếu quang học.

## 6. Kiểm thử

```bash
python -m unittest -v TESTS.test_sun_mcp_session
python -m TESTS.sun_mcp_roundtrip
```

Bài thứ hai chạy MCP client/server thật bằng SDK, kiểm handshake, danh sách công cụ, gửi/nhận tín hiệu DCL, id, bằng chứng, hash cũ, từ chối dữ liệu sai, dừng và không mở lại. Cấu hình được thiết kế theo [GitHub Docs](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/configure-mcp-servers) và [MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). Kiểm thử hiện dùng MCP 2025-11-25; không tuyên bố tương thích mọi phiên bản mới.
