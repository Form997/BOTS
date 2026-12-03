# Chương 4 — DCL V2 (`2.0.0`): Đa Tác Tử, Tranh Chấp Tri Thức & Truy Hồi Ký Ức

> Quay lại: [Chương 3 — Lưới đa module, Bytecode & DCVM](03_NANG_CAO_MESH_BYTECODE_VA_DCVM.md) | [Mục lục Giáo trình](README.md)

DCL V2 (`DCLB/2.0`, `DCVM/2.0`, `dcvm-rs 2.0.0`) giữ tương thích ngược 100% với toàn bộ 22 module V1 và bổ sung **4 câu lệnh thế hệ mới**, **4 opcode nhị phân (`0x1E`..`0x21`)** và **3 luật quản trị tĩnh mới (`DCL-G-13`..`DCL-G-15`)**.

---

## 1. Bốn câu lệnh mới của DCL V2

### 15) `agent` — Khai báo tác tử con có ngân sách & sandbox (`OP_REG_AGT = 0x1E`)
```text
agent <tên> role "<vai_trò>" cap ["<quyền_1>", ...] budget <số> sandbox <isolated|restricted>;
```
- **Luật `DCL-G-13`:** `budget` phải `> 0`, `sandbox` bắt buộc là `isolated` hoặc `restricted`, và cấm khai báo quyền vượt quyền quản trị (`policy.*`, `privilege.*`, `audit.disable`, `memory.delete`).

### 16) `delegate` — Ủy quyền tác vụ có bằng chứng cho tác tử con (`OP_DELEGATE = 0x1F`)
```text
delegate <tên> to <tên_agent> task "<mô_tả>" evidence [<claim_1>, ...] risk <R0..R4>;
```
- **Luật `DCL-G-14`:** Phải trỏ tới một `Agent` đã khai báo, có ít nhất 1 `Claim` làm bằng chứng, và **cấm ủy quyền tự động mức `R3`** (tác vụ `R3` bắt buộc dùng `propose` để trình Manager).

### 17) `dispute` — Khai báo mâu thuẫn tri thức trực tiếp (`OP_DISPUTE = 0x20`)
```text
dispute <tên> between [<claim_a>, <claim_b>] reason "<lý_do>";
```
- **Luật `DCL-G-15`:** Cả 2 toán hạng phải là 2 `Claim` khác nhau. Khi chạy trên `DCVM/2.0`, cả 2 claim lập tức chuyển sang trạng thái `disputed` và liên kết chéo nhau trong `E_BANK`.

### 18) `recall` — Truy hồi ký ức theo phạm vi quyền (`OP_RECALL = 0x21`)
```text
recall <tên> from "<phạm_vi_quyền>" class <episodic|semantic|procedural|affective>;
```
- Chạy trực tiếp trên `MemoryStore` / `SqliteMemoryStore` theo đúng phân quyền `CNS-AC-10`, lưu danh sách ID truy hồi vào `M_BANK`.

---

## 2. Chương trình mẫu DCL V2 thực tế trong kho mã nguồn
- [NEURAL_SYSTEM/v2_multi_agent_council.dcog](../../NEURAL_SYSTEM/v2_multi_agent_council.dcog) — Hội đồng đa tác tử xử lý mâu thuẫn cảm biến.
- [NEURAL_SYSTEM/v2_avatar_vr_world.dcog](../../NEURAL_SYSTEM/v2_avatar_vr_world.dcog) — Phối hợp tác tử lập kế hoạch cử động 3D/VR + truy hồi ký ức phiên làm việc.
