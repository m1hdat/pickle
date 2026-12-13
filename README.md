# PickleHub – AI Helpdesk Agent

PickleHub là dự án học phần Agent Engineering, hướng đến xây dựng trợ lý hỗ trợ khách hàng bằng tiếng Việt cho một doanh nghiệp bán lẻ pickleball giả lập tại Việt Nam. Tên repository dự kiến: `picklehub-helpdesk-agent`.

**Trạng thái hiện tại:** đã khởi tạo Git, `.gitignore` và tài liệu định nghĩa doanh nghiệp. Chưa triển khai agent, công cụ, dữ liệu hay tích hợp API; chưa tạo repository GitHub.

## Doanh nghiệp và bài toán

PickleHub phục vụ người mới chơi, người chơi phong trào và người chơi có kinh nghiệm cần mua dụng cụ hoặc được hỗ trợ sau mua. Danh mục dự kiến gồm vợt pickleball, bóng, giày, quần áo thể thao, túi thể thao và phụ kiện.

Khách hàng thường hỏi bằng ngôn ngữ tự nhiên, thiếu mã đơn hoặc mô tả sản phẩm chưa đầy đủ. Trợ lý cần xác định đúng nhu cầu, hỏi bổ sung khi thiếu thông tin và trả lời dựa trên dữ liệu có nguồn gốc rõ ràng. Các nghiệp vụ sau mua cần có giới hạn quyền và cơ chế chuyển xử lý phù hợp.

Mục tiêu của dự án:

- Tra cứu đơn hàng và tồn kho qua công cụ chỉ đọc trong Buổi 1.
- Từng bước hỗ trợ ngữ cảnh nhiều lượt, nhận diện khách hàng và quy trình hỗ trợ có kiểm soát.
- Rèn kỹ năng AI Engineering, Data Engineering và Software Engineering qua mã Python dễ đọc, kiểm thử tái lập được và kết quả thực thi có bằng chứng.
- Hiểu và giải thích được các quyết định thiết kế; ưu tiên cách đơn giản trước khi thêm framework hoặc tầng trừu tượng.

## Năm nhu cầu khách hàng

| Intent | Nhu cầu | Ví dụ tin nhắn | Phạm vi Buổi 1 |
| --- | --- | --- | --- |
| `order_tracking` | Xem trạng thái đơn, sản phẩm đã mua và ngày giao dự kiến | “Shop ơi, kiểm tra giúp mình đơn PH1001 với.” | Triển khai tra cứu chỉ đọc bằng JSON giả lập |
| `inventory_check` | Kiểm tra còn hàng theo mẫu, màu, kích cỡ hoặc độ dày vợt | “Shop còn vợt Gamicy Burning T700 màu Xám, bản 16mm không?” | Triển khai tra cứu chỉ đọc bằng JSON giả lập |
| `product_consultation` | Chọn sản phẩm theo ngân sách, kinh nghiệm, sở thích và lối chơi | “Mình mới chơi pickleball, có cây vợt nào dưới 1 triệu không?” | Chỉ định nghĩa nhu cầu; chức năng để sau |
| `return_request` | Yêu cầu đổi hoặc trả sản phẩm đã mua | “Mình muốn đổi cây vợt 14mm sang bản 16mm.” | Chỉ định nghĩa nhu cầu; chức năng để sau |
| `warranty_request` | Hỏi điều kiện bảo hành hoặc báo lỗi sản phẩm | “Vợt mình mua tháng trước bị bong viền, có được bảo hành không?” | Chỉ định nghĩa nhu cầu; chức năng để sau |

Tên sản phẩm và mã đơn trong ví dụ chỉ minh họa cách khách hàng đặt câu hỏi, không xác nhận danh mục, tồn kho hoặc giao dịch thực tế.

## Checklist Buổi 1 – Minimal Helpdesk Agent

