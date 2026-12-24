import fs from 'node:fs/promises';
import assert from 'node:assert/strict';

const tabs=await (await fetch('http://127.0.0.1:9335/json/list')).json();
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);
await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true});});
let nextId=0;const pending=new Map();const errors=[];
ws.addEventListener('message',({data})=>{
  const message=JSON.parse(data);
  if(message.id){const job=pending.get(message.id);pending.delete(message.id);message.error?job.reject(new Error(JSON.stringify(message.error))):job.resolve(message.result);}
  if(message.method==='Runtime.exceptionThrown')errors.push(message.params.exceptionDetails.text);
});
function command(method,params={}){return new Promise((resolve,reject)=>{const id=++nextId;const timeout=setTimeout(()=>{pending.delete(id);reject(new Error(`CDP timeout: ${method}`));},10000);pending.set(id,{resolve:value=>{clearTimeout(timeout);resolve(value);},reject:error=>{clearTimeout(timeout);reject(error);}});ws.send(JSON.stringify({id,method,params}));});}
async function evaluate(expression){const r=await command('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw new Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
async function until(expression){for(let i=0;i<200;i++){if(await evaluate(expression))return;await new Promise(resolve=>setTimeout(resolve,150));}throw new Error(`Timed out: ${expression}`);}
async function screenshot(name){const r=await command('Page.captureScreenshot',{format:'png'});await fs.writeFile(`work/qa/${name}.png`,Buffer.from(r.data,'base64'));}

try{
  await command('Runtime.enable');await command('Page.enable');
  await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1050,deviceScaleFactor:1,mobile:false});
  await command('Page.navigate',{url:'http://127.0.0.1:8011'});
  await until("document.querySelector('#field-echo-ef')&&!document.querySelector('#evaluate-button').disabled");
  assert.equal(await evaluate("document.querySelectorAll('[data-step]').length===4&&document.querySelector('#step-tab-1').disabled&&document.querySelector('#step-tab-2').disabled&&document.querySelector('#step-tab-3').disabled"),true);
  await evaluate(`window.__workflowChecks=[];const originalFetch=window.fetch;window.fetch=async(...args)=>{const response=await originalFetch(...args);if(args[0]==='/api/evaluate'){const data=await response.clone().json();window.__workflowChecks.push(data.workflow);}return response;};document.querySelector('#case-json').value=JSON.stringify({facts:{'kho_tho_khi_gang_suc':true},medications:[{scope:'CURRENT',mapping_status:'VERIFIED',ingredients:['enalapril']},{scope:'PLANNED',mapping_status:'VERIFIED',ingredients:['sacubitril/valsartan']}]});document.querySelector('#apply-json').click();document.querySelector('#evaluate-button').click();`);
  await until("!document.querySelector('#results-panel').hidden&&!document.querySelector('#next-step').hidden&&!document.querySelector('#next-step').disabled");
  assert.equal(await evaluate("document.querySelector('#model-result-1')!==null&&document.querySelector('#model-result-4')===null"),true);
  assert.equal(await evaluate("document.querySelector('#alerts-container').textContent.includes('ACE-I/ARNI')"),false);
  await evaluate("document.querySelector('#next-step').click()");
  await until("!document.querySelector('#step-1').hidden&&!document.querySelector('#evaluate-button').disabled");
  assert.ok((await evaluate("document.querySelector('#test-suggestions').textContent")).includes('ECG'));
  await evaluate("document.querySelector('.case-panel').scrollIntoView({behavior:'instant',block:'start'})");
  await screenshot('sequential-tests-step');
  assert.equal(await evaluate("document.querySelector('#model-result-2')!==null&&document.querySelector('#model-result-4')===null"),true);
  await evaluate("const structure=document.querySelector('#field-ext-structural_abnormality');structure.value='true';structure.dispatchEvent(new Event('change',{bubbles:true}));const ef=document.querySelector('#field-echo-ef');ef.value='35';ef.dispatchEvent(new Event('input',{bubbles:true}));");
  assert.equal(await evaluate("document.querySelector('#step-tab-2').disabled&&document.querySelector('#download-result').disabled"),true);
  await evaluate("document.querySelector('#evaluate-button').click()");
  await until("document.querySelector('#result-highlights').textContent.includes('HFrEF')&&!document.querySelector('#next-step').hidden&&!document.querySelector('#next-step').disabled");
  assert.ok((await evaluate("document.querySelector('#result-highlights').textContent")).includes('Stage C'));
  assert.equal(await evaluate("document.querySelector('#step-0 #field-ext-hf_confirmed')!==null"),false);
  await screenshot('known-hf-desktop');
  await command('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await evaluate("document.querySelector('#result-highlights').scrollIntoView()");
  assert.equal(await evaluate('document.documentElement.scrollWidth>window.innerWidth'),false);
  await screenshot('known-hf-mobile');
  await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1050,deviceScaleFactor:1,mobile:false});
  await evaluate("document.querySelector('#next-step').click()");
  await until("!document.querySelector('#step-2').hidden");
  assert.equal(await evaluate("document.querySelector('#results-panel').hidden"),true);
  await evaluate("document.querySelector('#evaluate-button').click()");
  await until("!document.querySelector('#evaluate-button').disabled&&document.querySelector('#model-result-3')!==null");
  assert.equal(await evaluate("document.querySelector('#model-result-4')===null&&document.querySelector('#step-tab-3').disabled===false"),true);
  assert.equal(await evaluate("document.querySelector('#alerts-container').textContent.includes('ACE-I/ARNI')"),false);
  await evaluate("document.querySelector('.case-panel').scrollIntoView({behavior:'instant',block:'start'})");
  await screenshot('four-step-treatment');
  await evaluate("document.querySelector('#next-step').click()");
  await until("!document.querySelector('#step-3').hidden");
  assert.equal(await evaluate("document.querySelector('#results-panel').hidden"),true);
  await evaluate("document.querySelector('#evaluate-button').click()");
  await until("!document.querySelector('#evaluate-button').disabled&&document.querySelector('#model-result-4')!==null");
  assert.ok((await evaluate("document.querySelector('#alerts-container').textContent")).includes('ACE-I/ARNI'));
  assert.equal(await evaluate("document.querySelector('#model-tabs')===null"),true);
  assert.deepEqual(await evaluate('window.__workflowChecks.map(w=>w.current_step)'),[1,2,2,3,4]);
  assert.deepEqual(await evaluate('window.__workflowChecks.map(w=>w.evaluated_model_ids)'),[[1],[1,2],[1,2],[1,2,3],[1,2,3,4]]);
  await evaluate("document.querySelector('#results-panel').scrollIntoView({behavior:'instant',block:'start'})");
  await screenshot('sequential-medication-check');
  await evaluate("document.querySelector('#step-tab-0').click();const symptom=document.querySelector('#field-kho_tho_khi_gang_suc');symptom.value='false';symptom.dispatchEvent(new Event('change',{bubbles:true}));");
  assert.equal(await evaluate("document.querySelector('#step-tab-1').disabled&&document.querySelector('#step-tab-2').disabled&&document.querySelector('#step-tab-3').disabled&&document.querySelector('#download-result').disabled"),true);
  await evaluate("location.hash='import'");
  const {root}=await command('DOM.getDocument');
  const {nodeId}=await command('DOM.querySelector',{nodeId:root.nodeId,selector:'#excel-file'});
  await command('DOM.setFileInputFiles',{nodeId,files:['D:\\Heart_Failure_Rule_Base_Model\\Suy tim (1).xlsx']});
  await evaluate("document.querySelector('#import-button').click()");
  await until("!document.querySelector('#import-preview').hidden");
  assert.ok((await evaluate("document.querySelector('#import-summary').textContent")).includes('1254'));
  await evaluate("document.querySelector('#batch-button').click()");
  await until("!document.querySelector('#batch-button').disabled&&!document.querySelector('#batch-statistics').hidden");
  const status=await evaluate("document.querySelector('#batch-status').textContent");
  assert.ok(status.includes('1254/1254'));assert.ok(status.includes('1025'));
  const stats=await evaluate("document.querySelector('#batch-statistics').textContent");
  assert.ok(stats.includes('0 hồ sơ khớp'));assert.ok(stats.includes('100%'));
  assert.equal(stats.includes('null'),false);
  await evaluate("document.querySelector('#batch-statistics').scrollIntoView()");
  await screenshot('hospital-group-statistics');
  await evaluate("location.hash='rules';document.querySelector('#rule-catalog details').open=true");
  const firstRule=await evaluate("document.querySelector('#rule-catalog .rule-content').textContent");
  assert.ok(firstRule.includes('NẾU'));assert.ok(firstRule.includes('THÌ'));
  assert.ok(firstRule.includes('Không có triệu chứng suy tim'));
  assert.equal(await evaluate("document.querySelectorAll('#rule-catalog pre').length"),0);
  assert.equal(await evaluate("/derived\\.|ext\\.|\\\"fact\\\"/.test(document.querySelector('#rule-catalog').textContent)"),false);
  await evaluate("document.querySelector('#rule-catalog details').scrollIntoView()");
  await screenshot('vietnamese-rule-catalogue');
  assert.equal(await evaluate("document.querySelector('#global-error').hidden"),true);
  assert.deepEqual(errors,[]);
  await command('Emulation.setDeviceMetricsOverride',{width:320,height:844,deviceScaleFactor:1,mobile:true});
  await evaluate("location.hash='case';window.scrollTo({top:0,behavior:'instant'})");
  await until("!document.querySelector('#page-case').hidden");
  assert.equal(await evaluate('document.documentElement.scrollWidth>window.innerWidth'),false);
  await screenshot('four-step-mobile');
  console.log(JSON.stringify({passed:true,status,browserErrors:errors,desktopAndMobileChecked:true}));
}finally{ws.close();}
