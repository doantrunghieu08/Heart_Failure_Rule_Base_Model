# Mô hình rule-based hỗ trợ suy tim

Bản Python chạy cục bộ từ hai tài liệu trong `docs`: bốn mô hình, danh mục 23 luật, chuẩn hóa đầu vào và giải thích từng điều kiện. Chạy bằng Python 3.11 trở lên, không cần cài thư viện ngoài khi chạy từ thư mục dự án.

Đây là **bản nghiên cứu phiên chép quy tắc nguồn**, chưa được thẩm định lâm sàng. Các kết quả khớp luật có trạng thái `CANDIDATE`, `research_only: true`, cần bác sĩ rà soát. Không tự tạo đơn, chọn liều hoặc ngừng thuốc.

## Mở giao diện web

Trong thư mục dự án, chạy:

```powershell
python -m hf_rulebase.web
```

Sau đó mở **http://127.0.0.1:8000** bằng trình duyệt. Trên Windows có thể nhấp đúp `start_web.bat`. Nếu cổng đang được sử dụng, chạy `python -m hf_rulebase.web --port 8001` rồi mở địa chỉ tương ứng. Nhấn Ctrl+C trong cửa sổ máy chủ để dừng.

Giao diện tiếng Việt đi theo bốn bước tuần tự, mỗi bước tương ứng một mô hình:

1. **Chẩn đoán:** nhập triệu chứng, yếu tố nguy cơ và sinh hiệu, chạy M1 để nhận định ban đầu. Chưa chạy các mô hình phía sau.
2. **Gợi ý xét nghiệm:** dùng nhận định bước 1 để chạy M2, xem xét nghiệm được gợi ý rồi bổ sung kết quả nếu có. Hệ thống cập nhật lại chẩn đoán từ kết quả mới.
3. **Hỗ trợ điều trị:** chuyển giai đoạn, kiểu hình và bằng chứng chẩn đoán sang M3 để xem định hướng điều trị, kết hợp bối cảnh lâm sàng. Không yêu cầu nhập lại kết luận chẩn đoán.
4. **An toàn thuốc:** đối chiếu thuốc hiện tại/dự kiến và chạy M4 để kiểm tra tương tác, cảnh báo trong bối cảnh các bước trước. M4 chưa chạy ở bước hỗ trợ điều trị.

Không nhảy qua bước chưa được đánh giá. Có thể tiếp tục khi dữ liệu còn thiếu để nhận gợi ý bổ sung; điều này không xác nhận chẩn đoán hay an toàn thuốc. Sửa dữ kiện bước trước sẽ yêu cầu chạy lại các bước sau. Cảnh báo dấu hiệu sinh tồn nguy hiểm vẫn được báo ngay ở bước đầu. Lô Excel tự chạy cả luồng theo thứ tự cho từng dòng.

Các chức năng khác:

- **Ca bệnh:** bốn tab tương ứng chẩn đoán, xét nghiệm, hỗ trợ điều trị và an toàn thuốc. Bao gồm tất cả cờ nhị phân engine sử dụng; trường phức hợp hoặc ngoài biểu mẫu có thể nạp bằng JSON nâng cao. Dùng ca giả lập để thử nhanh.
- **Nhập Excel:** chọn tệp `.xlsx`, xem lỗi từng dòng, mở ca để bổ sung dữ kiện hoặc đánh giá cả lô. Giao diện hỗ trợ tối đa **8 MB, 10.000 dòng** mỗi tệp, tự chia thành các lô nhỏ khi đánh giá.
- **Kết quả:** hiển thị mô hình thuộc bước hiện tại, kèm cảnh báo, giải thích từng điều kiện, dữ liệu chuẩn hóa, nguồn gốc và danh sách trường thiếu. Khi sửa dữ liệu, kết quả cũ được đánh dấu cần chạy lại và không thể tải như một kết quả hiện hành.
- **Bộ quy tắc:** tra cứu 23 luật, xem điều kiện/đầu ra và lý do hai luật khóa; tìm kiếm toàn bộ 206 biến.
- **Tải dữ liệu:** xuất ca JSON, kết quả JSON và lô đã nhập. Không tự lưu bệnh án vào database hay bộ nhớ trình duyệt lâu dài; dữ liệu chỉ có trong phiên đang mở. Tải dữ liệu cần giữ trước khi đóng hoặc tải lại trang.

