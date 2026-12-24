export const MODELS = ['Chẩn đoán', 'Cận lâm sàng', 'Điều trị', 'An toàn thuốc'];
export const MODEL_EN = ['Diagnosis', 'Lab / Test', 'Treatment', 'MedSafety'];
export const WORKFLOW_STEPS = [
  {title:'Chẩn đoán',submit:'Đánh giá dấu hiệu',next:'Tiếp tục: gợi ý xét nghiệm',models:[1]},
  {title:'Gợi ý xét nghiệm',submit:'Cập nhật kết quả xét nghiệm',next:'Tiếp tục: hỗ trợ điều trị',models:[2]},
  {title:'Hỗ trợ điều trị',submit:'Đánh giá hướng điều trị',next:'Tiếp tục: an toàn thuốc',models:[3]},
  {title:'An toàn thuốc',submit:'Kiểm tra tương tác thuốc',models:[4]},
];
export function workflowAccess(completed){const firstMissing=completed.findIndex(done=>!done);return firstMissing===-1?WORKFLOW_STEPS.length-1:Math.min(firstMissing,WORKFLOW_STEPS.length-1);}
export const GROUPS = [
  {step:0,title:'Thông tin chung',kind:'general',fields:['tuoi','gioi_tinh','ext.care_setting','nyha','chieu_cao','can_nang']},
  {step:0,title:'Đánh giá lâm sàng',intro:'Chỉ chọn “Không” khi đã khai thác hoặc đánh giá âm tính.',fields:['ext.current_hf_symptoms','ext.prior_hf_symptoms','ext.symptom_assessment_complete']},
  {step:0,title:'Triệu chứng và dấu hiệu cụ thể',fold:true,fields:['kho_tho_khi_gang_suc','kho_tho_khi_nam','kho_tho_kich_phat_ve_dem','met_moi','phu_hai_chi_duoi','phu_ngoai_bien','ran_am_phoi','tinh_mach_co_noi']},
  {step:0,title:'Yếu tố nguy cơ',fold:true,fields:['tang_huyet_ap_nguyen_nhan','dai_thao_duong','beo_phi','benh_than_man','benh_mach_vanh_nhoi_mau_co_tim','tien_su_hoa_tri_thuoc_doc_tim']},
  {step:0,title:'Sinh hiệu',kind:'measurement',fields:['bp.systolic','bp.diastolic','mach','nhip_tho','spo2']},
  {step:1,title:'Siêu âm tim',kind:'measurement',fields:['echo.ef']},
  {step:1,title:'Bằng chứng từ cận lâm sàng',fields:['ext.structural_abnormality','ext.diastolic_evidence']},
  {step:1,title:'Xét nghiệm',kind:'measurement',fields:['labs.bnp','labs.ntprobnp','labs.creatinine','labs.egfr','labs.potassium','labs.sodium']},
  {step:1,title:'Huyết áp tư thế',kind:'measurement',fold:true,fields:['bp.supine_systolic','bp.standing_systolic']},
  {step:2,title:'Bối cảnh điều trị',fields:['ext.hf_confirmed','ext.chronic_hf','ext.acute_hf_confirmed','ext.clinically_stable','ext.no_severe_contraindications','ext.congestion']},
  {step:0,title:'Diễn tiến và nhận định lâm sàng',fold:true,fields:['ext.hf_suspected','ext.rapid_need_urgent','ext.on_oxygen','ext.respiratory_effort','ext.refractory_optimal']},
  {step:1,title:'Thăm dò nguyên nhân',fold:true,fields:['ext.older_patient','ext.unexplained_lvh','ext.anginal_pain','ext.prior_mi','ext.pathological_q','ext.angina_despite_optimal']},
  {step:3,title:'Lão khoa và quản lý thuốc',fold:true,fields:['ext.frailty_confirmed','ext.cognitive_impairment','ext.orthostatic_protocol_verified','so_luong_thuoc_dong_thoi','ext.medications_complete']},
];
export const HTN_GROUPS = [
  {step:0,title:'Thông tin chung & Huyết áp phòng khám',kind:'general',fields:['tuoi','gioi_tinh','htn.onset_age']},
  {step:0,title:'Huyết áp & Sinh hiệu tại viện',kind:'measurement',fields:['bp.systolic','bp.diastolic','mach']},
  {step:0,title:'Đo ngoài phòng khám (ABPM / HBPM)',kind:'measurement',fold:true,fields:['bp.abpm_systolic','bp.abpm_diastolic','bp.hbpm_systolic','bp.hbpm_diastolic']},
  {step:0,title:'Cảnh báo cấp cứu & Thể đặc biệt',fields:['htn.acute_target_organ_damage','htn.rapid_malignant','htn.resistant']},
  {step:0,title:'Huyết áp tư thế (nằm / đứng)',kind:'measurement',fold:true,fields:['bp.supine_systolic','bp.standing_systolic','bp.supine_diastolic','bp.standing_diastolic']},
  {step:1,title:'Xét nghiệm thận & điện giải',kind:'measurement',fields:['labs.potassium','labs.creatinine','labs.egfr','labs.sodium']},
  {step:1,title:'Yếu tố nguy cơ & Tổn thương cơ quan đích',fields:['htn.cv_event','htn.target_organ_damage','dai_thao_duong','benh_than_man','htn.smoking','htn.dyslipidemia','beo_phi','htn.metabolic_syndrome']},
  {step:2,title:'Bệnh đồng mắc & Đích cá thể hóa',fields:['ext.hf_confirmed','ext.prior_mi','ext.frailty_confirmed','ext.orthostatic_protocol_verified']},
  {step:3,title:'Chống chỉ định & Tác dụng phụ',fields:['htn.pregnant','htn.bilateral_ras','htn.asthma_copd','htn.av_block_2_3','htn.gout','htn.acei_cough','htn.ccb_edema','htn.dose_titration','ext.medications_complete']},
];
export const DEMENTIA_GROUPS = [
  {step:0,title:'Thông tin chung & Thời gian triệu chứng',kind:'general',fields:['tuoi','gioi_tinh','dem.onset_age','dem.duration_months']},
  {step:0,title:'Tiêu chuẩn hội chứng sa sút trí tuệ (DSM-5)',fields:['dem.memory_decline','dem.other_domain_decline','dem.adl_iadl_impaired','dem.basic_adl_impaired','dem.delirium','dem.acute_confusion','dem.fluctuating_course']},
  {step:0,title:'Diễn tiến & Phân biệt Alzheimer',fields:['dem.insidious_onset','dem.progressive_decline','dem.other_cause_evident','dem.sudden_onset','dem.stepwise_decline','dem.stroke_tia_history','dem.focal_neuro_signs']},
  {step:0,title:'Nguyên nhân khác & Dấu hiệu bất thường',fold:true,fields:['dem.depression_mood','dem.anxiety','dem.objective_decline_proportionate','dem.metabolic_lab_abnormal','dem.symptom_after_drug','dem.substance_alcohol','dem.sedative_polypharmacy','dem.rapid_progression','dem.seizures_myoclonus','dem.early_motor_disorder','dem.family_history_dementia']},
  {step:1,title:'Trắc nghiệm nhận thức & Xét nghiệm',kind:'measurement',fields:['dem.mmse','labs.egfr']},
  {step:1,title:'Hình ảnh sọ não & Sinh dấu AA 2024',fields:['dem.basic_labs_complete','dem.mmse_function_mismatch','dem.mri_available','dem.mri_contraindicated','dem.imaging_atrophy','dem.imaging_vascular','dem.imaging_mass_hydrocephalus','dem.core1_positive','dem.core2_tau_stage']},
  {step:2,title:'Triệu chứng tâm thần - hành vi (BPSD) & Chăm sóc',fields:['dem.bpsd_psychosis_agitation','dem.harm_risk','dem.sleep_sundowning','dem.motor_impairment','dem.language_impairment','dem.fall_risk','dem.dysphagia_malnutrition','dem.caregiver_burden','dem.on_treatment_or_plan','dem.worsening_followup']},
  {step:3,title:'An toàn thuốc, Gen APOE ε4 & ARIA',fields:['dem.drug_allergy_or_ci','dem.liver_renal_impaired','dem.ecg_arrhythmia','dem.apoe4_carrier','dem.apoe4_homozygous','dem.aria_moderate_severe','dem.nonpharm_tried','dem.cannot_self_manage_meds','dem.pill_swallow_issue','dem.monitoring_plan_set','so_luong_thuoc_dong_thoi','ext.medications_complete']},
];
export const DISEASE_GROUPS = {hf:GROUPS, htn:HTN_GROUPS, dementia:DEMENTIA_GROUPS};
export const LABELS = {
  'ext.care_setting':'Bối cảnh khám','echo.ef':'Phân suất tống máu (EF)',
  'bp.systolic':'Huyết áp tâm thu','bp.diastolic':'Huyết áp tâm trương',
  'bp.supine_systolic':'Tâm thu khi nằm / ngồi','bp.standing_systolic':'Tâm thu khi đứng',
  'labs.bnp':'BNP','labs.ntprobnp':'NT-proBNP','labs.creatinine':'Creatinin máu','labs.egfr':'eGFR',
  'labs.potassium':'Kali máu','labs.sodium':'Natri máu',
  'ext.hf_confirmed':'Bác sĩ xác nhận cho nhánh điều trị (không dùng chẩn đoán)','ext.current_hf_symptoms':'Có triệu chứng / dấu hiệu suy tim hiện tại',
  'ext.prior_hf_symptoms':'Có tiền sử triệu chứng suy tim','ext.symptom_assessment_complete':'Đã khai thác đầy đủ nhóm triệu chứng',
  'ext.structural_abnormality':'Có bất thường cấu trúc / chức năng tim','ext.diastolic_evidence':'Có bằng chứng rối loạn tâm trương / tăng áp lực đổ đầy',
  'ext.chronic_hf':'Suy tim mạn','ext.acute_hf_confirmed':'Bác sĩ đã xác nhận bệnh cảnh suy tim cấp',
  'ext.clinically_stable':'Lâm sàng ổn định','ext.no_severe_contraindications':'Đã kiểm tra: không có chống chỉ định nghiêm trọng',
  'ext.congestion':'Có sung huyết / ứ dịch','ext.refractory_optimal':'Triệu chứng dai dẳng dù đã điều trị tối ưu',
  'ext.rapid_need_urgent':'Diễn tiến nhanh cần hỗ trợ y tế khẩn','ext.on_oxygen':'Đang thở oxy khi đo SpO₂',
  'ext.respiratory_effort':'Có co kéo cơ hô hấp','ext.hf_suspected':'Lâm sàng nghi ngờ suy tim',
  'ext.older_patient':'Được đánh giá là người cao tuổi theo tiêu chí cơ sở','ext.unexplained_lvh':'Phì đại thất trái không giải thích được do THA',
  'ext.anginal_pain':'Đau ngực kiểu mạch vành','ext.prior_mi':'Tiền sử nhồi máu cơ tim','ext.pathological_q':'Sóng Q bệnh lý',
  'ext.angina_despite_optimal':'Đau ngực dù đã tối ưu nội khoa','ext.frailty_confirmed':'Frailty đã được đánh giá xác nhận',
  'ext.cognitive_impairment':'Có suy giảm nhận thức','ext.orthostatic_protocol_verified':'Cặp đo huyết áp tư thế theo đúng quy trình',
  'ext.medications_complete':'Đã đối chiếu đầy đủ thuốc hiện tại, dự kiến và bệnh sử liên quan',
  'derived.stage':'Giai đoạn từ mô hình','derived.phenotype':'Kiểu hình EF từ mô hình',
  'derived.symptoms':'Có triệu chứng suy tim hiện tại hoặc trong tiền sử','derived.risk':'Có ít nhất một yếu tố nguy cơ suy tim',
  'derived.stage_c_criteria':'Đáp ứng tiêu chí suy tim có triệu chứng của Luật 1.3',
  'derived.hf_context':'Nhận định suy tim chuyển từ bước chẩn đoán',
  'derived.peptide_outpatient':'Peptide bài niệu đạt ngưỡng ngoại trú',
  'derived.peptide_acute':'Peptide bài niệu đạt ngưỡng trong luật suy tim cấp',
  'derived.hfref':'Có suy tim với phân suất tống máu giảm (HFrEF)',
  'derived.hfmref':'Có suy tim với phân suất tống máu giảm nhẹ (HFmrEF)',
  'derived.hfpef':'Có suy tim với phân suất tống máu bảo tồn (HFpEF)',
  'derived.acute_hf':'Có bệnh cảnh suy tim cấp','derived.suspected':'Có dữ kiện nghi ngờ suy tim',
  'derived.congestion':'Có dấu hiệu sung huyết hoặc ứ dịch','derived.danger':'Có dấu hiệu sinh tồn vượt ngưỡng cảnh báo',
  'derived.new_risky_drug':'Có thuốc mới thuộc nhóm có thể làm nặng suy tim',
  'derived.orthostatic_drop':'Mức giảm huyết áp tâm thu khi đứng',
  'ext.diuretic_poor_response':'Đáp ứng kém với lợi tiểu','ext.biochemical_alarm':'Có chỉ số sinh hóa ở ngưỡng báo động',
  'derived.biochemical_alarm':'Sinh hóa vượt ngưỡng báo động (K > 5,0 / Creatinin > 221 / eGFR < 30)',
  'derived.raas_or_mra':'Đang dùng hoặc dự kiến nhóm RAAS / MRA (ACE-I, ARB, ARNI, MRA)',
  'derived.current_acei':'Thuốc ACE-I hiện tại','derived.arni_present':'Có ARNI hiện tại / dự kiến',
  'derived.washout_violation':'Khoảng cách ACE-I / ARNI chưa đạt 36 giờ',
  'xac_suat_suy_tim':'Giai đoạn suy tim theo bộ luật',
  // THA labels
  'bp.supine_diastolic':'Tâm trương khi nằm / ngồi','bp.standing_diastolic':'Tâm trương khi đứng',
  'bp.abpm_systolic':'ABPM 24h tâm thu','bp.abpm_diastolic':'ABPM 24h tâm trương',
  'bp.hbpm_systolic':'Đo tại nhà (HBPM) tâm thu','bp.hbpm_diastolic':'Đo tại nhà (HBPM) tâm trương',
  'htn.onset_age':'Tuổi khởi phát THA','htn.acute_target_organ_damage':'Có tổn thương cơ quan đích cấp tính',
  'htn.rapid_malignant':'THA tiến triển nhanh / ác tính','htn.resistant':'THA khó kiểm soát / kháng trị',
  'htn.cv_event':'Tiền sử biến cố tim mạch (Đột quỵ, NMCT, đau thắt ngực, PAD)',
  'htn.target_organ_damage':'Tổn thương cơ quan đích (phì đại thất trái, protein niệu)',
  'htn.smoking':'Hút thuốc lá','htn.dyslipidemia':'Rối loạn lipid máu','htn.metabolic_syndrome':'Hội chứng chuyển hóa',
  'htn.pregnant':'Phụ nữ có thai','htn.bilateral_ras':'Hẹp động mạch thận hai bên',
  'htn.asthma_copd':'Tiền sử Hen phế quản / COPD','htn.av_block_2_3':'Blốc nhĩ thất độ 2–3',
  'htn.gout':'Bệnh Gout','htn.acei_cough':'Ho khan dai dẳng do ACEI','htn.ccb_edema':'Phù mắt cá chân do CCB',
  'htn.dose_titration':'Đang khởi trị hoặc vừa tăng liều ACEI/ARB/Lợi tiểu',
  'chan_doan_tha':'Chẩn đoán THA','phan_do_tha':'Phân độ THA','the_dac_biet_tha':'Thể đặc biệt',
  'canh_bao_tha_cap_cuu':'Cảnh báo THA cấp cứu','nghi_ngo_thu_phat':'Nghi ngờ THA thứ phát',
  'ha_huyet_ap_tu_the':'Hạ huyết áp tư thế','goi_y_xn_tha':'Xét nghiệm cơ bản THA',
  'phan_tang_nguy_co':'Phân tầng nguy cơ tim mạch','dich_huyet_ap':'Huyết áp mục tiêu',
  'chien_luoc_thuoc':'Chiến lược điều trị','thuoc_uu_tien_dong_mac':'Thuốc ưu tiên theo bệnh đồng mắc',
  'chong_chi_dinh_tha':'Chống chỉ định thuốc THA','tuong_tac_tha':'Tương tác / Trùng lặp thuốc',
  'xu_tri_tac_dung_phu':'Xử trí tác dụng phụ','theo_doi_can_lam_sang':'Lịch theo dõi cận lâm sàng',
  // Dementia / Alzheimer labels
  'dem.onset_age':'Tuổi khởi phát triệu chứng','dem.duration_months':'Thời gian suy giảm nhận thức',
  'dem.mmse':'Điểm MMSE (0–30)','dem.memory_decline':'Suy giảm trí nhớ',
  'dem.other_domain_decline':'Suy giảm thêm ≥ 1 miền nhận thức khác','dem.adl_iadl_impaired':'Ảnh hưởng hoạt động phức tạp (IADL)',
  'dem.basic_adl_impaired':'Phụ thuộc hoạt động cơ bản (ADL)','dem.delirium':'Có rối loạn ý thức / Sảng',
  'dem.acute_confusion':'Lú lẫn xuất hiện cấp tính','dem.fluctuating_course':'Triệu chứng dao động rõ trong ngày',
  'dem.insidious_onset':'Khởi phát âm thầm, từ từ','dem.progressive_decline':'Tiến triển liên tục, nặng dần',
  'dem.other_cause_evident':'Có bằng chứng nguyên nhân khác rõ ràng','dem.sudden_onset':'Khởi phát đột ngột',
  'dem.stepwise_decline':'Tiến triển từng bậc','dem.stroke_tia_history':'Tiền sử đột quỵ / TIA',
  'dem.focal_neuro_signs':'Có dấu hiệu thần kinh khu trú','dem.depression_mood':'Khí sắc giảm / trầm cảm',
  'dem.anxiety':'Lo âu / thu mình','dem.objective_decline_proportionate':'Suy giảm khách quan tương xứng than phiền',
  'dem.metabolic_lab_abnormal':'Bất thường xét nghiệm chuyển hóa / nội tiết / B12',
  'dem.basic_labs_complete':'Đã làm đủ bộ xét nghiệm cơ bản',
  'dem.symptom_after_drug':'Triệu chứng xuất hiện sau dùng/tăng liều thuốc','dem.substance_alcohol':'Sử dụng rượu / chất kích thích',
  'dem.sedative_polypharmacy':'Đang dùng nhiều thuốc an thần / gây lú lẫn','dem.rapid_progression':'Tiến triển nhanh (vài tuần – vài tháng)',
  'dem.seizures_myoclonus':'Có co giật hoặc rung giật cơ','dem.early_motor_disorder':'Rối loạn vận động xuất hiện sớm',
  'dem.family_history_dementia':'Tiền sử gia đình sa sút trí tuệ','dem.mri_available':'Cơ sở có máy MRI sọ não',
  'dem.mri_contraindicated':'Chống chỉ định chụp MRI','dem.imaging_atrophy':'MRI/CT ghi nhận teo não thoái hóa',
  'dem.imaging_vascular':'MRI/CT có tổn thương mạch máu não','dem.imaging_mass_hydrocephalus':'MRI/CT có u não / tụ máu / não úng thủy',
  'dem.core1_positive':'Core 1 Biomarker dương tính (Amyloid PET / CSF / p-tau217)',
  'dem.core2_tau_stage':'Mức lan rộng Tau (Core 2 · AA 2024)',
  'dem.apoe4_carrier':'Mang gen APOE ε4','dem.apoe4_homozygous':'Đồng hợp tử APOE ε4 (nguy cơ ARIA rất cao)',
  'dem.aria_moderate_severe':'Xuất hiện ARIA-E / ARIA-H mức độ trung bình–nặng',
  'dem.bpsd_psychosis_agitation':'Có hoang tưởng, ảo giác hoặc kích động','dem.harm_risk':'Nguy cơ gây hại bản thân / người khác',
  'dem.sleep_sundowning':'Mất ngủ / Hội chứng hoàng hôn','dem.motor_impairment':'Suy giảm vận động / đi lại',
  'dem.language_impairment':'Suy giảm ngôn ngữ / giao tiếp','dem.fall_risk':'Tiền sử ngã / dáng đi không vững',
  'dem.dysphagia_malnutrition':'Khó nuốt, hay sặc hoặc suy dinh dưỡng','dem.caregiver_burden':'Người chăm sóc quá tải / kiệt sức',
  'dem.on_treatment_or_plan':'Đã bắt đầu điều trị hoặc có kế hoạch chăm sóc','dem.worsening_followup':'Nhận thức / chức năng giảm rõ khi tái khám',
  'dem.drug_allergy_or_ci':'Có tiền sử dị ứng hoặc chống chỉ định thuốc','dem.liver_renal_impaired':'Suy giảm chức năng gan hoặc thận',
  'dem.ecg_arrhythmia':'ECG có rối loạn nhịp / dẫn truyền','dem.cannot_self_manage_meds':'Không tự quản lý thuốc an toàn',
  'dem.nonpharm_tried':'Đã thử biện pháp không dùng thuốc trước','dem.monitoring_plan_set':'Đã lập lịch theo dõi an toàn thuốc',
  'dem.pill_swallow_issue':'Thuốc đang dùng ở dạng viên khó uống','dem.mmse_function_mismatch':'MMSE và chức năng sinh hoạt không tương hợp',
  'chan_doan_sstt':'Nhận định hội chứng','phu_hop_alzheimer':'Mức phù hợp Alzheimer','canh_bao_sang':'Cảnh báo sảng / cấp tính',
  'chan_doan_phan_biet':'Chẩn đoán phân biệt','canh_bao_chuyen_khoa':'Cảnh báo chuyên khoa','yeu_to_gia_dinh':'Yếu tố gia đình',
  'goi_y_xn_sstt':'Chỉ định trắc nghiệm / xét nghiệm / hình ảnh','danh_gia_mmse':'Đánh giá MMSE','muc_do_sstt':'Phân mức độ SSTT',
  'danh_gia_xn_co_ban':'Đánh giá xét nghiệm cơ bản','ket_qua_hinh_anh':'Kết quả hình ảnh não','canh_bao_hinh_anh':'Cảnh báo tổn thương cấu trúc',
  'biomarker_aa2024':'Sinh dấu sinh học (AA 2024)','dieu_tri_nhan_thuc':'Điều trị triệu chứng nhận thức',
  'dieu_tri_dmt':'Liệu pháp trúng đích DMT (AA 2024)','luu_y_dieu_tri':'Lưu ý điều trị','xu_tri_bpsd':'Xử trí tâm thần - hành vi (BPSD)',
  'canh_bao_an_toan':'Cảnh báo an toàn khẩn','cham_soc_phcn':'Chăm sóc & Phục hồi chức năng','ho_tro_gia_dinh':'Hỗ trợ người chăm sóc',
  'ke_hoach_theo_doi':'Kế hoạch theo dõi','an_toan_ke_don':'An toàn kê đơn','chong_chi_dinh_sstt':'Chống chỉ định thuốc',
  'tuong_tac_sstt':'Tương tác / Trùng lặp thuốc','quan_ly_thuoc':'Quản lý dùng thuốc','canh_bao_bpsd_thuoc':'Cảnh báo thuốc BPSD',
  'ke_hoach_theo_doi_thuoc':'Lịch theo dõi thuốc','canh_bao_aria_dmt':'Cảnh báo ARIA & APOE ε4 (DMT)',
  // Derived facts for THA & Dementia
  'derived.htn_office':'Huyết áp tại phòng khám đạt ngưỡng THA (≥ 140/90 mmHg)',
  'derived.htn_out_of_office':'Huyết áp ngoài phòng khám đạt ngưỡng THA (ABPM/HBPM)',
  'derived.htn_confirmed':'Đã xác định Tăng huyết áp',
  'derived.htn_crisis_bp':'Huyết áp ở ngưỡng cấp cứu (> 180/120 mmHg)',
  'derived.htn_pre_or_above':'Huyết áp từ mức Tiền THA trở lên (≥ 120/80 mmHg)',
  'derived.htn_orthostatic':'Có hạ huyết áp tư thế đứng',
  'derived.orthostatic_dia_drop':'Mức giảm huyết áp tâm trương khi đứng',
  'derived.htn_grade':'Phân độ Tăng huyết áp',
  'derived.htn_risk_count':'Số yếu tố nguy cơ tim mạch',
  'derived.htn_risk_tier':'Tầng nguy cơ tim mạch',
  'derived.htn_has_acei':'Đang dùng / dự kiến nhóm ACEI',
  'derived.htn_has_arb':'Đang dùng / dự kiến nhóm ARB',
  'derived.htn_acei_or_arb':'Đang dùng / dự kiến nhóm ACEI hoặc ARB',
  'derived.htn_beta_blocker':'Đang dùng / dự kiến nhóm Chẹn beta',
  'derived.htn_thiazide':'Đang dùng / dự kiến lợi tiểu Thiazide',
  'derived.htn_diuretic':'Đang dùng / dự kiến thuốc lợi tiểu',
  'derived.htn_has_ccb':'Đang dùng / dự kiến nhóm CCB',
  'derived.htn_new_raa_or_diuretic':'Khởi trị mới ACEI / ARB / Lợi tiểu',
  'derived.dem_syndrome':'Đáp ứng tiêu chuẩn hội chứng sa sút trí tuệ (DSM-5)',
  'derived.dem_course_missing':'Chưa có đủ thông tin thời gian / kiểu tiến triển',
  'derived.dem_mmse_missing':'Chưa có điểm trắc nghiệm MMSE',
  'derived.dem_clinical_stage':'Giai đoạn lâm sàng (AA 2024)',
  'derived.dem_bio_stage':'Giai đoạn sinh học (AA 2024)',
  'derived.dem_ad_eligible':'Đủ điều kiện xem xét điều trị bệnh Alzheimer',
  'derived.dem_duplicate_achei':'Dùng trùng ≥ 2 thuốc cùng nhóm AChEI',
  'derived.dem_has_achei':'Đang dùng / dự kiến thuốc AChEI',
  'derived.dem_has_nmda':'Đang dùng / dự kiến Memantine',
  'derived.dem_has_dmt':'Đang dùng / dự kiến thuốc trúng đích DMT (Lecanemab/Donanemab)',
  'derived.dem_has_antipsychotic':'Đang dùng / dự kiến thuốc chống loạn thần',
  'derived.dem_has_ssri':'Đang dùng / dự kiến thuốc chống trầm cảm SSRI',
  'derived.dem_has_tca':'Đang dùng / dự kiến thuốc chống trầm cảm 3 vòng (TCA)',
  'derived.dem_has_benzo':'Đang dùng / dự kiến nhóm Benzodiazepine',
  'derived.dem_has_bpsd_drug':'Đang dùng / dự kiến thuốc điều trị hành vi (BPSD)',
  'derived.dem_any_planned_med':'Có thuốc mới dự kiến khởi trị',
};

