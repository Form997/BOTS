# DCL-Mission 0.1 · Mốc Sun 0.2

**Manager:** HAI ĐẤT | **Nguồn:** `.dcltask` | **Bytecode:** `DCLT/0.1` (`.dclt`)

## 1. Hai hệ thống

Không đánh đồng trạng thái **đang sống và có khả năng hoạt động** với **đã hoàn thành nhiệm vụ**.

| Hệ duy trì tồn tại — DCL-Life | Hệ nhiệm vụ — DCL-Mission |
|---|---|
| Danh tính thực thể, nguồn lực hữu hạn, cảm nhận | Mục tiêu, phạm vi, kế hoạch, ngân sách |
| Điều kiện cân bằng, hồi phục, dừng | Điều kiện để mỗi bước được phép thực hiện |
| Trạng thái được commit theo từng tick | Biên nhận quan sát, tiêu chí chấp nhận |
| Không tạo tài nguyên tùy ý; quyền dừng của host | Không sửa trạng thái sống, không vượt quyền |
| Trace và replay của vòng đời | Trace, replay/tiếp tục không lặp kết quả |

Một thực thể mô phỏng có thể tiếp tục tồn tại khi nhiệm vụ chờ, thất bại hoặc đã xong. Các biến nguồn lực là đại lượng kỹ thuật trừu tượng, không phải thông số sinh lý người. Hệ không có ý thức hay sự sống sinh học được chứng minh.

## 2. Bám README và kiến trúc DCL hiện tại

| Nhiệm vụ chính của DOTS trong README gốc | Mốc này | Mốc chưa làm |
|---|---|---|
| Perceive signals (CNS/PNS) | Khung môi trường tổng hợp; cảm nhận thiếu = unknown | Thiết bị thật có quyền, nguồn gốc/tính mới tín hiệu |
| Reason over evidence | Biên nhận typed `observed` gắn SHA trạng thái sống; không giả verified | Liên kết E_BANK, suy luận/phản biện/verify bằng DCL 3 |
| Manage long-term memory | Trace cục bộ replay được, bằng chứng đã ghi có thứ tự | Kho nhớ bền vững, vòng đời, thu hồi và quyền riêng tư |
| Propose goals | Compiler tạo đề xuất, scope, ngân sách và bước trước khi chạy | Sun tự đề xuất và lập kế hoạch bằng DCL |
| Bounded research/improvement | Một nhiệm vụ quan sát có 2 bước; 1 bước mỗi tick, có deadline, kiểm định | Nghiên cứu đa môi trường và sandbox cho thử nghiệm mới |
| Approved interfaces | Local-observation only; thủ tục consent riêng | Xác thực Manager/KMS, ủy quyền, thu hồi, PNS thật; không mời Agent |

**Tách propose/command theo tinh thần DCL-FIRST:** Nguồn .dcltask chứa điều kiện, kế hoạch và tiêu chí. Python chỉ hiện thực compiler, VM, kiểm tra cấu trúc dữ liệu và checksum và CLI; không có quy luật riêng về Sun nhúng trong Python. DCL-Mission là toolchain đồng hành thử nghiệm, chưa là mô-đun .dcog, chưa sửa DCLB/3.0 hoặc DCVM. Không đưa biên nhận cảm nhận thành claim verified và không dùng affect để xác minh.

## 3. Grammar và ví dụ

Mỗi câu lệnh một dòng, chú thích `#`, tên như DCL-Life. Thứ tự chính xác:

```ebnf
mission = "mission 0.1" name newline,
          "scope local_observation" newline,
          "budget ticks" integer "work" integer newline,
          "requires" bool_expr newline,
          step, { step },
          "accept when" bool_expr newline ;
step    = "step" name "when" bool_expr "capture" sensor_name newline ;
```

```dcltask
mission 0.1 RecoverySurvey
scope local_observation
budget ticks 20 work 2
requires reserve >= 3 and hydration >= 2 and known(warmth)
step baseline when tick >= 1 capture warmth
step recovery when tick >= 5 capture warmth
accept when baseline > 70 and recovery <= 70
```

Đọc biến trong requires và điều kiện step theo kiểu của DCL-Life, từ snapshot đã commit. capture chỉ có thể lấy cảm nhận hợp lệ của sensor khai báo, không thể đọc resource, trạng thái cảm xúc hoặc gán kết luận làm bằng chứng. accept chỉ dùng giá trị capture theo mã bước, phải tham chiếu đủ các bước; không được dùng tick hoặc biến ngoài. Chấp nhận khi tất cả các bước đã ghi và biểu thức đúng. Chưa có chuỗi, hàm I/O, mạng, command hoặc self-modification.

## 4. Vận hành và giới hạn quyền

### 4.1 Đề xuất và phê duyệt thử nghiệm

Artifact DCLT mang mã nguồn+IR, SHA-256 payload và mã SHA-256 toàn bộ bytecode DCL-Life tương ứng. Kiểm tra magic, checksum, JSON canonical, biên dịch lại nguồn và so artifact giống tuyệt đối. Đề xuất chứa hash hai artifact, danh tính nhiệm vụ, phạm vi, ngân sách và tên các bước.