Số đo trong biểu mẫu dùng đơn vị hiển thị, thời điểm theo **UTC+7**. Khi nạp Excel/JSON, đơn vị chưa xác minh và trạng thái stale/invalid vẫn được giữ đến khi người nhập chỉnh sửa; chỉ bổ sung giờ không tự xác nhận đơn vị. Có thể chủ động áp dụng một thời điểm chung cho các số đo đã nhập nếu đã xác nhận chúng được thực hiện cùng lúc.

Máy chủ chỉ lắng nghe tại `127.0.0.1`, không cần Node/npm hoặc Internet để chạy ứng dụng. Mọi yêu cầu phân tích chạy qua backend Python có kiểm tra Host/Origin và token của phiên máy chủ. Đây là bản dùng cục bộ, chưa có đăng nhập, lưu lịch sử phê duyệt hay cơ chế để mở cho nhiều người dùng qua Internet.

Kiểm tra backend và logic giao diện:

```powershell
python -m unittest discover -v
node --test tests/web_ui.test.mjs
```

Node chỉ cần cho nhóm kiểm thử JavaScript. Gói không dùng framework frontend hoặc CDN. Đã kiểm tra bằng trình duyệt tự động trên kích thước desktop/mobile: luồng chẩn đoán → xét nghiệm → hỗ trợ điều trị → an toàn thuốc, cập nhật EF, cảnh báo ACE-I/ARNI chỉ ở bước 4, khóa lại các bước sau khi sửa dấu hiệu, nhập và đánh giá đủ 1.254 lượt Excel. Đây là kiểm tra phần mềm, không phải thẩm định lâm sàng.

## Chạy một ca nhập tay

Từ thư mục `D:\Heart_Failure_Rule_Base_Model`:

```powershell
python -m hf_rulebase evaluate examples/case_hfref.json --output results/case_hfref.json
python -m hf_rulebase evaluate examples/case_acei_arni.json --output results/case_acei_arni.json
```

Hai ca mẫu hoàn toàn giả lập. Ca thứ nhất minh họa Stage C/HFrEF và gợi ý dự thảo; ca thứ hai minh họa kiểm tra khoảng cách ACE-I/ARNI dưới 36 giờ. Kết quả vẫn có những nhánh thiếu dữ liệu, không mặc định mọi thuốc đều an toàn.

## Nhập Excel mẫu và chạy theo từng dòng

```powershell
python -m hf_rulebase import-excel "D:\Downloads\Suy tim_9.11.xlsx" --profile examples/excel_profile_unconfirmed.json --output results/excel_results.json
```

Hỗ trợ `.xlsx` theo tệp mẫu hoặc chỉ có các cột dữ kiện lâm sàng cần dùng. Các cột ICD và hành chính không bắt buộc. Có thể chọn sheet bằng `--sheet Sheet1`. Mỗi dòng được chuẩn hóa và đánh giá độc lập; kết quả chứa `rows`, `issues`, `result` và `summary`. Lỗi một dòng không làm mất dòng hợp lệ. Không ghi đè tệp đầu vào.

Profile mặc định **chưa xác nhận** đơn vị và ý nghĩa `HuyetApCao`/`HuyetApThap`. Bộ nhập giữ các giá trị chưa đủ thông tin ở trạng thái thiếu/mơ hồ, không tự đổi hai cột theo độ lớn. Chỉ cấu hình ánh xạ và đơn vị khi đã xác minh với nguồn dữ liệu. Ví dụ hình dạng cấu hình:

