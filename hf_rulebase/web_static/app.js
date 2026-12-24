import {DISEASE_GROUPS,LABELS,STATUS,REASONS,MODELS,MODEL_EN,WORKFLOW_STEPS,editableCase,toObservedTime,toLocalInput,replaceFact,batchStatistics,conditionText} from './fields.js';

const $=id=>document.getElementById(id);
const state={disease:'hf',token:null,metadata:null,case:{facts:[],medications:[]},patientMeta:null,result:null,evaluatedStep:0,revision:0,resultRevision:-1,step:0,busy:false,imported:null,batch:null,rowPage:0,registryPage:0,rules:[],importBusy:false};
const controls=new Map();
let registryByKey=new Map();
let medId=0;
const DISEASE_META={hf:{name:'Suy tim',demo:'hfref'},htn:{name:'Tăng huyết áp',demo:'htn_demo'},dementia:{name:'Sa sút trí tuệ (Alzheimer)',demo:'dementia_demo'}};
function activeGroups(){return DISEASE_GROUPS[state.disease]??DISEASE_GROUPS.hf;}

function el(tag,attrs={},...children) {
  const node=document.createElement(tag);
  for(const [key,value] of Object.entries(attrs)) {
    if(value===null||value===undefined||value===false)continue;
    if(key==='class')node.className=value;
    else if(key.startsWith('on'))node.addEventListener(key.slice(2),value);
    else if(key==='text')node.textContent=value;
    else node.setAttribute(key,value===true?'':String(value));
  }
  for(const child of children.flat()) if(child!==null&&child!==undefined)node.append(child instanceof Node?child:document.createTextNode(String(child)));
  return node;
}

function label(key){return LABELS[key]??registryByKey.get(key)?.label??key;}
function badge(status){const [name,color]=STATUS[status]??[status,'neutral'];return el('span',{class:`badge ${color}`},name);}
function textValue(value){if(value===null||value===undefined||value==='')return 'Chưa có dữ liệu';if(typeof value==='boolean')return value?'Có':'Không';return typeof value==='object'?JSON.stringify(value):String(value);}
function announce(message){$('announcement').textContent=message;}
function showError(error){const node=$('global-error');node.textContent=error.message??String(error);node.hidden=false;node.focus();}
function clearError(){$('global-error').hidden=true;}
function findFact(key){return state.case.facts.find(f=>(state.metadata.aliases[f.key]??f.key)===key);}
function factVal(facts,key){const v=facts?.[key]?.value;return v===null||v===undefined||v===''||v==='NULL'?null:v;}

