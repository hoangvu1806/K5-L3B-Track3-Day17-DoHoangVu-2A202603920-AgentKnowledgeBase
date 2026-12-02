# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên** ĐỖ HOÀNG VŨ · **MSSV** 2A202603920 · **Provider** `openai` · **Strong** `openai/gpt-6-luna` · **Fast** `deepseek/deepseek-v4.1-flash`

## 0. Đọc repo

- Sáu hệ thống dùng cùng bộ 25 câu, model strong và rubric chấm. Mỗi thread có bộ đếm riêng. `llm.imap` gộp usage của worker vào bộ đếm thread gọi dưới khóa. Chi phí judge được loại khỏi chi phí hỏi.
- Metadata gồm `url`, `title`, `section`, `prev`, `next`, `links`, `symbols`; slug lấy từ tên tệp. `prev` và `next` ghi thứ tự điều hướng, với `next` dùng cho cạnh `NEXT` và tool `follow_links`. `links` cấp liên kết cho agent và graph. `symbols` tạo nút API cùng cạnh `MENTIONS` và `MEMBER_OF`.
- Có 13 single-hop, 4 multi-hop, 3 cross-component, 2 aggregation, 2 unanswerable và 1 conflict. Giả thuyết trước khi chạy là flat dễ bỏ sót nguồn ở multi-hop, cross-component và conflict.

## 1. Corpus

| Section | Trang | Section | Trang |
|---|---:|---|---:|
| about | 5 | basics | 8 |
| best-practices | 7 | examples | 13 |
| features | 12 | graph-nexus | 3 |
| installing | 10 | integrations | 6 |
| site | 1 | timeline-js | 24 |
| timeline-react | 21 | **Tổng** | **110** |

Nội dung Markdown dài nhất là `graph-nexus-timeline-js-api` (41.246 ký tự), ngắn nhất là `examples-teammessages` (105). Jaccard trên shingle 5 từ, ngưỡng 0,5, cho 17 cặp gần trùng, trong đó có 16 cặp khác section. Top symbol là `Chart.load` (12 trang), `Chart.layout` (10) và `Chart.foreground` (8). Bản Timeline JS và React có thể tranh cùng vị trí top-k. Q11 còn cần đọc nhiều trang để thấy hai tuyên bố trái nhau.

## 2. Chunking và BM25

| Số trang chuẩn trong top 6 chunk | fixed | heading |
|---|---:|---:|
| q01 | 1/1 | 1/1 |
| q09 | 1/2 | 1/2 |
| q10 | 1/2 | 1/2 |
| q11 | 2/3 | 3/3 |
| q14 | 2/2 | 2/2 |
| Recall trung bình trên 23 câu có nguồn | 92,0% | 93,5% |

Cả hai có ít nhất một trang chuẩn ở 23/23 câu. Breadcrumb đưa tên trang và mục vào BM25. Tokenizer giữ token API đầy đủ và tách camelCase để khớp từ trong câu hỏi, ví dụ `webGLSupport` và “WebGL support”. Thí nghiệm dùng BM25; embedding là tùy chọn.

## 3. Agentic loop

| Ca đo | Hành động của judge | Dừng | Calls agentic / flat | Token vào/ra agentic và flat |
|---|---|---|---:|---|
| q01 | answer | Đủ sau 1 bước | 2 / 1 | 933/168 và 549/37 |
| Hỏi liên kết từ trang PDF Export | follow_links → answer | Đủ sau 2 bước | 3 / 1 | 2313/354 và 869/176 |
| q24 | search × 3 → follow_links | Hết 4 bước, từ chối | 5 / 1 | 7396/958 và 905/27 |

Ở câu bổ sung, `follow_links` trả cả liên kết `next`; câu trả lời gộp trang kế tiếp với ba liên kết trực tiếp. Agentic có thể tăng chi phí mà vẫn dừng quá sớm, như q11 khi judge chỉ thấy phía nói cần PDFKit.

## 4. Wiki

110 trang được biên dịch thành 22 bài chủ đề, 16 alias gần trùng và 6 dòng lint. Trích [lint](data/wiki/_lint.md):

