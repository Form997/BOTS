# Giáo Trình Ngôn Ngữ Lập Trình DCL (`.dcog`) — Từ Cơ Bản Đến Nâng Cao

> **Dành cho:** Người đọc hiểu hệ thống • Người viết module `.dcog` mới • Người sửa lỗi và bảo trì HAI ĐẤT DOTS  
> **Phiên bản ngôn ngữ:** DCL `3.0.0` • Mã máy `DCLB/3.0` (`.dcb`) • Gói lưới `DCLM/0.1` (`.dcogm`) • Máy ảo `DCVM/3.0` & `dcvm-rs 3.0.0`

---

## Mục Lục Giáo Trình

| Chương | Nội dung | Phù hợp cho |
|---|---|---|
| **[Chương 1 — Cơ bản: Từ điển toàn bộ từ khóa & Cú pháp](01_CO_BAN_TU_KHOA_VA_CU_PHAP.md)** | Giải thích đầy đủ **100% từ khóa, ký hiệu, kiểu dữ liệu và 14 câu lệnh** của DCL từ đầu đến cuối, có ví dụ minh họa từng lệnh. | Người mới đọc & người bắt đầu viết `.dcog` |
| **[Chương 2 — Trung cấp: Tư duy Tri thức & 12 Luật Quản trị (`DCL-G-01..12`)](02_TRUNG_CAP_TRI_THUC_VA_QUAN_TRI.md)** | Sơ đồ chuyển trạng thái sự thật, tách biệt cảm xúc khỏi bằng chứng, bảng lỗi **SAI → ĐÚNG** cho đủ 12 luật trình biên dịch. | Người viết & người sửa lỗi `.dcog` |
| **[Chương 3 — Nâng cao: Lưới đa module, Bytecode `.dcb`/`.dcogm`, `DCVM` & `dcvm-rs`](03_NANG_CAO_MESH_BYTECODE_VA_DCVM.md)** | Liên kết `use`/`route`/`guard`, bảng đầy đủ **15 opcode nhị phân**, kiến trúc 4 bank thanh ghi `E/A/G/M`, sổ tay dòng lệnh CLI/REPL và quy trình thêm module mới. | Kỹ sư hệ thống, người bảo trì compiler/VM |
| **[Chương 4 — DCL V2 (`2.0.0`): Đa tác tử, Tranh chấp & Truy hồi ký ức](04_V2_DA_TAC_TU_TRANH_CHAP_VA_TRUY_HOI.md)** | 4 câu lệnh V2 (`agent`, `delegate`, `dispute`, `recall`), 4 opcode mới (`0x1E..0x21`) và 3 luật quản trị tĩnh `DCL-G-13..15`. | Thiết kế hệ thống đa tác tử DCL V2 |
| **[Chương 5 — DCL V3 (`3.0.0`): Lập kế hoạch `plan`, Thu hồi `revoke` & Phản tư `reflect`](05_V3_LAP_KE_HOACH_THU_HOI_VA_PHAN_TU.md)** | 3 câu lệnh V3 (`plan`, `revoke`, `reflect`), 3 opcode mới (`0x22..0x24`), 3 luật tĩnh `DCL-G-16..18` và tự suy nghĩ/tự nhớ SQLite. | Phát triển hệ thống tự suy nghĩ DCL V3 |

---

## Lộ Trình Đọc Nhanh Theo Vai Trò

1. **Nếu bạn là Người Đọc (muốn hiểu 1 file `.dcog` đang làm gì):** Đọc Chương 1 (Mục 1–3) rồi mở xem file mẫu [thermal_guard.dcog](../../DCL/examples/thermal_guard.dcog) và [cns_orchestrator.dcog](../../NEURAL_SYSTEM/cns_orchestrator.dcog).
2. **Nếu bạn là Người Viết (muốn tạo module `.dcog` mới):** Đọc Chương 1 → Chương 2 → dùng REPL `python DCL/dcl_repl.py` để thử trực tiếp từng câu lệnh.
3. **Nếu bạn là Người Sửa / Bảo trì (debug lỗi biên dịch hoặc máy ảo):** Tra mã lỗi `DCL-G-01..12` ở Chương 2, dùng `python DCL/dclc.py trace` và bảng Opcode ở Chương 3.
