# Sun 0.3 · Nhận thức và ký ức có nguồn gốc

**Chủ dự án:** HAI ĐẤT · **Profile:** Local-First thử nghiệm · **Phụ thuộc:** DCL-Life 0.1, DCL-Mission 0.1, DCVM 3.0.

## 1. Hợp đồng ba tầng

```text
DCL-Life (trạng thái sống đã commit)
   → DCL-Mission (đề xuất, consent local, bước, biên nhận, tiêu chí)
   → replay toàn bộ trace, kiểm artifact/consent/bằng chứng
   → DCL 3: signal → claim observed → claim inferred → verify replay
              → abstain khi thiếu chứng cứ bên ngoài
              → recall + memory episodic (M_BANK)
   → SQLite Sun: định danh + bằng chứng + nhật ký vòng đời
```

Đây là kết nối thật với compiler DCLB/3.0 và DCVM Python tham chiếu, không gọi LLM, không dùng Python để giả kết quả VM. Quy luật nhận thức được viết trong [sun_cognition_bridge.dcog](../NEURAL_SYSTEM/sun_cognition_bridge.dcog), đăng ký trong dots.dcog.json. Compiler/VM gốc vẫn được sử dụng; đây không thay thế DCL 3.0. [cognition.py](../DCL/life/cognition.py) là cầu nối kiểm chứng, driver SQLite và CLI.

## 2. Quan sát không phải sự thật

Trace trước khi nhập phải chạy lại từ đúng bytecode .dcll, .dclt, bản đồng ý thử nghiệm cục bộ và frame đầu vào. Tất cả receipt và trạng thái phải trùng canonical; trace sửa rồi tính lại hash vẫn không đạt nếu không khớp replay.

Mỗi receipt đã kiểm tra tạo unit DCL cố định từ literal dữ liệu ràng buộc vào template được đăng ký. Khi build chung template chạy fixture minh họa trình biên dịch, **không** là phép đo. Bridge sử dụng đúng 10 opcode theo thứ tự: hai signal, recall, hai claim, verify, abstain, guard, memory, halt. Không cho nhập chương trình DCL tùy ý, không có command, agent, delegation hoặc giao tiếp ngoài.

- E_BANK: claim observation có state **observed**, confidence uncalibrated và nguồn receipt; giữ nguyên observed.
- Một claim riêng **inferred** mô tả phép đối chiếu receipt với replay đã chạy. Chỉ claim kỹ thuật này đi qua verify của DCVM sang **verified**, với procedure `sun_exact_mission_replay_v1` và hai source ID ràng buộc. DCVM không tự gọi kiểm chứng vật lý; host đã thực hiện replay trước khi nạp unit.
- A_BANK không tham gia xác minh. Guard kích hoạt abstain đối với kết luận thực tế bên ngoài. Không gắn state verified cho cảm nhận mô phỏng hoặc tuyên bố tri thức về thế giới.
- M_BANK ghi episodic, important=true, observed. Recall nạp lại tối đa 32 ký ức active gần nhất của cùng thực thể đã lưu, không đưa archived/revoked vào VM.

Kết quả gồm nguồn synthetic_environment, tick, field/value, hash snapshot, ID quan sát, ID/nguồn phép verify, opcode count và hash bytecode. Mỗi ID claim/memory transient từ DCVM là ID của lần thực thi; vault ánh xạ đến ID ký ức bền vững. Không sử dụng claim đã nhớ làm bằng chứng xác minh độc lập. Chưa suy luận tổng quát, chưa kết hợp bằng chứng thực nghiệm hoặc nhận thức tự chủ như AGI.

## 3. Định danh và nguồn gốc

Một file vault chứa một thực thể UUID canonical, tên từ artifact và hash DCL-Life. Mỗi run có nhãn cục bộ không chứa thông tin riêng và ID hash theo entity+label, binding với mission/consent. Mỗi bước đã capture có memory ID bền vững theo run ID + step. Source ID theo run+receipt; ID verify theo run+trace SHA. Đặt lại nhãn để biểu diễn một lần thử khác; giữ nhãn để nối cùng vòng đời/nhiệm vụ. Nối trace chỉ được thêm input vào cuối prefix cũ với cùng artifact/consent; không hồi quy hay phân nhánh cùng một lần chạy. Nếu lifecycle đã dừng, không nối.

