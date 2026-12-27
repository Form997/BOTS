# HAI ĐẤT DOTS

**Tên giao tiếp tiếng Việt: Mặt Trời · tên kỹ thuật: Sun.**

**Nghiên cứu hệ thống trí tuệ số có khả năng cảm nhận, duy trì trạng thái, suy luận từ bằng chứng và hoàn thành nhiệm vụ trong giới hạn được cấp.**

![DCL 3.0](https://img.shields.io/badge/DCL-3.0-087E8B?style=flat-square) ![Sun 0.5](https://img.shields.io/badge/Sun-0.5%20%7C%20Experimental-E5A823?style=flat-square) ![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square) ![Rust](https://img.shields.io/badge/Rust-Native%20DCL-B7410E?style=flat-square) [![GitHub Actions](https://img.shields.io/badge/CI-Xem%20kết%20quả-2EA44F?style=flat-square)](https://github.com/Form997/BOTS/actions)

[Trang web Sun](https://form997.github.io/BOTS/) · [Chạy Sun](#chạy-sun) · [Kết nối MCP](INTERFACE/sun_mcp/README.md) · [Công nghệ](#công-nghệ) · [Bản đồ mã nguồn](#bản-đồ-mã-nguồn) · [Lộ trình](#lộ-trình) · [Tài liệu kỹ thuật](#tài-liệu-kỹ-thuật)

> **Chủ dự án:** HAI ĐẤT | **Trạng thái:** nghiên cứu Local-First. Sun là thực thể mô phỏng có quy luật thực thi được, chưa phải sinh vật, ý thức hay hệ thống được chứng minh vượt Agent. Không dùng 3D, video hoặc kết nối agent thật trong Sun.

**Chân dung cục bộ** — Chạy `python INTERFACE/avatar_bridge.py` để mở [giao diện video](DOCUMENTATION/PORTRAIT_VIDEO.md). Xem [mô phỏng cơ thể](ARCHITECTURE/EMBODIED_HUMAN_FOUNDATION.md) và [kiểm tra bytecode DCL](ARCHITECTURE/DCL_ADMISSION_3.0.md). Trình dựng video cần cấu hình riêng.

## Sun làm được gì?

| Chức năng | Cách hoạt động |
|---|---|
| 🌱 Duy trì tồn tại | Cảm nhận môi trường, cân bằng nguồn lực, nghỉ, phục hồi, dừng khi cạn. |
| 🎯 Thực hiện nhiệm vụ | Đề xuất, phạm vi thử nghiệm, ngân sách, kế hoạch, kiểm điều kiện sống trước mỗi bước. |
| 🔎 Kiểm chứng kết quả | Ghi quan sát tổng hợp, đối chiếu tiêu chí; chưa đạt thì không báo thành công. |
| 💾 Lưu và tiếp tục | Đồng hồ cục bộ chạy DCL, lưu SQLite đúng ID, khôi phục trạng thái và ký ức khi mở lại. |
| 🔌 Giao tiếp MCP | Nhiều client cục bộ cùng đọc đúng Mặt Trời đã cam kết; quyền thay đổi vẫn riêng chủ runtime. |

## Chạy Sun

**Người mới:** [mở trang Sun](https://form997.github.io/BOTS/) để xem ba kịch bản tổng hợp đã chạy bằng VM. GitHub Pages chỉ phát lại kết quả; không vận hành Sun trực tuyến. Để chạy VM trên máy riêng cần Git và Python 3.11+, không cần GPU:

```bash
git clone https://github.com/Form997/BOTS.git
cd BOTS
python -m INTERFACE.sun_dashboard
```

Mở `http://127.0.0.1:8765/`, chọn kịch bản rồi bấm **Chạy lại VM cục bộ**. Để giao tiếp và vận hành theo đồng hồ, lưu trạng thái qua khởi động lại:

```bash
python -m INTERFACE.sun_dashboard --interactive --state-db sun-state.sqlite --tick-seconds 60 --environment recovery
```

Chỉ chạy khi chương trình đang mở; giới hạn 64 khung hoạt động và lệnh dừng riêng. Không tạo nhịp khi tắt máy. Chọn rõ môi trường tổng hợp phục hồi; không phải số đo thật. [Môi trường và MCP chung 0.5](INTERFACE/sun_runtime/ENVIRONMENT.md) · [Lõi bền vững 0.4](INTERFACE/sun_runtime/README.md) · [Giao diện và giọng Mặt Trời](INTERFACE/sun_dashboard/README.md).

**DCL-Life 0.1 — chạy vòng đời:**

```bash
python -m DCL.life compile DCL/life/examples/sun.dclife -o sun.dcll
python -m DCL.life run sun.dcll DCL/life/examples/day.json -o sun-trace.json
python -m DCL.life replay sun.dcll sun-trace.json
```

Kết quả: Sun chạy 50 bước mô phỏng, lưu trạng thái và sự kiện trong `sun-trace.json`. Xem [hướng dẫn giao nhiệm vụ, kiểm chứng và tiếp tục](DCL/life/README.md) để chạy DCL-Mission.

**Kiểm chứng Sun 0.3 bằng một lệnh:**

```bash
python -m unittest -v TESTS.test_sun_cognition.SunCognitionTests.test_real_vm_verified_replay_only_and_durable_observations
```

**Kỹ thuật viên:** từ thư mục gốc, kiểm tra đầy đủ hệ thống:

```bash
python DCL/dcl_build.py
python -m unittest discover -s TESTS -v
python SECURITY/release_gate.py
cargo test --manifest-path DCL/dcvm-rs/Cargo.toml
```

Lệnh `cargo` cần Rust; không bắt buộc khi chỉ dùng Sun. [Kết quả CI](https://github.com/Form997/BOTS/actions): 34 mô-đun DCL, 152 bài kiểm thử Python ở mốc Sun 0.3; giao diện bổ sung kiểm tra dữ liệu và HTTP. DCL-Life 19, DCL-Mission 20, nhận thức Sun 20 kiểm thử. Kiểm thử không đồng nghĩa với phê duyệt phát hành.

## Công nghệ

| Ngôn ngữ / lớp | Vai trò |
|---|---|
| [DCL 3.0](DCL/README.md) · `.dcog` | Ngôn ngữ nhận thức và quản trị, biên dịch DCLB/3.0, liên kết DCLM/0.1. |
| [DCL-Life 0.1](ARCHITECTURE/DCL_LIFE_SPEC_0.1.md) · `.dclife` | Quy luật vòng đời và tài nguyên, bytecode DCLL/0.1. |
| [DCL-Mission 0.1](ARCHITECTURE/DCL_MISSION_SPEC_0.1.md) · `.dcltask` | Hợp đồng nhiệm vụ và tiêu chí chấp nhận, bytecode DCLT/0.1. |
| Python / Rust | Compiler, VM tham chiếu, máy thực thi native cho DCL 3 và kiểm thử. Ngôn ngữ của dự án không bị thay thế bằng Python/Rust. |

## Bản đồ mã nguồn

| Khu vực | Thư mục |
|---|---|
| Ngôn ngữ và thực thể Sun | [`DCL/`](DCL/) · [`DCL/life/`](DCL/life/) |
| Nền tảng, tín hiệu và nhận thức | [`CORE/`](CORE/) · [`NEURAL_SYSTEM/`](NEURAL_SYSTEM/) |
| Ký ức, độ nổi bật và trí tuệ | [`MEMORY/`](MEMORY/) · [`AFFECT/`](AFFECT/) · [`INTELLIGENCE/`](INTELLIGENCE/) |
| Kết nối mô hình, thiết bị, hạ tầng | [`MODEL_GATEWAY/`](MODEL_GATEWAY/) · [`INTERFACE/`](INTERFACE/) · [`INFRASTRUCTURE/`](INFRASTRUCTURE/) |
| Sandbox, quản trị và bảo mật | [`SANDBOX/`](SANDBOX/) · [`SECURITY/`](SECURITY/) |
| Tài liệu và kiểm thử | [`ARCHITECTURE/`](ARCHITECTURE/) · [`DOCUMENTATION/`](DOCUMENTATION/) · [`TESTS/`](TESTS/) |

Các lớp trên là bản đồ kiến trúc, không phải tuyên bố mọi thành phần đã hoàn thiện. Giao diện 3D/video cũ không phải hướng phát triển Sun.

## Lộ trình

| Mốc | Nội dung | Trạng thái |
|---|---|---|
| 0.1 | Ngôn ngữ sự sống số, compiler, VM và Sun | 🟢 MERGED · [PR #5](https://github.com/Form997/BOTS/pull/5) |
| 0.2 | Điều kiện sống, hợp đồng nhiệm vụ, kiểm chứng, replay | 🟢 MERGED · [PR #6](https://github.com/Form997/BOTS/pull/6) |
| 0.3 | [DCVM, bằng chứng replay và ký ức có định danh](ARCHITECTURE/SUN_COGNITION_SPEC_0.3.md) | 🟢 MERGED · [PR #7](https://github.com/Form997/BOTS/pull/7) |
| 0.4 | MCP thử nghiệm, phòng giao tiếp, đồng hồ và định danh bền vững | 🟢 TESTED (local) |
| 0.5 | Môi trường tổng hợp có đối chứng, MCP cục bộ cùng danh tính | 🟢 TESTED (local) |
| Sau 0.5 | Nguồn cảm nhận được phép, vòng đời nguồn lực và nhiệm vụ mới, kết nối bảo mật production | 🟡 PLANNED |

Đề xuất → Manager duyệt → sandbox → kiểm thử → đánh giá độc lập → duyệt phát hành. Không tự gộp và không tự nâng quyền. Quan sát, suy luận, giả thuyết và kiến thức đã kiểm chứng phải tách biệt; affect không phải bằng chứng. Manager giữ quyền sửa, thu hồi, khôi phục và dừng. Không truy cập cảm biến/thiết bị thật mặc định. Production vẫn bị chặn bởi ODR-001/004/005/006/007.

## Tài liệu kỹ thuật

- [Kiến trúc tổng thể](ARCHITECTURE/MASTER_ARCHITECTURE_0.1.md) · [Thư mục đặc tả](ARCHITECTURE/)
- [Giáo trình DCL V3](DOCUMENTATION/DCL_TEXTBOOK/README.md) · [Kiểm chuẩn 6 trụ cột](DOCUMENTATION/DCL_6_PILLARS_CONFORMANCE.md)
- [DCL-First](DOCUMENTATION/DCL_FIRST_RULE.md) · [Hồ sơ phát hành V3](DOCUMENTATION/RELEASE_CANDIDATE_3.0.0-rc1.md)
- [Bài thử Sun](DCL/life/examples/sun.dclife) · [Nhiệm vụ mẫu](DCL/life/examples/recovery.dcltask) · [Đối chiếu dự án liên quan](DOCUMENTATION/SUN_RELATED_WORK.md)

**Đóng góp:** thay đổi nhỏ có kiểm thử và nguồn gốc rõ, không commit bí mật, dữ liệu cá nhân hoặc dữ liệu chưa có quyền. Phiên bản phá vỡ tương thích phải có hướng dẫn chuyển đổi.

**Giấy phép:** Chủ dự án chưa chọn giấy phép mã nguồn mở chung; các quyền vẫn thuộc chủ sở hữu bản quyền tương ứng.
