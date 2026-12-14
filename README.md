# PickleHub – AI Helpdesk Agent

Trợ lý hỗ trợ khách hàng tiếng Việt cho **doanh nghiệp bán lẻ pickleball giả lập** tại Việt Nam. Dự án áp dụng **Agent = Model + Harness**: model hiểu ngôn ngữ, Python kiểm soát nghiệp vụ và quyền thực thi.

**Trạng thái:** đã triển khai các thành phần Buổi 1, **332 test offline pass**, có [output LIVE thật](runs/buoi1.txt) và [output MOCK riêng](runs/buoi1_mock.txt). Ngày 14/12/2026 đã chạy ba câu gốc: **hai câu thành công, một câu dừng tại classifier**; một câu bổ sung được cho phép riêng bị timeout. Không coi các lượt lỗi là thành công. Repository [m1hdat/pickle](https://github.com/m1hdat/pickle) công khai.

## Doanh nghiệp và năm nhu cầu khách hàng

PickleHub phục vụ người mới chơi, người chơi phong trào và người có kinh nghiệm; bán vợt, bóng, giày, quần áo, túi/balo, phụ kiện và dụng cụ tập luyện. Mục tiêu: hiểu câu hỏi tự nhiên, hỏi bổ sung khi thiếu thông tin và trả lời đúng dữ liệu; rèn AI/Data/Software Engineering bằng code minh bạch, pipeline tái lập và kiểm thử có bằng chứng.

| Intent | Ví dụ tiếng Việt | Buổi 1 |
| --- | --- | --- |
| `order_tracking` | “Shop ơi, kiểm tra giúp mình đơn PH1001 với.” | Tra đơn sau xác minh phone |
| `inventory_check` | “Shop còn vợt Gamicy Burning T700 màu Xám, bản 16mm không?” | Tra SKU/tên và biến thể |
| `product_consultation` | “Mình mới chơi, có vợt nào dưới một triệu không?” | Nhận diện; chưa tư vấn |
| `return_request` | “Mình muốn đổi vợt 14mm sang bản 16mm.” | Nhận diện; chưa đổi trả |
| `warranty_request` | “Vợt mua tháng trước bị bong viền, có bảo hành không?” | Nhận diện; chưa xử lý |

Có `unknown` cho yêu cầu không rõ/ngoài lĩnh vực. Ví dụ giới thiệu không xác nhận sản phẩm hay chính sách bán hàng thực tế.

## Checklist năm yêu cầu Buổi 1

- [x] Doanh nghiệp giả lập và năm loại yêu cầu trong README.
- [x] Pydantic `CustomerRequest`: `intent`, `order_id`, `phone` trong `scripts/schemas.py`.
- [x] Hai tool chỉ đọc từ JSON: `lookup_order`, `check_inventory`.
- [x] Agent loop có step budget và loop detection, kiểm thử offline. Chưa có file ví dụ `s1_03`/`s1_04` để đối chiếu từng chi tiết.
- [x] Chạy ba câu mẫu thật, lưu output vào [runs/buoi1.txt](runs/buoi1.txt), commit và công bố repo. Kết quả gồm hai lượt thành công và một lượt lỗi được ghi rõ; chưa đạt ba mẫu thành công.

Task 2–4.2 và 5.1 đã hoàn thành; Task 5.2 có bằng chứng live nhưng còn lỗi cần điều tra. Ba câu mock đều kết thúc `completed`, dùng 3/3/4 lượt model giả lập và 1/1/2 lượt tool; không phải quota thật. Mỗi yêu cầu độc lập có commit có ý nghĩa. Output live giữ cả thất bại; không dùng mock thay thế hoặc xóa lịch sử lỗi.

## Kiến trúc và trách nhiệm

```mermaid
flowchart TD
    A[Câu hỏi tiếng Việt] --> B[LLM: classification một lần]
    B --> C[Python: Pydantic và grounding identifier]
    C --> D{Đủ thông tin, đúng phạm vi?}
    D -->|Không| E[Hỏi bổ sung hoặc thông báo giới hạn]
    D -->|Có| F{Còn budget?}
    F -->|Không| G[Dừng an toàn]
    F -->|Có| H[LLM chọn tool hoặc kết thúc]
    H -->|Calls| I[Python: registry, schema, quyền và loop detection]
    I -->|Hợp lệ| J[Đọc JSON, xác minh chủ đơn và nghiệp vụ]
    I -->|Lặp hoặc lỗi nghiêm trọng| G
    J --> K[Tool result đúng tool_call_id]
    K -->|Cần khách chọn| E
    K -->|Tiếp tục| F
    H -->|Kết thúc| L[Python dựng câu trả lời từ kết quả tool]
```

**LLM** hiểu tiếng Việt, phân loại và đề xuất tool/arguments. **Python** validate JSON, normalize/ground identifier, xác minh chủ đơn, tìm biến thể, lấy quantity/giá và dựng câu trả lời. Model không tự công bố facts hoặc cấp quyền hành động. Mỗi yêu cầu stateless; không có memory/framework agent.

`lookup_order(order_id, phone)` trả trạng thái, dòng hàng, giá lịch sử, tổng và ngày giao. Sai phone và đơn không tồn tại đều trả `ORDER_VERIFICATION_FAILED`; không trả tên khách/phone. `check_inventory(sku, product_name, color, size, thickness_mm)` ưu tiên exact match, không phân biệt hoa/thường/dấu tiếng Việt; không tự chọn biến thể mơ hồ. Inventory giả lập là nguồn quantity. Giá SKU thiếu có thể fallback sang giá cha hợp lệ theo chính sách dữ liệu giả lập; thiếu cả hai thì null.

Contract `{ok, code, data, hint}`; code gồm `ORDER_FOUND`, `IN_STOCK`, `OUT_OF_STOCK`, `AMBIGUOUS_PRODUCT`, `AMBIGUOUS_VARIANT`… Tối đa năm gợi ý. `OUT_OF_STOCK` là lookup thành công với quantity=0. Registry sinh function definitions từ Pydantic, chỉ allowlist hai tool read-only, chặn tên lạ/tham số thừa; không dynamic execution. Chỉ trả fields chọn lọc, không raw HTML/mô tả dài/toàn bộ record. Label nguồn không có quyền chỉ dẫn. Dataset validate/cache mỗi process; khởi động lại sau khi thay snapshot.

## Budgets, stop conditions và evidence

Mỗi câu tối đa **6 request LLM**, kể cả classification/request lỗi, và **6 lượt dispatch tool**. Kiểm tra trước từng operation; call trong batch tính riêng. Không gọi model sau khi hết budget; SDK `max_retries=0`, timeout 20 giây. Output cap: classification 128 token, lượt sau 512 token; đây là giới hạn, không phải usage thực đo.

Loop detection dùng tên tool + arguments validate/normalize + canonical JSON. Chặn call lặp/chu kỳ A → B → A; arguments khác có ý nghĩa vẫn được phép. Ngoại lệ hẹp: SKU bị chặn vì thiếu bằng chứng được thử lại nếu đơn vừa xác minh cung cấp đúng SKU. Mơ hồ cần khách chọn thì Python dừng ngay, không hỏi model thêm.

Reasons: `completed`, `clarification_required`, `step_budget_exceeded`, `tool_budget_exceeded`, `repeated_tool_call`, `invalid_tool_call`, `model_error`, `tool_error`. Trace thường chỉ chứa metadata/counters/codes và usage SDK; không phone, arguments, exception body hoặc hidden reasoning. Observer chỉ xuất classification đã validate và tool results khi caller chủ động yêu cầu, ví dụ runner dùng khách hư cấu.

Runner live có trần **15 request cho cả ba câu**, chạy tuần tự; câu sau nhận budget còn lại, không quá 6. Câu đầu là compatibility check, dùng lại kết quả. Dừng ngay khi một câu không đạt, gồm HTTP 401/429/502/503/504 hoặc timeout; không retry, không fallback mock hoặc request kiểm tra kết nối riêng. Lưu `http_status` và `failure_code` có chọn lọc, không exception body hoặc headers.

## Cài đặt và kiểm thử offline

Python **3.11+**. `requirements.txt` pin Requests, BeautifulSoup, Pydantic, OpenAI SDK và Pytest. PowerShell tại gốc repository:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.demo
# Tái lập ba output MOCK để nộp phần offline, UTF-8
.\.venv\Scripts\python.exe -m scripts.demo --save-mock
# Chọn một câu mock
.\.venv\Scripts\python.exe -m scripts.demo --case 3
```

Task 5.2: **332 test offline pass**, `pip check` không có dependency lỗi. Network bị chặn trong suite, chỉ mock model boundary; classifier, harness, registry và JSON chạy thật. 13 kịch bản tích hợp gồm đúng/sai/thiếu phone, đơn không tồn tại, còn/hết hàng, mơ hồ, order → inventory, lặp call, budgets, ngoài phạm vi và injection trong bản sao dữ liệu test. Runner tests thêm trần tổng, HTTP 401/429/502/503/504 và timeout (SDK/built-in), dừng sau một lần gọi, đối chiếu classification/facts và ngăn trộn output mock/live. Pass chứng minh harness deterministic, không chứng minh accuracy/chống injection của Qwen.

Mock mặc định ghi `.cache/demo_mock.json`, không cần key. `--save-mock` ghi thêm [runs/buoi1_mock.txt](runs/buoi1_mock.txt), có nhãn `MOCK` ở report và từng case; không ghi `runs/buoi1.txt`, không dùng cùng `--live`. Audit Unicode characters của JSON compact: prompt classifier 438, agent 252; tool definitions giảm 1.077 → 1.002 ký tự. Không resend assistant preamble; clarification giảm 3 → 2 request. Ký tự và mock usage không phải token Qwen hoặc chi phí thực tế; token usage mock là null.

## Ba demo và live có kiểm soát

| Case | Câu hỏi chuẩn bị | Tool sequence | Request mock / trần mỗi câu |
| --- | --- | --- | --- |
| 1 | Shop ơi, kiểm tra giúp mình đơn PH1001, số điện thoại đặt hàng là 0000000001. | `lookup_order` | 3 / 6 |
| 2 | Shop còn Balo Kaiwin K-Pro màu Xanh Đen, bản freesize (SKU SKUfa2443e21b1ed96be2af) không? | `check_inventory` | 3 / 6 |
| 3 | Shop tra giúp đơn PH1001, số đặt hàng 0000000001. Mình muốn mua lại đôi giày màu Trắng size 38 trong đơn, hiện còn không? | `lookup_order → check_inventory` | 4 / 6 |

Facts độc lập từ JSON: PH1001 đã giao, hai dòng hàng tổng **2.169.000 VND**; balo còn **4**, giá **700.000 VND**; giày `SKU00390d35ebdb0cd8a4da` Trắng/38 hết hàng, giá **1.469.000 VND**. Phone là namespace thử nghiệm, không dùng liên hệ/OTP.

Kết quả LIVE ngày **14/12/2026**, model `Qwen-27B` tại FIT-AI:

| Case | Kết quả thực thi | Request / tool | Token API báo cáo |
| --- | --- | --- | --- |
| 1 | `completed`, `ORDER_FOUND`; đúng trạng thái đã giao, hai dòng hàng, tổng và ngày giao | 3 / 1 | 1.933 |
| 2 | `completed`, `IN_STOCK`; đúng balo Xanh Đen/freesize, quantity=4, giá 700.000 VND | 3 / 1 | 1.464 |
| 3 | `model_error` tại classification; chưa chạy tool, không công bố facts | 1 / 0 | 188 |
| 3b, bổ sung được cho phép riêng | `model_error`, `failure_code=timeout`; dừng sau request đầu, không retry | 1 / 0 | Không có usage |

Câu 3b: “Shop còn Giày Kaiwin Area màu Trắng size 38, SKU SKU00390d35ebdb0cd8a4da không?”. Chỉ dùng để kiểm tra thêm sau khi được cho phép; không tự chạy lại câu 3. Tổng **8 request**, dưới trần 15; **7 response có usage**, tổng số được báo cáo **3.585 token** (3.177 input + 408 output). Không biết token của request timeout, không coi là 0 và không suy ra chi phí tiền. Hai lượt thành công đã được đối chiếu độc lập với JSON cục bộ. Chưa xác định chi tiết nguyên nhân câu 3 từ artifact hiện có; không suy đoán lỗi đó là HTTP 504.

Chỉ chạy live khi được chủ dự án cho phép. Cấu hình `FITAI_API_KEY` trong môi trường process, không đưa key vào Git, chat hoặc command history. Ví dụ nhập ẩn tại PowerShell:

```powershell
$fitaiCredential = Get-Credential -UserName FITAI -Message 'Nhập API key vào trường Password; chỉ dùng cục bộ'
$env:FITAI_API_KEY = $fitaiCredential.GetNetworkCredential().Password
Remove-Variable fitaiCredential
$env:OPENAI_BASE_URL = 'https://api-fit.hcmus.edu.vn/v1'
.\.venv\Scripts\python.exe -m scripts.demo --live --case all
```

Model vẫn là `Qwen-27B`, key đọc từ `FITAI_API_KEY`. Client không truyền `base_url` trong code; SDK nhận địa chỉ qua `OPENAI_BASE_URL`, nếu thiếu thì dùng endpoint mặc định của OpenAI. Cần cấu hình đúng FIT-AI như trên; key không tự xác định server. Không tự đọc `.env`; thiếu key dừng trước inference. **Lệnh trên tiêu thụ quota thật**; chỉ chạy thêm khi được cho phép và môi trường cấu hình đúng. Sau timeout bổ sung đã dừng, không tự retry hoặc đổi provider/model.

Sau live attempt thật, runner append UTF-8 vào `runs/buoi1.txt`: model/timestamp, câu hỏi, classification đã validate, tool sequence/kết quả chọn lọc, câu trả lời, counters, reason, verification và usage SDK nếu có. File hiện chứa hai JSON report nối tiếp theo lần chạy, không phải một JSON document duy nhất. Không headers, credentials, exception body hoặc reasoning. Câu chưa chạy được liệt kê riêng; lỗi không coi là thành công. Không suy ra token thiếu hoặc chi phí tiền.

## Dữ liệu và cấu trúc

```text
data/                 # đúng năm dataset ứng dụng
  products.json
  product_variants.json
  inventory.json
  customers.json
  orders.json
scripts/              # pipeline, classifier, tools, harness, demo
tests/                # offline, cấm network
docs/                 # nguồn dữ liệu, dictionary, chất lượng
runs/buoi1_mock.txt   # ba demo MOCK đã xác minh, không phải live evidence
runs/buoi1.txt        # output thật: ba câu gốc và một lượt bổ sung, giữ cả lỗi
.cache/               # ignored: crawler artifacts và mock reports
```

Catalog công khai từ [Vina Pickleball](https://vinapickleball.vn/): **255 sản phẩm, 3.169 biến thể**, giữ URL nguồn, timestamp và ID ổn định. Không công bố mô tả dài, ảnh hoặc raw HTML. Inventory (**3.169 record**), customers (**100**), orders (**250**, 648 dòng hàng nhúng) là **giả lập**, sinh bằng Python với seed/ngày cố định; không lấy khách thật. Quan hệ: variant → product; inventory/order items → SKU; order → customer. Giá đơn là lịch sử; inventory là snapshot hiện tại, không suy từ website hay trừ ngược lịch sử đơn.

```powershell
# Validate, không sửa dữ liệu hoặc truy cập mạng
.\.venv\Scripts\python.exe -m scripts.validate_business_data
# Chủ động sinh lại nghiệp vụ khi cần
.\.venv\Scripts\python.exe -m scripts.generate_mock_data --seed 2705 --reference-date 2026-12-13 --customers 100 --orders 250
# Extraction offline cần cache cục bộ, không có trong bản clone
.\.venv\Scripts\python.exe -m scripts.run_pipeline --offline
# Thu thập lại nguồn, có truy cập website và kiểm tra robots/điều khoản
.\.venv\Scripts\python.exe -m scripts.run_pipeline
```

Chi tiết: [nguồn/extraction](docs/data_sources.md), [dictionary](docs/data_dictionary.md), [quality report](docs/data_quality_report.md), [đối chiếu nguồn](docs/collection_review.md). Clone có năm JSON để chạy app/tests; tái tạo extraction offline cần cache riêng. Generator ghi từng file atomic, chưa transaction cả ba output; nếu gián đoạn, chạy lại cùng cấu hình rồi validate. Chính sách đổi trả/bảo hành sẽ thiết kế riêng cho PickleHub.

## Giới hạn và lộ trình

Đã xác minh FIT-AI/Qwen hoạt động với hai luồng tra đơn/tồn kho và có usage thật. Luồng mua lại đa tool mới pass offline, live dừng tại classifier; câu bổ sung timeout. Đây là smoke test, không phải evaluation toàn diện hoặc bằng chứng mọi câu tiếng Việt đều đúng. Chưa lưu raw model output để chẩn đoán chi tiết lỗi phân loại. Mã đơn + phone là quy tắc demo, chưa phải authentication production. Label ngoài vẫn không đáng tin; allowlist không loại bỏ mọi rủi ro nội dung hiển thị. Snapshot chưa phải tồn kho thời gian thực.

Sau Buổi 1 mới phát triển: hội thoại/memory, nhận diện khách, ticket, workflow đổi trả/bảo hành, evaluation rộng hơn, RAG, MCP và human approval. Chưa có các phần này, database, backend API hoặc giao diện chatbot.

PickleHub là dự án học thuật, **không liên kết, đại diện hay được bảo trợ bởi Vina Pickleball**. Bản quyền nội dung nguồn thuộc chủ sở hữu; nghiệp vụ hư cấu không mô tả hoạt động thực tế của doanh nghiệp tham khảo.
