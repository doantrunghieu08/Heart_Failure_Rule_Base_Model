# Báo cáo thực trạng dữ liệu bệnh viện & Nhu cầu bổ sung cho hệ thống Rule-Based Suy tim

> **Phạm vi đối chiếu:** [Suy tim.xlsx](../Suy%20tim.xlsx) (dữ liệu khám mới nhất), [thuốc.xlsx](../thu%E1%BB%91c.xlsx) (danh mục hoạt chất tim mạch) đối chiếu với bộ **4 mô hình / 23 quy tắc nguồn** (`docs/Rules-based_Suy tim.docx`) và **206 biến** từ điển dữ liệu.

---

## 1. Tổng quan dữ liệu hiện có

### 1.1. Tệp dữ liệu khám lâm sàng (`Suy tim.xlsx`)
So với bản mẫu trước (`Suy tim (1).xlsx`: 1.254 dòng, 29 cột), tệp mới mở rộng quy mô gần **17 lần** và cải thiện rõ chất lượng cột sinh hiệu/chức năng thận:

| Chỉ tiêu | Giá trị thực tế | Ghi chú |
|---|---|---|
| Tổng số lượt khám | **21.015 lượt** | Từ `2025-01-02` đến `2026-11-30` (31 cột) |
| Số mã `SoVaoVien` duy nhất | **4.584 hồ sơ** | `17.438` mã tiếp nhận (`SoTiepNhan`) |
| Nhân khẩu học | Tuổi trung vị **81** (4–105); Nam **73,7%** (15.478), Nữ **26,3%** (5.537) | Quần thể người cao tuổi chiếm đa số |
| Bối cảnh khám (`Kham`) | **100% ngoại trú** (92 tên phòng khám `Khám Nội [Tim Mạch]`, `Khám Nội`…) | Không có lượt Cấp cứu / Nội trú / ICU |
| Lượt có mã ICD `I50` | **20.991 / 21.015 lượt (99,9%)** · 4.583/4.584 hồ sơ | Hệ thống không dùng ICD làm đầu vào chẩn đoán M1 |
| Cải thiện cột so với bản cũ | Tách rõ `HuyetApTamThu`, `HuyetApTamTruong`, thêm `Mach`, `MDRD`, `clcr` | Các ô xét nghiệm đã kèm sẵn đơn vị (`pg/ml`, `Umol/l`, `mmol/l`, `%`) |

#### Tỷ lệ điền đầy đủ theo từng nhóm cột trong `Suy tim.xlsx`

| Nhóm dữ liệu | Cột trong Excel | Số lượt có dữ liệu | Tỷ lệ | Vấn đề chất lượng dữ liệu đã phát hiện |
|---|---|---:|---:|---|
| Hành chính / ICD | `SoVaoVien`, `SoTiepNhan`, `Tuoi`, `GioiTinh`, `NgayKham`, `Kham`, `ICDChinh`, `MaBenhKemTheo`, `TongLuotKham` | 21.015 | 100,0% | Đầy đủ; `ICDPhu` đạt 91,5% (19.239) |
| Thể trạng | `CanNang` / `ChieuCao` | 21.008 / 3.323 | 100,0% / 15,8% | Thiếu đơn vị trong ô (cần mặc định `kg`/`cm`); chỉ tính được BMI ở ~15,8% lượt |
| Sinh hiệu | `HuyetApTamThu` / `HuyetApTamTruong` / `Mach` | 5.347 / 5.341 / 4.540 | 25,4% / 25,4% / 21,6% | Thiếu giờ đo (`observed_at`); **thiếu hoàn toàn `NhipTho`, `SpO2`** |
| Chức năng thận | `MDRD` / `clcr` / `CreatininMau` | 20.970 / 20.970 / 4.611 | 99,8% / 99,8% / 21,9% | **6.014 lượt `MDRD = 0.00`** là giá trị rỗng giả (khi không làm Creatinin); chỉ **14.956 lượt (71,2%)** là eGFR thực |
| Peptide bài niệu | `NTProBNp` | 3.367 | 16,0% | 100% có đơn vị `pg/ml`; không có cột `BNP` |
| Điện giải | `Na` / `K` / `Cl` | 4.735 / 4.738 / 4.741 | ~22,5% | 100% có đơn vị `mmol/l`; thiếu giờ lấy mẫu |
| Chuyển hóa / nước tiểu | `HbA1c` / Lipid (`HDL, LDL, Chol, TG`) / `CreatininNieu` / `AlbuminNieu` | 2.165 / ~3.835 / 848 / 781 | 10,3% / 18,3% / 4,0% / 3,7% | `CreatininNieu` có **83 lượt** ghi đơn vị `"Lần"`, `AlbuminNieu` có **22 lượt** ghi `"lần"` (lỗi đơn vị nguồn) |
| Đơn thuốc | `Thuoc` | 18.945 | 90,1% | Dạng chuỗi tự do phân tách `;` kèm liều `(S:1.0 Viên)`; chưa tách thuốc đang dùng vs thuốc mới kê vs đã ngừng |