- [x] Định nghĩa doanh nghiệp giả lập và năm loại yêu cầu phổ biến trong `README.md`.
- [ ] Định nghĩa schema Pydantic gồm `intent`, `order_id` và `phone`.
- [ ] Triển khai công cụ tra cứu đơn hàng chỉ đọc từ JSON giả lập.
- [ ] Triển khai công cụ tra cứu tồn kho chỉ đọc từ JSON giả lập.
- [ ] Triển khai agent loop có giới hạn bước và phát hiện vòng lặp, dựa trên ví dụ học phần `s1_03` và `s1_04`.
- [ ] Chạy ba câu hỏi mẫu, lưu đầu ra thực tế vào `runs/buoi1.txt`.
- [ ] Công bố dự án hoàn chỉnh trên repository GitHub công khai.

Mỗi yêu cầu học phần độc lập phải có một commit riêng, có ý nghĩa. Hai công cụ tra cứu cũng được tách thành hai commit. Đầu ra mẫu chỉ được ghi nhận sau khi chạy thật, không viết sẵn kết quả để thay thế bằng chứng thực thi.

## Luồng agent dự kiến

Sơ đồ dưới đây mô tả thiết kế dự kiến cho Buổi 1, chưa phải chức năng đã chạy. Bộ điều khiển bằng Python sẽ kiểm tra giới hạn và lời gọi công cụ; JSON chỉ được đọc.

```mermaid
flowchart TD
    A[Nhận câu hỏi tiếng Việt] --> B[Trích xuất và kiểm tra schema Pydantic]
    B --> C{Đủ thông tin và thuộc phạm vi?}
    C -->|Thiếu thông tin| D[Hỏi bổ sung và kết thúc lượt]
    C -->|Ngoài phạm vi Buổi 1| E[Thông báo giới hạn hỗ trợ]
    C -->|Có| F{Còn ngân sách bước và không lặp?}
    F -->|Không| G[Dừng an toàn và thông báo]
    F -->|Có| H{Hành động tiếp theo}
    H -->|Tra đơn| I[Order lookup: đọc JSON giả lập]
    H -->|Tra tồn kho| J[Inventory lookup: đọc JSON giả lập]
    H -->|Đủ kết quả| K[Trả lời dựa trên dữ liệu công cụ]
    I --> L[Ghi nhận kết quả và cập nhật trạng thái vòng lặp]
    J --> L
    L --> F
```

Cách tính ngân sách bước và nhận diện hành động lặp sẽ được chốt khi đọc ví dụ `s1_03`, `s1_04` và triển khai bộ điều khiển. Không xem sơ đồ này là bằng chứng đã đáp ứng yêu cầu agent loop.

## Nguồn và chiến lược dữ liệu

