# HAI ĐẤT DOTS — Lộ trình hoàn thiện sau V3

## 1. Lõi ngôn ngữ và công cụ
| Hạng mục | Trạng thái | Tiêu chí nghiệm thu |
|---|---|---|
| Đặc tả DCL | Có bản 0.1 và giáo trình V3, quy cách admission V3 bổ sung | Đặc tả lexer/EBNF, kiểu, 21 statement và 22 opcode nhất quán với cả compiler |
| Admission | Đề xuất đã có regression test | toàn bộ mô-đun trong dots.dcog.json compile/boot; từ chối fixture sai cả hai toolchain; SHA-256 không phải chữ ký |
| Native DCVM | Có verifier, disassembler và bộ đếm | Mọi opcode có trạng thái thực nghiệm phù hợp Python; đối chiếu trên fixture, lưu bền, quyền/audit |
| Runtime thật | Stage-0 có service SQLite/manager và bridge local | Ràng buộc procedure bằng phép đo thật; điều phối plan có điều kiện, rollback, không chạy lệnh chưa phê duyệt |

## 2. Trợ lý cá nhân
- Hội thoại: bản local theo luật/heuristic, tùy chọn model gateway, không phải mô hình đã huấn luyện. Tiếp theo tách text do model tạo khỏi bằng chứng; cấu hình model/thông tin gửi rõ ràng, đo recall và hồi quy tiếng Việt.
- Bộ nhớ: kiểm tra provenance, quyền theo scope, sửa/xóa/xuất/sao lưu dữ liệu do người dùng quản lý; không gửi bộ nhớ ra mạng mặc định.
- Tác vụ: từ ý định tới đề xuất có bằng chứng, kế hoạch, phê duyệt và hậu kiểm; công cụ thật chỉ trong sandbox và theo capability cụ thể. Đánh giá theo tình huống thất bại, không chỉ demo.
- Giao diện local avatar: bảo vệ phiên local, xác minh Origin/Host, nhập liệu có giới hạn, không tự bật cảm biến và không tự đánh dấu thao tác minh họa là thực tế.

## 3. Trước production
ODR-001 DB đa nút, ODR-004 MFA, ODR-005 KMS, ODR-006 chữ ký artifact, ODR-007 mTLS/PKI; cần ADR, test có thể tái lập, đánh giá bảo mật độc lập, kiểm thử khôi phục, phê duyệt Manager. Không bỏ gate hoặc tự biến thử nghiệm thành phát hành.

Mỗi đợt nâng cấp giữ DCL-first: chính sách/logic nhận thức thuộc .dcog; Python/Rust dùng cho compiler/VM/storage boundary và test. Không sửa cú pháp gốc hoặc thay hệ ngôn ngữ chỉ vì chưa có tài liệu bên ngoài.