export function conditionText(condition,getLabel=key=>LABELS[key]??key) {
  if(condition.all||condition.any){
    const children=condition.all??condition.any;
    return `(${children.map(child=>conditionText(child,getLabel)).join(condition.all?' VÀ ':' HOẶC ')})`;
  }
  if(condition.not){
    const child=condition.not,value=child.value??child.expected;
    if((child.op??child.operator)==='eq'&&typeof value==='boolean')return conditionText({fact:child.fact,op:'eq',value:!value},getLabel);
    return `KHÔNG thỏa mãn ${conditionText(child,getLabel)}`;
  }
  const name=getLabel(condition.fact),op=condition.op??condition.operator;
  const value=Object.hasOwn(condition,'expected')?condition.expected:condition.value;
  if(op==='eq'&&typeof value==='boolean'){
    if(name.startsWith('Có '))return value?name:`Không có ${name.slice(3)}`;
    return `${name}: ${value?'Có':'Không'}`;
  }
  const operators={eq:'bằng',lt:'nhỏ hơn',lte:'nhỏ hơn hoặc bằng',gt:'lớn hơn',gte:'lớn hơn hoặc bằng',in:'thuộc một trong các giá trị'};
  const values={OUTPATIENT:'Ngoại trú',EMERGENCY:'Cấp cứu',INPATIENT:'Nội trú'};
  const format=item=>values[item]??String(item).replace(/^(\d+)\.(\d+)$/,'$1,$2');
  const expected=Array.isArray(value)?value.map(format).join(', '):format(value);
  const unit=condition.unit==='/min'?'lần/phút':condition.unit;
  return `${name} ${operators[op]??op} ${expected}${unit?' '+unit:''}`;
}
export const STATUS = {
  TRUE:['Khớp luật','green'],FALSE:['Không khớp','neutral'],UNKNOWN:['Thiếu dữ liệu','amber'],DISABLED:['Đang khóa','amber'],DEFERRED:['Chưa đến bước','neutral'],
  CANDIDATE:['Gợi ý dự thảo','green'],INSUFFICIENT_DATA:['Chưa đủ dữ liệu','amber'],NOT_IMPLEMENTED:['Chưa có quy tắc','neutral'],
  NO_MATCH:['Chưa khớp luật','neutral'],KNOWN:['Đã ghi nhận','green'],MISSING:['Thiếu dữ liệu','neutral'],PARTIAL:['Một phần','amber'],
  NOT_ASSESSED:['Chưa đánh giá','neutral'],AMBIGUOUS:['Cần xác minh','amber'],INVALID:['Không hợp lệ','red'],
  CONFLICT:['Mâu thuẫn','red'],STALE:['Quá hạn','amber'],PENDING_HUMAN_REVIEW:['Chờ bác sĩ','neutral'],
  EVALUATED_RESEARCH:['Đã đối chiếu','green'],
};
export const REASONS = {
  MISSING:'Chưa cung cấp dữ kiện',NOT_ASSESSED:'Chưa đánh giá',
  UNIT_MISSING_OR_UNSUPPORTED:'Cần bổ sung hoặc xác minh đơn vị',OBSERVATION_TIME_REQUIRED:'Cần bổ sung thời điểm đo',
  OBSERVATION_TIME_UNKNOWN:'Chưa có thời điểm đo; chưa xác định độ mới của kết quả',
  NO_VALUE:'Chưa có giá trị',OUT_OF_RANGE:'Giá trị nằm ngoài miền cho phép',EXPECTED_INTEGER:'Cần nhập số nguyên',
  INVALID_VALUE_OR_TIMESTAMP:'Giá trị hoặc thời điểm không hợp lệ',AMBIGUOUS_NUMBER_FORMAT:'Định dạng số chưa rõ',
  CONFLICTING_ALIASES:'Các trường cùng ý nghĩa có giá trị mâu thuẫn',VERIFIED_DOSE_TIMES_REQUIRED:'Cần xác minh thời điểm liều thuốc',
  CURRENT_SYMPTOM_SUMMARY_CONTRADICTS_SIGNS:'Đánh giá tổng hợp trái với triệu chứng cụ thể',
};

