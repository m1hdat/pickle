# PickleHub – AI Helpdesk Agent

PickleHub là dự án học phần Agent Engineering, hướng đến xây dựng trợ lý hỗ trợ khách hàng bằng tiếng Việt cho một doanh nghiệp bán lẻ pickleball giả lập tại Việt Nam. Tên repository dự kiến: `picklehub-helpdesk-agent`.

**Trạng thái hiện tại:** đã có catalog, dữ liệu nghiệp vụ, classifier, hai tool chỉ đọc và agent loop tối giản (Task 4.1), được kiểm thử offline bằng model giả lập. Xem [báo cáo chất lượng](docs/data_quality_report.md). Repository: [m1hdat/pickle](https://github.com/m1hdat/pickle). Chưa chạy live FIT-AI/Qwen.

**Mốc hoàn thành dữ liệu:** đã hoàn tất thu thập, chuẩn hóa và chuẩn bị năm dataset cho ứng dụng: sản phẩm, biến thể, tồn kho giả lập, khách hàng hư cấu và đơn hàng giả lập. Đã kiểm tra quan hệ dữ liệu, khả năng sinh lại cùng kết quả và hoàn thành hai công cụ chỉ đọc. Task 4.1 đã nối các thành phần bằng harness Python; chưa có phát hiện vòng lặp nâng cao.

Snapshot hiện có **255 sản phẩm, 3.169 biến thể**, từ 235 URL sitemap và 20 URL bổ sung qua danh mục. Đã kiểm tra 46 trang danh mục, đối chiếu tám mẫu trong pha thu thập. Bộ kiểm thử hiện tại có **253 test offline pass**. Validation dữ liệu có 0 lỗi và 27 cảnh báo thông số không đủ rõ để chuyển thành số; không tự điền dữ liệu thiếu.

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
- [x] Định nghĩa `CustomerRequest` Pydantic gồm `intent`, `order_id` và `phone`.
- [x] Implement `classify_intent(message)` bằng OpenAI-compatible SDK, xác thực identifier với tin nhắn gốc và kiểm thử phản hồi LLM giả lập; chưa chạy live FIT-AI/Qwen. Dùng `FITAI_API_KEY`, tối đa một request, không tự retry, output tối đa 128 token.
- [x] Triển khai `lookup_order(order_id, phone)` chỉ đọc từ JSON, tự kiểm tra khách sở hữu đơn và giữ giá mua lịch sử.
- [x] Triển khai `check_inventory(sku, product_name, color, size, thickness_mm)` chỉ đọc, dùng tồn kho giả lập và yêu cầu làm rõ khi còn nhiều lựa chọn.
- [x] Task 4.1: loop stateless, giới hạn cứng tổng số request, validated tool calling tuần tự/batch và test offline thứ tự message/tool_call_id.
- [ ] Triển khai agent loop có giới hạn bước và phát hiện vòng lặp, dựa trên ví dụ học phần `s1_03` và `s1_04`.
- [ ] Chạy ba câu hỏi mẫu, lưu đầu ra thực tế vào `runs/buoi1.txt`.
- [ ] Công bố dự án hoàn chỉnh trên repository GitHub công khai.

Mỗi yêu cầu học phần độc lập phải có một commit riêng, có ý nghĩa. Hai công cụ tra cứu cũng được tách thành hai commit. Đầu ra mẫu chỉ được ghi nhận sau khi chạy thật, không viết sẵn kết quả để thay thế bằng chứng thực thi.

Hai hàm nằm trong `scripts/helpdesk_tools.py`. `scripts/tool_registry.py` cung cấp `FUNCTION_DEFINITIONS` từ schema Pydantic và `execute_tool(name, arguments)` chỉ cho phép hai tool này; nhận dict hoặc chuỗi JSON, chặn tên lạ/tham số thừa. Task 4.1 tích hợp tool calling qua `scripts/agent.py`, chưa chạy model thật.

```python
from scripts.tool_registry import execute_tool

execute_tool('lookup_order', {'order_id': 'PH1001', 'phone': '0000000001'})
execute_tool('check_inventory', {'sku': 'SKU00390d35ebdb0cd8a4da'})
```

Kết quả có `ok`, `code`, `data`, `hint`. Sai phone và đơn không tồn tại cùng trả `ORDER_VERIFICATION_FAILED`; không trả tên khách hoặc phone. Tồn kho ưu tiên tên khớp chính xác trước tìm một phần, không phân biệt hoa/thường/dấu tiếng Việt; size khớp chính xác, màu ưu tiên khớp chính xác. Nhiều sản phẩm/SKU trả `AMBIGUOUS_PRODUCT`/`AMBIGUOUS_VARIANT` với tối đa 5 gợi ý và tổng số ứng viên. `OUT_OF_STOCK` là tra cứu thành công (`ok=true`) với quantity=0.

Giá tồn kho dùng chính sách giá SKU → giá cha hiện có; thiếu giá vẫn null. Độ dày dùng giá trị SKU, fallback duy nhất sang thông số số đã chuẩn hóa của sản phẩm cha, không suy từ tên/mô tả. Dữ liệu được validate và cache một lần mỗi process, chỉ trả các trường được chọn; cần khởi động lại process sau khi thay JSON. Các label nguồn vẫn là dữ liệu không đáng tin, không phải chỉ dẫn hoặc quyền thực hiện hành động.

## Agent loop Task 4.1 và mục tiêu Buổi 1

`run_agent(message, client=mock_client, max_steps=4)` trong `scripts/agent.py` nhận tin nhắn gốc, tái sử dụng classifier đúng một lần rồi cung cấp tool definitions cần thiết cho model. Python điều phối; tool chỉ được chạy qua registry. Mỗi batch có một assistant message khai báo toàn bộ calls, sau đó một tool message cho mỗi call với đúng ID, rồi mới tới lượt model tiếp theo. Client có thể inject; không cần API key cho mock. Import module không gọi API.

Giới hạn mặc định **4 request model tổng cộng, tính cả classification**; output classification tối đa 128 token, các lượt chọn tool/tổng kết tối đa 512 token, SDK không retry. Thiếu mã đơn/phone hoặc intent ngoài phạm vi hai tool được trả lời trực tiếp bằng Python để tránh lượt routing thừa. Không giữ hội thoại giữa các yêu cầu độc lập. Kết quả tra cứu chỉ được dựng từ fields của tool bằng Python, không dùng văn xuôi tự do của model để công bố giá, tồn kho, trạng thái hoặc hành động thành công. Tin nhắn/tool result là dữ liệu, không cấp quyền thực hiện hành động.

Harness chặn model tự đổi mã đơn/phone khỏi identifier đã grounded, và chỉ dùng SKU khách nêu hoặc lấy từ đơn đã xác minh. Nhiều lựa chọn yêu cầu khách làm rõ, không tự chọn. Khi chạm giới hạn, trả phần dữ liệu đã tra được và thông báo dừng; không gọi model thêm để viết lời kết. Chưa có loop detection, retry planner, RAG hay memory. Chưa tìm thấy `s1_03`/`s1_04` trong repo hoặc các thư mục học phần đã kiểm tra; chưa xác nhận khớp chi tiết với ví dụ gốc.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_agent.py -q
```

Đây là kiểm thử offline: model/client được mock và network bị chặn. Không chứng minh chất lượng tiếng Việt, chọn tool hay độ tương thích FIT-AI khi chạy thật. Không gọi live khi chưa được chủ dự án cho phép. Sơ đồ dưới đây vẫn là mục tiêu đầy đủ Buổi 1, gồm loop detection chưa triển khai:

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

Nguồn là thông tin sản phẩm công khai tại [Vina Pickleball](https://vinapickleball.vn/). Pipeline lấy facts từ JSON-LD và HTML server-rendered, gồm tên, thương hiệu, danh mục, giá, biến thể, thông số có nhãn và URL nguồn. Không công bố mô tả dài, FAQ, ảnh hoặc bản sao HTML trong repository.

Pipeline dài hạn dự kiến:

`Discovery → Extraction → Cleaning → Normalization → Validation → Business Data Generation`

- **Dữ liệu thu thập:** giữ URL nguồn, thời điểm thu thập và dấu vết biến đổi; không coi giá hoặc tình trạng trên website là tồn kho của PickleHub.
- **Dữ liệu tổng hợp:** khách hàng, đơn hàng, dòng sản phẩm trong đơn, số lượng tồn kho và ticket hỗ trợ đều là dữ liệu giả lập. Inventory, khách hàng và đơn hàng đã được tạo bằng Python với seed/ngày tham chiếu cố định; ticket chưa triển khai.
- **Phân biệt nguồn gốc:** mọi dataset ứng dụng nằm trực tiếp trong `data/`; nguồn gốc collected/derived/synthetic được ghi trong từ điển dữ liệu và kiểm tra bằng khóa ngoại.
- **Chính sách kinh doanh:** thiết kế riêng cho PickleHub; không mặc định sử dụng chính sách đổi trả hoặc bảo hành của doanh nghiệp tham khảo.

Hai công cụ chỉ đọc đã triển khai trên catalog thu thập và dữ liệu nghiệp vụ giả lập cục bộ; chưa kết nối với agent loop.

## Dữ liệu nghiệp vụ và cấu trúc tối giản

```text
data/
  products.json
  product_variants.json
  inventory.json
  customers.json
  orders.json
.cache/                 # ignored: HTML, HTTP cache, checkpoint, thống kê trung gian
scripts/                # collection, cleaning, generation, validation
tests/
docs/
```

`products.json` và `product_variants.json` là facts thu thập, giữ nguyên ID/SKU và nội dung. Ba file còn lại là **dữ liệu giả lập**: 3.169 hàng tồn kho, 100 khách và 250 đơn với 648 dòng hàng nhúng. Không có file `order_items.json`. Metadata chất lượng không phục vụ ứng dụng được chuyển vào `.cache/`; báo cáo đọc được vẫn ở `docs/`.

```powershell
# Sinh lại dữ liệu nghiệp vụ, không truy cập mạng hoặc sửa catalog
.\.venv\Scripts\python.exe -m scripts.generate_mock_data

# Cấu hình tường minh; mặc định chính là các giá trị này
.\.venv\Scripts\python.exe -m scripts.generate_mock_data --seed 2705 --reference-date 2026-12-13 --customers 100 --orders 250

# Validate cả năm dataset; không cần crawler cache
.\.venv\Scripts\python.exe -m scripts.validate_business_data

# Kiểm tra khớp giá với snapshot catalog khi vừa sinh dữ liệu và cập nhật tài liệu
.\.venv\Scripts\python.exe -m scripts.validate_business_data --verify-catalog-prices --update-docs
```

Generator dùng `random.Random` riêng theo seed và thành phần; không cần Faker hay dependency mới. Chạy lại cùng catalog, seed, ngày tham chiếu và counts cho JSON giống từng byte trên cùng môi trường Python. Mặc định ngày tham chiếu cố định, không dùng ngày hệ thống. Tất cả ba dataset được validate trong bộ nhớ trước khi thay file đầu ra; từng file được ghi atomic. Không chạy đồng thời nhiều generator. Đây chưa phải transaction cho cả ba file: nếu máy dừng giữa các lần thay file, chạy lại cùng cấu hình rồi validate.

Tồn kho là snapshot giả lập hiện tại, không suy từ trạng thái website và không trừ bằng các đơn lịch sử. Số điện thoại có dạng `0000000001`: namespace thử nghiệm của dự án, không phải số di động để liên hệ/OTP. Giá mua lịch sử được lưu cùng nguồn giá và timestamp catalog; không tính lại tổng đơn bằng giá hiện tại. Thiếu giá SKU thì áp dụng chính sách giá cha của PickleHub cho dữ liệu giả lập, không tuyên bố website bán mọi biến thể cùng giá.

Thống kê thực đo: 475 SKU hết hàng, 632 SKU ít hàng (1–5), 2.062 SKU bình thường; 15 khách chưa có đơn, 73 khách mua nhiều lần. [Từ điển dữ liệu và 10 câu hỏi demo](docs/data_dictionary.md), [báo cáo đầy đủ](docs/data_quality_report.md). Các thao tác lookup và agent chưa triển khai.

## Pipeline dữ liệu – cài đặt và chạy

Yêu cầu Python 3.11 trở lên. Dependency được pin trong `requirements.txt`: Requests, BeautifulSoup, Pydantic và Pytest. Ví dụ PowerShell, chạy tại thư mục gốc repository:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.run_pipeline
```

Lệnh cuối chạy tuần tự: kiểm tra robots/điều khoản → sitemap → extraction → cleaning → kiểm tra danh mục → validation/báo cáo → đối chiếu mẫu HTML. Dùng cache nếu đã tải; mỗi request mạng cách nhau tối thiểu 3 giây, không chạy nhiều crawler đồng thời. Nếu có challenge hoặc hạn chế truy cập, dừng và xử lý nguyên nhân; không tìm cách vượt chặn.

Chạy từng bước hoặc chạy lại offline:

```powershell
# Khám phá URL; extraction toàn bộ snapshot
.\.venv\Scripts\python.exe -m scripts.discover_products
.\.venv\Scripts\python.exe -m scripts.crawl_products

# Chỉ làm sạch và kiểm tra lại, không truy cập website
.\.venv\Scripts\python.exe -m scripts.clean_products
.\.venv\Scripts\python.exe -m scripts.validate_data
.\.venv\Scripts\python.exe -m scripts.review_samples

# Tái lập toàn pipeline từ cache cục bộ; thiếu cache thì báo lỗi
.\.venv\Scripts\python.exe -m scripts.run_pipeline --offline

# Chủ động tải snapshot mới, chỉ khi cần cập nhật nguồn
.\.venv\Scripts\python.exe -m scripts.run_pipeline --refresh
```

Thử một sản phẩm bằng `python -m scripts.crawl_products --url https://vinapickleball.vn/vot-pickleball-gamicy-burning-t700.html` trong môi trường đã cài dependency. Có thể lặp `--url` cho mẫu năm sản phẩm. Lệnh này thay `products_raw.json` bằng snapshot mẫu; chạy lại toàn bộ extraction trước khi tạo báo cáo độ phủ cuối cùng.

Cache và checkpoint nằm trong `.cache/crawler/`, bị Git loại trừ. Khi gián đoạn, chạy lại lệnh cũ để tái sử dụng trang đã tải; extraction sẽ parse lại cache để nhận các sửa lỗi parser. `--offline` cần cache tại máy; clone repository có năm dataset ứng dụng nhưng không có cache nên không thể tự tái tạo extraction offline.

Đọc JSON bằng editor UTF-8 hoặc PowerShell:

```powershell
$products = Get-Content data/products.json -Raw -Encoding UTF8 | ConvertFrom-Json
$products.Count
$products | Select-Object -First 5 name, category, brand, sale_price
$variants = Get-Content data/product_variants.json -Raw -Encoding UTF8 | ConvertFrom-Json
$variants | Where-Object product_id -eq $products[0].product_id
```

Tài liệu: [nguồn và phương pháp](docs/data_sources.md), [từ điển dữ liệu](docs/data_dictionary.md), [báo cáo chất lượng](docs/data_quality_report.md), [đối chiếu mẫu](docs/collection_review.md). Không cần API key để chạy pipeline.

## Công nghệ và quy tắc phát triển dự kiến

| Thành phần | Lựa chọn dự kiến |
| --- | --- |
| Ngôn ngữ và điều phối | Python, vòng lặp và hàm công cụ viết trực tiếp |
| Kiểm tra cấu trúc dữ liệu | Pydantic |
| Truy cập mô hình | SDK tương thích OpenAI, Qwen-27B qua FIT-AI API theo định hướng học phần |
| Lưu trữ ban đầu | JSON |
| Kiểm thử | Pytest, phản hồi LLM giả lập để kiểm thử offline |
| Quản lý phiên bản | Git; GitHub công khai sau khi hoàn thành Buổi 1 |

Dependency cho pipeline đã được khai báo; kết nối mô hình chưa triển khai hay xác minh. Chỉ gọi FIT-AI API khi chủ dự án **cho phép rõ ràng một lần chạy thử trực tiếp**; không gọi API trong phát triển hoặc kiểm thử offline. Khi tích hợp, đọc khóa từ biến môi trường `FITAI_API_KEY`, không hardcode hoặc commit thông tin xác thực và file môi trường cục bộ.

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

Các phần hiện có: `scripts/` cho pipeline, `tests/` cho test offline, `docs/` cho phương pháp và chất lượng, `data/` cho đúng năm dataset ứng dụng, `.cache/` cho artifact cục bộ. `.gitignore` loại trừ file môi trường, môi trường ảo, cache, dữ liệu thô và bản xuất lớn. Các thay đổi Phase 1 được commit cục bộ; không tự push.

Đã có schema sản phẩm/biến thể, `CustomerRequest`, intent classifier, hai tool và loop Task 4.1; chưa chạy live FIT-AI/Qwen. Chưa có advanced loop detection, RAG, MCP hay giao diện chatbot. Checklist Buổi 1 ở trên phản ánh phần còn lại.

## Tuyên bố độc lập

PickleHub là dự án học thuật với doanh nghiệp giả lập, không phải dịch vụ bán hàng đang vận hành và **không có quan hệ liên kết, đại diện hay bảo trợ với Vina Pickleball**. Website được nêu là nguồn tham khảo sản phẩm; dữ liệu nghiệp vụ và chính sách giả lập không mô tả hoạt động thực tế của doanh nghiệp đó. Bản quyền nội dung nguồn thuộc chủ sở hữu tương ứng.
