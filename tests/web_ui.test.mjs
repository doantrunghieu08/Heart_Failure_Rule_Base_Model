import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {editableCase,replaceFact,toObservedTime,toLocalInput,GROUPS,STATUS,batchStatistics,conditionText,WORKFLOW_STEPS,workflowAccess} from '../hf_rulebase/web_static/fields.js';

test('workflow unlocks sequentially and returns to earlier prerequisites after edits',()=>{
  assert.equal(workflowAccess([false,false,false,false]),0);
  assert.equal(workflowAccess([true,false,false,false]),1);
  assert.equal(workflowAccess([true,true,false,false]),2);
  assert.equal(workflowAccess([true,true,true,false]),3);
  assert.equal(workflowAccess([true,true,true,true]),3);
  assert.equal(workflowAccess([false,true,true,true]),0);
  assert.equal(workflowAccess([true,false,true,true]),1);
  assert.deepEqual(WORKFLOW_STEPS.map(s=>s.models),[[1],[2],[3],[4]]);
  assert.ok(GROUPS.find(g=>g.fields.includes('nhip_tho')).step===0);
  assert.ok(GROUPS.find(g=>g.fields.includes('echo.ef')).step===1);
});

test('Vietnamese rules preserve AND, OR, negation and numeric boundaries',()=>{
  const condition={all:[{not:{fact:'derived.symptoms',op:'eq',value:true}},{any:[{fact:'echo.ef',op:'lte',value:40,unit:'%'},{fact:'echo.ef',op:'gte',value:50,unit:'%'}]}]};
  assert.equal(conditionText(condition),'(Không có triệu chứng suy tim hiện tại hoặc trong tiền sử VÀ (Phân suất tống máu (EF) nhỏ hơn hoặc bằng 40 % HOẶC Phân suất tống máu (EF) lớn hơn hoặc bằng 50 %))');
  assert.equal(conditionText({not:{fact:'derived.risk',op:'eq',value:false}}),'Có ít nhất một yếu tố nguy cơ suy tim');
  assert.equal(conditionText({fact:'ext.care_setting',op:'eq',value:'OUTPATIENT'}),'Bối cảnh khám bằng Ngoại trú');
});

test('Vietnamese trace wording keeps missing values unknown and retains expected false',()=>{
  const trace={fact:'derived.symptoms',operator:'eq',expected:false,actual:null,status:'MISSING',result:'UNKNOWN'};
  assert.equal(conditionText(trace),'Không có triệu chứng suy tim hiện tại hoặc trong tiền sử');
  assert.equal(trace.actual,null);assert.equal(trace.result,'UNKNOWN');
});

test('batch rates describe encounter rows, retain unknown groups and exclude failures',()=>{
  const stats=batchStatistics([
    {status:'PARTIAL',assessment:{hf_status:'RULE_SUPPORTED'},stage:'Stage C',phenotype:'HFrEF'},
    {status:'PARTIAL',assessment:{hf_status:'MISSING'},stage:null,phenotype:null},
    {status:'FAILED'},
  ]);
  assert.equal(stats.unit,'encounter_row');assert.equal(stats.evaluated,2);
  assert.equal(stats.hf_rule_supported_percent,50);
  assert.deepEqual(stats.stages,{'Stage C':1,'Chưa phân giai đoạn':1});
  assert.equal(stats.phenotypes['Chưa phân loại EF'],1);
  assert.equal(batchStatistics([]).hf_rule_supported_percent,null);
});

test('recorded diagnosis labels do not count as rule-based diagnoses',()=>{
  const stats=batchStatistics([{status:'PARTIAL',patient_key:'A',assessment:{hf_status:'DOCUMENTED'}}]);
  assert.equal(stats.hf_rule_supported,0);
  assert.equal(stats.patients.hf_rule_supported,0);
  assert.equal(stats.patients.phenotypes.find(r=>r.group==='Chưa phân loại EF').percent,100);
  assert.ok(!GROUPS.filter(g=>g.step===0).flatMap(g=>g.fields).includes('ext.hf_confirmed'));
});

test('patient proportions deduplicate visits and use latest date independently of row order',()=>{
  const rows=[
    {status:'PARTIAL',patient_key:'A',encounter_date:'2026-01-01',stage:'Stage B',phenotype:'HFpEF'},
    {status:'PARTIAL',patient_key:'B',encounter_date:'2026-02-01',stage:null,phenotype:null},
    {status:'PARTIAL',patient_key:'A',encounter_date:'2026-02-01',stage:'Stage C',phenotype:'HFrEF',assessment:{hf_status:'RULE_SUPPORTED'}},
    {status:'PARTIAL',patient_key:null},
    {status:'FAILED',patient_key:'C'},
  ];
  const patients=batchStatistics(rows).patients;
  assert.deepEqual(patients,batchStatistics([...rows].reverse()).patients);
  assert.equal(patients.total,2);assert.equal(patients.unidentified_rows,1);
  assert.equal(patients.hf_rule_supported_percent,50);
  assert.equal(patients.stages.find(r=>r.group==='Stage C').percent,50);
  assert.equal(patients.stages.find(r=>r.group==='Stage B').count,0);
  assert.equal(patients.phenotypes.find(r=>r.group==='Chưa phân loại EF').percent,50);
  assert.equal(patients.phenotypes.reduce((sum,r)=>sum+r.count,0),2);
});

