# Chương 1 — Cơ Bản: Từ Điển Toàn Bộ Từ Khóa & Cú Pháp DCL (`.dcog`)

> Quay lại: [Mục lục Giáo trình](README.md) | Tiếp theo: [Chương 2 — Tri thức & 12 Luật Quản trị](02_TRUNG_CAP_TRI_THUC_VA_QUAN_TRI.md)

---

## 1. Cấu trúc tổng thể của một file `.dcog`

Mỗi file `.dcog` là một **đơn vị nhận thức có phiên bản (`unit`)**. Mọi câu lệnh đều kết thúc bằng dấu chấm phẩy `;`, chú thích bắt đầu bằng dấu `#`.

```text
# Chú thích bắt đầu bằng dấu #
unit ten_module v0.3.0 {
    # Các câu lệnh DCL nằm bên trong cặp ngoặc nhọn { ... }
}
```

### Quy ước ký hiệu & giá trị cơ bản
| Thành phần | Dạng viết | Ví dụ | Ý nghĩa |
|---|---|---|---|
| Tên định danh (`IDENT`) | Chữ cái/số/`_`/`-` | `rack_temp`, `cns_guard` | Tên biến/biểu tượng trong `unit` |
| Chuỗi (`STRING`) | `"..."` | `"Rack 01 qua nhiet"` | Nội dung văn bản, ID nguồn, điều kiện |
| Số (`NUMBER`) | Số nguyên hoặc thực | `0.92`, `-0.8`, `8192.0` | Độ tin cậy, trục cảm xúc, giới hạn tài nguyên |
| Phiên bản (`VERSION`) | `vMAJOR.MINOR.PATCH` | `v0.3.0` | Phiên bản ngữ nghĩa của `unit` |
| Độ mật (`CLASSIF`) | `@<mức>` | `@public`, `@internal`, `@confidential`, `@restricted` | Phân loại bảo mật dữ liệu (Foundation §5) |
| Gán nội dung | `:=` | `claim c1 := "...";` | Gán mệnh đề, vector cảm xúc hoặc nội dung ký ức |
| Danh sách | `[a, b]` | `[rack_temp, fan_rpm]` | Danh sách nguồn, bằng chứng hoặc quyền |

---

## 2. Bảng từ điển đầy đủ 100% các nhóm từ khóa giá trị

### 2.1. Bảy trạng thái tri thức (`EpistemicState`)
| Từ khóa | Nghĩa tiếng Việt | Ghi chú quan trọng |
|---|---|---|
| `observed` | Quan sát trực tiếp | Dữ liệu thu trực tiếp từ cảm biến/tín hiệu |
| `inferred` | Suy luận | Suy ra từ quan sát hoặc tri thức trước đó |
| `hypothesized` | Giả thuyết | Giả thuyết ứng viên, chưa được kiểm chứng |
| `verified` | Đã xác minh | **Cấm khai báo trực tiếp**; chỉ đạt được qua lệnh `verify` |
| `disputed` | Đang tranh chấp | Có bằng chứng mâu thuẫn |
| `superseded` | Đã bị thay thế | Có bản ghi mới hơn thay thế (vẫn giữ lịch sử) |
| `revoked` | Đã thu hồi | Trạng thái kết thúc (tombstone kiểm toán) |

### 2.2. Năm lớp rủi ro (`RiskClass`)
| Từ khóa | Mức rủi ro | Yêu cầu quyền |
|---|---|---|
| `R0` | Chỉ đọc | Quyền đọc trong phạm vi cho phép |
| `R1` | Cục bộ, đảo ngược được | Cấp quyền theo phạm vi + ghi audit |
| `R2` | Tác động ngoài / đáng kể | Cần phê duyệt hoặc chính sách định sẵn |
| `R3` | Trọng yếu (phát hành, bảo mật, chi phí) | **Bắt buộc có phê duyệt Manager** (cấm `approval none`) |
| `R4` | Phản xạ an toàn khẩn cấp | Chỉ dùng cho `reflex` giới hạn đã duyệt trước |

### 2.3. Bốn lớp ký ức (`MemoryClass`) & Năm trục cảm xúc (`AffectVector`)
- **Lớp ký ức:** `episodic` (sự kiện theo thời gian), `semantic` (khái niệm/sự thật), `procedural` (quy trình/kỹ năng), `affective` (siêu dữ liệu nổi bật cảm xúc).
- **Năm trục cảm xúc `A = (V, R, I, N, S)`:**
  - `V` (Valence — tích cực/tiêu cực): từ `-1.0` đến `1.0`
  - `R` (Arousal — mức kích hoạt/khẩn cấp): từ `0.0` đến `1.0`
  - `I` (Importance — tầm quan trọng): từ `0.0` đến `1.0`
  - `N` (Novelty — độ mới lạ): từ `0.0` đến `1.0`
  - `S` (Significance — ý nghĩa dài hạn): từ `0.0` đến `1.0`