Nguồn tham khảo dự kiến là thông tin sản phẩm công khai tại [Vina Pickleball](https://vinapickleball.vn/): tên, thương hiệu, danh mục, giá, biến thể, màu, kích cỡ, thông số kỹ thuật, mô tả và URL nguồn. Hiện chưa thu thập hay xác minh dữ liệu từ website.

Pipeline dài hạn dự kiến:

`Discovery → Extraction → Cleaning → Normalization → Validation → Business Data Generation`

- **Dữ liệu thu thập:** giữ URL nguồn, thời điểm thu thập và dấu vết biến đổi; không coi giá hoặc tình trạng trên website là tồn kho của PickleHub.
- **Dữ liệu tổng hợp:** khách hàng, đơn hàng, dòng sản phẩm trong đơn, số lượng tồn kho và ticket hỗ trợ đều là dữ liệu giả lập. Sẽ tạo bằng script Python xác định được kết quả khi chạy lại, dùng seed cố định nếu cần ngẫu nhiên.
- **Phân biệt nguồn gốc:** khi triển khai sẽ tách dữ liệu thu thập và dữ liệu tổng hợp, gắn nhãn nguồn gốc rõ ràng và kiểm tra liên kết giữa sản phẩm, đơn hàng và tồn kho.
- **Chính sách kinh doanh:** thiết kế riêng cho PickleHub; không mặc định sử dụng chính sách đổi trả hoặc bảo hành của doanh nghiệp tham khảo.

Buổi 1 dùng JSON giả lập nhỏ cho hai công cụ chỉ đọc, không phụ thuộc crawler. Chưa tạo dữ liệu ở bước khởi tạo này.

## Công nghệ và quy tắc phát triển dự kiến

| Thành phần | Lựa chọn dự kiến |
| --- | --- |
| Ngôn ngữ và điều phối | Python, vòng lặp và hàm công cụ viết trực tiếp |
| Kiểm tra cấu trúc dữ liệu | Pydantic |
| Truy cập mô hình | SDK tương thích OpenAI, Qwen-27B qua FIT-AI API theo định hướng học phần |
| Lưu trữ ban đầu | JSON |
| Kiểm thử | Pytest, phản hồi LLM giả lập để kiểm thử offline |
| Quản lý phiên bản | Git; GitHub công khai sau khi hoàn thành Buổi 1 |

Chưa cài đặt dependency hay xác minh kết nối mô hình. Chỉ gọi FIT-AI API khi chủ dự án **cho phép rõ ràng một lần chạy thử trực tiếp**; không gọi API trong phát triển hoặc kiểm thử offline. Khi tích hợp, đọc khóa từ biến môi trường `FITAI_API_KEY`, không hardcode hoặc commit thông tin xác thực và file môi trường cục bộ.

Dùng Codex để hỗ trợ phát triển, gỡ lỗi, tài liệu và chuẩn bị dữ liệu. Dùng Python thông thường cho các tác vụ xác định được như tạo dữ liệu, tra cứu và kiểm tra điều kiện; không dùng LLM thay cho các xử lý này. Kết quả kiểm thử offline và kết quả chạy mô hình trực tiếp phải được ghi nhãn riêng.

## Lộ trình học phần

| Giai đoạn | Nội dung dự kiến |
| --- | --- |
| Buổi 1 | Schema, hai công cụ chỉ đọc, agent loop có giới hạn, ba lần chạy mẫu và công bố GitHub |
| Các buổi tiếp theo | Hội thoại nhiều lượt, bộ nhớ, nhận diện khách hàng và tạo ticket hỗ trợ |
| Mở rộng quy trình | Business workflow skills, đổi trả và bảo hành với chính sách giả lập rõ ràng |
| Bổ sung tri thức và tích hợp | Pipeline dữ liệu sản phẩm, RAG và MCP |
| Đánh giá và kiểm soát | Đánh giá agent, xử lý lỗi và human-in-the-loop approval cho hành động cần phê duyệt |

Thứ tự chi tiết sau Buổi 1 sẽ theo yêu cầu học phần; đây là kế hoạch, chưa phải các mốc đã hoàn thành.

## Cấu trúc và trạng thái triển khai

Hiện repository chỉ có `README.md` và `.gitignore`. `.gitignore` loại trừ file môi trường, môi trường ảo, cache Python, file tạm IDE, cache crawler và dữ liệu thô hoặc bản xuất dữ liệu lớn. JSON giả lập nhỏ và `runs/*.txt` vẫn có thể được quản lý phiên bản.

Chưa có mã nguồn, schema, công cụ tra cứu, dữ liệu giả lập, crawler, tích hợp API, bộ kiểm thử hoặc kết quả chạy. Cấu trúc mã nguồn sẽ được bổ sung khi có chức năng thực tế, tránh thư mục rỗng và module giữ chỗ.

## Tuyên bố độc lập

PickleHub là dự án học thuật với doanh nghiệp giả lập, không phải dịch vụ bán hàng đang vận hành và **không có quan hệ liên kết, đại diện hay bảo trợ với Vina Pickleball**. Website được nêu chỉ là nguồn tham khảo dự kiến; dữ liệu và chính sách giả lập không mô tả hoạt động thực tế của doanh nghiệp đó.