---

### 1.2. Tệp danh mục hoạt chất thuốc (`thuốc.xlsx`)

| Chỉ tiêu | Giá trị thực tế | Ghi chú chất lượng |
|---|---|---|
| Quy mô tệp | **968 dòng** (Sheet1: 939 dòng; Sheet2: 29 dòng MRA) | Gộp lại còn **348 tên biệt dược (`TenBietDuoc`)** và **24 hoạt chất chuẩn**, 0 xung đột |
| Nhóm thuốc được phủ | 6 nhóm tim mạch: `ACEi` (236), `ARB` (294 — gồm cả `Sacubitril+Valsartan`), `Beta blocker` (145), `CCB` (165), `Diuretic` (99), `MRA` (29) | **Chưa có:** `SGLT2i`, `NSAID`, `Corticoid`, `TZD`, `Chống loạn nhịp nhóm I`, thuốc bệnh đồng mắc |
| Độ phủ trên `Suy tim.xlsx` | Khớp chính xác **29.237 / 126.247 dòng thuốc (23,2%)** · **99 / 924 tên biệt dược** | Phân bố nhóm đã khớp: Beta blocker (8.287), ARB (7.490), MRA (5.621), Diuretic (5.234), CCB (3.980), ACEi (2.937), ARNI (761) |
| Lỗi dữ liệu trong `thuốc.xlsx` | 1. Cột `TenThuoc` (cột C, Sheet1) bị **lệch dòng so với `TenBietDuoc` (cột B)** ở **689/939 dòng**.<br>2. Nhãn `NhomThuoc` chỉ ghi 1 nhóm nên gán `Sacubitril+Valsartan` thành `ARB`, `Coveram` (Perindopril+Amlodipin) thành `CCB`, `Ebitac` (Enalapril+HCTZ) thành `Diuretic`.<br>3. Một số lỗi chính tả hoạt chất (`Enalaprin`, `Perindoril`, `Bisoprolol funmaralate`, `Hypochlorothiazide`). | Bộ engine hiện đã **khắc phục tự động** bằng cách đối chiếu qua `TenBietDuoc` → tách từng hoạt chất riêng lẻ → phân nhóm chuẩn. |

---

## 2. Mức độ đáp ứng của dữ liệu hiện tại với 4 Mô hình (23 Luật)

| Mô hình | Khả năng chạy tự động trên `Suy tim.xlsx` | Tín hiệu thực tế đã phát hiện trên 21.015 lượt | Nguyên nhân nghẽn chính |
|---|---|---|---|
| **M1 · Chẩn đoán & phân loại (Luật 1.1–1.9)** | **Chưa chốt được Stage / EF** (chỉ phát tín hiệu sơ bộ & cảnh báo sinh tồn) | • **2.253 lượt** `NT-proBNP ≥ 125 pg/mL` (tín hiệu nghi ngờ Stage B/C)<br>• **1.559 lượt** `NT-proBNP ≥ 300 pg/mL`<br>• **99 lượt** `HA tâm thu < 90 mmHg`, **14 lượt** `Mạch < 40 hoặc > 130` (cảnh báo Luật 1.9) | Thiếu hoàn toàn **triệu chứng cơ năng/thực thể**, **EF siêu âm tim**, **bất thường cấu trúc/tâm trương**, **NYHA**, **nhịp thở/SpO₂** |
| **M2 · Gợi ý cận lâm sàng (Luật 2.1–2.4)** | **Chưa tự kích hoạt được** | 0 lượt tự động từ Excel thô (chỉ chạy khi bác sĩ bổ sung triệu chứng/yếu tố nguy cơ) | Phụ thuộc triệu chứng/nguy cơ (2.1–2.2) và dữ kiện mạch vành / LVH / EF (2.3–2.4) |
| **M3 · Hỗ trợ điều trị (Luật 3.1–3.6)** | **Chưa tự kích hoạt được** | Phụ thuộc hoàn toàn vào đầu ra Stage C + kiểu hình EF từ M1 | Thiếu `Stage`, `EF`, tình trạng **sung huyết**, **ổn định lâm sàng**, **chống chỉ định** (và Luật 3.6 đang khóa) |
| **M4 · An toàn thuốc (Luật 4.1–4.4)** | **Chạy được 4.1 & 4.2**; chưa chạy được 4.3 & 4.4 | • **1 lượt** kê đồng thời **ACE-I + ARNI** trên cùng đơn (Luật 4.1 `SEVERE`)<br>• **372 lượt** khớp **Luật 4.2 chính thức** (RAAS/MRA đã xác minh + `K > 5.0` / `Cr > 221` / `eGFR < 30`)<br>• **390 lượt** cảnh báo sinh hóa vượt ngưỡng chưa đối chiếu thuốc (`4.2-meds-unverified`)<br>• **96 lượt** `K > 5.0` (**12 lượt > 5.5**), **103 lượt** `Cr > 221`, **682 lượt** `eGFR < 30`<br>• **14.396 lượt (68,5%)** có **≥ 5 thuốc/đơn** | • **Luật 4.1 (36h):** thiếu giờ liều cuối ACE-I / liều đầu ARNI giữa các lần tái khám<br>• **Luật 4.3:** thiếu danh mục **NSAID / Corticoid** (đang có **633 lượt** trong `Suy tim.xlsx` bị lọt!) và thiếu cờ thuốc mới kê<br>• **Luật 4.4:** thiếu **HA tư thế đứng–nằm** và đánh giá **Frailty / suy giảm nhận thức** |