Lệnh `approve-local` ghi **sự đồng ý thử nghiệm cục bộ** với nhãn người chạy; không phải chữ ký hay bằng chứng xác thực Manager. Không tự tạo phê duyệt lúc run. Run yêu cầu bản ghi khớp toàn bộ đề xuất, kể cả scope và ngân sách. Bản ghi có checksum chứ không có PKI; người có quyền ghi file có thể tạo bản ghi mới. Vì vậy chỉ dùng cho mô phỏng local; quyền thực hành thật, danh tính Manager, thu hồi chữ ký và production vẫn là cổng chưa triển khai. Bản ghi không phải thông tin đăng nhập và không mở quyền truy cập bất cứ hệ thống ngoài nào.

### 4.2 Chạy một tick và bảo vệ sự tồn tại

Frame JSON có `senses` (object) và tùy chọn `manager_stop` Boolean; stop=true không được đồng thời đưa quan sát. Tất cả frame được xét hợp lệ trước, kể cả đuôi không chạy vì dừng. Tick mô phỏng không phải thời gian thực. Host phải chạy LifeVM trước, nếu tick thất bại không ghi kết quả nhiệm vụ. Mission VM chỉ đọc snapshot commit, không thay đổi resource/state hoặc kích thích LifeVM.

DCL-Life được nhận vào mốc này phải khai báo `state resting 0..1`. Với từng snapshot mới:

1. Nếu lifecycle đã dừng hoặc host yêu cầu stop: nhiệm vụ chưa terminal chuyển stopped, không chạy bước.
2. Nếu hết ngân sách tick: timeout; ở tick cuối cùng vẫn được phép hoàn thành nếu thực sự đạt.
3. Nếu resting=1 hoặc requires không đúng (false/unknown), pause; ghi một sự kiện chuyển pause mỗi đoạn, không diễn giải sự vắng mặt của emit rest là hồi phục.
4. Nếu đủ điều kiện, rời pause và xét **duy nhất bước tiếp theo**. Điều kiện sai/unknown hoặc sensor chưa biết: chờ. Nếu đúng và giá trị hiện có, ghi biên nhận. Một capture tốn một đơn vị quota công việc (không phải năng lượng vật lý); biên dịch từ chối ngân sách ít hơn số bước.
5. Khi bước cuối đã ghi, kiểm accept trên dữ liệu capture. Nếu đúng: completed một lần, nếu sai: rejected. Nếu lỗi biểu thức: failed. Các trạng thái terminal không chạy hay phát hoàn thành thêm, kể cả tiếp tục trace.

Một task đã terminal không chặn vòng đời chạy tiếp. Stop của host được ghi trong trace mà không tăng tick. Trace đã có lifecycle dừng không được resume. Không có cơ chế tự phục hồi sau stop. Không tự ý nâng ngân sách. Mọi lần chạy lại chỉ dựng từ cùng chương trình và frame đã lưu, không phải lặp các side effects thật. Mỗi trace gắn cùng bản consent và đề xuất đã được kiểm tra. Chỉ một thực thể, một nhiệm vụ, giới hạn 1000 tick, 16 bước, 64 KiB nguồn, 1 MiB IR payload và 32 MiB trace.

### 4.3 Bằng chứng, tiếp tục và kiểm thử

Mỗi biên nhận gắn mã bước, tick, tên sensor, value, SHA-256 snapshot sống, `epistemic_state: observed` và nguồn `synthetic_environment`. Nó chứng minh kết quả của một lần mô phỏng xác định, không xác minh nhiệt độ ngoài đời. Không có I/O bên ngoài. Trace hash không phải chữ ký.

Replay chạy lại LifeVM + MissionVM, kiểm toàn bộ kết quả, không nhận checkpoint tùy ý. Resume xác minh trace cũ rồi nối frame và replay lịch sử; kiểm tra terminal để không tạo hai lần sự kiện hoàn thành. Mốc này không lưu trữ có xác thực, không có hệ thống đồng thời, crash-safe transaction hoặc dedup ngoại vi. Lần sau cần cơ chế persistent IDs trước khi thực hiện hành động có hậu quả thực.

| Kịch bản nghiệm thu | Kết quả |
|---|---|
| 8 frame warmth=90, 12 frame warmth=50 | Capture baseline tick 1; nghỉ tick 5–16; recovery và completed tick 17 |
| Tick 15–16 không emit rest nhưng resting=1 | Không chạy công việc; pause không lặp |
| Host stop tick 0 hoặc giữa đoạn nghỉ | Không completed; không mở lại |
| Cảm nhận unknown, acceptance sai, hết deadline | Không báo hoàn thành |
| Resume qua checkpoint giữa pause hoặc sau completed | Kết quả trùng replay, completed đúng một lần |
| Sửa artifact/IR, approval, sensor hoặc trace | Từ chối |
| So với LifeVM đơn độc | Snapshot vòng đời trùng từng tick |

Xem [mã nguồn nhiệm vụ](../DCL/life/examples/recovery.dcltask), [kiểm thử](../TESTS/test_dcl_mission.py). Mốc chưa phát hành; trước khi đưa vào DCL 3 hay cấp quyền thực tế phải kiểm chuẩn riêng.
