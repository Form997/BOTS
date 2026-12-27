# Đối chiếu Sun với các dự án công khai

**Phạm vi:** khảo sát định hướng ngày 27/12/2026 từ README/đặc tả của các kho công khai, không phải rà toàn bộ GitHub, không thử chạy hết đối thủ, không phải đánh giá sáng chế.

| Dự án | Đặc điểm được tài liệu dự án mô tả | Quan hệ với Sun |
|---|---|---|
| [Evochora](https://github.com/evochora/evochora) · [EvoASM](https://github.com/evochora/evochora/blob/main/docs/EVOASM_SPEC.md) | Sinh vật số, VM thực thi chương trình trong môi trường, chi phí năng lượng và động lực tiến hóa, khả năng replay. | Tiền lệ trực tiếp cho VM sinh vật và nguồn lực; cần học cách đánh giá cân bằng, chi phí và tái lập. Sun hiện không có tiến hóa quần thể. |
| [Avida](https://github.com/devosoft/avida) | Nền tảng nghiên cứu tiến hóa số của Digital Evolution Laboratory. | Tiền lệ nghiên cứu sinh vật số, không thể xem sự sống số là lĩnh vực mới do Sun khởi tạo. |
| [OpenCog Hyperon / MeTTa](https://github.com/trueagi-io/hyperon-experimental) | Ngôn ngữ riêng và kiến trúc suy luận đa kiểu, triển khai Rust và Python. | Tiền lệ cho ngôn ngữ nhận thức; Sun chưa có năng lực suy luận tổng quát tương đương hay vượt trội được chứng minh. |
| [AI Town](https://github.com/a16z-infra/ai-town) · [Kiến trúc](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md) | Môi trường nhiều nhân vật tương tác, quản lý trạng thái, ký ức hội thoại, tác nhân kết hợp quy tắc và LLM. | Tiền lệ cho môi trường xã hội và ký ức; Sun mốc 0.3 chưa có xã hội hoặc LLM. |

Kiến trúc thử nghiệm của HAI ĐẤT DOTS hiện tập trung kết hợp **DCL-Life** (vòng đời), **DCL-Mission** (hợp đồng nhiệm vụ) và **DCL 3** (bằng chứng, tách nhận thức/quản trị, ký ức). Đây là cách phân lớp cụ thể của dự án, không tự động chứng minh tính mới hoặc ưu thế. Không tìm thấy bản trùng khít trong lượt khảo sát này; còn vô số kho chưa kiểm tra và mã riêng tư không thể rà. Không sao chép mã các dự án trên. Các mốc tiếp theo nên so sánh bằng benchmark định lượng (tái lập, không báo thành công sai, tính liên tục ký ức, dừng đúng quyền, chi phí tài nguyên và chất lượng suy luận), không xếp hạng chủ quan hay tuyên bố đầu tiên trên thế giới.
