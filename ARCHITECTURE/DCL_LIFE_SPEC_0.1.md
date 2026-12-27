# DCL-Life · Đặc tả thử nghiệm 0.1

**Manager:** HAI ĐẤT | **Định dạng nguồn:** `.dclife` | **Bytecode/IR:** `DCLL/0.1` (`.dcll`)

## 1. Phạm vi và bản chất

Một thực thể có trạng thái nội tại, tiếp nhận khung môi trường, thực hiện các quy luật và giữ lịch sử có thể tái hiện. Quyền tự điều chỉnh là quyền nội bộ: không đồng nghĩa với quyền truy cập thiết bị, hệ thống thật, tiền, thông tin cá nhân hay hành động bên ngoài. Người vận hành có thể dừng VM. Không có luật nào bỏ qua lệnh dừng đó.

DCL 3.0 biểu diễn bằng chứng, nhận thức và quản trị; DCL-Life 0.1 là một ngôn ngữ con thử nghiệm với ngữ nghĩa chuyển trạng thái riêng, không phải DCL 4.0, không phải mô hình AI đã huấn luyện. DCL-FIRST áp dụng: luật thực thể đặt trong nguồn DSL; Python chỉ làm compiler/VM/CLI và kiểm thử. Không tuyên bố đây là công nghệ duy nhất trên thế giới. Không khẳng định thực thể có ý thức, sự sống sinh học hoặc quyền pháp lý.

## 2. Cú pháp

Mỗi câu lệnh nằm trên một dòng; `#` bắt đầu chú thích. Bỏ khoảng trắng hai đầu dòng; giữa các từ khóa khai báo là một dấu cách theo grammar tham chiếu. Tên ASCII, tối đa 32 ký tự, phân biệt chữ hoa/thường. Từ khóa và tick là tên dành riêng. Không chuỗi, vòng lặp, import, truy cập tệp hoặc gọi hàm hệ thống.

```ebnf
program   = "life 0.1" name newline, { declaration newline },
            { invariant newline | rule } ;
declaration = "resource" name name "=" signed_int
            | "state" name signed_int ".." signed_int "=" signed_int
            | "sense" name signed_int ".." signed_int ;
invariant = "invariant" bool_expr ;
rule      = "rule" name "when" bool_expr ":" newline,
            action newline, { action newline }, "end" newline ;
action    = "transfer" int_expr "from" name "to" name
            | "set" name "=" int_expr | "emit" name | "halt" ;
```

Biểu thức: số nguyên, đọc biến đã khai báo, tick, true/false, known(sensor), min(a,b), max(a,b), ngoặc. Từ mạnh đến yếu: dấu trừ một ngôi, nhân, cộng/trừ, so sánh, not, and, or. So sánh không mắc xích. Hai kiểu int và bool tách biệt; không ép kiểu ngầm, không số thực. Số nguyên và mọi kết quả số học thuộc [-1.000.000.000; 1.000.000.000]. Cảm nhận có thể unknown (JSON null hoặc không có khóa); còn state/resource phải là số nguyên.

```dclife
life 0.1 Sun
resource energy food = 100
resource energy reserve = 10
state experience 0..100 = 0
sense food_near 0..1
rule feed when food_near == 1 and food >= 2:
    transfer 2 from food to reserve
    set experience = min(100, experience + 1)
    emit replenish
end
```

## 3. Ngữ nghĩa