---

## 3. Toàn bộ 14 câu lệnh của ngôn ngữ DCL 0.3

### 1) `signal` — Khai báo tín hiệu đầu vào
```text
signal <tên> : <loại_tín_hiệu> from "<source_id>" @<độ_mật>;
```
Ví dụ:
```text
signal rack_temp : telemetry from "hd-dots:node:sensor-rack-01" @internal;
```

### 2) `claim` — Khai báo nhận định tri thức
```text
claim <tên> := "<mệnh_đề>" state <trạng_thái> from [<nguồn_1>, ...] conf <số | uncalibrated>;
```
Ví dụ:
```text
claim temp_obs := "Nhiet do vuot 85C" state observed from [rack_temp] conf 0.92;
claim risk_inf := "Nguy co qua nhiet" state inferred from [temp_obs] conf uncalibrated;
```

### 3) `affect` — Gắn vector cảm xúc tính toán (tách khỏi sự thật)
```text
affect <tên> := (V=<số>, R=<số>, I=<số>, N=<số>, S=<số>) on <tên_claim>;
```
Ví dụ:
```text
affect urgency := (V=-0.8, R=0.95, I=0.9, N=0.4, S=0.85) on risk_inf;
```

### 4) `verify` — Xác minh một `claim` lên trạng thái `verified`
```text
verify <tên_claim> via "<tên_quy_trình>" using [<bằng_chứng_1>, ...];
```
Ví dụ:
```text
verify risk_inf via "dual_sensor_crosscheck_v1" using [rack_temp, temp_obs];
```

### 5) `abstain` — Từ chối kết luận khi thiếu bằng chứng
```text
abstain <tên> when "<điều_kiện_thiếu>" reason "<lý_do>";
```
Ví dụ:
```text
abstain no_fan_data when "fan_sensor == missing" reason "Thieu cam bien quat phu.";
```

### 6) `propose` — Đề xuất mục tiêu (tách biệt với thực thi)
```text
propose <tên_mục_tiêu> outcome "<kết_quả_mong_muốn>" when "<điều_kiện_hoàn_thành>" risk <R0..R4> evidence [<claim_1>, ...];
```

### 7) `command` — Chuẩn bị lệnh hành động có kiểm soát quyền
```text
command <tên_lệnh> cap "<quyền_cần>" on "<đích>" risk <R0..R4> approval <"<mã_duyệt>" | none>;
```

### 8) `memory` — Ghi vào hệ thống ký ức có quản trị
```text
memory <tên> class <episodic|semantic|procedural|affective> scope "<phạm_vi>" important <true|false> := "<nội_dung>";
```

### 9) `reflex` — Phản xạ an toàn khẩn cấp giới hạn (`R4`)
```text
reflex <tên> on "<ngưỡng_kích_hoạt>" limit <số> cap "<hành_động_an_toàn>" risk R4;
```

### 10) `sandbox` — Khai báo môi trường thử nghiệm tự cải tiến cô lập
```text
sandbox <tên> branch "<nhánh_thử>" cpu <số> mem <số> net <isolated|restricted> release_gate manager;
```

### 11) `node` — Khai báo node ngoại vi (PNS) theo nguyên tắc quyền tối thiểu
```text
node <tên> class "<loại_node>" declare ["<quyền_khai_báo>", ...] grant ["<quyền_được_cấp>", ...] trust <active|offline|quarantined|revoked>;
```

### 12) `use` — Nhập phụ thuộc từ một `unit` `.dcog` khác
```text
use <tên_unit_khác> as <bí_danh>;
```

### 13) `route` — Định tuyến tín hiệu/nhận định sang `unit` khác (bảo toàn độ mật)
```text
route <tên_tuyến> from <signal_hoặc_claim> to "<đích_unit>" @<độ_mật>;
```

### 14) `guard` — Luật điều kiện tri thức (chỉ kích hoạt `Proposal` hoặc `Abstain`)
```text
guard <tên_luật> when <tên_claim> is <trạng_thái_tri_thức> then <tên_propose_hoặc_abstain>;
```

---

> Tiếp theo: [Chương 2 — Trung cấp: Tư duy Tri thức & 12 Luật Quản trị (`DCL-G-01..12`)](02_TRUNG_CAP_TRI_THUC_VA_QUAN_TRI.md)