```json
{
  "version": "profile-da-xac-minh-tai-co-so",
  "units": {"CanNang": "kg", "ChieuCao": "cm", "NTProBNp": "pg/mL"},
  "blood_pressure_mapping": null
}
```

Nếu đã xác minh huyết áp, `blood_pressure_mapping` phải có hai khóa `systolic`, `diastolic`, mỗi khóa trỏ tới một trong hai cột nguồn và không trùng nhau. Cần khai báo cả đơn vị hai cột. Không có giá trị mặc định cho ánh xạ này.

Excel mẫu thiếu thời điểm lấy mẫu/siêu âm/sinh hiệu: chương trình **không lấy `NgayKham` thay cho thời điểm đo**. Số đo có đơn vị hợp lệ vẫn được đối chiếu với ngưỡng; nếu thiếu thời điểm, kết quả ghi cảnh báo `OBSERVATION_TIME_UNKNOWN`, chưa xác định độ mới. Dữ kiện đã đánh dấu `STALE`/`INVALID` vẫn bị loại khỏi suy luận. Các phép tính khoảng cách liều thuốc vẫn cần thời điểm thật. Công thức Excel và cached value không dùng để suy luận; yêu cầu xuất values-only. Không chạy macro hoặc mở liên kết workbook ngoài.

Các cột `ChanDoanICD`, `ICDChinh`, `ICDPhu`, `MaBenhKemTheo` được bỏ qua hoàn toàn, không lưu thành facts hoặc suy ra suy tim/bệnh đồng mắc. Thay đổi riêng các cột này không thay đổi kết quả. M1 suy luận từ triệu chứng, yếu tố nguy cơ được đánh giá độc lập, sinh hiệu, peptide và siêu âm tim. Luật 1.5/1.6 lấy bằng chứng suy tim từ điều kiện Luật 1.3 trước khi phân loại EF; không yêu cầu nhập sẵn kết luận suy tim.

Excel có thể dùng tên cột canonical như `kho_tho_khi_gang_suc`, `ext.structural_abnormality`, `echo.ef`, `ext.care_setting`; hỗ trợ thêm `EF` và `NYHA`. Giá trị nhị phân dùng Có/Không hoặc true/false. Khai báo đơn vị trong profile theo tên cột nguồn, ví dụ `{"units":{"EF":"%"}}`. Các mục thiếu vẫn giữ là chưa biết. `SoVaoVien`, nếu có, chỉ phục vụ gom hồ sơ khi thống kê, không tham gia chẩn đoán.

## Cấu trúc ca bệnh

Đầu vào gồm `facts` (object hoặc array theo canonical schema) và `medications` (danh sách có cấu trúc). Các tên biến S2 được giữ trong registry; các trường phức hợp được tách thành dữ kiện canonical cho engine.

```json
{
  "facts": {
    "kho_tho_khi_gang_suc": true,
    "ext.structural_abnormality": true,
    "sieu_am_tim_ef": {
      "ef": {"value": 35, "unit": "%", "observed_at": "2026-11-22T08:00:00+07:00"}
    }
  },
  "medications": []
}
```

Đồng thời chấp nhận `echo.ef` thay cho `sieu_am_tim_ef.ef`. Dạng canonical array:

```json
{
  "facts": [
    {"key": "echo.ef", "value": 35, "status": "KNOWN", "unit": "%", "observed_at": "2026-11-22T08:00:00+07:00", "source_ref": "manual:echo"}
  ]
}
```