- Khởi tạo pool và state từ nguồn. Sensor bắt đầu unknown; tick bắt đầu 0.
- Mỗi tick nhận đúng một frame. Không tự sao chép quan sát cũ. Chỉ các giá trị số nguyên trong giới hạn đã định hoặc null hợp lệ; dữ liệu thiếu không biến thành 0.
- Tăng tick trong trạng thái tạm; xét rule theo thứ tự nguồn. Rule sau nhìn thấy kết quả rule trước trong tick đó. Khi điều kiện đúng, thực hiện các action theo thứ tự. Điều kiện false hoặc unknown không kích hoạt; and/or có logic ba giá trị và ngắt ngắn.
- transfer chuyển lượng không âm giữa hai pool khác nhau cùng họ tài nguyên. Không có phép tạo/hủy pool; không thể set pool. Tổng mỗi họ tài nguyên bảo toàn.
- set chỉ sửa state và không được vượt giới hạn. emit là sự kiện nội bộ có tên; không phải lệnh I/O. halt chấm dứt tick, bỏ qua rule sau và khóa vòng đời.
- Bất biến phải đúng tại khởi tạo và cuối mỗi tick, không chấp nhận unknown. Sai bất biến, vượt giới hạn, chuyển quá số dư hoặc lỗi dữ liệu → không commit bất cứ trạng thái hay sự kiện nào của tick.
- VM chỉ commit một tick thành công. Host có hàm stop bất khả nghịch trên instance. Trạng thái dừng do halt được giữ trong trace và từ chối resume trong CLI. Không có opcode tự cấp quyền hay tự khởi động lại.

Quy luật Sun dùng các đơn vị trừu tượng của tài nguyên, mệt mỏi và cảm nhận. Năng lượng và nước là họ độc lập; pool spent/returned là sổ cái chuyển tài nguyên, không phải phương trình nhiệt động học. Phản ứng môi trường và kinh nghiệm được viết thành quy luật giới hạn. Gặp lời chào nhiều lần chỉ tăng biến đếm độ quen, không chứng minh quan hệ xã hội, cảm xúc hay sự hiểu biết ngôn ngữ. Không sử dụng đơn vị sinh lý, ngưỡng lâm sàng hoặc dữ liệu bệnh nhân.

## 4. Bytecode, thực thi và lịch sử

Compiler lexer + Pratt parser tạo IR có kiểu được tuần tự hóa JSON ASCII canonical. Tệp gồm magic `DCLL/0.1\n`, SHA-256 hex payload, LF và payload chứa nguồn và IR. VM xác minh khung, checksum, JSON không khóa trùng/NaN, rồi biên dịch lại nguồn và đòi bytecode trùng tuyệt đối. Dữ liệu sửa IR dù tính lại checksum cũng bị từ chối. Checksum bảo toàn tính toàn vẹn, **không phải chữ ký định danh**; người sửa cả nguồn và biên dịch lại có thể tạo chương trình mới. Không chạy bytecode từ nguồn không được tin cậy trong môi trường có quyền đặc biệt.

Trace gồm mã chương trình, trạng thái đầu, các frame đầu vào, rule/event, trạng thái từng bước và cuối, số frame chưa dùng do halt, SHA-256. Replay chạy lại và đối chiếu toàn bộ trace canonical. Resume chỉ nhận trace đã replay đúng và nối thêm frame, với cùng mã chương trình, trong cùng ngân sách. Không phải cơ sở dữ liệu có ký số; không lưu lệnh stop của host, không xử lý đồng thời nhiều process, không tự lưu hoặc chạy nền. Không chấp nhận từ trace giả là trạng thái được phê duyệt.

## 5. Giới hạn xét duyệt

| Mục | Giới hạn |
|---|---:|
| Nguồn / IR payload | 64 KiB / 1 MiB |
| Biến khai báo / rule / bất biến | 64 / 32 / 16 |
| Action mỗi rule / token mỗi biểu thức | 16 / 96 |
| Độ sâu gọi parser | 16 |
| Số tick mỗi trace / kích thước trace | 1.000 / 32 MiB |

Giới hạn là bảo vệ định tính, không phải chứng nhận sandbox cho mã đối địch. Không kết nối môi trường vật lý, không xuất mạng, không tự tạo tiến trình, không tự thay đổi nguồn, không học từ dữ liệu riêng tư. CLI chỉ đọc/ghi tệp đường dẫn người chạy chỉ định. Đánh giá bằng kiểm thử được công bố; chỉ sau khi Manager đồng ý mới mở rộng, tích hợp mạng hay phát hành.
