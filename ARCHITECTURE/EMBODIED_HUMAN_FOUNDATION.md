# DOTS — nền tảng con người kỹ thuật đa ngành

**Định hướng:** lấy cấu trúc và chức năng của con người làm cảm hứng kỹ thuật, không chỉ vẽ một khuôn mặt hay xây chatbot hỏi đáp. Y học (giải phẫu, sinh lý, thần kinh) là nền móng, sinh thái là quan hệ với môi trường, văn hóa-xã hội là giao tiếp phù hợp bối cảnh. Thiết kế một nhân vật xuyên ngành, không sinh nhiều bản sao và không cấp cho mỗi ngành một loại quyền khác nhau.

## 1. Kiến trúc cơ thể – thần kinh – môi trường

| Tầng | Nguyên lý gốc | Thiết kế DOTS | Trạng thái bản này |
|---|---|---|---|
| Cơ xương khớp | Xương nâng đỡ, khớp tạo bậc tự do; cơ truyền lực | Skeleton/pivot phân đoạn; cổ, vai, khuỷu giới hạn góc và tốc độ; kế tiếp IK, chân tiếp xúc nền | Khung dữ liệu góc/tốc độ đã chạy; rig ảnh thật là nhánh riêng |
| Cơ mặt – thanh quản | Cơ quanh mắt/môi làm biến dạng da; luồng khí và bộ phát âm tạo giọng | Blink, jaw, viseme, chuyển động đầu và ngực; giọng nghe được + phụ đề | Frame có blink/jaw/ngực; jaw là biên độ hiển thị được truyền vào, không phải giải mã âm vị |
| Thần kinh ngoại vi (PNS) | Thụ thể và đường dẫn truyền chuyển kích thích thành tín hiệu | Adapter input với nguồn gốc, thời gian, quyền, tính mới, mức tin cậy | Chỉ đầu vào giả lập/thủ công; không truy cập cảm biến |
| Thần kinh trung ương (CNS) | Tích hợp cảm giác và kinh nghiệm trước phản ứng | DCL E/A/G/M tách bằng chứng/biểu cảm/quản trị/bộ nhớ; đề xuất và phê duyệt | DCL policy 34 mô-đun; một unit mới kiểm giới hạn hiển thị |
| Điều hòa – hô hấp | Feedback âm chống lệch; ngực chuyển động khi thở | Vòng workload → reserve ảo → cử động → phục hồi; nhịp co giãn ngực | Time-step tái lập, giới hạn, dừng; không dựng phổi, tim, máu hay đo sinh hiệu |
| Sinh thái | Môi trường có chu kỳ, tài nguyên, ràng buộc | Ánh sáng/ồn/giờ giả lập, tạm nghỉ khi ẩn, reduced motion | Giá trị không có nguồn là null; chỉ thay đổi hiệu ứng trang trí |
| Văn hóa/xã hội | Giao tiếp phụ thuộc quan hệ, lựa chọn và ngữ cảnh | Domain/register do người vận hành chọn; lớp xưng hô/giọng vùng/tiếp cận riêng | Chuyển ngành không tăng quyền hoặc đổi chân lý; xưng hô và lựa chọn giọng chi tiết là bước sau |

**Không phải cơ thể sống:** không tế bào, không trao đổi chất, không cảm giác chủ quan, không bệnh nhân ảo đã hiệu chuẩn. Chỉ là hệ mô phỏng kỹ thuật hỗ trợ nghiên cứu đa ngành.

### Hợp đồng frame

`INTERFACE/embodiment_simulator.py` lấy giới hạn và capability từ **DCVM G_BANK** của unit `embodied_human_foundation.dcog`, không chuyển trigger thành mã thực thi. Máy chủ chỉ xuất một dữ liệu frame hiển thị; không gửi lệnh điều khiển thiết bị.
- `head_yaw_deg, head_pitch_deg, shoulder_deg, elbow_deg`: góc rig, giới hạn theo policy DCL; tốc độ giới hạn theo timestep.
- `blink, jaw_open, breathing_scale`: tín hiệu hình học. Chưa đánh giá cơ học sinh học, khẩu hình chuẩn âm vị hay sinh hiệu.
- `energy`: số dự trữ animation không đơn vị (0–1); không phải năng lượng sinh hóa hoặc trạng thái người dùng. Tải làm giảm reserve, nghỉ phục hồi.
- `perceived_light, perceived_noise, day_phase`: **chỉ ngữ cảnh do giả lập/chỉ định**; không có nguồn ghi null. Không cảm nhận người biết mệt, không đo không khí, nhiệt độ cơ thể.
- `domain, register`: do người dùng chọn, không suy đoán độ tuổi, giới tính, dân tộc, nghề nghiệp. `general, engineering, medicine, ecology, culture, society` cùng một nhân vật và một capability set.
- `authority: display_only`, `calibration: engineering_simulation_not_biology`, `origin`, `policy_digest`: bắt buộc trong frame. Emergency stop được giữ đến khi gọi resume rõ ràng; reduced motion/hidden tạm dừng biểu cảm hình học.

