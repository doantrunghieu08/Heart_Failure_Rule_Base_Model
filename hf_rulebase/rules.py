"""The 23 S1 rules, transcribed as research candidates with explicit gaps."""

from dataclasses import dataclass


def cond(fact, op="eq", value=True, unit=None):
    return {"fact": fact, "op": op, "value": value, **({"unit": unit} if unit else {})}


def all_of(*children):
    return {"all": list(children)}


def any_of(*children):
    return {"any": list(children)}


def not_(child):
    return {"not": child}


@dataclass(frozen=True)
class Rule:
    id: str
    model: int
    title: str
    condition: dict
    outputs: dict
    severity: str = "NONE"
    disabled_reason: str | None = None
    interpretation: str | None = None


S, O = cond("derived.symptoms"), cond("ext.structural_abnormality")
EVIDENCE = any_of(O, cond("derived.peptide_outpatient"))
C = all_of(S, EVIDENCE)
DIAGNOSTIC_HF = cond("derived.stage_c_criteria")
HF = cond("derived.hf_context")
REF = cond("derived.hfref")
MREF = cond("derived.hfmref")
PEF = cond("derived.hfpef")
CONGESTION = cond("derived.congestion")
RULES = (
    Rule("1.1", 1, "Stage A", all_of(not_(S), not_(O), cond("derived.risk")),
         {"xac_suat_suy_tim": "Stage A"}),
    Rule("1.2", 1, "Stage B", all_of(not_(S), EVIDENCE), {"xac_suat_suy_tim": "Stage B"},
         interpretation="Không có triệu chứng suy tim VÀ (có bất thường cấu trúc tim HOẶC peptide bài niệu đạt ngưỡng ngoại trú). Cách kết hợp và ngưỡng peptide cần chuyên gia duyệt."),
    Rule("1.3", 1, "Stage C", C, {"xac_suat_suy_tim": "Stage C"},
         interpretation="Có triệu chứng suy tim VÀ (có bất thường cấu trúc tim HOẶC peptide bài niệu đạt ngưỡng ngoại trú). Đây là nhận định theo tài liệu nguồn, cần bác sĩ xác nhận."),
    Rule("1.4", 1, "Stage D", all_of(C, cond("nyha", value="IV"), cond("ext.refractory_optimal")),
         {"xac_suat_suy_tim": "Stage D"}),
    Rule("1.5", 1, "HFrEF", all_of(DIAGNOSTIC_HF, cond("echo.ef", "lte", 40, "%")),
         {"kieu_hinh_ef": "HFrEF"}, interpretation="Bằng chứng suy tim lấy từ điều kiện Luật 1.3; không lấy ICD hoặc kết luận chẩn đoán có sẵn làm đầu vào M1."),
    Rule("1.6", 1, "HFmrEF", all_of(DIAGNOSTIC_HF, cond("echo.ef", "gte", 41, "%"), cond("echo.ef", "lte", 49, "%")),
         {"kieu_hinh_ef": "HFmrEF"}, interpretation="Giữ khoảng 41–49% theo bộ quy tắc, không làm tròn EF."),
    Rule("1.7", 1, "HFpEF", all_of(S, cond("echo.ef", "gte", 50, "%"), cond("ext.diastolic_evidence")),
         {"kieu_hinh_ef": "HFpEF"}),
    Rule("1.8", 1, "Bệnh cảnh cấp", all_of(cond("ext.rapid_need_urgent"), cond("derived.peptide_acute")),
         {"benh_canh_suy_tim": "Suy tim cấp — nhận định từ nguồn"},
         interpretation="Ngưỡng peptide bài niệu trong bộ quy tắc cần bác sĩ rà soát theo bối cảnh lâm sàng."),
    Rule("1.9", 1, "Cảnh báo suy tim cấp", all_of(cond("derived.acute_hf"), cond("derived.danger")),
         {"canh_bao_cap_cuu": "Cần bác sĩ rà soát khẩn theo Luật 1.9; xem bằng chứng và bối cảnh."}, "SEVERE"),
    Rule("2.1", 2, "Bộ thăm dò ban đầu", cond("derived.suspected"),
         {"goi_y_ecg": "ECG 12 chuyển đạo", "goi_y_bnp_ntprobnp": "BNP hoặc NT-proBNP",
          "goi_y_sieu_am_tim": "Siêu âm tim qua thành ngực", "goi_y_xquang_tim_phoi": "X-quang tim phổi"}),
    Rule("2.2", 2, "Bộ xét nghiệm thường quy", any_of(cond("derived.suspected"), HF),
         {"goi_y_cong_thuc_mau": "Công thức máu", "goi_y_ure_creatinin_egfr": "Urê, creatinin, eGFR",
          "goi_y_kali_natri": "Na, K", "goi_y_chuc_nang_gan": "Chức năng gan",
          "goi_y_duong_huyet_hba1c": "Đường huyết/HbA1c", "goi_y_tsh": "TSH",
          "goi_y_ferritin_tsat": "Ferritin và TSAT"}),
    Rule("2.3", 2, "Đánh giá mạch vành", all_of(REF, any_of(cond("ext.anginal_pain"), cond("ext.prior_mi"), cond("ext.pathological_q"))),
         {"goi_y_danh_gia_mach_vanh": "Đánh giá mạch vành; chọn nhánh theo nguy cơ và đau ngực dù tối ưu."},
         interpretation="Suy tim EF giảm VÀ (đau ngực kiểu mạch vành HOẶC tiền sử nhồi máu cơ tim HOẶC sóng Q bệnh lý). Cần đánh giá chuyên khoa để chọn thăm dò."),
    Rule("2.4", 2, "Đánh giá amyloidosis", all_of(cond("ext.older_patient"), PEF, cond("ext.unexplained_lvh")),
         {"goi_y_mri_tim": "Cân nhắc MRI tim/LGE theo đánh giá chuyên khoa",
          "goi_y_xet_nghiem_amyloidosis": "Đánh giá xạ hình xương/tim theo chỉ định chuyên khoa"},
         interpretation="older_patient là đánh giá đã xác minh; không tự gán theo tuổi."),
    Rule("3.1", 3, "Bốn nhóm điều trị nền tảng", all_of(cond("ext.chronic_hf"), cond("derived.stage", value="C"), REF,
         cond("ext.clinically_stable"), cond("ext.no_severe_contraindications")),
         {"dieu_tri_stage_c": "Dự thảo đánh giá bốn nhóm: RAAS (lựa chọn một chiến lược ARNI/ACE-I/ARB), chẹn beta, MRA, SGLT2i; bác sĩ chọn thuốc và liều."}),
    Rule("3.2", 3, "Sung huyết trong HFrEF", all_of(REF, CONGESTION),
         {"dieu_tri_stage_c": "Dự thảo xem xét lợi tiểu quai khi sung huyết; chưa tính liều."}),
    Rule("3.3", 3, "HFmrEF", MREF,
         {"dieu_tri_stage_c": "Dự thảo HFmrEF: đánh giá SGLT2i; lợi tiểu nếu ứ dịch; nhóm khác tùy bệnh đồng mắc và chống chỉ định."}),
    Rule("3.4", 3, "HFpEF", all_of(HF, PEF),
         {"dieu_tri_stage_c": "Dự thảo HFpEF: kiểm soát bệnh đồng mắc; đánh giá sung huyết và SGLT2i, kiểm tra chống chỉ định."}),
    Rule("3.5", 3, "HF cấp sung huyết", all_of(cond("derived.acute_hf"), CONGESTION),
         {"xu_tri_decompensated_hf": "Cần đánh giá chuyên khoa về lợi tiểu tĩnh mạch (IV); hệ thống không tự chọn liều."},
         interpretation="Chỉ nhận dạng nhánh. Chưa thực thi chọn 20–40 mg hoặc 1–2 lần liều uống."),
    Rule("3.6", 3, "Đáp ứng lợi tiểu", cond("ext.diuretic_poor_response"),
         {"xu_tri_decompensated_hf": None, "ke_hoach_theo_doi": None},
         disabled_reason="Q08: ngưỡng 50–70/100–150, AND–OR, mốc đo và liều tối đa chưa chốt."),
    Rule("4.1", 4, "ACE-I và ARNI", all_of(cond("derived.arni_present"), any_of(cond("derived.current_acei"), cond("derived.washout_violation"))),
         {"tuong_tac_thuoc_thuoc": "Chống chỉ định dùng đồng thời ACE-I và ARNI hoặc khoảng cách chuyển đổi dưới 36 giờ (nguy cơ phù mạch).",
          "chong_chi_dinh": "Cần bác sĩ rà soát và ngừng ACE-I ít nhất 36 giờ trước khi bắt đầu ARNI.",
          "thuoc_suy_tim_dac_hieu": "Cảnh báo tương tác ACE-I / ARNI (Luật 4.1)."}, "SEVERE"),
    Rule("4.2", 4, "Kali và chức năng thận", all_of(cond("derived.raas_or_mra"), cond("derived.biochemical_alarm")),
         {"canh_bao_nguy_co": "Nguy cơ tăng kali máu và suy thận cấp nặng lên khi dùng nhóm RAAS/MRA (K > 5,0 mmol/L, Creatinin > 221 µmol/L hoặc eGFR < 30).",
          "khuyen_nghi_chinh_lieu": "Bác sĩ xem xét giảm liều hoặc tạm ngừng ACE-I/ARB/ARNI/MRA theo đánh giá lâm sàng; hệ thống không tự ngừng thuốc.",
          "ke_hoach_xet_nghiem_theo_doi": "Theo dõi sát điện giải đồ (K, Na) và chức năng thận (Creatinin, eGFR) mỗi 24–48 giờ."},
         "IMPORTANT",
         interpretation="K > 5,0 mmol/L kích hoạt cảnh báo IMPORTANT và nâng lên SEVERE khi K > 5,5 mmol/L; giữ nguyên ngưỡng Creatinin > 221 µmol/L hoặc eGFR < 30."),
    Rule("4.3", 4, "Thuốc có thể làm nặng HF", all_of(HF, cond("derived.new_risky_drug")),
         {"thuoc_lam_nang_suy_tim": "Thuốc mới thuộc nhóm có thể làm nặng suy tim (NSAID, Corticoid, TZD, chống loạn nhịp nhóm I): cần bác sĩ/dược sĩ rà soát.",
          "tuong_tac_thuoc_benh": "Cảnh báo trong phạm vi HF đã được bác sĩ xác nhận."}, "IMPORTANT",
         interpretation="Q10 chưa chốt Stage A và ngoại lệ. Bản nghiên cứu chỉ đánh giá HF xác nhận, không tuyên bố chống chỉ định toàn nhóm."),
    Rule("4.4", 4, "Đa thuốc và huyết áp tư thế", all_of(cond("so_luong_thuoc_dong_thoi", "gte", 5),
         any_of(cond("ext.frailty_confirmed"), cond("ext.cognitive_impairment")),
         cond("derived.orthostatic_drop", "gte", 20, "mmHg")),
         {"phat_hien_da_thuoc": "Có đa thuốc trong bối cảnh Luật 4.4; không đánh giá toàn bộ trùng lặp điều trị.",
          "don_gian_hoa_phac_do": "Rà soát đơn giản hóa và hỗ trợ quản lý thuốc.",
          "giam_ngung_thuoc": "Bác sĩ xem xét lợi ích/nguy cơ từng thuốc; hệ thống không tự ngừng thuốc."}, "IMPORTANT",
         interpretation="Số thuốc do người có chuyên môn xác nhận; không đếm mục tên thô. AND–OR lão khoa là diễn giải nghiên cứu."),
)
