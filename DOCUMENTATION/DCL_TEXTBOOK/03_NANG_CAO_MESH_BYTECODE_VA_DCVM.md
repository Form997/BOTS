# Chương 3 — Nâng Cao: Lưới Đa Module, Bytecode `.dcb`/`.dcogm`, `DCVM` & `dcvm-rs`

> Quay lại: [Chương 2 — Tri thức & 12 Luật Quản trị](02_TRUNG_CAP_TRI_THUC_VA_QUAN_TRI.md) | [Mục lục Giáo trình](README.md)

---

## 1. Đường đi của một chương trình `.dcog` từ mã nguồn đến máy ảo

```text
  file.dcog (Mã nguồn ngôn ngữ DCL 0.3)
      │
      ▼  Lexer + Parser + Static Governance Validator (DCL-G-01..12)
  Cognitive IR (dcl-ir/0.1, có SHA-256 ir_digest)
      │
      ▼  Bytecode Compiler (Stage-0 dclc.py hoặc Stage-1 Rust dcvm-rs)
  file.dcb (DCLB/0.3 — Magic "DCLB" + Constant Pool + Opcodes + SHA-256 32B)
      │
      ▼  Multi-Unit Linker (sắp xếp tô-pô theo `use`, chặn thiếu & chặn vòng lặp)
  dots.dcogm (DCLM/0.1 — 1 file gói nhị phân duy nhất niêm phong SHA-256)
      │
      ▼  Thực thi trên DCVM (Stage-0) hoặc dcvm-rs (Stage-1 native Rust)
  E_BANK | A_BANK | G_BANK | M_BANK + SQLite WAL AuditLog (chuỗi băm SHA-256)
```

---

## 2. Kiến trúc 4 Bank thanh ghi tách biệt trong `DCVM`

| Bank | Lưu trữ | Quy tắc cách ly phần cứng-giả lập |
|---|---|---|
| **`E_BANK`** | `Signal`, `Claim`, `Abstain` | Nguồn sự thật & bằng chứng duy nhất mà `OP_VER_CLM` và `OP_GUARD` được phép đọc. |
| **`A_BANK`** | `AffectVector (V, R, I, N, S)` | **Cách ly vật lý khỏi `E_BANK`**: nếu bytecode cố đưa thanh ghi `A_BANK` vào `OP_VER_CLM`, `DCVM` kích hoạt `DclVmTrap` ngay lập tức. |
| **`G_BANK`** | `Proposal`, `Command`, `Reflex`, `Sandbox`, `Node`, `Use`, `Route`, `Guard` | Tách bạch đề xuất và lệnh thực thi; lệnh `R2`/`R3` phải qua `AuthorizationEngine` và phê duyệt của Manager. |
| **`M_BANK`** | `MemoryRecord` | Ghi bền vững xuống `MemoryStore` hoặc `SqliteMemoryStore` (WAL), bảo vệ ký ức `important=true`. |

---

## 3. Bảng đầy đủ 15 Opcode nhị phân của `DCLB/0.3` (`.dcb`)

| Mã Hex | Mnemonic | Câu lệnh `.dcog` tương ứng | Bank đích |
|---|---|---|---|
| `0x10` | `OP_REG_SIG` | `signal` | `E_BANK` |
| `0x11` | `OP_NEW_CLM` | `claim` | `E_BANK` |
| `0x12` | `OP_SET_AFF` | `affect` | `A_BANK` |
| `0x13` | `OP_VER_CLM` | `verify` | `E_BANK` |
| `0x14` | `OP_PROPOSE` | `propose` | `G_BANK` |
| `0x15` | `OP_STG_CMD` | `command` | `G_BANK` |
| `0x16` | `OP_ING_MEM` | `memory` | `M_BANK` |
| `0x17` | `OP_REG_RFX` | `reflex` | `G_BANK` |
| `0x18` | `OP_NEW_SBX` | `sandbox` | `G_BANK` |
| `0x19` | `OP_REG_NOD` | `node` | `G_BANK` |
| `0x1A` | `OP_ABSTAIN` | `abstain` | `E_BANK` |
| `0x1B` | `OP_USE_MOD` | `use` | `G_BANK` |
| `0x1C` | `OP_ROUTE` | `route` | `G_BANK` |
| `0x1D` | `OP_GUARD` | `guard` | `G_BANK` |
| `0xFF` | `OP_HALT` | Kết thúc chương trình | Control |

---

## 4. Sổ tay dòng lệnh thực hành đầy đủ

### 4.1. Dùng bộ công cụ Stage-0 (`dclc.py`, `dcl_build.py`, `dcl_repl.py`)
```bash
# Biên dịch 1 file .dcog -> .dcb
python DCL/dclc.py compile NEURAL_SYSTEM/cns_orchestrator.dcog -o build/cns_orchestrator.dcb

# Giải mã opcode của file .dcb
python DCL/dclc.py disasm build/cns_orchestrator.dcb

# Chạy file .dcb trên DCVM (tùy chọn --db để lưu bền vững SQLite)
python DCL/dclc.py run build/cns_orchestrator.dcb --db dots.sqlite

# Gỡ lỗi từng lệnh (in trạng thái E/A/G/M tại từng bước pc)
python DCL/dclc.py trace build/cns_orchestrator.dcb

# Biên dịch & xác minh toàn bộ monorepo theo dots.dcog.json
python DCL/dcl_build.py

# Đóng gói toàn bộ lưới thành 1 file duy nhất .dcogm và khởi động
python DCL/dclc.py bundle build/dcb -o build/dots.dcogm
python DCL/dclc.py boot build/dots.dcogm --db dots.sqlite

# Mở REPL tương tác để gõ thử câu lệnh .dcog trực tiếp
python DCL/dcl_repl.py
```

### 4.2. Dùng trình biên dịch & máy ảo Native Rust Stage-1 (`dcvm-rs`, 0 crate ngoài)
```bash
cargo test --manifest-path DCL/dcvm-rs/Cargo.toml
cargo build --release --manifest-path DCL/dcvm-rs/Cargo.toml

DCL/dcvm-rs/target/release/dcvm-rs check NEURAL_SYSTEM/dots_mesh_boot.dcog
DCL/dcvm-rs/target/release/dcvm-rs compile NEURAL_SYSTEM/dots_mesh_boot.dcog -o build/rust_boot.dcb
DCL/dcvm-rs/target/release/dcvm-rs verify build/rust_boot.dcb
DCL/dcvm-rs/target/release/dcvm-rs boot build/dots.dcogm
```

### 4.3. Kiểm định 6 trụ cột, quét bí mật & đo hiệu năng
```bash
python SECURITY/release_gate.py
python TESTS/dcl_benchmark.py
python -m unittest discover -s TESTS -v
```

---

## 5. Quy trình chuẩn để thêm 1 module `.dcog` mới vào dự án

1. Tạo file `<PHÂN_HỆ>/<tên_module>.dcog` tuân thủ cú pháp Chương 1 & 12 luật Chương 2.
2. Đăng ký đường dẫn file vào mảng `"modules"` trong [dots.dcog.json](../../dots.dcog.json).
3. Nếu module tham gia khởi động toàn lưới, thêm `use <tên_unit> as <bí_danh>;` vào [NEURAL_SYSTEM/dots_mesh_boot.dcog](../../NEURAL_SYSTEM/dots_mesh_boot.dcog).
4. Chạy `python SECURITY/release_gate.py`, `python TESTS/dcl_benchmark.py`, và `python -m unittest discover -s TESTS -v` — tất cả phải xanh 100% trước khi commit và push.