- Nhị phân: `true`/`false` hoặc `Có`/`Không`. Rỗng/`NULL` là chưa biết; không ép thành false.
- Số đo lâm sàng dùng đơn vị rõ ràng. `observed_at`, nếu có, phải có múi giờ; thiếu thời điểm tạo cảnh báo về độ mới, không tự chặn đối chiếu giá trị. EF/SpO₂: `%`; HA: `mmHg`; nhịp thở/mạch: `/min`; peptide: `pg/mL`; K/Na: `mmol/L`; creatinin: `umol/L`; eGFR: `mL/min/1.73m2`. Chưa tự quy đổi đơn vị.
- Dấu phẩy thập phân/phân nhóm mơ hồ bị từ chối. Dùng số JSON hoặc chuỗi số với dấu chấm thập phân.
- `INVALID`, `STALE`, `AMBIGUOUS`, `CONFLICT`, `NOT_ASSESSED` không được dùng như dữ kiện xác định.
- Các alias có giá trị trái nhau thành `CONFLICT`. Không nhận biến đầu ra hoặc tên `derived.*` do bên gọi tự truyền vào.
- Đánh giá triệu chứng tổng hợp trái với các triệu chứng cụ thể được giữ là mâu thuẫn; nhánh điều trị HFpEF còn yêu cầu HF đã được xác nhận.
- ICD và nhãn chẩn đoán không được sử dụng làm đầu vào suy luận. BMI chỉ tính từ chiều cao và cân nặng có đơn vị hợp lệ; không tự gán béo phì từ BMI.

Các dữ kiện mở rộng dùng trực tiếp trong luật nằm ở `hf_rulebase/normalize.py` (`BOOLS`) và các điều kiện trong `rules.py`. Ví dụ: `ext.current_hf_symptoms`, `ext.prior_hf_symptoms`, `ext.symptom_assessment_complete`, `ext.structural_abnormality`, `ext.diastolic_evidence`, `ext.acute_hf_confirmed`, `ext.clinically_stable` và `ext.no_severe_contraindications`. Đây phải là dữ kiện đã được đánh giá, không phải mặc định để điền cho đủ.

`ext.older_patient`, `ext.frailty_confirmed`, `ext.cognitive_impairment` yêu cầu đánh giá chuyên môn; engine không tự chọn ngưỡng tuổi hoặc thang điểm. Giảm huyết áp tư thế chỉ tính khi có cặp đo và `ext.orthostatic_protocol_verified=true`.

Để chỉnh một ca đã nhập Excel, lấy **các facts gốc** từ `result.normalization.facts` (bỏ các `derived.*`), bổ sung đơn vị/thời điểm và chuyển thành `{"facts": [...], "medications": [...]}`. Danh sách thuốc phải được đối chiếu và bổ sung từ nguồn thực tế.

## Thuốc và phạm vi kiểm tra

Mỗi thuốc có `scope` (`CURRENT`, `PLANNED`, `HISTORICAL`), `mapping_status`, `ingredients` và thời điểm liều khi cần. Chỉ `VERIFIED` được phân nhóm. Danh mục nhận dạng tên generic rất hẹp theo S1; biệt dược từ Excel luôn `UNMAPPED`. Có thể nhập `classes` đã được dược sĩ xác minh (`ACEI`, `ARNI`, `ARB`, `MRA`, `NSAID`, `CORTICOID`, `TZD`, `CLASS_I_ANTIARRHYTHMIC`, `OTHER`). `OTHER` chỉ dùng sau khi thực sự xác minh rằng thuốc không thuộc nhóm được kiểm tra.

`ext.medications_complete=true` chỉ được nhập khi đã đối chiếu đầy đủ thuốc hiện tại, dự kiến và bệnh sử thuốc liên quan. Thiếu giờ ACE-I cuối/ARNI đầu hoặc còn thuốc chưa nhận dạng sẽ giữ các nhánh âm tính ở trạng thái chưa xác minh. Khi dùng đồng thời hai nhóm được xác minh, cảnh báo vẫn hiển thị dù còn thiếu các thuốc khác. Thuốc phối hợp sacubitril/valsartan được nhận dạng từ chuỗi generic hoặc hai hoạt chất có cấu trúc.

