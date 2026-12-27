# DCL-Life 0.1 · Sun

**Chủ dự án:** HAI ĐẤT · **Trạng thái:** bản thử nghiệm Stage-0, chưa phê duyệt phát hành.

DCL-Life là ngôn ngữ đồng hành mới của DCL 3.0, dùng để mô tả sự tồn tại có trạng thái của một thực thể số trong môi trường. Sun là thực thể thử nghiệm đầu tiên (mặt sáng). Rub chỉ là tên dự kiến cho hướng nghiên cứu đối trọng sau này, chưa có thực thể Rub.

Không dùng hình 3D, ảnh, video, giọng nói, mô hình tạo sinh hay kết nối mạng. Sun vận hành bằng quy luật thực thi được: tiếp nhận cảm nhận, giữ nguồn lực, tự điều chỉnh, ghi dấu trải nghiệm, nghỉ và dừng khi không còn nguồn lực. Đây là mô phỏng tính chất sống, không phải sự sống sinh học, ý thức, cảm giác thật hoặc chẩn đoán y học.

## Chạy

Cần Python 3.11 trở lên cho compiler và VM tham chiếu; không có gói phụ thuộc ngoài thư viện chuẩn. Chạy tại gốc kho:

```bash
python -m DCL.life compile DCL/life/examples/sun.dclife -o sun.dcll
python -m DCL.life verify sun.dcll
python -m DCL.life inspect sun.dcll
python -m DCL.life run sun.dcll DCL/life/examples/day.json -o sun-trace.json
python -m DCL.life replay sun.dcll sun-trace.json
python -m unittest TESTS.test_dcl_life -v
```

Tiếp tục một vòng đời từ dấu vết đã lưu; tạo tệp more.json bằng các khung cảm nhận mới, ví dụ `[{"warmth":50,"food_near":1,"water_near":1},{}]`. Nếu thực thể đã dừng do cạn nguồn lực, không thể tiếp tục bằng lệnh này.

```bash
python -m DCL.life resume sun.dcll sun-trace.json more.json -o sun-next.json
python -m DCL.life replay sun.dcll sun-next.json
```

Dấu vết được kiểm lại toàn bộ trước khi tiếp tục; không nhận điểm lưu tùy ý. Không có tiến trình chạy nền, đồng hồ thời gian thực hay quyền truy cập cảm biến thật. Một bước thời gian chỉ là một bước tính toán.

## Các lớp

| Lớp | Tệp | Vai trò |
|---|---|---|
| Ngôn ngữ | [Đặc tả 0.1](../../ARCHITECTURE/DCL_LIFE_SPEC_0.1.md) | Cú pháp, kiểu, quy tắc, giới hạn |
| Chương trình Sun | [sun.dclife](examples/sun.dclife) | Toàn bộ quy luật vòng đời |
| Compiler / VM | [runtime.py](runtime.py) | Biên dịch, niêm phong DCLL, xác minh, thực thi |
| Kịch bản | [day.json](examples/day.json) | 50 khung môi trường tổng hợp, không phải dữ liệu đo thực |
| Kiểm thử | [test_dcl_life.py](../../TESTS/test_dcl_life.py) | Kiểm tra ngôn ngữ, chuyển trạng thái, bảo toàn nguồn lực, replay, dừng |

## Mốc nghiệm thu

1. **Mốc 0.1:** ngôn ngữ + compiler + VM + Sun độc lập. Các kiểm thử tự động phải đạt; main giữ nguyên đến khi Manager duyệt.
2. **Mốc 0.2 (thử nghiệm):** ngôn ngữ DCL-Mission, nhu cầu sống tách nhiệm vụ, tiêu chí hoàn thành và biên nhận quan sát. Chưa có kho nhớ định danh hoặc cảm biến thật.
3. **Mốc 0.3 (thử nghiệm):** cầu nối DCL 3.0, E_BANK observed/verification replay, M_BANK và SQLite có định danh, vòng đời; chưa nhận thức tự chủ hoặc cảm biến thật.
4. **Mốc 0.4 (chưa triển khai):** môi trường xã hội, giao tiếp và cửa dành cho khách giả lập. Chưa kết nối agent thật.
5. **Sau nghiệm thu từng tầng:** xem xét cơ chế thời gian thực, bản native, kiểm thử độc lập và quyền được cấp. Không vượt mốc hoặc tự gộp/phát hành.

Mốc 0.1 không sửa DCLB/3.0, DCLM/0.1, DCVM hay quyền Manager. DCL-Life không phải mô-đun .dcog, không được đăng ký giả vào lưới nhận thức cũ. Python chỉ hiện thực toolchain và test; quy luật thực thể nằm ở .dclife.