### Cách chạy mẫu và nghiệm thu

```bash
python -m INTERFACE.embodiment_simulator
python -m INTERFACE.embodiment_simulator --all-frames
python -m unittest TESTS.test_embodied_human_foundation -v
python INTERFACE/avatar_bridge.py
```

Cầu nối localhost cung cấp `GET /api/body/policy` (giới hạn đã biên dịch) và `GET /api/body/demo` (102 frame mẫu). Đó là **hợp đồng kết nối với nhân vật 3D**, chưa phải renderer nhận các frame trực tiếp trong phiên hội thoại. Không đổi đường truyền model, không lưu thông tin bệnh nhân. Kết nối trực tiếp với rig đang phát triển là bước tích hợp riêng.

Các góc cổ 35/20°, vai 70°, khuỷu 110°, tốc độ, biên độ ngực và hằng số thời gian là **tham số kỹ thuật chọn cho bản thử nghiệm**, không phải giới hạn vận động bình thường của người, chỉ số điều trị hay tiêu chuẩn lâm sàng. Có thể thay đổi policy trong nhánh review; phần driver từ chối capability không thuộc profile hiển thị.

## 2. Bản đồ nguồn gốc đã đối chiếu (27/12/2026)

Các câu dưới là tóm tắt nguyên lý và đề xuất ánh xạ riêng của dự án, không chép hình/bài báo hoặc mô hình bệnh nhân. Không có tuyên bố đã được phản biện chuyên khoa. Nguồn động phải kiểm lại khi sử dụng. Các tài liệu y học bên dưới dùng để hiểu cơ thể, không dùng đưa ra quyết định khám chữa bệnh.

### Y học – giải phẫu, sinh lý, thần kinh (ưu tiên)