async function api(path,body) {
  const response=await fetch(path,{cache:'no-store',...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-HF-Token':state.token},body:JSON.stringify(body)})});
  const data=await response.json();
  if(!response.ok)throw new Error(data.error??'Không kết nối được bộ suy luận.');
  return data;
}

async function action(button,text,operation) {
  if(button.disabled)return;
  const original=Array.from(button.childNodes).map(n=>n.cloneNode(true));
  button.disabled=true;button.textContent=text;button.setAttribute('aria-busy','true');clearError();
  try {await operation();}catch(error){showError(error);}finally{button.replaceChildren(...original);button.disabled=false;button.removeAttribute('aria-busy');}
}

function dirty() {
  state.revision++;
  const filled=state.case.facts.filter(f=>f.value!==null&&f.value!==undefined&&f.value!=='').length;
  const medCount=state.case.medications.length;
  $('filled-count').textContent=`${filled} dữ kiện${medCount?` · ${medCount} thuốc`:''}`;
  const stale=!!state.result&&state.revision!==state.resultRevision;
  $('stale-banner').hidden=!stale;
  $('draft-badge').textContent=stale?'Cần phân tích lại':state.result?'Đã phân tích':'Bản nháp';
  $('draft-badge').className=`badge ${stale?'amber':state.result?'green':'neutral'}`;
  $('download-result').disabled=!state.result||stale;
  renderPatientStrip();
}

function renderPatientStrip() {
  const strip=$('patient-strip');
  const bits=[];
  if(state.patientMeta?.patient_key)bits.push(`Mã HS ${state.patientMeta.patient_key}`);
  if(state.patientMeta?.encounter_date)bits.push(state.patientMeta.encounter_date);
  const age=findFact('tuoi')?.value,sex=findFact('gioi_tinh')?.value;
  if(age||sex)bits.push([age?`${age}t`:null,sex].filter(Boolean).join(' '));
  const sys=findFact('bp.systolic')?.value,dia=findFact('bp.diastolic')?.value;
  if(sys)bits.push(`HA ${sys}${dia?'/'+dia:''}`);
  const hr=findFact('mach')?.value;if(hr)bits.push(`Mạch ${hr}`);
  const ef=findFact('echo.ef')?.value;if(ef)bits.push(`EF ${ef}%`);
  const nt=findFact('labs.ntprobnp')?.value;if(nt)bits.push(`NT-proBNP ${nt}`);
  const egfr=findFact('labs.egfr')?.value;if(egfr)bits.push(`eGFR ${egfr}`);
  const k=findFact('labs.potassium')?.value;if(k)bits.push(`K ${k}`);
  if(state.case.medications.length)bits.push(`${state.case.medications.length} thuốc`);
  strip.hidden=!bits.length;
  strip.replaceChildren(...bits.map(b=>el('span',{class:'meta-chip'},b)));
}

function changeFact(key,part) {
  const current=findFact(key)??{};
  const entry=controls.get(key);
  let value=entry.input.value;
  if(entry.kind==='boolean')value=value===''?null:value==='true';
  else if(entry.kind==='number')value=value===''?null:Number(value);
  const meta={...current,source_ref:`manual:web:${key}`};
  delete meta.key;delete meta.reason;
  if(part==='time') {
    meta.observed_at=toObservedTime(entry.time.value);
    if(current.value===undefined||current.value===null)return;
    meta.value=current.value;
  } else {
    if(value===null||value===''){state.case.facts=replaceFact(state.case.facts,key,null,state.metadata.aliases);dirty();return;}
    meta.value=value;meta.status='KNOWN';
    if(entry.unit)meta.unit=entry.unit;
    if(entry.time)meta.observed_at=toObservedTime(entry.time.value);
  }
  state.case.facts=replaceFact(state.case.facts,key,meta,state.metadata.aliases);
  entry.input.dataset.empty=entry.input.value==='';
  entry.help.textContent='';entry.input.removeAttribute('aria-invalid');entry.error.hidden=true;
  dirty();
}

function field(key,measurement=false) {
  const id=`field-${key.replaceAll('.','-')}`;
  const numeric=state.metadata.numbers[key];
  const isBool=state.metadata.booleans.includes(key);
  let input,kind='select';
  if(isBool){kind='boolean';input=el('select',{id},el('option',{value:''},'Chưa đánh giá'),el('option',{value:'true'},'Có'),el('option',{value:'false'},'Không'));}
  else if(numeric){kind='number';input=el('input',{id,type:'number',step:['tuoi','so_luong_thuoc_dong_thoi','htn.onset_age','dem.onset_age'].includes(key)?'1':'any',min:numeric[1],max:numeric[2],placeholder:'Chưa nhập',inputmode:'decimal'});}
  else {
    const options=key==='gioi_tinh'?[['Nam','Nam'],['Nữ','Nữ']]:key==='nyha'?['I','II','III','IV'].map(x=>[x,x]):key==='dem.core2_tau_stage'?[['NONE','Chưa lan rộng (Stage A)'],['INTERMEDIATE','Thái dương–đỉnh (Stage B)'],['WIDESPREAD','Lan rộng vỏ não (Stage C)'],['SEVERE_ATYPICAL','Rất nặng / đa bệnh lý (Stage D)']]:[['OUTPATIENT','Ngoại trú'],['EMERGENCY','Cấp cứu'],['INPATIENT','Nội trú']];
    input=el('select',{id},el('option',{value:''},'Chưa xác định'),options.map(([v,l])=>el('option',{value:v},l)));
  }
  const unit=numeric?.[0]??null;
  const error=el('p',{id:`${id}-error`,class:'field-error',hidden:true});
  const help=el('p',{id:`${id}-help`,class:'field-help'});
  input.setAttribute('aria-describedby',`${id}-help ${id}-error`);
  const title=el('label',{for:id},label(key),unit?el('span',{},` (${unit})`):null);
  const wrapper=el('div',{class:measurement?'measure-card':'field'},title,input,help,error);
  let time;
  if(measurement){
    time=el('input',{id:`${id}-time`,type:'datetime-local','aria-label':`Thời điểm đo ${label(key)} (giờ Việt Nam)`});
    wrapper.append(el('div',{class:'measure-time-wrap'},time));
    time.addEventListener('change',()=>changeFact(key,'time'));
  }
  input.addEventListener(kind==='number'?'input':'change',()=>changeFact(key,'value'));
  input.dataset.empty='true';
  controls.set(key,{key,input,time,kind,unit,help,error,step:activeGroups().find(g=>g.fields.includes(key)).step});
  return wrapper;
}

function buildForm() {
  controls.clear();
  for(let i=0;i<4;i++)$(`step-${i}`).replaceChildren();
  for(const group of activeGroups()){
    const container=el(group.fold?'details':'section',{class:group.fold?'fold-section':'form-section'});
    const rows=el('div',{class:group.kind==='measurement'?'measurements':`field-grid ${group.kind==='general'?'three':''}`});
    if(group.fold){
      container.append(el('summary',{},group.title));
    } else if(group.kind==='measurement'){
      const toggle=el('button',{type:'button',class:'time-toggle',onclick:()=>{const on=rows.classList.toggle('show-times');toggle.textContent=on?'Ẩn giờ đo':'+ Nhập giờ đo';}},'+ Nhập giờ đo');
      container.append(el('div',{class:'section-head'},el('h3',{class:'section-title'},group.title),toggle));
    } else {
      container.append(el('h3',{class:'section-title'},group.title));
    }
    if(group.intro)container.append(el('p',{class:'section-intro'},group.intro));
    for(const key of group.fields)rows.append(field(key,group.kind==='measurement'));
    container.append(rows);$(`step-${group.step}`).append(container);
    if(!group.fold&&group.step===0)$(`step-${group.step}`).append(el('div',{class:'form-divider'}));
  }
  $('step-1').prepend(el('div',{id:'lab-suggestions-banner',class:'lab-banner',hidden:true}));
  const timeTools=el('details',{class:'fold-section'},el('summary',{},'Đặt giờ đo chung cho các xét nghiệm (tùy chọn)'),
    el('div',{class:'time-tools'},el('label',{for:'shared-time'},'Thời điểm chung (UTC+7)'),
      el('div',{},el('input',{id:'shared-time',type:'datetime-local'}),el('button',{type:'button',class:'button secondary',onclick:applySharedTime},'Áp dụng'))));
  $('step-1').append(timeTools);
  const meds=el('section',{class:'form-section'},el('h3',{class:'section-title'},'Danh sách thuốc'),
    el('p',{class:'section-intro'},'Chọn hoạt chất từ danh mục gợi ý (tim mạch, hạ áp, nhận thức, DMT, BPSD) và chọn Đã xác minh để kiểm tra an toàn.'),
    el('datalist',{id:'ingredient-options'},(state.metadata.ingredients??[]).map(item=>el('option',{value:item}))),
    el('div',{id:'medication-list'}),el('div',{class:'button-row'},el('button',{id:'add-medication',type:'button',class:'button secondary',onclick:()=>{state.case.medications.push({raw_name:'',ingredients:[],scope:'CURRENT',mapping_status:'UNMAPPED'});renderMedications();dirty();$('medication-list').lastElementChild.querySelector('input').focus();}},'Thêm thuốc'),
    ...(state.disease==='hf'?[el('button',{type:'button',class:'button quiet',onclick:()=>loadExample('acei_arni',3)},'Ví dụ ACE-I / ARNI')]:[])));
  $('step-3').prepend(meds);
  renderMedications();
}

function selectDisease(disease,{reset=false}={}) {
  if(!DISEASE_META[disease])return;
  state.disease=disease;
  document.querySelectorAll('[data-disease]').forEach(btn=>btn.setAttribute('aria-selected',String(btn.dataset.disease===disease)));
  state.result=null;state.evaluatedStep=0;state.resultRevision=-1;
  $('results-empty').hidden=false;$('results-body').hidden=true;
  if(reset){state.case={facts:[],medications:[]};state.patientMeta=null;}
  buildForm();fillForm();dirty();switchStep(0);
  $('results-heading').textContent='Chưa phân tích';
  $('case-origin').textContent=`Mô hình ${DISEASE_META[disease].name} · Nhập trực tiếp hoặc mở từ Excel`;
}

function applySharedTime() {
  const value=$('shared-time').value;
  if(!value){$('shared-time').focus();announce('Chọn thời điểm trước khi áp dụng.');return;}
  let count=0;
  for(const [key,entry] of controls){
    if(entry.time&&entry.input.value!==''&&entry.time.value===''){entry.time.value=value;changeFact(key,'time');count++;}
  }
  announce(`Đã áp dụng thời điểm cho ${count} số đo.`);
}

function renderMedications() {
  const list=$('medication-list');list.replaceChildren();
  if(!state.case.medications.length){list.append(el('div',{class:'empty-medication'},'Chưa có thuốc. Bấm "Thêm thuốc" hoặc mở ca từ Excel.'));return;}
  state.case.medications.forEach((med,index)=>{
    const id=`med-${++medId}`;
    const grid=el('div',{class:'field-grid'});
    const add=(name,title,type='text',options=null)=>{
      let input;
      if(options)input=el('select',{id:`${id}-${name}`},options.map(([value,text])=>el('option',{value},text)));
      else input=el('input',{id:`${id}-${name}`,type,list:name==='ingredients'?'ingredient-options':null,placeholder:name==='ingredients'?'VD: perindopril hoặc sacubitril/valsartan':''});
      const value=name==='ingredients'?(med.ingredients??[]).join('; '):name==='classes'?(med.classes??[]).join('; '):name.endsWith('_at')?toLocalInput(med[name]):med[name];
      input.value=value??'';
      input.addEventListener(options?'change':'input',()=>{
        med[name]=['ingredients','classes'].includes(name)?input.value.split(';').map(v=>v.trim()).filter(Boolean):name.endsWith('_at')?toObservedTime(input.value):input.value;
        dirty();
      });
      const wrapper=el('div',{class:'field'},el('label',{for:input.id},title),input);
      if(name==='classes')wrapper.append(el('p',{class:'field-help'},`${(state.metadata.drug_classes??[]).join(', ')}. Ngăn bằng dấu ;`));
      grid.append(wrapper);
    };
    add('raw_name','Tên thuốc nguồn');add('scope','Trạng thái','text',[['UNKNOWN','Chưa xác định'],['CURRENT','Đang dùng'],['PLANNED','Dự kiến'],['HISTORICAL','Đã ngừng']]);
    add('ingredients','Hoạt chất · chọn hoặc gõ');add('mapping_status','Xác minh hoạt chất','text',[['UNMAPPED','Chưa đối chiếu'],['VERIFIED','Đã xác minh'],['AMBIGUOUS','Chưa rõ']]);
    const more=el('details',{class:'fold-section'},el('summary',{},'Giờ liều cuối / đầu & mã nhóm thuốc (tùy chọn)'));
    const extraGrid=el('div',{class:'field-grid'});
    const addExtra=(name,title,type='text')=>{add(name,title,type);extraGrid.append(grid.lastElementChild);};
    addExtra('last_dose_at','Thời điểm liều cuối · UTC+7','datetime-local');
    addExtra('first_dose_at','Thời điểm liều đầu · UTC+7','datetime-local');
    addExtra('classes','Mã nhóm thuốc · tùy chọn');
    more.append(extraGrid);
    const row=el('section',{class:'medication-item'},el('div',{class:'medication-heading'},el('h3',{},med.raw_name?`Thuốc ${index+1}: ${med.raw_name}`:`Thuốc ${index+1}`),el('button',{type:'button',class:'button quiet','aria-label':`Xóa thuốc ${index+1}`,onclick:()=>{state.case.medications.splice(index,1);renderMedications();dirty();$('add-medication').focus();}},'Xóa')),grid,more);
    list.append(row);
  });
}

function fillForm() {
  for(const [key,entry] of controls){
    const fact=findFact(key);let value=fact?.value;
    entry.input.value=value===undefined||value===null?'':entry.kind==='boolean'?String(value):String(value);
    entry.input.dataset.empty=entry.input.value==='';
    if(entry.time)entry.time.value=toLocalInput(fact?.observed_at);
    entry.input.removeAttribute('aria-invalid');entry.error.hidden=true;
    entry.help.textContent=fact?.status&&fact.status!=='KNOWN'?(STATUS[fact.status]?.[0]??fact.status):'';
    if(entry.unit&&fact?.value!==null&&fact?.value!==undefined&&fact?.unit!==entry.unit){entry.help.textContent='Đơn vị nguồn chưa khớp — nhập lại để xác nhận.';}
  }
  $('form-errors').hidden=true;$('shared-time').value='';renderMedications();
}

function canReplace(){return !state.case.facts.length&&!state.case.medications.length||window.confirm('Thay ca hiện tại? Dữ liệu đang nhập sẽ bị thay.');}

async function setCase(caseData,origin='Nhập tay',{patientMeta=null,step=0,autoEval=false,disease=null}={}) {
  const targetDisease=disease??caseData.disease??state.disease;
  if(targetDisease!==state.disease&&DISEASE_META[targetDisease])selectDisease(targetDisease);
  state.case=editableCase(caseData,state.metadata.aliases);state.patientMeta=patientMeta;
  state.result=null;state.evaluatedStep=0;state.resultRevision=-1;
  $('results-empty').hidden=false;$('results-body').hidden=true;
  $('lab-suggestions-banner').hidden=true;
  $('results-heading').textContent='Chưa phân tích';$('case-origin').textContent=origin;
  fillForm();dirty();switchStep(step);navigate('case');$('case-json').value=JSON.stringify({...state.case,disease:state.disease},null,2);
  if(autoEval)await runEvaluation(step+1);
}

async function loadExample(name=null,step=0) {
  const chosen=name??DISEASE_META[state.disease].demo;
  if(!canReplace())return;
  await action($('load-demo'),'Đang nạp…',async()=>{
    await setCase(await api(`api/examples/${chosen}`),`Ca mẫu (${DISEASE_META[state.disease].name}) · Dữ liệu giả lập`,{step,autoEval:true});
    announce('Đã nạp và đánh giá ca giả lập.');
  });
}

function updateStepControls() {
  const s=state.step;
  for(let i=0;i<WORKFLOW_STEPS.length;i++){
    const tab=$(`step-tab-${i}`);
    tab.setAttribute('aria-selected',String(i===s));
    tab.classList.toggle('done',state.evaluatedStep>i&&state.revision===state.resultRevision);
    tab.tabIndex=i===s?0:-1;
    $(`step-${i}`).hidden=i!==s;
  }
  $('evaluate-button').textContent=WORKFLOW_STEPS[s].submit;
  $('previous-step').hidden=s===0;
  $('next-step').hidden=s===WORKFLOW_STEPS.length-1;
  if(s<WORKFLOW_STEPS.length-1)$('next-step').textContent=`Sang Model ${s+2} →`;
  $('results-kicker').textContent=`Model ${s+1} · ${MODELS[s]}`;
}

function switchStep(step,focus=false) {
  step=Number(step);
  if(!Number.isInteger(step)||step<0||step>=WORKFLOW_STEPS.length)return;
  state.step=step;
  updateStepControls();
  if(state.result){
    if(state.evaluatedStep>=step+1){
      $('results-empty').hidden=true;$('results-body').hidden=false;
      renderResults();
    } else {
      $('results-empty').hidden=false;$('results-body').hidden=true;
      $('results-heading').textContent=`Chưa đánh giá Model ${step+1}`;
    }
  }
  if(focus)$(`step-tab-${state.step}`).focus();
}

function navigate(page) {
  const target=['case','import','rules'].includes(page)?page:'case';
  for(const id of ['case','import','rules'])$(`page-${id}`).hidden=id!==target;
  document.querySelectorAll('[data-page]').forEach(a=>{const selected=a.dataset.page===target;a.classList.toggle('active',selected);if(selected)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
  $('breadcrumb-current').textContent={case:'Ca bệnh',import:'Nhập Excel',rules:'Bộ quy tắc'}[target];
  if(location.hash!==`#${target}`)location.hash=target;
  clearError();
}

function formErrors() {
  const errors=[];
  for(const [key,entry] of controls){
    if(entry.step>state.step)continue;
    if(!entry.input.validity.valid){
      const message=`${label(key)}: ${entry.input.validity.badInput?'cần nhập số hợp lệ':'giá trị ngoài miền cho phép'}.`;
      entry.error.textContent=message;entry.error.hidden=false;entry.input.setAttribute('aria-invalid','true');
      errors.push({key,message,entry});
    }
  }
  const node=$('form-errors');node.replaceChildren();node.hidden=!errors.length;
  if(errors.length){node.append(el('strong',{},'Kiểm tra lại giá trị'),el('ul',{},errors.map(({message,entry})=>el('li',{},el('a',{href:`#${entry.input.id}`,onclick:event=>{event.preventDefault();switchStep(entry.step);entry.input.closest('details')?.setAttribute('open','');entry.input.focus();}},message)))));node.focus();}
  return errors.length>0;
}

async function runEvaluation(throughStep=state.step+1) {
  if(state.busy||formErrors())return;
  const revision=state.revision,caseReference=state.case;
  const input=structuredClone(state.case);input.workflow_step=throughStep;input.disease=state.disease;
  state.busy=true;
  await action($('evaluate-button'),'Đang đánh giá…',async()=>{
    const result=await api('api/evaluate',input);
    if(caseReference!==state.case||revision!==state.revision)return;
    state.result=result;state.evaluatedStep=throughStep;state.resultRevision=revision;
    $('results-empty').hidden=true;$('results-body').hidden=false;
    $('stale-banner').hidden=true;$('download-result').disabled=false;
    $('draft-badge').textContent=`Đã đánh giá đến M${throughStep}`;$('draft-badge').className='badge green';
    updateStepControls();renderResults();
    announce(`Đã đánh giá Model ${throughStep}: ${MODELS[throughStep-1]}.`);
  });
  state.busy=false;
}

function renderResults() {
  const result=state.result;
  const currentModelId=state.step+1;
  const evaluatedIds=result.workflow?.evaluated_model_ids??[1,2,3,4];
  const container=$('alerts-container');container.replaceChildren();
  const visibleAlerts=result.alerts.filter(a=>a.model_id===currentModelId||(currentModelId===1&&a.model_id===1));
  const otherAlerts=result.alerts.filter(a=>!visibleAlerts.includes(a));
  for(const alert of [...visibleAlerts,...otherAlerts]){
    const ruleLabel=alert.rule_id==='1.9-context-incomplete'?'Luật 1.9 (chưa đủ bối cảnh suy tim cấp)':
      alert.rule_id==='4.2-meds-unverified'?'Luật 4.2 (chưa đối chiếu đủ thuốc RAAS/MRA)':`Luật ${alert.rule_id}`;
    const triggerList=alert.triggers?.length?el('ul',{class:'alert-triggers'},alert.triggers.map(t=>el('li',{},t))):null;
    const bodyText=alert.message??Object.values(alert.outputs??{}).filter(Boolean).join(' ');
    container.append(el('div',{class:`alert-box ${alert.severity==='SEVERE'?'':'important'}`},
      el('strong',{},`${alert.severity==='SEVERE'?'Cảnh báo khẩn':'Cần lưu ý'} · ${ruleLabel}`),
      triggerList,
      alert.triggers?.length&&alert.message?el('p',{class:'alert-note'},alert.rule_id==='1.9-context-incomplete'?'Chưa đủ bối cảnh suy tim cấp — cần bác sĩ rà soát ngay.':'Chưa đối chiếu đủ thuốc RAAS/MRA — cần bác sĩ rà soát.'):el('p',{class:'alert-note'},bodyText)));
  }
  const assessment=result.assessment,signal=assessment.preliminary_signal;
  if(signal&&currentModelId<=2){
    const targetEntry=controls.get(signal.next_action);
    container.append(el('div',{class:'alert-box important signal-box'},
      el('strong',{},`Tín hiệu xét nghiệm · ${signal.label}`),
      el('span',{},signal.detail),
      targetEntry?el('div',{class:'button-row'},el('button',{type:'button',class:'button secondary',onclick:()=>{switchStep(targetEntry.step);targetEntry.input.closest('details')?.setAttribute('open','');targetEntry.input.focus();}},`Bổ sung: ${label(signal.next_action)}`)):null));
  }
  const modelRules=result.rule_evaluations.filter(r=>r.model_id===currentModelId);
  const modelExec=modelRules.filter(r=>r.result!=='DISABLED'&&r.result!=='DEFERRED').length;
  const modelAssessed=modelRules.filter(r=>r.result==='TRUE'||r.result==='FALSE').length;
  const modelMatched=modelRules.filter(r=>r.result==='TRUE').length;
  const modelPct=modelExec?Math.round(1000*modelAssessed/modelExec)/10:0;
  $('results-kicker').textContent=`${DISEASE_META[state.disease].name} · Model ${currentModelId} · ${MODELS[currentModelId-1]}`;
  $('results-heading').textContent=currentModelId===1?(signal?signal.label:assessment.hf_label):
    modelMatched?`${modelMatched} quy tắc khớp ở Model ${currentModelId}`:`Chưa có quy tắc khớp ở Model ${currentModelId}`;
  let kpi1,kpi2;
  if(assessment.kpis?.length===2){
    kpi1=[assessment.kpis[0][0],assessment.kpis[0][1],assessment.kpis[0][1].startsWith('Chưa')?'neutral':'green',null];
    kpi2=[assessment.kpis[1][0],assessment.kpis[1][1],assessment.kpis[1][1].startsWith('Chưa')?'neutral':'green',null];
  } else {
    const diag=result.model_results[0].outputs;
    const stage=diag.xac_suat_suy_tim,phenotype=diag.kieu_hinh_ef;
    kpi1=['Giai đoạn (M1)',stage.value??(signal?'Nghi ngờ B/C':'Chưa rõ'),stage.value?'green':signal?'amber':'neutral',null];
    kpi2=['Kiểu hình EF (M1)',phenotype.value??'Chưa rõ',phenotype.value?'green':phenotype.status==='AMBIGUOUS'?'amber':'neutral',null];
  }
  $('result-highlights').replaceChildren(...[
    kpi1,kpi2,
    ['Cảnh báo',result.alerts.length?`${result.alerts.length} cảnh báo`:'Không có',result.alerts.some(a=>a.severity==='SEVERE')?'red':result.alerts.length?'amber':'green',null],
    [`Luật Model ${currentModelId}`,`${modelPct}%`,'neutral',`${modelMatched} khớp · ${modelAssessed}/${modelExec}`],
  ].map(([title,value,tone,sub])=>el('div',{class:'kpi-card'},el('span',{class:'label'},title),el('strong',{class:`tone-${tone}`},value),sub?el('small',{},sub):null)));

  const target=$('model-output');target.replaceChildren();
  // Show ONLY the active model prominently; prior evaluated models appear cleanly below.
  const orderedIds=[currentModelId,...evaluatedIds.filter(id=>id<currentModelId).reverse()];
  for(const modelId of orderedIds){
    const model=result.model_results.find(m=>m.model_id===modelId);
    if(!model||model.status==='DEFERRED')continue;
    const isCurrent=modelId===currentModelId;
    const matched=Object.entries(model.outputs).filter(([,o])=>o.status==='CANDIDATE'&&o.value!==null);
    const card=el('section',{class:`summary-card ${isCurrent?'current-model':'prior-model'}`},
      el('div',{class:'summary-head'},el('h3',{},`${model.model_id}. ${MODELS[model.model_id-1]}${isCurrent?'':' · Bước trước'}`),
        el('span',{class:`badge ${matched.length?'green':'neutral'}`},matched.length?`${matched.length} kết quả`:'Chưa khớp')));
    if(model.model_id===2&&model.lab_summary){
      const ls=model.lab_summary;
      const nonOrder=matched.filter(([k])=>!k.startsWith('goi_y_'));
      if(nonOrder.length){
        card.append(el('ul',{class:'summary-list'},nonOrder.map(([key,o])=>el('li',{},el('strong',{},`${label(key)}: `),Array.isArray(o.value)?o.value.join(' · '):textValue(o.value)))));
      }
      if(ls.interpreted.length){
        card.append(el('div',{class:'lab-block'},
          el('span',{class:'lab-subhead'},`Kết quả đã có (${ls.interpreted.length} chỉ số)`),
          el('div',{class:'lab-interpret-list'},ls.interpreted.map(item=>{
            const tone=item.status==='abnormal'?'red':item.status==='warn'?'amber':'green';
            return el('div',{class:'lab-interpret-row'},
              el('span',{},el('strong',{},item.label),` ${item.value} ${item.unit}`),
              el('span',{class:`badge ${tone}`},item.note));
          }))));
      }
      if(ls.needed.length){
        card.append(el('div',{class:'lab-block'},
          el('span',{class:'lab-subhead'},`Cần chỉ định bổ sung (${ls.needed.length} mục)`),
          el('div',{class:'chip-list'},ls.needed.map(text=>el('span',{class:'result-chip'},text)))));
      } else if(ls.already_done.length){
        card.append(el('p',{class:'muted-note'},'Các xét nghiệm gợi ý chính đều đã có trong hồ sơ.'));
      }
      if(ls.already_done.length){
        card.append(el('p',{class:'muted-note lab-done-note'},`Đã có sẵn: ${ls.already_done.join(' · ')}`));
      }
      if(!nonOrder.length&&!ls.interpreted.length&&!ls.needed.length){
        card.append(el('p',{class:'muted-note'},'Chưa đủ dữ kiện để gợi ý xét nghiệm ở Model này.'));
      }
    } else if(model.model_id===3&&model.treatment_summary){
      const ts=model.treatment_summary;
      if(matched.length){
        card.append(el('ul',{class:'summary-list'},matched.map(([key,o])=>el('li',{},el('strong',{},`${label(key)}: `),Array.isArray(o.value)?o.value.join(' · '):textValue(o.value)))));
      }
      card.append(el('div',{class:'lab-block'},
        el('span',{class:'lab-subhead'},ts.headline),
        el('div',{class:'lab-interpret-list'},ts.items.map(item=>{
          const tone=item.status==='abnormal'?'red':item.status==='warn'?'amber':item.status==='ok'?'green':'neutral';
          return el('div',{class:'lab-interpret-row'},
            el('strong',{},item.label),
            el('span',{class:`badge ${tone}`},item.note));
        }))));
      for(const n of ts.notes??[])card.append(el('p',{class:'muted-note lab-done-note'},n));
    } else if(matched.length){
      card.append(el('ul',{class:'summary-list'},matched.map(([key,o])=>el('li',{},el('strong',{},`${label(key)}: `),Array.isArray(o.value)?o.value.join(' · '):textValue(o.value)))));
    } else {
      card.append(el('p',{class:'muted-note'},model.model_id===4?'Chưa phát hiện tương tác trong phạm vi bộ luật.':'Chưa đủ dữ kiện để kết luận ở Model này.'));
    }
    if(model.model_id===4&&result.derived_lineage.medications?.length){
      const meds=result.derived_lineage.medications;
      card.append(el('div',{class:'chip-list med-chips'},meds.map((m,i)=>{
        const entry=state.case.medications[i]??{};
        const raw=entry.raw_name||(entry.ingredients??[]).join(' + ')||`Thuốc ${i+1}`;
        const ings=(entry.ingredients??[]).join(' + ');
        const detail=m.groups.length?(ings?`${ings} (${m.groups.join('/')})`:m.groups.join('/')):'Ngoài danh mục / Chưa đối chiếu';
        return el('span',{class:`result-chip ${m.verified?'verified':'unmapped'}`},`${raw} → ${detail}`);
      })));
    }
    target.append(card);
  }
  if(currentModelId<WORKFLOW_STEPS.length){
    target.append(el('div',{class:'next-model-cta'},
      el('button',{type:'button',class:'button secondary',onclick:()=>advanceModel(currentModelId)},`Tiếp tục: Model ${currentModelId+1} · ${MODELS[currentModelId]} →`)));
  }
  if(assessment.measurement_times_unknown.length){
    target.append(el('p',{class:'muted-note time-note'},`Lưu ý: ${assessment.measurement_times_unknown.length} số đo chưa có giờ thực hiện (vẫn đã đối chiếu ngưỡng).`));
  }
  const m2=result.model_results.find(m=>m.model_id===2);
  const ls=m2&&m2.status!=='DEFERRED'?m2.lab_summary:null;
  const banner=$('lab-suggestions-banner');
  banner.hidden=!ls||(!ls.needed.length&&!ls.already_done.length);
  if(ls&&(ls.needed.length||ls.already_done.length)){
    banner.replaceChildren(
      el('strong',{},ls.needed.length?`Xét nghiệm còn thiếu cần bổ sung (${ls.needed.length} mục)`:'Đã có đủ các xét nghiệm gợi ý chính'),
      ls.needed.length?el('div',{class:'chip-list'},ls.needed.map(item=>el('span',{class:'result-chip'},item))):null,
      ls.already_done.length?el('p',{class:'muted-note lab-done-note'},`Đã có kết quả trong hồ sơ: ${ls.already_done.join(' · ')}`):null);
  }
  $('rules-summary-count').textContent=`Model ${currentModelId}: ${modelMatched} khớp / ${modelRules.length}`;
  renderResultRules();renderFacts();renderMissing();
}

async function advanceModel(nextStepIndex) {
  switchStep(nextStepIndex,true);
  const needed=nextStepIndex+1;
  if((state.evaluatedStep>0||state.case.facts.length>0)&&(state.evaluatedStep<needed||state.revision!==state.resultRevision)){
    await runEvaluation(needed);
  }
}

function renderResultRules() {
  if(!state.result)return;
  const filter=$('result-rule-filter').value;
  const currentModelId=state.step+1;
  const rows=state.result.rule_evaluations.filter(r=>r.model_id===currentModelId&&(filter==='all'||(filter==='matched'&&r.result==='TRUE')||(filter==='unknown'&&r.result==='UNKNOWN')));
  const target=$('result-rules-list');target.replaceChildren(...rows.map(r=>ruleDetail(r,true)));
  if(!rows.length)target.append(el('p',{class:'empty-state'},'Không có quy tắc nào trong nhóm lọc này.'));
}

function formatSource(ref){
  if(!ref||ref==='not_provided')return 'Chưa cung cấp';
  if(ref.startsWith('derived:'))return 'Tự động suy luận từ dữ kiện đã nhập';
  if(ref.startsWith('manual:'))return 'Nhập trên biểu mẫu';
  if(ref.startsWith('xlsx:'))return `Tệp Excel (${ref.slice(5)})`;
  return ref;
}

function traceNodes(trace) {
  if(!trace)return el('p',{},'Luật đang khóa; chưa đánh giá điều kiện.');
  if(trace.children){return el('div',{class:'trace-list'},el('strong',{},`${trace.operator==='all'?'Đồng thời (VÀ)':trace.operator==='any'?'Ít nhất một (HOẶC)':'Phủ định (KHÔNG)'} · ${STATUS[trace.result]?.[0]??trace.result}`),trace.children.map(t=>traceNodes(t)));}
  const extraReason=trace.reason&&trace.reason!=='MISSING'?` · ${REASONS[trace.reason]??trace.reason}`:'';
  return el('div',{class:'trace-leaf'},el('strong',{},conditionText(trace,label)),el('p',{},`Hiện có: ${textValue(trace.actual)} ${trace.unit??''} · ${STATUS[trace.result]?.[0]??trace.result}`),
    el('span',{class:'trace-meta'},`Nguồn: ${formatSource(trace.source_ref)}${trace.observed_at?' · '+formatTime(trace.observed_at):''}${extraReason}`));
}

function conditionNode(condition){
  if(condition.all||condition.any){
    const children=condition.all??condition.any;
    return el('div',{class:'rule-conditions'},el('strong',{},condition.all?'Thỏa mãn đồng thời (VÀ):':'Thỏa mãn ít nhất một (HOẶC):'),el('ul',{},children.map(child=>el('li',{},conditionNode(child)))));
  }
  return el('span',{},conditionText(condition,label));
}

function ruleDetail(rule,evaluation=false) {
  const id=rule.rule_id??rule.id;
  const item=el('details',{class:'rule-item'},el('summary',{},el('span',{class:'rule-id'},id),el('span',{class:'rule-name'},rule.title),badge(evaluation?rule.result:rule.disabled_reason?'DISABLED':'CANDIDATE')));
  const body=el('div',{class:'rule-content'},el('p',{},`Nguồn: ${rule.source_ref??`Bộ quy tắc suy tim / Model ${rule.model} / Luật ${id}`}`));
  if(rule.disabled_reason)body.append(el('p',{},rule.disabled_reason));
  if(rule.interpretation)body.append(el('p',{},rule.interpretation));
  if(evaluation){body.append(traceNodes(rule.trace));if(rule.missing_fields?.length)body.append(el('p',{},'Cần bổ sung: '+rule.missing_fields.map(label).join('; ')));}
  else {
    body.append(el('h4',{},'NẾU'),conditionNode(rule.condition),el('h4',{},'THÌ'));
    body.append(el('ul',{class:'rule-conclusions'},Object.entries(rule.outputs).map(([key,value])=>el('li',{},el('strong',{},`${label(key)}: `),value===null?'Chưa thực thi':textValue(value)))));
  }
  item.append(body);return item;
}

function formatTime(value){const date=new Date(value);return Number.isNaN(date.valueOf())?value:new Intl.DateTimeFormat('vi-VN',{dateStyle:'short',timeStyle:'short',timeZone:'Asia/Ho_Chi_Minh'}).format(date)+' (UTC+7)';}

function renderFacts() {
  if(!state.result)return;
  const term=$('fact-search').value.toLocaleLowerCase('vi');
  const facts=state.result.normalization.facts.filter(f=>`${f.key} ${label(f.key)}`.toLocaleLowerCase('vi').includes(term));
  $('normalized-count').textContent=`${state.result.normalization.facts.length} mục`;
  $('normalized-data').replaceChildren(...facts.map(f=>el('div',{class:'fact-row'},el('div',{},el('strong',{},label(f.key)),el('code',{},f.key)),el('div',{class:'fact-value'},`${textValue(f.value)} ${f.unit??''}`),badge(f.status),el('div',{class:'source'},`Nguồn: ${formatSource(f.source_ref)}${f.observed_at?' · '+formatTime(f.observed_at):''}${f.reason&&f.reason!=='MISSING'?' · '+(REASONS[f.reason]??f.reason):''}`))));
  if(!facts.length)$('normalized-data').append(el('p',{class:'empty-state'},'Không có dữ kiện phù hợp.'));
}

function renderMissing() {
  const keys=state.result.missing_fields;
  $('missing-count').textContent=`${keys.length} trường`;
  $('missing-list').replaceChildren(el('p',{},'Bấm vào một trường để nhảy tới ô nhập tương ứng (chỉ cần điền mục bạn cần).'),...keys.map(key=>{
    const entry=controls.get(key);
    if(!entry)return el('span',{class:'missing-chip'},label(key));
    return el('a',{class:'missing-chip',href:`#${entry.input.id}`,onclick:event=>{event.preventDefault();switchStep(entry.step);entry.input.closest('details')?.setAttribute('open','');entry.input.focus();}},label(key));
  }));
}

function download(data,filename){const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json;charset=utf-8'}));const link=el('a',{href:url,download:filename});document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}

async function readExcel() {
  const file=$('excel-file').files[0];if(!file||state.importBusy)return;
  state.importBusy=true;
  try {
    await action($('import-button'),'Đang đọc tệp…',async()=>{
      if(file.size>state.metadata.limits.max_file_bytes)throw new Error(`Tệp vượt giới hạn ${(state.metadata.limits.max_file_bytes/1048576).toFixed(0)} MB.`);
      if(!file.name.toLowerCase().endsWith('.xlsx'))throw new Error('Vui lòng chọn tệp .xlsx.');
      const profileText=$('profile-json').value.trim();
      const profile=profileText?JSON.parse(profileText):$('default-vn-units').checked?{
        version:'vn-standard',
        units:{ChieuCao:'cm',CanNang:'kg',NTProBNp:'pg/mL',CreatininMau:'umol/L',Na:'mmol/L',K:'mmol/L',NhipTho:'/min'}
      }:undefined;
      const bytes=new Uint8Array(await file.arrayBuffer());let binary='';for(let i=0;i<bytes.length;i+=32768)binary+=String.fromCharCode(...bytes.subarray(i,i+32768));
      const groupByPatient=$('group-by-patient')?.checked??false;
      const imported=await api('api/import',{filename:file.name,content_base64:btoa(binary),profile,sheet:$('sheet-name').value.trim()||undefined,group_by_patient:groupByPatient});
      if(file!==$('excel-file').files[0])return;
      state.imported=imported;state.batch=null;state.rowPage=0;$('batch-statistics').hidden=true;
      $('import-preview').hidden=false;
      const unitLabel=imported.import.grouped_by_patient?'hồ sơ (đã gom theo SoVaoVien)':'lượt';
      $('import-summary').textContent=`${imported.summary.total.toLocaleString('vi-VN')} ${unitLabel} · ${imported.summary.valid.toLocaleString('vi-VN')} đọc được · ${imported.summary.needs_review.toLocaleString('vi-VN')} lỗi cần sửa · Sheet ${imported.import.sheet}`;
      $('batch-status').textContent='Sẵn sàng mở ca hoặc đánh giá cả lô';
      renderRows();$('import-preview').scrollIntoView({behavior:'smooth',block:'start'});
      announce('Đã đọc xong tệp Excel.');
    });
  }finally{state.importBusy=false;$('import-button').disabled=!$('excel-file').files[0];}
}

function rowMetrics(row) {
  const f=row.case?.facts??{},bits=[];
  const sys=factVal(f,'bp.systolic'),dia=factVal(f,'bp.diastolic');if(sys)bits.push(`HA ${sys}${dia?'/'+dia:''}`);
  const hr=factVal(f,'mach');if(hr)bits.push(`Mạch ${hr}`);
  const nt=factVal(f,'labs.ntprobnp');if(nt)bits.push(`NT-proBNP ${nt}`);
  const egfr=factVal(f,'labs.egfr');if(egfr)bits.push(`eGFR ${egfr}`);
  const k=factVal(f,'labs.potassium');if(k)bits.push(`K ${k}`);
  const meds=row.case?.medications?.length??0;if(meds)bits.push(`${meds} thuốc`);
  return bits;
}

function renderRows() {
  if(!state.imported)return;
  const term=$('row-search').value.trim().toLocaleLowerCase('vi');
  const filter=$('row-filter').value;
  const batchMap=state.batch?.byRow;
  const records=state.imported.rows.filter(row=>{
    if(term){
      const meds=(row.case?.medications??[]).map(m=>m.raw_name??'').join(' ');
      if(!`${row.row} ${row.patient_key??''} ${meds}`.toLocaleLowerCase('vi').includes(term))return false;
    }
    const summary=batchMap?.get(row.row);
    const hardErrors=row.issues.filter(i=>i.severity!=='WARNING');
    if(filter==='ntprobnp')return factVal(row.case?.facts,'labs.ntprobnp')!==null;
    if(filter==='alerts')return (summary?.alerts??0)>0;
    if(filter==='hf')return summary?.assessment?.hf_status==='RULE_SUPPORTED';
    if(filter==='errors')return !row.case||hardErrors.length>0;
    return true;
  });
  const pages=Math.max(1,Math.ceil(records.length/15));state.rowPage=Math.min(state.rowPage,pages-1);
  const target=$('import-rows');target.replaceChildren();
  for(const row of records.slice(state.rowPage*15,(state.rowPage+1)*15)){
    const summary=batchMap?.get(row.row);
    const f=row.case?.facts??{};
    const patient=[factVal(f,'tuoi')?`${factVal(f,'tuoi')}t`:null,factVal(f,'gioi_tinh')].filter(Boolean).join(' · ')||'—';
    const hardErrors=row.issues.filter(i=>i.severity!=='WARNING');
    let statusCell;
    if(summary){
      const sig=summary.assessment?.preliminary_signal;
      statusCell=summary.status==='FAILED'?badge('INVALID'):el('div',{},
        el('span',{class:`badge ${summary.alerts?'red':summary.assessment.hf_status==='RULE_SUPPORTED'?'green':sig?'amber':'neutral'}`},
          summary.alerts?`${summary.alerts} cảnh báo`:summary.stage??sig?.label??summary.assessment.hf_label),
        el('small',{},`${summary.assessment.rule_coverage.percent}% luật · ${summary.matched} khớp`));
    } else if(!row.case){
      statusCell=badge('INVALID');
    } else if(hardErrors.length){
      const detail=hardErrors.slice(0,4).map(i=>i.code==='BP_MAPPING_UNCONFIRMED'?'Chưa xác nhận cột HuyetApCao/Thap':`${i.key?label(i.key)+': ':''}${REASONS[i.reason]??i.reason??i.code}`).join(' · ');
      statusCell=el('div',{},el('span',{class:'badge amber'},`${hardErrors.length} mục cần rà soát`),el('small',{},detail+(hardErrors.length>4?'…':'')));
    } else {
      statusCell=el('span',{class:'badge green'},`${row.known_count??0} chỉ số đọc tốt`);
    }
    const metrics=rowMetrics(row);
    const dateText=row.visit_count>1?`${row.encounter_date??'—'}`:`${row.encounter_date??'—'}`;
    const visitSub=row.visit_count>1?el('small',{},`Gom ${row.visit_count} lượt (${row.first_encounter_date??'—'} → ${row.encounter_date??'—'})`):null;
    const originText=row.visit_count>1?`Hồ sơ ${row.patient_key??'—'} · gom ${row.visit_count} lần khám`:`Excel · dòng ${row.row} · Mã HS ${row.patient_key??'—'}`;
    target.append(el('tr',{},
      el('td',{},String(row.row)),
      el('td',{},row.patient_key??'—',visitSub),
      el('td',{},dateText),
      el('td',{},patient),
      el('td',{},metrics.length?el('div',{class:'chip-list compact-chips'},metrics.map(m=>el('span',{class:'meta-chip'},m))):'—'),
      el('td',{},statusCell),
      el('td',{},el('div',{class:'button-row'},
        el('button',{type:'button',class:'button secondary',disabled:!row.case,onclick:()=>{
          if(canReplace())setCase(row.case,originText,{patientMeta:{patient_key:row.patient_key,encounter_date:row.encounter_date},autoEval:true,disease:'hf'});
        }},'Suy tim'),
        el('button',{type:'button',class:'button quiet',disabled:!row.case,onclick:()=>{
          if(canReplace())setCase(row.case,originText,{patientMeta:{patient_key:row.patient_key,encounter_date:row.encounter_date},autoEval:true,disease:'htn'});
        }},'THA')))));
  }
  if(!records.length)target.append(el('tr',{},el('td',{colspan:7},'Không có dòng nào phù hợp bộ lọc.')));
  $('pagination-label').textContent=`${records.length.toLocaleString('vi-VN')} dòng · Trang ${state.rowPage+1} / ${pages}`;
  $('previous-rows').disabled=state.rowPage===0;$('next-rows').disabled=state.rowPage>=pages-1;
}

async function batchEvaluate(){
  if(!state.imported)return;
  const importedReference=state.imported;
  await action($('batch-button'),'Đang đánh giá lô…',async()=>{
    const cases=state.imported.rows.filter(r=>r.case).map(r=>({row:r.row,patient_key:r.patient_key,encounter_date:r.encounter_date,case:r.case}));
    if(!cases.length)throw new Error('Không có dòng hợp lệ để đánh giá.');
    const batch={rows:[],byRow:new Map(),summary:{total:cases.length,evaluated:0,failed:0}};
    const chunkSize=state.metadata.limits.max_rows;
    for(let offset=0;offset<cases.length;offset+=chunkSize){
      const part=await api('api/batch',{cases:cases.slice(offset,offset+chunkSize)});
      if(state.imported!==importedReference)return;
      for(const r of part.rows){batch.rows.push(r);batch.byRow.set(r.row,r);}
      batch.summary.evaluated+=part.summary.evaluated;batch.summary.failed+=part.summary.failed;
      $('batch-status').textContent=`Đã xử lý ${batch.rows.length.toLocaleString('vi-VN')}/${cases.length.toLocaleString('vi-VN')} lượt…`;
    }
    batch.statistics=batchStatistics(batch.rows);state.batch=batch;
    const stats=batch.statistics;
    const alertsCount=batch.rows.filter(r=>(r.alerts??0)>0).length;
    $('batch-status').textContent=`Xong ${batch.summary.evaluated.toLocaleString('vi-VN')} lượt · ${stats.patients.total.toLocaleString('vi-VN')} hồ sơ · ${alertsCount} lượt có cảnh báo`;
    renderBatchStatistics(stats.patients);renderRows();announce($('batch-status').textContent);
  });
}

function renderBatchStatistics(stats){
  const target=$('batch-statistics');target.hidden=false;
  const table=(title,rows)=>el('section',{},el('h3',{},title),el('div',{class:'table-wrap'},el('table',{},
    el('thead',{},el('tr',{},['Nhóm','Số hồ sơ','Tỷ lệ'].map(name=>el('th',{scope:'col'},name)))),
    el('tbody',{},rows.map(row=>el('tr',{},el('th',{scope:'row'},row.group),el('td',{},String(row.count)),el('td',{},row.percent===null?'—':`${row.percent}%`)))))));
  target.replaceChildren(el('h2',{},'Thống kê theo hồ sơ (SoVaoVien)'),
    el('p',{},`Mẫu số: ${stats.total.toLocaleString('vi-VN')} hồ sơ · ${stats.hf_rule_supported} khớp tiêu chí suy tim theo bộ luật (${stats.hf_rule_supported_percent??'—'}%, không dùng ICD).`),
    el('div',{class:'stats-grid'},table('Theo giai đoạn',stats.stages),table('Theo kiểu hình EF',stats.phenotypes)));
}

function renderCatalogue(){const term=$('rule-search').value.toLocaleLowerCase('vi');const model=$('rule-model').value;const rows=state.rules.filter(r=>(model==='all'||String(r.model)===model)&&`${r.id} ${r.title} ${MODEL_EN[r.model-1]} ${r.interpretation??''}`.toLocaleLowerCase('vi').includes(term));$('rule-catalog').replaceChildren(...rows.map(r=>ruleDetail(r)));if(!rows.length)$('rule-catalog').append(el('p',{class:'empty-state'},'Không tìm thấy quy tắc phù hợp.'));}

function renderRegistry(){const term=$('registry-search').value.toLocaleLowerCase('vi'),direction=$('registry-direction').value;const rows=state.metadata.fields.filter(f=>(direction==='all'||f.direction===direction)&&`${f.key} ${f.label}`.toLocaleLowerCase('vi').includes(term));const pages=Math.max(1,Math.ceil(rows.length/12));state.registryPage=Math.min(state.registryPage,pages-1);$('registry-list').replaceChildren(...rows.slice(state.registryPage*12,(state.registryPage+1)*12).map(f=>el('div',{class:'registry-row'},el('div',{},el('strong',{},f.label),el('code',{},f.key),el('p',{},`Mô hình ${f.model} · ${f.type} · ${f.options??''}`)),el('span',{class:'badge neutral'},f.direction==='input'?'Đầu vào':'Đầu ra'))));if(!rows.length)$('registry-list').append(el('p',{class:'empty-state'},'Không tìm thấy biến phù hợp.'));$('registry-pagination').textContent=`${rows.length} biến · Trang ${state.registryPage+1}/${pages}`;$('registry-prev').disabled=state.registryPage===0;$('registry-next').disabled=state.registryPage>=pages-1;}

async function loadRulesCatalogue() {
  const d=$('rule-disease')?.value??'hf';
  const data=await api(`api/rules?disease=${encodeURIComponent(d)}`);
  state.rules=data.rules;
  renderCatalogue();
}

function bindEvents(){
  document.querySelectorAll('[data-page]').forEach(a=>a.addEventListener('click',()=>navigate(a.dataset.page)));
  document.querySelectorAll('[data-disease]').forEach(btn=>btn.addEventListener('click',()=>selectDisease(btn.dataset.disease)));
  window.addEventListener('hashchange',()=>navigate(location.hash.slice(1)));
  document.querySelectorAll('[data-step]').forEach(button=>{button.addEventListener('click',()=>advanceModel(Number(button.dataset.step)));});
  $('previous-step').addEventListener('click',()=>switchStep(state.step-1,true));
  $('next-step').addEventListener('click',()=>advanceModel(state.step+1));
  $('case-form').addEventListener('submit',event=>{event.preventDefault();runEvaluation(state.step+1);});
  $('load-demo').addEventListener('click',()=>loadExample());
  $('new-case').addEventListener('click',()=>{if(canReplace())setCase({facts:{},medications:[]});});
  $('apply-json').addEventListener('click',()=>{try{const parsed=JSON.parse($('case-json').value);if(canReplace())setCase(parsed,'Ca JSON',{autoEval:true});}catch(error){showError(error);}});
  $('download-case').addEventListener('click',()=>download(state.case,'ca_benh.json'));
  $('download-result').addEventListener('click',()=>{if(state.result&&state.resultRevision===state.revision)download(state.result,'ket_qua_suy_tim.json');});
  $('result-rule-filter').addEventListener('change',renderResultRules);
  $('fact-search').addEventListener('input',renderFacts);
  $('excel-file').addEventListener('change',()=>{const file=$('excel-file').files[0];$('selected-file').textContent=file?`${file.name} · ${(file.size/1048576).toFixed(2)} MB`:'Chưa chọn tệp';$('import-button').disabled=state.importBusy||!file;state.imported=null;state.batch=null;$('import-preview').hidden=true;$('batch-statistics').hidden=true;});
  const dz=$('dropzone');
  dz.addEventListener('dragover',e=>{e.preventDefault();dz.classList.add('drag-over');});
  dz.addEventListener('dragleave',()=>dz.classList.remove('drag-over'));
  dz.addEventListener('drop',e=>{e.preventDefault();dz.classList.remove('drag-over');if(e.dataTransfer?.files?.length){$('excel-file').files=e.dataTransfer.files;$('excel-file').dispatchEvent(new Event('change'));}});
  $('import-button').addEventListener('click',readExcel);$('batch-button').addEventListener('click',batchEvaluate);
  $('download-import').addEventListener('click',()=>{if(state.imported)download({...state.imported,batch_evaluation:state.batch?{rows:state.batch.rows,summary:state.batch.summary,statistics:state.batch.statistics}:null},'du_lieu_excel.json');});
  $('row-search').addEventListener('input',()=>{state.rowPage=0;renderRows();});
  $('row-filter').addEventListener('change',()=>{state.rowPage=0;renderRows();});
  $('previous-rows').addEventListener('click',()=>{state.rowPage--;renderRows();});$('next-rows').addEventListener('click',()=>{state.rowPage++;renderRows();});
  for(const id of ['rule-search','rule-model'])$(id).addEventListener(id.includes('search')?'input':'change',renderCatalogue);
  $('rule-disease').addEventListener('change',()=>loadRulesCatalogue().catch(showError));
  for(const id of ['registry-search','registry-direction'])$(id).addEventListener(id.includes('search')?'input':'change',()=>{state.registryPage=0;renderRegistry();});
  $('registry-prev').addEventListener('click',()=>{state.registryPage--;renderRegistry();});$('registry-next').addEventListener('click',()=>{state.registryPage++;renderRegistry();});
}

async function start(){
  $('evaluate-button').disabled=true;$('load-demo').disabled=true;
  try {
    const [session,metadata,catalogue]=await Promise.all([api('api/session'),api('api/metadata'),api('api/rules')]);
    state.token=session.token;state.metadata=metadata;state.rules=catalogue.rules;
    registryByKey=new Map(metadata.fields.map(f=>[f.key,f]));
    buildForm();bindEvents();updateStepControls();renderCatalogue();renderRegistry();navigate(location.hash.slice(1));
    $('evaluate-button').disabled=false;$('load-demo').disabled=false;
  }catch(error){showError(new Error('Không tải được không gian làm việc. Kiểm tra máy chủ Python rồi tải lại trang. '+error.message));}
}
start();