test('conflicting same-day classifications are kept separate; latest missing EF stays unknown',()=>{
  const patients=batchStatistics([
    {status:'PARTIAL',patient_key:'A',encounter_date:'2026-02-01',phenotype:'HFrEF'},
    {status:'PARTIAL',patient_key:'A',encounter_date:'2026-02-01',phenotype:'HFpEF'},
    {status:'PARTIAL',patient_key:'B',encounter_date:'2026-01-01',phenotype:'HFrEF'},
    {status:'PARTIAL',patient_key:'B',encounter_date:'2026-02-01',phenotype:null},
  ]).patients;
  assert.equal(patients.phenotypes.find(r=>r.group==='Kết quả mâu thuẫn').count,1);
  assert.equal(patients.phenotypes.find(r=>r.group==='Chưa phân loại EF').count,1);
  assert.equal(patients.phenotypes.find(r=>r.group==='HFrEF').count,0);
});

test('nested source facts retain units, timestamps and metadata',()=>{
  const input={facts:{sieu_am_tim_ef:{ef:{value:35,unit:'%',observed_at:'2026-11-22T08:00:00+07:00',status:'STALE'}}}};
  const converted=editableCase(input);
  assert.equal(converted.facts[0].key,'sieu_am_tim_ef.ef');
  assert.equal(converted.facts[0].unit,'%');
  assert.equal(converted.facts[0].status,'STALE');
  assert.equal(converted.facts[0].observed_at,'2026-11-22T08:00:00+07:00');
});

test('duplicate canonical facts are preserved for backend conflict detection',()=>{
  const input={facts:[{key:'echo.ef',value:35},{key:'echo.ef',value:55}]};
  assert.equal(editableCase(input).facts.length,2);
});

test('only an explicit edit resolves aliases; other facts retain provenance',()=>{
  const facts=[{key:'echo.ef',value:35,status:'STALE'},{key:'sieu_am_tim_ef.ef',value:55},{key:'tuoi',value:70,source_ref:'xlsx:C2'}];
  const updated=replaceFact(facts,'echo.ef',{value:40,status:'KNOWN',unit:'%'},{'sieu_am_tim_ef.ef':'echo.ef'});
  assert.equal(updated.length,2);
  assert.equal(updated.find(f=>f.key==='echo.ef').value,40);
  assert.equal(updated.find(f=>f.key==='tuoi').source_ref,'xlsx:C2');
  assert.equal(facts.length,3);
});

test('empty edit removes a fact instead of writing a clinical false',()=>{
  assert.deepEqual(replaceFact([{key:'met_moi',value:true}],'met_moi',null),[]);
});

test('false and NULL remain different',()=>{
  const data=editableCase({facts:{met_moi:false,beo_phi:null}});
  assert.equal(data.facts[0].value,false);
  assert.equal(data.facts[1].value,null);
});

test('timestamps explicitly use Vietnam timezone, preserving washout boundaries',()=>{
  assert.equal(toObservedTime('2026-11-22T08:00'),'2026-11-22T08:00:00+07:00');
  assert.equal(toLocalInput('2026-11-22T01:00:00Z'),'2026-11-22T08:00');
  assert.equal(toObservedTime(''),null);
  assert.equal(toLocalInput('invalid'),'');
});

test('bad input envelopes fail clearly',()=>{
  for(const input of [null,[],{}, {facts:5},{facts:['invalid']},{facts:{},medications:'wrong'}])assert.throws(()=>editableCase(input));
});

test('canonical compound metadata expands without overriding stale parent',()=>{
  const data=editableCase({facts:[{key:'sieu_am_tim_ef',status:'STALE',unit:'%',source_ref:'echo:file',value:{ef:{value:35,status:'KNOWN'}}}]},{'sieu_am_tim_ef.ef':'echo.ef'});
  assert.equal(data.facts[0].key,'sieu_am_tim_ef.ef');
  assert.equal(data.facts[0].status,'STALE');
  assert.equal(data.facts[0].source_ref,'echo:file');
});

test('curated form does not duplicate controls and uses valid step IDs',()=>{
  const keys=GROUPS.flatMap(g=>g.fields);
  assert.equal(keys.length,new Set(keys).size);
  assert.ok(GROUPS.every(g=>[0,1,2,3].includes(g.step)));
  assert.ok(STATUS.UNKNOWN[0].includes('Thiếu'));
  assert.ok(STATUS.CANDIDATE[0].includes('dự thảo'));
});

test('bundled synthetic examples round-trip through editable representation',()=>{
  const cases=JSON.parse(fs.readFileSync(new URL('../hf_rulebase/data/web_examples.json',import.meta.url),'utf8'));
  for(const data of Object.values(cases)){
    assert.equal(data.synthetic,true);
    const parsed=editableCase(data);
    assert.ok(parsed.facts.length>0);
    assert.ok(Array.isArray(parsed.medications));
  }
});