Không tự đếm số mục biệt dược thành số thuốc. `so_luong_thuoc_dong_thoi` phải là số đã được đối chiếu theo chính sách chuyên môn. Chưa có cơ sở dữ liệu tương tác/sai liều đầy đủ.

## Đọc kết quả

- `assessment.hf_status`: `RULE_SUPPORTED` khi M1 khớp luật nhận định suy tim; nếu chưa đủ dữ kiện giữ `INSUFFICIENT_DATA`. `supporting_rule_ids` chỉ ra luật nguồn. Không lấy chẩn đoán có sẵn để tính thống kê. `ext.hf_confirmed` nằm ở bối cảnh điều trị/an toàn thuốc; không chi phối kết quả chẩn đoán M1.
- `workflow`: thứ tự các bước và mô hình đã đánh giá. Đặt `workflow_step` từ 1 đến 4 trong ca JSON để chạy đến mô hình tương ứng; mặc định 4 cho CLI/lô. Mô hình chưa đến bước trả `DEFERRED`, không tạo gợi ý hay cảnh báo thuốc. `derived.hf_context` chuyển bằng chứng M1 sang các mô hình sau; đánh giá lâm sàng tường minh vẫn được giữ nếu có.
- `assessment.rule_coverage`: tỷ lệ luật đánh giá được = số luật có kết quả TRUE/FALSE chia số luật không bị khóa. Đây không phải xác suất mắc bệnh, độ chính xác hay tỷ lệ đáp ứng điều trị. Bộ 23 luật không có công thức xác suất; `disease_probability_percent` giữ `null`.
- Giao diện Excel hiển thị tỷ lệ Stage A/B/C/D và HFrEF/HFmrEF/HFpEF, giữ nhóm chưa phân loại và mâu thuẫn trong mẫu số. Gom các lượt cùng `SoVaoVien` thành một hồ sơ, phân nhóm theo ngày khám mới nhất; cùng ngày có phân loại trái nhau giữ mâu thuẫn, thiếu ngày thì đối chiếu mọi lượt. Lượt thiếu mã không được tính vào mẫu số hồ sơ. `SoVaoVien` có thể là mã đợt điều trị, cần xác minh hoặc thay bằng định danh người bệnh thống nhất để có số bệnh nhân duy nhất chính xác.
- `normalization.facts`: dữ kiện có kiểu, đơn vị, thời điểm, trạng thái và nguồn.
- `normalization.model_inputs`: đủ 141 dòng đầu vào theo bốn view S2; dữ kiện không có giữ `MISSING`, trường phức hợp có thể `PARTIAL`.
- `model_results`: bốn mô hình và đủ 65 khóa đầu ra; đầu ra ngoài phạm vi S1 trả `NOT_IMPLEMENTED`/`null`.
- `rule_evaluations`: đủ 23 luật; `TRUE`, `FALSE`, `UNKNOWN` hoặc `DISABLED`, kèm trace và trường thiếu.
- `derived_lineage`: cách tính các dữ kiện dẫn xuất; có thể lần từ điều kiện về phép đo/thuốc nguồn.
- `recommendations`, `alerts`: kết quả ứng viên cần rà soát. Cảnh báo sinh tồn vượt ngưỡng S1 vẫn được báo là dữ kiện cần rà soát nếu thiếu bối cảnh suy tim cấp.
- `snapshot_hash`: kiểm tra tái lập; cùng dữ kiện và phiên bản tạo cùng kết quả. Không thay thế lưu trữ bệnh án, chữ ký hoặc phân quyền.

`FALSE` chỉ nói điều kiện không khớp. Danh sách cảnh báo rỗng không khẳng định an toàn. Chưa có kết quả nguy cơ tử vong/tái nhập viện vì S1 không có công thức dự báo.

## Luật đã thực thi và điểm còn khóa

