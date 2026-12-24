import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {editableCase} from '../hf_rulebase/web_static/fields.js';

const base='http://127.0.0.1:8000';
const session=await (await fetch(base+'/api/session')).json();
async function api(path,body){const response=await fetch(base+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-HF-Token':session.token},body:body===undefined?undefined:JSON.stringify(body)});const data=await response.json();assert.equal(response.status,200,JSON.stringify(data));return data;}
const metadata=await api('/api/metadata');
const synthetic=await api('/api/examples/hfref');
const converted=editableCase(synthetic,metadata.aliases);
const original=await api('/api/evaluate',synthetic);
const roundtrip=await api('/api/evaluate',converted);
assert.deepEqual(roundtrip.model_results,original.model_results);
assert.equal(roundtrip.model_results[0].outputs.kieu_hinh_ef.value,'HFrEF');
assert.equal(roundtrip.model_results[0].outputs.xac_suat_suy_tim.value,'Stage C');
assert.equal(roundtrip.rule_evaluations.find(r=>r.rule_id==='3.1').result,'TRUE');
const medications=await api('/api/examples/acei_arni');
const medResult=await api('/api/evaluate',editableCase(medications,metadata.aliases));
assert.equal(medResult.rule_evaluations.find(r=>r.rule_id==='4.1').result,'TRUE');
const content=await fs.readFile('D:/Downloads/Suy tim_9.11.xlsx');
const preview=await api('/api/import',{filename:'source.xlsx',content_base64:content.toString('base64')});
assert.equal(preview.rows.length,216);
const batch=await api('/api/batch',{cases:preview.rows.filter(r=>r.case).map(r=>({row:r.row,case:r.case}))});
assert.equal(batch.summary.evaluated,216);
assert.equal(batch.summary.failed,0);
assert.equal((await fetch(base+'/')).status,200);
console.log(JSON.stringify({page:'HTTP 200',synthetic_roundtrip:'Stage C / HFrEF, unchanged decisions',medication_check:'4.1 TRUE',excel_rows:216,batch:batch.summary,patient_details_logged:false}));
