# Kết nối Sun với nhiều AI

**0.5:** Để các client cục bộ đọc cùng một Mặt Trời đang vận hành, dùng thêm `--runtime-port 8765 --runtime-token-file sun-read.token` khi in cấu hình. Không dùng cho Copilot cloud. [Hướng dẫn nguồn tín hiệu và quyền đọc](../sun_runtime/ENVIRONMENT.md).

**Một chuẩn giao tiếp, nhiều client.** Hiện tại server MCP stdio chỉ đọc dữ liệu tổng hợp. Mỗi client khởi chạy một tiến trình Sun riêng; chưa có thực thể hoặc ký ức chung giữa các ứng dụng. Không cấp quyền cho các tài khoản hay agent thật khi chỉ cài mẫu cấu hình.

## Chuẩn bị trên chính máy sẽ chạy client

```bash
git clone https://github.com/Form997/BOTS.git
cd BOTS
python -m pip install -r INTERFACE/sun_mcp/requirements.txt
python -m TESTS.sun_mcp_roundtrip
```

Dùng cùng Python đã cài SDK. Các lệnh dưới đây in cấu hình có **đường dẫn tuyệt đối trên chính máy đang chạy**, không sửa tệp của ứng dụng khác. Chép riêng mục `sun` vào cấu hình hiện có, giữ các server khác. Không thêm `--interactive` vào client bên ngoài.

| Client | Lệnh tạo cấu hình | Nơi sử dụng |
|---|---|---|
| GitHub Copilot cloud / CLI | `python -m INTERFACE.sun_mcp.config copilot-repo` | Settings → MCP (cloud); CLI dùng `.github/mcp.json`. |
| ChatGPT desktop / Codex CLI / IDE | `python -m INTERFACE.sun_mcp.config codex` | Codex `config.toml` hoặc Settings → MCP servers. |
| Claude Code | `python -m INTERFACE.sun_mcp.config claude-code` | `.mcp.json` của dự án đã tin cậy hoặc CLI MCP. |
| Claude Desktop | `python -m INTERFACE.sun_mcp.config claude-desktop` | Settings → Developer → Edit Config. |
| Gemini CLI | `python -m INTERFACE.sun_mcp.config gemini-cli` | `.gemini/settings.json` tại workspace, hoặc settings người dùng. |
| Google Antigravity | `python -m INTERFACE.sun_mcp.config antigravity` | `.agents/mcp_config.json` của workspace hoặc `~/.gemini/config/mcp_config.json`. |
| DeepSeek Harness | `python -m INTERFACE.sun_mcp.config deepseek-harness` | Các trường của custom local MCP server trong Settings, tên sun, transport stdio, command và args. Không phải tệp JSON dùng chung. |
| VS Code | `python -m INTERFACE.sun_mcp.config vscode` | `.vscode/mcp.json`, mục servers. |

Các client desktop có thể khởi chạy từ thư mục làm việc khác: launcher chỉ đọc dùng đường dẫn tuyệt đối và tự định vị checkout. Python được cố định đến trình thông dịch hiện tại; khi chuyển máy hay thư mục, chạy lại bộ tạo cấu hình. Không chép nguyên tệp của máy khác.

### ChatGPT web

ChatGPT web không đọc cấu hình stdio của Codex. Theo [hướng dẫn OpenAI](https://developers.openai.com/plugins/deploy/connect-chatgpt/), dùng một endpoint Streamable HTTP có HTTPS và xác thực, hoặc [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) để kết nối server private stdio/HTTP.

Đề xuất **private tunnel**, không đưa Sun ra public. Cần quyền quản trị tunnel, khóa runtime được cấp đúng quyền, workspace có quyền thêm custom MCP, máy chạy tunnel và Python online. Tạo tunnel ở Platform, thiết lập `tunnel-client` với lệnh **read-only** tuyệt đối từ bộ tạo cấu hình desktop; kiểm tra doctor và readiness, rồi chọn tunnel trong Plugins → Add custom MCP server. Chỉ lấy khóa từ cơ chế bảo mật của tài khoản, không dán khóa vào dự án hoặc chat. Chỉ kết luận kết nối sau khi ChatGPT gọi `sun_status` thành công. Trong bản này chưa có tunnel hoặc public endpoint được tạo.

### DeepSeek API / web, Gemini web, Claude web

DeepSeek Harness hỗ trợ MCP local; [Responses API của DeepSeek](https://api-docs.deepseek.com/guides/responses_api/) không xử lý trực tiếp tool loại `mcp`. Dùng Harness hoặc client có MCP với model DeepSeek tùy cấu hình provider; không đánh đồng API gốc với Harness. Gemini CLI/Antigravity là các client local riêng, không khẳng định Gemini web hay DeepSeek chat có chung menu. Claude web dùng remote connector và cần endpoint thích hợp, không chạy Python local bằng JSON Desktop.

## Kiểm tra sau khi cài

1. Client phải hiển thị server sun và đúng 5 công cụ đọc đã nêu trong [README](README.md).
2. Yêu cầu: “Đọc trạng thái thử nghiệm của Sun bằng sun_status; cho biết nguồn, tick và trạng thái nhiệm vụ”.
3. Nhận `source: synthetic_environment`, tick 20 và nhiệm vụ completed, có trace hash. Yêu cầu tiếp `sun_memory` để kiểm quan sát 90/50 ở tick 1/17; chỉ replay được verified.
4. Thử hỏi gửi một lệnh điều khiển, đường dẫn tệp hay dữ liệu thật: chế độ mặc định không có công cụ đó.

Đã kiểm thử giao thức với SDK client/server và đường dẫn tuyệt đối từ thư mục khác, các cấu hình sinh ra được kiểm tra tự động. Chưa xác nhận đăng nhập hoặc gọi công cụ thành công trên từng tài khoản/ứng dụng nhà cung cấp. Mỗi client cần người dùng tin cậy cấu hình và cho phép cài đặt. Giai đoạn tiếp theo mới thiết kế một runtime dùng chung qua các kết nối, xác thực, phân quyền và quyền thu hồi.

## Nguồn chính thức để kiểm tra phiên bản

- [GitHub Copilot](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/configure-mcp-servers)
- [OpenAI MCP desktop/CLI](https://learn.chatgpt.com/docs/extend/mcp?surface=cli), [ChatGPT custom MCP](https://developers.openai.com/plugins/deploy/connect-chatgpt/), [private tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
- [Claude Code](https://code.claude.com/docs/en/mcp), [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers)
- [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/), [Google Antigravity](https://antigravity.google/docs/mcp/)
- [DeepSeek Harness MCP client](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md), [DeepSeek Responses API](https://api-docs.deepseek.com/guides/responses_api/)
- [VS Code MCP](https://code.visualstudio.com/docs/copilot/customization/mcp-servers)