Ký ức lưu episode bao gồm receipt, entity/run, mã artifact và hash trace tại thời điểm nhập; provenance kiểm tra lại đối với receipt của trace mới nhất và toàn bộ lịch sử hash run. Bằng chứng không được sửa khi đã lưu. Trace mới có thể thêm ký ức, không tạo lại bước cũ; import lại cùng trace không tăng nhật ký. Lưu cả receipt đã capture của nhiệm vụ chưa đạt nếu có, không giả định mission thành công.

## 4. Vòng đời và lưu trữ

SQLite dành riêng cho Sun, không đổi hoặc ghi đè DB của các hệ thống khác; profile/schema version 1. Run, memory và nhật ký nhập commit nguyên tử bằng transaction SQLite. Khi bất kỳ kiểm tra DCVM thất bại, rollback toàn bộ run/memory của lần nhập đó; profile mới có thể vẫn tồn tại mà chưa có run. Namespace riêng tránh dùng nhầm dữ liệu cũ của HAI ĐẤT DOTS.

Ký ức important không có lệnh xóa tự động. Duy trì ba trạng thái:

- active → archived (người vận hành chỉ định rõ, ghi lý do).
- archived → active (khôi phục rõ ràng).
- active/archived → revoked (thu hồi; terminal, không phục hồi từ lệnh import).
- Recall mặc định chỉ active; lịch sử/dấu vết vẫn tồn tại trong DB, **không phải xóa vật lý**.

Mỗi thay đổi cần `--operator`, `--reason`, `--confirm-local`. Đây là nhãn/xác nhận thao tác cục bộ, không phải xác thực danh tính Manager, không cấp quyền ngoài hệ thống. Bảo vệ file bằng quyền hệ điều hành; không công khai database hoặc trace. Không có đồng bộ nhiều node, mã hóa dữ liệu ở trạng thái nghỉ, PKI/KMS, MFA, thiết bị thật hay kết nối agent. Không tự cấp quyền hoặc chạy nền.

Journal hash chain kiểm thứ tự, dữ liệu, projection trạng thái của các bảng và provenance receipt. Verify đọc nhất quán một snapshot SQLite, và import/lifecycle ghi dưới transaction khóa ghi ngắn. Scope recall yêu cầu đúng entity ID; đây là kiểm tra phạm vi logic trong môi trường local, không phải authentication. Hash không phải chữ ký, người có quyền ghi cả DB có thể viết lại toàn bộ lịch sử. Verify chỉ kiểm toàn vẹn cục bộ; phép replay thật cần các artifact và consent gốc, nên người vận hành phải giữ chúng riêng. Giới hạn 128 run, 2048 memory, 4 MiB trace/run, 64 MiB tổng trace, 32 memory recall mỗi unit DCL; không tuyên bố chứng nhận production.

## 5. Nghiệm thu

| Kiểm thử | Kết quả yêu cầu |
|---|---|
| Bridge thực chạy unit DCL và parse/compile artifact | E_BANK observed và chỉ replay verified, abstain ngoài đời, M_BANK observed |
| Nhập prefix, đóng DB, mở lại, tiếp tục | Identity giữ nguyên, ID bước cũ không đổi; DCVM recall ký ức cũ |
| Lặp nhập, phân nhánh, lùi trace, đổi artifact hoặc approval | Không trùng; từ chối thay đổi lịch sử |
| Không có quan sát hợp lệ hoặc manager stop trước capture | Không sinh ký ức giả |
| Archive / restore / revoke | Nhập lại không sống lại bản revoked; không recall archived/revoked |
| Giả trace, sửa payload/journal, lỗi ở receipt thứ hai | Từ chối hoặc rollback, không nhập một phần |
| Scope sai / DB khác / giới hạn recall | Từ chối hoặc giới hạn đúng |

Chạy [20 kiểm thử riêng](../TESTS/test_sun_cognition.py) và toàn suite. Đây là mốc **TESTED** khi CI đạt, không phải VALIDATED/RELEASED; DCL-Life/Mission cũ giữ nguyên syntax và VM. Các công việc tiếp theo: nhận thức có nhiều nguồn độc lập, xung đột bằng chứng, quản trị định danh và vòng đời có xác thực, môi trường xã hội mô phỏng. [Đối chiếu dự án liên quan](../DOCUMENTATION/SUN_RELATED_WORK.md).