| Mã | Nguồn gốc | Ánh xạ chức năng và giới hạn |
|---|---|---|
| MED01 | [OpenStax Anatomy & Physiology 2e, 6.1 Skeletal System](https://openstax.org/books/anatomy-and-physiology-2e/pages/6-1-the-functions-of-the-skeletal-system) | Khung xương nâng đỡ và làm đòn bẩy → phân đoạn bone/pivot, không mô tả sức mạnh cơ thật. |
| MED02 | [OpenStax 9.5 Types of Body Movements](https://openstax.org/books/anatomy-and-physiology-2e/pages/9-5-types-of-body-movements) | Tách gập/duỗi, xoay, dạng/khép và hàm → trục rig khác nhau, thông số do kỹ sư chọn. |
| MED03 | [OpenStax 11.1 Skeletal Muscles & Lever Systems](https://openstax.org/books/anatomy-and-physiology-2e/pages/11-1-interactions-of-skeletal-muscles-their-fascicle-arrangement-and-their-lever-systems) | Cơ phối hợp/hãm chuyển động → easing, kiểm tốc độ; chưa có lực và mô mềm. |
| MED04 | [OpenStax 11.3 Axial Muscles of Head, Neck, Back](https://openstax.org/books/anatomy-and-physiology-2e/pages/11-3-axial-muscles-of-the-head-neck-and-back) | Vòng cơ mắt/môi liên quan chớp và chuyển động miệng → morph độc lập, không suy đoán cảm xúc. |
| MED05 | [OpenStax 12.1 Basic Structure and Function of Nervous System](https://openstax.org/books/anatomy-and-physiology-2e/pages/12-1-basic-structure-and-function-of-the-nervous-system) | Cảm nhận → tích hợp → phản ứng qua CNS/PNS, mô hình software chứ không mạng neuron sinh học. |
| MED06 | [OpenStax 14.1 Sensory Perception](https://openstax.org/books/anatomy-and-physiology-2e/pages/14-1-sensory-perception) | Kích thích phải qua thụ thể → signal có nguồn, phân biệt dữ liệu thật/giả lập/không có. |
| MED07 | [OpenStax 13.2 Central Nervous System](https://openstax.org/books/anatomy-and-physiology-2e/pages/13-2-the-central-nervous-system) | Vai trò feedback vị thế và thăng bằng → hướng IK/posture; chưa có mô hình tiểu não. |
| MED08 | [OpenStax 1.5 Homeostasis](https://openstax.org/books/anatomy-and-physiology-2e/pages/1-5-homeostasis) | Điều hòa bằng feedback → reserve ảo, hồi phục có giới hạn; không suy ra sức khỏe. |
| MED09 | [OpenStax 22.3 Process of Breathing](https://openstax.org/books/anatomy-and-physiology-2e/pages/22-3-the-process-of-breathing) | Cơ hoành/lồng ngực phối hợp → biên độ ngực minh họa, không có thông khí hay nhịp thở lâm sàng. |
| MED10 | [OpenStax 19 Chapter Review, Cardiac Physiology](https://openstax.org/books/anatomy-and-physiology-2e/pages/19-chapter-review) | Hệ tuần hoàn là tầng tương lai; không thiết lập nhịp tim giả và không hiển thị sinh hiệu bắt chước máy đo. |
| MED11 | [NIH/NIDCD How does the human body produce voice and speech?](https://www.nidcd.nih.gov/news/multimedia/how-does-human-body-produce-voice-and-speech-text-version) | Luồng khí/bộ tạo giọng/bộ phát âm phối hợp → tách TTS, timestamp âm vị và jaw; chưa có mô hình giải phẫu thanh quản. |
| MED12 | [NIH/NIDCD How Do We Hear?](https://www.nidcd.nih.gov/health/how-do-we-hear) | Tín hiệu âm thanh được hệ thần kinh xử lý → adapter audio có quyền, không giả vờ nghe khi mic tắt. |
| MED13 | [NIH/NEI How the Eyes Work](https://www.nei.nih.gov/eye-health-information/healthy-vision/how-eyes-work) | Ánh sáng và xử lý tín hiệu là hai tầng → gaze hình học khác perception camera. |
| MED14 | [NIH/NIGMS Circadian Rhythms](https://www.nigms.nih.gov/education/fact-sheets/Pages/circadian-rhythms) | Chu kỳ ánh sáng/tối thúc đẩy nhịp sinh học → phase trang trí do mô phỏng, không ngủ/thức sinh học. |
| MED15 | [McFarland et al., 2016, A conceptual framework for homeostasis](https://pmc.ncbi.nlm.nih.gov/articles/PMC5002438/) | Nghiên cứu giáo dục về sơ đồ feedback, không phải tham số sinh lý số. |
| MED16 | [WHO ICF](https://www.who.int/standards/classifications/international-classification-of-functioning-disability-and-health) | Chức năng, hoạt động, tham gia và môi trường được phân biệt → kiến trúc tiếp cận; không gán mã khuyết tật cho cá nhân. |
| MED17 | [WHO Ethics and governance of AI for health, 2021](https://www.who.int/publications/i/item/9789240029200) | Tách minh họa khỏi tư vấn y tế, quy trình giám sát chuyên gia, chưa xác nhận lâm sàng. |
| MED18 | [WHO AI large multimodal models, 2024](https://www.who.int/publications/i/item/9789240084759) | Model có thể sai, bịa hoặc gây lệ thuộc; hình ảnh sống động không làm tăng độ tin cậy bằng chứng. |

MED01–10 cùng một giáo trình, **không tính là 10 công trình độc lập**. Các nguồn NIH là giáo dục sinh học; WHO là khung sức khỏe/quản trị, không xác nhận mô hình DOTS. Chỉ dẫn nguồn và diễn giải mới; quyền sao chép theo từng ấn phẩm, không mirror nội dung.

### Sinh thái – bối cảnh, tài nguyên, thiết bị

| Mã | Nguồn | Ánh xạ |
|---|---|---|
| ECO01 | [NASA Environmental Control & Life Support Systems](https://www.nasa.gov/reference/environmental-control-and-life-support-systems-eclss/) | Tương tự kỹ thuật: quản lý tài nguyên phân kênh, không giả định đang thở hoặc uống nước. |
| ECO02 | [CDC/NIOSH Heat Stress and Workers](https://www.cdc.gov/niosh/heat-stress/about/) | Môi trường và hoạt động cùng ảnh hưởng người; chỉ mô phỏng bối cảnh, không dự đoán nhiệt độ cơ thể. |
| ECO03 | [W3C Generic Sensor API](https://www.w3.org/TR/generic-sensor/) | Tách nguồn tín hiệu, quyền, thời gian, chất lượng; profile hiện tại từ chối input thiết bị. |
| ECO04 | [Android Thermal API](https://developer.android.com/games/optimize/adpf/thermal) | Tương lai điều chỉnh tải render dựa telemetry thật; không giả báo nhiệt máy. |
| ECO05 | [WHATWG Page Visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility) | Tạm nghỉ khi tab ẩn; renderer phải tắt lịch animation không cần thiết; không tự bật lại mic. |
| ECO06 | [W3C WCAG 2.2 animation from interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions) | Cho người dùng giảm chuyển động; giữ phụ đề và dữ liệu bằng chứng. |

### Văn hóa – xã hội – giao tiếp và sử dụng đa ngành

| Mã | Nguồn | Ánh xạ |
|---|---|---|
| SOC01 | [Sidnell & Vũ, Vietnamese interlocutor reference, 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC10828962/) | Xưng hô do quan hệ/ngữ cảnh, không suy từ tuổi/gương mặt; ưu tiên tuỳ chọn người dùng. |
| SOC02 | [Brunelle, Southern Vietnamese prosody, 2017](https://doi.org/10.1017/S0025100316000402) | Âm điệu nói Nam Bộ là tuỳ chọn giọng; không suy rộng 18 người tham gia tới mọi phương ngữ, không biến đổi chính tả. |
| SOC03 | [UNESCO AI Ethics Recommendation 2021](https://www.unesco.org/en/legal-affairs/recommendation-ethics-artificial-intelligence) | Ngôn ngữ, hòa nhập, chống phân biệt và giám sát; phong cách không là quyền. |
| SOC04 | [NIST AI 600-1 Generative AI Profile, 2024](https://doi.org/10.6028/NIST.AI.600-1) | Nguy cơ nhân cách hóa và quá tin cậy, cần nói rõ là hệ thống kỹ thuật. |
| SOC05 | [Amershi et al. CHI 2019 Human-AI Interaction Guidelines](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) | Người dùng sửa sai, hủy bỏ, biết hệ thống làm gì; không dự đoán sở thích riêng. |
| SOC06 | [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Phụ đề, điều khiển âm thanh, bàn phím, dừng motion; kiểm thử thực tế mới được nói đạt. |
| SOC07 | [UNESCO 2003 Intangible Cultural Heritage Convention](https://www.unesco.org/en/legal-affairs/convention-safeguarding-intangible-cultural-heritage) | Nhận diện áo bà ba/hoa sen là lựa chọn mỹ thuật, không quy chụp cộng đồng hay chiếm dụng di sản. |
| SOC08 | [Cục Di sản Văn hóa Việt Nam](https://dsvh.gov.vn/di-san-van-hoa-phi-vat-the-dai-dien-cua-nhan-loai-1755) | Nguồn tra cứu di sản Nam Bộ; không lấy giai điệu/bản thu hoặc lời ca làm tài sản nhân vật. |
| SOC09 | [UNESCO Multilingual Education](https://www.unesco.org/en/languages-education/need-know?hub=66703) | Giữ con đường văn bản và giọng đọc đa ngôn ngữ, không mặc định mọi ngôn ngữ/dialect đồng nhất. |

### Lộ trình minh bạch tiếp theo
1. Gắn thực sự bộ frame/limits với renderer có xương, skin/morph, eye tracking hình học và IK; đo tốc độ khung hình, thử chuyển góc, stop, reduced motion.
2. Hệ sinh lý mô phỏng theo tầng (riêng cơ–xương, thần kinh, hô hấp, tuần hoàn, điều hòa), không gắn nhãn y học/normal ranges khi chưa hiệu chuẩn và có phản biện giải phẫu. Tuyệt đối không giả đo sinh hiệu.
3. Ngôn ngữ và nhân cách lựa chọn: xưng hô, mức diễn đạt, văn hóa môi trường, giọng, ngữ cảnh nghề nghiệp; cùng chính sách an toàn và hệ bằng chứng, không suy đoán cảm xúc người dùng từ mặt/giọng.
4. Phiên làm việc thực: test role, kỹ năng và quyền từng ngành, không tự điều khiển thuốc, thiết bị y tế hoặc máy móc. Học/tri thức chuyên ngành là lớp có nguồn riêng, không lẫn với cơ thể mô phỏng.
5. Nghiệm thu với nhà giải phẫu/biomechanics, chuyên gia sư phạm văn hóa, người dùng khuyết tật và kỹ sư realtime. Hiện chưa có phản biện độc lập hoặc chứng nhận lâm sàng.
