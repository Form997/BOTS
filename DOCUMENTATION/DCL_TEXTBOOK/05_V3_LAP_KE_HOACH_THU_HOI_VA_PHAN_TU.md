# Chương 5 — DCL V3 (`3.0.0`): Lập Kế Hoạch `plan`, Thu Hồi `revoke` & Phản Tư `reflect`

> **Phiên bản:** `DCL 3.0.0` • Bytecode `DCLB/3.0` • Máy ảo `DCVM/3.0` & `dcvm-rs 3.0.0`  
> **Module mẫu tham chiếu:** [`NEURAL_SYSTEM/v3_autonomous_planner.dcog`](../../NEURAL_SYSTEM/v3_autonomous_planner.dcog), [`NEURAL_SYSTEM/autonomous_dialogue.dcog`](../../NEURAL_SYSTEM/autonomous_dialogue.dcog), [`AFFECT/autonomous_affect_engine.dcog`](../../AFFECT/autonomous_affect_engine.dcog)

---

## 1. Ba câu lệnh mới trong DCL V3

### 1.1. `plan` — Lập kế hoạch đa bước có chính sách Rollback (`DCL-G-16`, `OP_PLAN 0x22`)
Khai báo một chuỗi bước thực thi gắn chặt với một mục tiêu (`propose`) đã được khai báo và bắt buộc chỉ rõ chiến lược hoàn tác (`rollback`):

```dcl
plan v3_sync_dag
    goal execute_v3_plan
    steps [
        "snapshot_sqlite_memory",
        "consolidate_semantic_facts",
        "emit_verified_subtitle_report"
    ]
    rollback "restore_sqlite_snapshot_and_halt_non_essential_adapters"
    risk R1;
```

- **Luật tĩnh `DCL-G-16`:**
  - `goal` bắt buộc phải trỏ tới một `Proposal` đã khai báo.
  - `steps` không được rỗng; `rollback` không được rỗng.

### 1.2. `revoke` — Thu hồi quyền/node/bằng chứng có kiểm toán (`DCL-G-17`, `OP_REVOKE 0x23`)
Cho phép thu hồi tường minh một `Node` hoặc `Claim` đã khai báo, bắt buộc ghi lý do và định danh thẩm quyền chuẩn (`hd-dots:manager:...` hoặc `hd-dots:service:...`):

```dcl
revoke revoke_legacy_adapter
    target legacy_adapter
    reason "Unverified raw microphone adapter revoked under Governance Principle 6"
    authority "hd-dots:manager:haidat";
```

- **Luật tĩnh `DCL-G-17`:** `target` phải là `Claim` hoặc `Node`, `reason` khác rỗng, `authority` phải có tiền tố `hd-dots:manager:` hoặc `hd-dots:service:`.
- **Hành vi máy ảo `DCVM/3.0`:** Nếu `target` là `Node` trong `G_BANK`, tự động chuyển `trust_status` sang `"revoked"` và ghi bản ghi kiểm toán `dcvm.v3.revoked` vào chuỗi băm SHA-256 `AuditLog`.

### 1.3. `reflect` — Tự phản tư cảm xúc tách biệt sự thật (`DCL-G-18`, `OP_REFLECT 0x24`)
Cho phép hệ thống tự phản tư về một `Claim` và cập nhật cảm xúc `A = (V, R, I, N, S)` trong `A_BANK` mà tuyệt đối không làm biến dạng sự thật hoặc độ tin cậy trong `E_BANK`:

```dcl
reflect planner_reflection
    on plan_ready
    affect (V=0.72, R=0.48, I=0.80, N=0.55, S=0.70)
    summary "Planning confidence grounded in verified evidence; affect kept separate from truth.";
```

- **Luật tĩnh `DCL-G-18`:** `on` phải trỏ tới một `Claim`; `V ∈ [-1.0, 1.0]`; `R, I, N, S ∈ [0.0, 1.0]`; `summary` không được rỗng.

---

## 2. Bảng Opcode DCLB/3.0 Mở Rộng (Khớp 100% Python `DCVM/3.0` & Rust `dcvm-rs 3.0.0`)

| Mã Hex | Opcode | Câu lệnh `.dcog` | Bank đích |
|---|---|---|---|
| `0x22` | `OP_PLAN` | `plan` | `G_BANK` (`g_bank_plans`) |
| `0x23` | `OP_REVOKE` | `revoke` | `G_BANK` (`g_bank_revocations`) + `AuditLog` |
| `0x24` | `OP_REFLECT` | `reflect` | `A_BANK` (`a_bank_affects`, `a_bank_reflections`) |