export function batchStatistics(rows) {
  const evaluated=rows.filter(row=>row.status!=='FAILED');
  const supported=evaluated.filter(row=>row.assessment?.hf_status==='RULE_SUPPORTED').length;
  const stages={},phenotypes={};
  for(const row of evaluated){
    const stage=row.stage??'Chưa phân giai đoạn',phenotype=row.phenotype??'Chưa phân loại EF';
    stages[stage]=(stages[stage]??0)+1;phenotypes[phenotype]=(phenotypes[phenotype]??0)+1;
  }
  const patients=new Map();
  let unidentified=0;
  for(const row of evaluated){
    if(typeof row.patient_key!=='string'||!row.patient_key.trim()){unidentified++;continue;}
    const key=row.patient_key.trim();
    if(!patients.has(key))patients.set(key,[]);
    patients.get(key).push(row);
  }
  const patientStages={},patientPhenotypes={};let patientHF=0;
  for(const visits of patients.values()){
    const dated=visits.every(v=>/^\d{4}-\d{2}-\d{2}$/.test(v.encounter_date??''));
    const latest=dated?visits.map(v=>v.encounter_date).sort().at(-1):null;
    const candidates=latest?visits.filter(v=>v.encounter_date===latest):visits;
    if(candidates.some(v=>v.assessment?.hf_status==='RULE_SUPPORTED'))patientHF++;
    for(const [field,counts,unknown] of [['stage',patientStages,'Chưa phân giai đoạn'],['phenotype',patientPhenotypes,'Chưa phân loại EF']]){
      const known=new Set(candidates.map(v=>v[field]).filter(Boolean));
      const group=known.size>1?'Kết quả mâu thuẫn':known.size===1?[...known][0]:unknown;
      counts[group]=(counts[group]??0)+1;
    }
  }
  const percent=(count,total)=>total?Math.round(1000*count/total)/10:null;
  const groups=(counts,names)=>[...new Set([...names,...Object.keys(counts)])].map(group=>({group,count:counts[group]??0,percent:percent(counts[group]??0,patients.size)}));
  return {unit:'encounter_row',evaluated:evaluated.length,hf_rule_supported:supported,
    hf_rule_supported_percent:percent(supported,evaluated.length),stages,phenotypes,
    patients:{identity_field:'SoVaoVien',total:patients.size,unidentified_rows:unidentified,
      hf_rule_supported:patientHF,hf_rule_supported_percent:percent(patientHF,patients.size),
      grouping_policy:'Một mã SoVaoVien một hồ sơ. Phân nhóm theo ngày khám mới nhất; cùng ngày có phân loại trái nhau giữ mâu thuẫn. Nếu thiếu ngày, đối chiếu mọi lượt.',
      stages:groups(patientStages,['Stage A','Stage B','Stage C','Stage D','Chưa phân giai đoạn']),
      phenotypes:groups(patientPhenotypes,['HFrEF','HFmrEF','HFpEF','Chưa phân loại EF'])}};
}