## Mốc Sun 0.2 · DCL-Mission 0.1

Ngôn ngữ nhiệm vụ riêng `.dcltask`: đề xuất → xác nhận chạy thử cục bộ → kiểm trạng thái sống → ghi bằng chứng → chấp nhận hoặc từ chối. Đặc tả và liên hệ với nhiệm vụ của README gốc: [DCL-Mission 0.1](../../ARCHITECTURE/DCL_MISSION_SPEC_0.1.md). Giữ nguyên Sun và DCLL/0.1 của mốc trước. Đây chưa phải tự lập kế hoạch hoặc trí tuệ vượt Agent; mới là thực thi nhiệm vụ theo hợp đồng kiểm chứng được.

```bash
python -m DCL.life compile DCL/life/examples/sun.dclife -o sun.dcll
python -m DCL.life.mission compile sun.dcll DCL/life/examples/recovery.dcltask -o recovery.dclt
python -m DCL.life.mission propose sun.dcll recovery.dclt
# Chỉ khi người chạy đồng ý thử nghiệm local; không phải chữ ký Manager.
python -m DCL.life.mission approve-local sun.dcll recovery.dclt --operator local_demo -o consent.json
python -m DCL.life.mission run sun.dcll recovery.dclt consent.json DCL/life/examples/recovery.json -o recovery-trace.json
python -m DCL.life.mission replay sun.dcll recovery.dclt consent.json recovery-trace.json
python -m unittest TESTS.test_dcl_mission -v
```

Kịch bản có hai quan sát (90 và 50 là **đơn vị tổng hợp**, không phải nhiệt độ thực). Sun ghi bước 1 tại tick 1, nghỉ ở tick 5–16, bước 2 và kiểm định ở tick 17. Sinh mệnh mô phỏng không đồng nghĩa với hoàn thành công việc. Manager stop, cạn nguồn lực, thiếu cảm nhận hoặc không đạt tiêu chí → không báo thành công.

Để tiếp tục vòng đời và lịch sử nhiệm vụ từ trace đã xác minh, cung cấp thêm tệp more.json gồm các frame ví dụ `[{"senses":{"warmth":50}},{}]`:

```bash
python -m DCL.life.mission resume sun.dcll recovery.dclt consent.json recovery-trace.json more.json -o next-trace.json
```

Sau mốc này, kiến trúc đích vẫn là DCL 3 cho nhận thức/bằng chứng, nhớ, đề xuất và quản trị; chưa đưa ra claim verified, chưa cấp quyền thật, chưa kết nối Agent. Các tầng phải nghiệm thu riêng.

## Mốc Sun 0.3 · DCL 3 và kho nhớ

Từ trace nhiệm vụ hợp lệ (đã tạo theo mốc 0.2), chuyển quan sát vào DCVM thật và lưu SQLite riêng. [Đặc tả mốc 0.3](../../ARCHITECTURE/SUN_COGNITION_SPEC_0.3.md) phân biệt claim observed và claim verified về replay; không gọi chúng là kiến thức đã kiểm chứng về thế giới.

```bash
python -m DCL.life.cognition ingest sun.sqlite sun.dcll recovery.dclt consent.json recovery-trace.json --run demo
python -m DCL.life.cognition status sun.sqlite
python -m DCL.life.cognition verify sun.sqlite
```

Lệnh ingest trả entity ID và memory ID. Sao chép entity ID thật vào lệnh recall (thay ENTITY_ID):

```bash
python -m DCL.life.cognition recall sun.sqlite --entity ENTITY_ID
python -m DCL.life.cognition history sun.sqlite
```

Nhập lại cùng trace hoặc nối trace với cùng nhãn `demo` không tạo trùng ký ức; dùng nhãn khác cho lần thử độc lập. Chỉ người vận hành chỉ định rõ mới archive, restore hoặc revoke (thay MEMORY_ID lấy từ ingest). Thu hồi không xóa dữ liệu vật lý và không thể mở lại bằng import.

```bash
python -m DCL.life.cognition archive sun.sqlite MEMORY_ID --operator local_demo --reason "local maintenance" --confirm-local
python -m DCL.life.cognition restore sun.sqlite MEMORY_ID --operator local_demo --reason "local restore" --confirm-local
python -m unittest TESTS.test_sun_cognition -v
```

Giữ DB, trace, artifact và consent trên máy cục bộ; không commit dữ liệu tạo ra. Chỉ các nguồn synthetic đã replay được nhận vào. ID/nhãn local không phải xác thực Manager. Không tự cấp quyền, không lấy cảm biến thật, không dùng Agent hoặc video.
