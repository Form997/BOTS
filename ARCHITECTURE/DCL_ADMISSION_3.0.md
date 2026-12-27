# DCL 3.0 — Quy cách nạp bytecode và mesh (đề xuất kiểm chuẩn)

DCL là **DOTS Cognitive Language**, ngôn ngữ nhận thức và quản trị do HAI ĐẤT thiết kế. Các chương trình vẫn viết bằng `.dcog`; Python là trình biên dịch và DCVM tham chiếu Stage-0, Rust là bộ công cụ native Stage-1. Không thay đổi cú pháp, mã opcode hay cách phân chia E/A/G/M.

## DCLB/3.0 và DCLM/0.1
- Một artifact DCLB có header DCLB + phiên bản (3,0), độ dài pool JSON (uint32 BE), pool UTF-8, độ dài stream (uint32 BE), stream, SHA-256 cuối. Các phiên bản khác cần biên dịch lại nguồn bằng DCL 3.0, không được tự diễn giải như V3.
- Pool là mảng gồm metadata ở chỉ số 0 (tên unit, phiên bản unit, IR digest dạng hex 64 ký tự), theo sau đúng một đối tượng operand có kiểu cho từng statement. Mỗi lệnh 3 byte: opcode + chỉ số uint16 BE. Lệnh thứ n (tính từ 1) trỏ đúng constant n. Lệnh cuối duy nhất HALT trỏ 0. Không chấp nhận dữ liệu dư, key JSON trùng, số phi hữu hạn, thiếu trường hay sai kiểu. Tối đa 65.535 statement và 16 MiB/artifact trong profile phát triển.
- DCLM/0.1 là bundle có header DCLM + phiên bản (0,1), số unit uint16 BE, khối uint32 BE length + DCLB từng unit theo thứ tự topo do linker xác định, SHA-256 cuối. Từ 1 đến 65.535 unit, tối đa 128 MiB; loại unit trùng, thiếu import, vòng lặp và thứ tự sai.
- SHA-256 chỉ kiểm toàn vẹn byte, **không xác thực người phát hành**. Chữ ký bất đối xứng và khóa tin cậy thuộc ODR-006/005 chưa được phê duyệt.
- Stage-0 đọc operand theo chính AST rồi kiểm DCL-G-01..18 trước khi bắt đầu thực thi. Stage-1 đọc JSON giới hạn độ lồng, kiểm cú pháp/toán hạng và kiểm lại quy tắc native trên dạng DCL. DCL-G-03 phải tuân trạng thái chuyển tiếp của Foundation: `verify` chỉ đi từ inferred/hypothesized/disputed và cần procedure cùng nguồn. `affect` và `reflect` không được nhập hai lần cùng trục.
- Bản ghi manifest chỉ cho phép unit đã đăng ký, kiểm SHA-256 trước khi Local Live Bridge nạp; file .dcb khác còn sót trên đĩa không được tự động tham gia.

## Kiểm chứng độc lập
```sh
python DCL/dcl_build.py
python DCL/dclc.py bundle build/dcb -o build/dots.dcogm
python DCL/dclc.py boot build/dots.dcogm
cargo test --manifest-path DCL/dcvm-rs/Cargo.toml
cargo build --release --manifest-path DCL/dcvm-rs/Cargo.toml
DCL_RUST_BIN="$PWD/DCL/dcvm-rs/target/release/dcvm-rs" python -m unittest discover -s TESTS -v
python SECURITY/release_gate.py
```
Trên Windows đặt biến môi trường DCL_RUST_BIN thành đường dẫn .exe tương ứng. Test đối chiếu toàn bộ mô-đun trong dots.dcog.json: thứ tự opcode, operand đã giải mã (không so SHA hai compiler vì IR digest đang tính khác nhau), thực thi Stage-0, và từ chối các fixture không hợp lệ ngay cả khi checksum khớp.

## Trạng thái và giới hạn
- Python DCVM có register/đối tượng, lưu SQLite, audit; Rust hiện xác minh cấu trúc/các quy tắc cú pháp và cung cấp **tổng đếm** ngân hàng register, chưa có đầy đủ tác động/trạng thái Foundation, SQLite, AuditLog và authorization như Stage-0.
- Cụm từ `verify` trong các mô-đun mẫu chưa đồng nghĩa với phép kiểm chứng khoa học/đo lường thực tế. Cần đăng ký procedure có bằng chứng, ràng buộc quyền, ngăn khai báo tự xác nhận; `plan` hiện là khai báo bước, chưa thực thi DAG tổng quát. `revoke` claim còn cần chuyển trạng thái và propagation được kiểm chứng; authority trong nguồn không thay thế xác thực runtime.
- Không cấp năng lực ngoài hệ thống, không thêm quyền hay khóa, không đánh dấu production approved. Đây là đề xuất thay đổi cho profile development/local-first, chờ người quản lý duyệt.