// Preserve metadata and duplicate entries until the user explicitly edits a field.
export function editableCase(input,aliases={}) {
  if (!input || typeof input !== 'object' || Array.isArray(input) || (!('facts' in input) && !('inputs' in input))) throw new Error('Ca JSON cần có facts hoặc inputs.');
  const result=[];
  const compositeKeys=new Set(Object.keys(aliases).map(key=>key.split('.')[0]));
  function visit(key, raw, inherited={}) {
    if (raw && typeof raw === 'object' && !Array.isArray(raw) && !['value','status','source_ref'].some(k=>k in raw)) {
      for (const [name,value] of Object.entries(raw)) visit(key?`${key}.${name}`:name,value,inherited);
    } else if (raw && typeof raw === 'object' && !Array.isArray(raw) && compositeKeys.has(key) && raw.value && typeof raw.value==='object' && !Array.isArray(raw.value)) {
      const {value,key:ignored,...meta}=raw;
      for(const [name,child] of Object.entries(value)) {
        const childMeta=child&&typeof child==='object'&&!Array.isArray(child)?{...meta,...child}:{...meta,value:child};
        if(meta.status&&meta.status!=='KNOWN')childMeta.status=meta.status;
        visit(`${key}.${name}`,childMeta,inherited);
      }
    } else if (raw && typeof raw === 'object' && !Array.isArray(raw)) {
      result.push({...inherited,...raw,key});
    } else result.push({...inherited,key,value:raw});
  }
  const facts=input.facts??input.inputs;
  if (Array.isArray(facts)) {
    for (const fact of facts) {
      if (!fact || typeof fact!=='object' || typeof fact.key!=='string') throw new Error('Mỗi dữ kiện trong mảng cần có key.');
      visit(fact.key,fact);
    }
  } else if (facts && typeof facts==='object') {
    for (const [key,value] of Object.entries(facts)) visit(key,value);
  } else throw new Error('facts phải là đối tượng hoặc mảng.');
  if (input.medications!==undefined && !Array.isArray(input.medications)) throw new Error('medications phải là một danh sách.');
  return {...structuredClone(input),inputs:undefined,facts:result,medications:structuredClone(input.medications??[])};
}

export function toObservedTime(value) {
  return value ? `${value.length===16?value+':00':value}+07:00` : null;
}

export function toLocalInput(value) {
  if (!value) return '';
  const date=new Date(value);
  return Number.isNaN(date.valueOf())?'':new Date(date.valueOf()+7*3600000).toISOString().slice(0,16);
}

export function replaceFact(facts, key, value, aliases={}) {
  return [...facts.filter(f=>(aliases[f.key]??f.key)!==key), ...(value===null?[]:[{...value,key}])];
}