---

## 3. Cần bổ sung những gì? (Sắp xếp theo thứ tự ưu tiên)

### Ưu tiên 1 — Bổ sung cột lâm sàng tối thiểu vào tệp khám (`Suy tim.xlsx`) để mở khóa M1, M2, M3

| Thứ tự | Dữ liệu cần xuất thêm từ HIS / EMR | Mở khóa trực tiếp các luật | Khuyến nghị định dạng cột |
|---:|---|---|---|
| **1** | **Triệu chứng suy tim cơ năng / thực thể** (ít nhất cờ tổng hợp `Có/Không triệu chứng suy tim` hoặc tách: khó thở gắng sức, khó thở khi nằm, mệt mỏi, phù chi dưới, ran ẩm, tĩnh mạch cổ nổi) | **1.1, 1.2, 1.3, 1.4, 1.7, 2.1, 2.2** — chuyển **2.253 lượt** có `NT-proBNP ≥ 125` từ "nghi ngờ B/C" thành kết luận Stage B hoặc Stage C chính xác | `Có` / `Không` / để trống (`NULL`) khi chưa khai thác (không tự điền `Không` cho ô trống) |
| **2** | **Siêu âm tim: `EF (%)`**, bất thường cấu trúc tim (`ext.structural_abnormality`), bằng chứng rối loạn tâm trương (`ext.diastolic_evidence`) | **1.2, 1.3, 1.5 (HFrEF), 1.6 (HFmrEF), 1.7 (HFpEF), 2.3, 2.4, 3.1–3.4** | Số `%` cho `EF` (giữ đúng số, không làm tròn biên 40–41 / 49–50); `Có`/`Không` cho 2 cờ cấu trúc & tâm trương |
| **3** | **Phân độ `NYHA`** (`I`, `II`, `III`, `IV`) & **yếu tố nguy cơ tường minh** (THA, ĐTĐ, béo phì, BTM, BMV, hóa trị độc tim — không suy từ ICD) | **1.1 (Stage A), 1.4 (Stage D), 2.1, 2.2** | `I` / `II` / `III` / `IV`; các yếu tố nguy cơ dạng `Có`/`Không` |
| **4** | **Bối cảnh điều trị M3:** tình trạng sung huyết (`ext.congestion`), ổn định lâm sàng (`ext.clinically_stable`), không chống chỉ định nặng (`ext.no_severe_contraindications`), suy tim mạn/cấp | **3.1, 3.2, 3.3, 3.4, 3.5** | `Có` / `Không` do bác sĩ đánh giá |

### Ưu tiên 2 — Mở rộng danh mục hoạt chất thuốc (`thuốc.xlsx`) để mở khóa Luật 4.3 & đủ 4 trụ cột suy tim

Trong 825 tên thuốc của `Suy tim.xlsx` chưa có trong `thuốc.xlsx`, cần ưu tiên bổ sung theo 2 bước:

1. **Bổ sung ngay (~30 tên biệt dược cốt lõi đang xuất hiện nhiều trong `Suy tim.xlsx`):**
   - **NSAID (kích hoạt Luật 4.3 — 277 lượt đang bị bỏ sót):** `Diclofenac methyl` (122), `Cebrex` (112), `Mobic` / `Mobic 7.5mg` (17), `Arcoxia 60mg/90mg` (15), `Meloxicam` (7) và các NSAID khác trong kho dược bệnh viện.
   - **Corticoid (kích hoạt Luật 4.3 — 356 lượt đang bị bỏ sót):** `Betamethason` (238), `Methylprednisolon 4` (43), `Methylprednisolone MKP 16mg` (35), `Medrol` (26), `Prednisolon` (8), `Depo-Medrol` (6).
   - **TZD & Chống loạn nhịp nhóm I (Luật 4.3):** bổ sung từ danh mục kho dược toàn viện (hiện chưa xuất hiện trong 21.015 lượt ngoại trú nhưng cần có sẵn để chặn khi kê mới).
   - **SGLT2i (trụ cột thứ 4 M3 — 10.222 lượt):** `Jardiance` (5.252), `Forxiga` (4.969), `Xigduo` (1).
   - **Thuốc tim mạch suy tim khác (~1.958 lượt):** `DigoxineQualy` (761), `Procoralan` / `Ivabradin` (758), `Cordarone` (439).
2. **Về dài hạn (cách sạch nhất):** Xuất **toàn bộ bảng `DanhMucThuoc` của bệnh viện** (chỉ cần 3 cột chuẩn: `TenBietDuoc`, `TenHoatChat`, `NhomThuoc` — kiểm tra không lệch dòng giữa các cột) để phân loại đủ 924/924 thuốc (những thuốc bệnh đồng mắc ngoài nhóm nguy cơ sẽ thành `OTHER` đã xác minh).

### Ưu tiên 3 — Bổ sung dữ kiện thời gian, hô hấp & lão khoa (nâng độ phủ 1.8, 1.9, 4.1, 4.4)

| Nhóm dữ kiện | Phục vụ luật | Lý do thực tế |
|---|---|---|
| **Thời điểm đo/lấy mẫu thực (`observed_at`)** & **giờ ngừng ACE-I / bắt đầu ARNI** | **M1–M4, Luật 4.1 (36h)** | Hiện chỉ có `NgayKham` (ngày), chưa phân biệt kết quả mới hay quá hạn (`STALE`) và chưa tính được khoảng cách 36 giờ khi chuyển đổi ACE-I → ARNI giữa 2 lần khám |
| **Cờ phân biệt thuốc `Đang dùng` vs `Mới kê` vs `Đã ngừng`** | **Luật 4.1, 4.3** | Hiện cột `Thuoc` gộp chung một chuỗi nên không phân biệt được thuốc NSAID/Corticoid mới thêm vào đơn |
| **Huyết áp tư thế nằm/đứng** & **đánh giá Frailty / suy giảm nhận thức** | **Luật 4.4** | Quần thể có tuổi trung vị **81** và **68,5% lượt dùng ≥ 5 thuốc**, đây là nhóm rủi ro đa thuốc rất lớn |
| **Nhịp thở, SpO₂, thở oxy, co kéo cơ hô hấp, diễn tiến cấp** | **Luật 1.8, 1.9** | Cần thiết khi mở rộng dữ liệu sang khoa Cấp cứu / Nội trú |
| **Đau ngực mạch vành, tiền sử NMCT, sóng Q trên ECG, LVH không giải thích được** | **Luật 2.3, 2.4** | Kích hoạt nhánh gợi ý thăm dò chuyên sâu (MSCT/chụp mạch vành, MRI tim/xạ hình amyloidosis) |

---

## 4. Các lỗi dữ liệu nguồn cần bệnh viện chuẩn hóa lại khi xuất HIS

1. **Không xuất `MDRD = 0.00` khi không có Creatinin máu** (6.014 dòng): để trống hoặc `NULL` thay vì `0.00`.
2. **Sửa lỗi đơn vị cột nước tiểu:** 83 dòng `CreatininNieu` ghi `"Lần"` và 22 dòng `AlbuminNieu` ghi `"lần"` thay vì `umol/l`, `mg/l`.
3. **Khắc phục lệch cột trong `thuốc.xlsx`:** cột `TenThuoc` (cột C, Sheet1) đang lệch 689/939 dòng so với `TenBietDuoc` (cột B); đồng thời tách riêng nhóm `ARNI` cho `Sacubitril + Valsartan` thay vì xếp chung nhóm `ARB`.
4. **Định danh người bệnh thống nhất (`MaBenhNhan`):** hiện dùng `SoVaoVien` (4.584 mã) — cần xác nhận `SoVaoVien` là mã duy nhất theo người bệnh hay theo đợt khám để thống kê tỷ lệ bệnh nhân chính xác.