> CONFLICT: PDF export uses PDFKit and optionally SVG-to-PDFKit [graph-nexus-about-security, graph-nexus-integrations-third-party-libraries] vs PDF export needs no dependencies because its writer is built into Nexus [graph-nexus-features-pdf-export].

Đối chiếu [PDF Export](data/raw/graph-nexus-features-pdf-export.md#dependencies), [Security](data/raw/graph-nexus-about-security.md), [Third-party Libraries](data/raw/graph-nexus-integrations-third-party-libraries.md) xác nhận hai phía. `--ask` nêu đúng mâu thuẫn và cả ba nguồn. Chi phí index ước tính **0,1281 USD**, 139 lượt gọi, 224.303/203.101 token vào/ra.

## 5. Knowledge graph

- **1.080 nút.** Metadata gồm 110 Page, 11 Section, 266 Symbol, 11 Object. Nút từ LLM gồm 204 Feature, 142 Value, 122 Option, 66 Component, 59 Method, 32 Library, 30 Event, 27 Mode.
- **3.520 cạnh.** Deterministic có 1.242 cạnh (MENTIONS 434, LINKS_TO 347, MEMBER_OF 256, IN_SECTION 110, NEXT 95). LLM có 690 (CONFIGURED_BY 244, REQUIRES 131, DEFAULT_IS 122, PART_OF 96, ALTERNATIVE_TO 36, IGNORES 32, INCOMPATIBLE_WITH 22, REPLACED_BY 7). Derived có 1.588 (MENTIONED_IN 1.058, RELATED 530).
- **692 ứng viên.** Loại 0 vì ontology và 2 vì evidence (0,29%). Index ước tính 0,0923 USD cho 110 lượt gọi và 138.101/156.938 token vào/ra.
- **Ba triple hữu ích** là `map mode IGNORES view3d`, `PDF export REQUIRES PDFKit` theo trang Security và `Chart.serialize IGNORES Aggregate links`.
- **Triple sai lọt qua** là `Aggregate links CONFIGURED_BY bg`. Câu trích nói aggregate link được đưa xuống nền nếu mọi link con đã ở nền. Triple bỏ mất điều kiện trên các link con. Bộ lọc kiểm sự hiện diện của câu trích, nên không bắt được lỗi suy diễn này.

## 6. GraphRAG

Q11 tìm được 54 trang trong 176 nút, qua 364 cạnh. Sáu trang được chọn gồm Third-party Libraries, Security, Architecture, Graph Nexus, Chart Export và PDF Export, cùng tập trang với flat. Bỏ hub cut-off làm tăng lên 306 nút, 812 cạnh và 88 trang. Ngữ cảnh sau xếp hạng có cùng SHA-256 ở hai cấu hình. Graph giữ thêm mục Dependencies của PDF Export nhờ cho phép hai đoạn mỗi trang, giúp nêu rõ mâu thuẫn và đạt 1,0.

## 7. Benchmark

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| closed_book | 36% | 0% | 13,14 | 1,6 | 80 / 937 | 0,0005 | 0 |
| flat | 84% | 93% | 2,36 | 1,0 | 999 / 77 | 0,0001 | 0 |
| agentic | 92% | 92% | 6,85 | 2,4 | 2215 / 335 | 0,0003 | 0 |
| wiki | 76% | 98% | 3,30 | 1,0 | 1983 / 93 | 0,0002 | 0 |
| graph | 88% | 98% | 4,69 | 1,0 | 2585 / 90 | 0,0003 | 0 |
| hybrid | 90% | 98% | 2,79 | 1,0 | 3158 / 107 | 0,0004 | 0 |

[Kết quả từng câu và từng nhóm](out/benchmark.md). 16 lượt `closed_book` trả rỗng ở giới hạn 500 token, nên được thử lại với 4.096 token. Token và độ trễ tính cả lần đầu.

- **Theo loại câu.** Agentic và hybrid dẫn single-hop (96%) và aggregation (100%). Agentic, graph và hybrid dẫn cross-component (83%). Cả ba và wiki đạt 87,5% multi-hop, với q17 là ví dụ về rủi ro beta. Wiki, graph và hybrid đều đạt 1,0 ở q11. Flat, agentic, wiki và graph cùng đạt 100% trên hai câu unanswerable. Hybrid trả hướng dẫn npm chung cho q25 dù tài liệu không có hướng dẫn riêng cho Svelte.
- **Recall và accuracy.** Flat q11 có recall 100% nhưng chỉ đạt 0,5 vì chọn một phía. Graph q09 cũng có recall 100% nhưng chỉ đạt 0,5 vì thiếu giới hạn về việc mở combo trong map mode. Chỉ số cấp trang đếm nguồn được trích trong ngữ cảnh, kể cả khi đoạn được chọn thiếu đúng dữ kiện.
- **Hòa vốn.** Số câu bằng chi phí index chia cho phần tiết kiệm mỗi câu so với flat. Flat trung bình 0,000138 USD/câu và 1.075 token. Wiki tốn 0,0002452 USD và 2.076 token, graph 0,0003036 USD và 2.675 token. Không có điểm hòa vốn so với flat vì cả hai đều tốn nhiều hơn khi hỏi.
- **Đối chiếu tay 5 câu.** Flat q01 = 1 (đúng hàm WebGL); flat q11 = 0,5 (thiếu phía còn lại); agentic q14 = 1 (migration giống nhau); graph q03 = 1 (layout organic, force-directed); wiki q21 = 0 (không liệt kê ngôn ngữ). Đồng ý với judge 5/5 ở mẫu này. Judge cùng model có thể ưu tiên cách diễn đạt của model hoặc đánh giá quá cao câu trả lời dài.
- **Bootstrap từng cặp trên 25 câu.** Lấy mẫu có hoàn lại 25 câu, lặp 1.000 lần, seed 17, lấy phân vị 2,5% và 97,5%. So với flat, agentic +8 điểm % [2, 16], wiki −8 [−22, 6], graph +4 [−6, 14], hybrid +6 [−6, 16]. Ba khoảng sau chứa 0. Mẫu có 25 câu, chung model chấm và đơn giá theo cấu hình.

## Bonus

- **Graph thắng có lý do.** Trên 8 câu multi-hop, cross-component và conflict, graph và hybrid cùng đạt **87,50%**, hơn flat (**68,75%**) **18,75 điểm phần trăm**, vượt ngưỡng 15 điểm. Ba câu q11, q14 và q17 đều tăng từ 0,5 lên 1,0. Việc ưu tiên đoạn gốc theo BM25 trước các fact của graph giúp giữ được mục Dependencies ở q11 và đoạn chỉ dẫn migration JS ở q14. Hai hệ thống được chạy lại trên đủ 25 câu sau khi sửa cách truy hồi. Cùng bộ câu đã được dùng để chẩn đoán lỗi, nên mức tăng này cần được kiểm tra trên một tập riêng trước khi suy rộng.
- **Global Summaries.** Louvain gom 110 trang thành 6 cộng đồng trên đồ thị trang có trọng số. Model tóm tắt mỗi cộng đồng từ đoạn đầu trang và triple có evidence, rồi đọc toàn bộ 6 tóm tắt khi trả lời. Global đạt **25%** trên q07 (0,5) và q21 (0), so với 75% của flat và graph, và 100% của hybrid và agentic. Q07 có thêm nhận định mà judge xem là thiếu căn cứ; q21 thiếu danh sách ngôn ngữ. Index tốn thêm 0,0152 USD và 6 lượt gọi. Chi phí hỏi trung bình 0,00121 USD/câu trên hai câu.

## 8. Khuyến nghị

Với bộ tài liệu SDK có cấu trúc tương tự, tôi sẽ triển khai flat BM25 làm mặc định vì đạt 84% với độ trễ 2,36 giây. Có thể thử agentic cho câu cần nhiều nguồn khi chấp nhận tăng thời gian và chi phí. Tôi sẽ dùng lint wiki để rà các tuyên bố mâu thuẫn, vì q11 cho thấy lợi ích cụ thể của việc tổng hợp bằng chứng trước.
