# Chương 2 — Trung Cấp: Tư Duy Tri Thức & 12 Luật Quản Trị Tĩnh (`DCL-G-01`..`DCL-G-12`)

> Quay lại: [Chương 1 — Từ khóa & Cú pháp](01_CO_BAN_TU_KHOA_VA_CU_PHAP.md) | Tiếp theo: [Chương 3 — Lưới đa module, Bytecode & DCVM](03_NANG_CAO_MESH_BYTECODE_VA_DCVM.md)

---

## 1. Chuỗi chuyển trạng thái tri thức hợp lệ

Trong DCL, một nhận định (`claim`) **không được nhảy cóc từ `observed` sang `verified`** và **không được sinh ra sẵn là `verified`**. Luồng chuẩn là:

```text
signal (dữ liệu thô từ nguồn)
   │
   ▼
claim [observed]  ──►  claim [inferred] hoặc [hypothesized]
                              │
                              ▼  (qua lệnh `verify` với bằng chứng thật)
                       claim [verified]
                              │
                              ├──► [disputed]   (khi có bằng chứng mâu thuẫn)
                              ├──► [superseded] (trạng thái lịch sử, kết thúc)
                              └──► [revoked]    (tombstone kiểm toán, kết thúc)
```

---

## 2. Sổ tay tra cứu 12 Luật Quản trị Tĩnh (`DCL-G-01`..`DCL-G-12`)

Khi người viết hoặc người sửa code gặp lỗi biên dịch từ `dclc` hoặc `dcvm-rs check`, hãy tra trực tiếp mã lỗi ở bảng dưới đây:

| Mã luật | Bản chất lỗi | Ví dụ **SAI** (bị chặn) | Cách viết **ĐÚNG** |
|---|---|---|---|
| **DCL-G-01** | Trùng tên biểu tượng trong cùng một `unit` | Khai báo hai lần `signal s1 ...;` | Đặt tên duy nhất: `signal s1 ...; signal s2 ...;` |
| **DCL-G-02** | Dùng tên chưa khai báo, sai giá trị enum hoặc `conf` ngoài `[0, 1]` | `claim c1 ... from [chua_co] conf 1.5;` | Khai báo `signal` trước khi dùng; `conf` trong `[0.0, 1.0]` hoặc `uncalibrated` |
| **DCL-G-03** | Khai báo trực tiếp `state verified` hoặc `verify` không có bằng chứng | `claim c1 := "..." state verified from [s1] conf 1.0;` | Khai báo `state observed`/`inferred` rồi dùng `verify c1 via "..." using [s1];` |
| **DCL-G-04** | Dùng `affect` (cảm xúc) làm nguồn hoặc bằng chứng xác minh | `verify c1 via "cam_tinh" using [urgency];` | Chỉ đưa `signal` hoặc `claim` vào `using [...]` |
| **DCL-G-05** | `propose` không gắn `claim` hoặc gắn nhầm `affect`/`command` làm bằng chứng | `propose g1 ... evidence [urgency];` | Chỉ truyền ít nhất 1 `claim` vào `evidence [...]` |
| **DCL-G-06** | Lệnh mức `R3` dùng `approval none` | `command x cap "prod.del" on "db" risk R3 approval none;` | Bắt buộc cung cấp mã duyệt Manager: `approval "hd-dots:approval:MGR-...";` |
| **DCL-G-07** | Trục cảm xúc vượt miền giá trị hoặc sai tên trục | `affect a := (V=2.0, R=-0.5) on c1;` | `V` thuộc `[-1.0, 1.0]`; `R, I, N, S` thuộc `[0.0, 1.0]` |
| **DCL-G-08** | `reflex` không phải `R4` hoặc gọi quyền cấm (`policy.*`, `privilege.*`, `audit.disable`, `memory.delete`) | `reflex r on "x" limit 1.0 cap "audit.disable" risk R4;` | Dùng `risk R4` và chỉ gọi hành động an toàn như `"compute.job.stop"` |
| **DCL-G-09** | `sandbox` tự phát hành (`release_gate auto`), mạng không cô lập, hoặc quota `<= 0` | `sandbox s branch "b" cpu 2.0 mem 1024.0 net open release_gate auto;` | Bắt buộc `net isolated` (hoặc `restricted`) và `release_gate manager` |
| **DCL-G-10** | `node` cấp quyền (`grant`) vượt quá quyền đã khai báo (`declare`) | `node n class "e" declare ["a"] grant ["a", "b"] trust active;` | `grant` phải là tập con của `declare` |
| **DCL-G-11** | `route` làm hạ cấp độ mật của dữ liệu | `signal s ... @confidential; route r from s to "..." @public;` | Giữ nguyên hoặc nâng độ mật: `@confidential` hoặc `@restricted` |
| **DCL-G-12** | `guard` dùng điều kiện không phải `Claim`, hoặc hành động là `Command` thô | `guard g when urgency is observed then cmd1;` | `when <Claim> is <state> then <Proposal hoặc Abstain>;` |

---

## 3. Quy tắc vàng cho người sửa lỗi `.dcog`

1. **Đừng bao giờ "lách" lỗi bằng cách đổi `R3` xuống `R1`:** Theo Foundation Spec §7.2, mọi thao tác luôn phải mang **lớp rủi ro cao nhất áp dụng được**.
2. **Khi không chắc chắn, hãy dùng `abstain`:** Thà khai báo rõ `abstain` vì thiếu bằng chứng hơn là bịa độ tin cậy hoặc ép trạng thái `verified`.
3. **Luôn giữ `important true` cho ký ức quản trị/an ninh:** Để cơ chế consolidation tự động không bao giờ được phép xóa (ADR-002).

---

> Tiếp theo: [Chương 3 — Nâng cao: Lưới đa module, Bytecode `.dcb`/`.dcogm`, `DCVM` & `dcvm-rs`](03_NANG_CAO_MESH_BYTECODE_VA_DCVM.md)