21 luật thực thi ở chế độ nghiên cứu; hai luật `3.6`, `4.2` giữ `DISABLED`, kèm lý do trong kết quả. Tất cả luật vẫn chưa có phê duyệt lâm sàng.

| Phần | Phạm vi thực hiện |
|---|---|
| M1, 1.1–1.9 | Phiên chép Stage, EF, bệnh cảnh, cảnh báo với logic ba trạng thái. Stage D ưu tiên C; giữ khoảng hở EF 40–41/49–50 thành mơ hồ. |
| M2, 2.1–2.4 | Gợi ý bộ xét nghiệm và đánh giá chuyên khoa; không tự chọn thăm dò xâm lấn hoặc tự đặt ưu tiên thời gian. |
| M3, 3.1–3.5 | Nhận dạng nhánh và gợi ý hướng điều trị dự thảo; không tính/chọn liều. |
| M3, 3.6 | Khóa vì ngưỡng đáp ứng dạng khoảng, AND–OR và liều tối đa chưa rõ. |
| M4, 4.1 | Kiểm tra dùng đồng thời và khoảng cách 36 giờ, cần thuốc/thời điểm xác minh. |
| M4, 4.2 | Khóa vì ngưỡng K và ngữ nghĩa kết hợp kali/thận chưa thống nhất. |
| M4, 4.3 | Bản nghiên cứu chỉ áp dụng HF đã xác nhận; chưa bao phủ Stage A và ngoại lệ từng hoạt chất. |
| M4, 4.4 | Phiên chép tổ hợp đa thuốc + lão khoa + giảm HA tư thế; đánh giá đầu vào phải được xác minh. |

Stage B/C và suy tim cấp vẫn dùng ngưỡng peptide trong S1 để kiểm chứng phiên chép nguồn, **không tuyên bố đây là tiêu chuẩn chẩn đoán đã được xác nhận**. Cách đặt ngoặc AND–OR có ghi trong từng luật. Chưa tự đánh giá độ mới xét nghiệm theo TTL; bên nhập/tích hợp phải đánh dấu `STALE` theo quy trình được chuyên gia duyệt. Chưa có quy trình phê duyệt/triển khai lâm sàng trong phần mềm này.

```powershell
python -m hf_rulebase rules --output results/rules.json
python -m unittest discover -v
```

## Gọi từ mã Python

```python
import json
from pathlib import Path
from hf_rulebase import evaluate_case

case = json.loads(Path("examples/case_hfref.json").read_text(encoding="utf-8"))
result = evaluate_case(case)
print(result["model_results"][0]["outputs"]["kieu_hinh_ef"])
```

## Cấu trúc mã

```text
hf_rulebase/
  logic.py       # AST, logic ba trạng thái, trace
  normalize.py   # Validation và alias dữ kiện
  derive.py      # Dữ kiện dẫn xuất và kiểm tra thời điểm thuốc
  rules.py       # Danh mục thực thi 23 luật S1
  engine.py      # Điều phối M1 → M2 → M3 → M4 và hợp đồng đầu ra
  excel.py       # Đọc XLSX nguồn bằng OOXML
  cli.py         # Lệnh cục bộ; ghi kết quả nguyên tử
  web.py         # API và máy chủ web chỉ chạy trên loopback
  web_static/    # Giao diện HTML/CSS/JavaScript tiếng Việt
  data/registry.json
tests/
examples/
```

Hồ sơ phân tích thiết kế gốc ở `deliverables/Thiet_ke_he_thong_suy_tim`. Phần triển khai hiện tại có thư viện/CLI và giao diện web cục bộ; chưa có database, tài khoản/phân quyền theo người dùng, lưu lịch sử duyệt, tích hợp HIS/LIS hoặc vận hành production. Kết quả JSON có dữ liệu sức khỏe: giữ trong nơi được phép truy cập; CLI chỉ in thống kê, máy chủ web không ghi request chứa bệnh án vào access log.
