import base64
from http.client import HTTPConnection
from html.parser import HTMLParser
from importlib.resources import files
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest

from hf_rulebase.normalize import BOOLS
from hf_rulebase.web import MAX_BODY, WorkspaceServer, import_preview
from tests.test_excel_cli import workbook


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=[]
        self.controls=[]

    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if 'id' in attrs:self.ids.append(attrs['id'])
        if tag in ('input','textarea','select'):self.controls.append(attrs)


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=WorkspaceServer(('127.0.0.1',0))
        cls.thread=Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def request(self,path,body=None,headers=None,method=None):
        connection=HTTPConnection('127.0.0.1',self.server.server_address[1],timeout=10)
        combined={'X-HF-Token':self.server.token,'Content-Type':'application/json'}
        combined.update(headers or {})
        payload=json.dumps(body).encode() if body is not None else None
        connection.request(method or ('POST' if body is not None else 'GET'),path,payload,combined)
        response=connection.getresponse()
        data=response.read()
        result=(response.status,dict(response.getheaders()),data)
        connection.close()
        return result

    def test_static_workspace(self):
        code,headers,body=self.request('/')
        self.assertEqual(code,200)
        self.assertIn('HF Workspace',body.decode())
        self.assertIn("frame-ancestors 'none'",headers['Content-Security-Policy'])
        self.assertEqual(headers['Cache-Control'],'no-store')
        self.assertEqual(headers['X-Content-Type-Options'],'nosniff')
        parser=PageParser();parser.feed(body.decode())
        self.assertEqual(len(parser.ids),len(set(parser.ids)))
        self.assertIn('results-panel',parser.ids)
        self.assertIn('page-import',parser.ids)

    def test_no_directory_or_source_exposure(self):
        for path in ('/results/excel_results.json','/../README.md','/docs/','/api/examples/../../results/excel_results.json'):
            with self.subTest(path=path):self.assertEqual(self.request(path)[0],404)

    def test_scripts_and_styles_served(self):
        for path in ('/app.js','/fields.js','/styles.css'):
            with self.subTest(path=path):
                code,headers,body=self.request(path)
                self.assertEqual(code,200)
                self.assertGreater(len(body),100)
                self.assertIn('text/',headers['Content-Type'])

    def test_metadata_and_rules(self):
        code,_,body=self.request('/api/metadata')
        metadata=json.loads(body)
        self.assertEqual(code,200)
        self.assertEqual(len(metadata['fields']),206)
        self.assertEqual(set(metadata['booleans']),BOOLS)
        self.assertIn('sacubitril/valsartan',metadata['ingredients'])
        self.assertIn('ramipril',metadata['ingredients'])
        self.assertIn('BETA_BLOCKER',metadata['drug_classes'])
        rules=json.loads(self.request('/api/rules')[2])['rules']
        self.assertEqual(len(rules),23)
        self.assertEqual([r['id'] for r in rules if r['disabled_reason']],['3.6'])

    def test_examples_evaluate_via_http(self):
        for name in ('hfref','acei_arni','htn_demo','dementia_demo'):
            case=json.loads(self.request('/api/examples/'+name)[2])
            self.assertTrue(case['synthetic'])
            code,_,body=self.request('/api/evaluate',case)
            self.assertEqual(code,200)
            result=json.loads(body)
            self.assertEqual(len(result['model_results']),4)
            self.assertTrue(result['research_only'])
        self.assertEqual(len(json.loads(self.request('/api/rules?disease=htn')[2])['rules']),26)
        self.assertEqual(len(json.loads(self.request('/api/rules?disease=dementia')[2])['rules']),57)
        self.assertEqual(len(json.loads(self.request('/api/rules?disease=all')[2])['rules']),106)

    def test_evaluate_api_obeys_workflow_step(self):
        for step, models in ((1,[1]),(2,[1,2]),(3,[1,2,3]),(4,[1,2,3,4])):
            code,_,body=self.request('/api/evaluate',{'workflow_step':step,'facts':{'kho_tho_khi_gang_suc':True}})
            self.assertEqual(code,200)
            r=json.loads(body)
            self.assertEqual(r['workflow']['evaluated_model_ids'],models)
            self.assertTrue(all(item['model_id'] in models for item in r['recommendations']))

    def test_cross_origin_rejected(self):
        code,_,_=self.request('/api/evaluate',{'facts':{}},{'Origin':'https://untrusted.example'})
        self.assertEqual(code,403)

    def test_missing_token_rejected(self):
        self.assertEqual(self.request('/api/evaluate',{'facts':{}},{'X-HF-Token':''})[0],403)
        self.assertEqual(self.request('/api/evaluate',{'facts':{}},{'X-HF-Token':'\u00e9'})[0],403)

    def test_host_rebinding_rejected(self):
        self.assertEqual(self.request('/api/session',headers={'Host':'untrusted.example'})[0],403)

    def test_reverse_proxy_allowed_origin(self):
        proxied = WorkspaceServer(('127.0.0.1', 0), allowed_origins=('http://202.191.56.11',))
        thread = Thread(target=proxied.serve_forever, daemon=True)
        thread.start()
        try:
            conn = HTTPConnection('127.0.0.1', proxied.server_address[1], timeout=10)
            conn.request('POST', '/api/evaluate', json.dumps({'facts': {}}).encode(),
                         {'Host': '202.191.56.11', 'Origin': 'http://202.191.56.11',
                          'X-HF-Token': proxied.token, 'Content-Type': 'application/json'})
            self.assertEqual(conn.getresponse().status, 200)
            conn.close()
            conn = HTTPConnection('127.0.0.1', proxied.server_address[1], timeout=10)
            conn.request('POST', '/api/evaluate', json.dumps({'facts': {}}).encode(),
                         {'Host': '202.191.56.11', 'Origin': 'https://evil.example',
                          'X-HF-Token': proxied.token, 'Content-Type': 'application/json'})
            self.assertEqual(conn.getresponse().status, 403)
            conn.close()
        finally:
            proxied.shutdown()
            proxied.server_close()
            thread.join(timeout=3)

    def test_session_token_for_same_origin(self):
        self.assertEqual(json.loads(self.request('/api/session')[2])['token'],self.server.token)

    def test_bad_payloads(self):
        self.assertEqual(self.request('/api/evaluate',[])[0],422)
        self.assertEqual(self.request('/api/evaluate',{'facts':{ 'derived.stage':'C'}})[0],422)
        self.assertEqual(self.request('/api/evaluate',{'facts':{}},{'Content-Type':'text/plain'})[0],415)
        self.assertEqual(self.request('/api/evaluate',{'facts':{}},{'Content-Length':str(MAX_BODY+1)})[0],413)
        self.assertEqual(self.request('/api/nonexistent',{})[0],404)

    def test_import_preview_and_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'sample.xlsx'
            workbook(path,rows=[{'Tuoi':70,'NgayKham':46300},{'Tuoi':71,'NgayKham':'bad'}])
            payload={'filename':'source.xlsx','content_base64':base64.b64encode(path.read_bytes()).decode()}
            code,_,body=self.request('/api/import',payload)
            self.assertEqual(code,200)
            preview=json.loads(body)
            self.assertEqual(preview['summary']['total'],2)
            self.assertEqual(preview['summary']['valid'],1)
            self.assertIsNone(preview['rows'][1]['case'])
            self.assertNotIn('bp.systolic',preview['rows'][0]['case']['facts'])
            record=preview['rows'][0]
            code,_,body=self.request('/api/batch',{'cases':[{'row':record['row'],'case':record['case']},{'row':3,'case':{}}]})
            self.assertEqual(code,200)
            self.assertEqual(json.loads(body)['summary'],{'total':2,'evaluated':1,'failed':1})

    def test_import_supports_hospital_file_larger_than_batch_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'hospital.xlsx'
            workbook(path, rows=[{'NgayKham':46300, 'ICDChinh':'I50'}]*501)
            preview = import_preview({'filename':'hospital.xlsx','content_base64':base64.b64encode(path.read_bytes()).decode()})
            self.assertEqual(preview['summary']['valid'],501)
            record = preview['rows'][0]
            code,_,body = self.request('/api/batch', {'cases':[{'row':record['row'],'case':record['case'],'patient_key':'000123','encounter_date':'2026-01-01'}]})
            self.assertEqual(code,200)
            self.assertEqual(json.loads(body)['rows'][0]['assessment']['hf_status'],'INSUFFICIENT_DATA')
            self.assertEqual(json.loads(body)['rows'][0]['patient_key'],'000123')
            self.assertEqual(json.loads(body)['rows'][0]['encounter_date'],'2026-01-01')

    def test_invalid_import_and_batch(self):
        self.assertEqual(self.request('/api/import',{'filename':'test.exe','content_base64':''})[0],422)
        self.assertEqual(self.request('/api/import',{'filename':'test.xlsx','content_base64':'bad!'})[0],422)
        self.assertEqual(self.request('/api/batch',{'cases':[]})[0],422)
        self.assertEqual(self.request('/api/batch',{'cases':[{}]*501})[0],422)

    def test_full_boolean_form_coverage(self):
        # Each boolean consumed by the engine must have a visible field definition.
        source=files('hf_rulebase').joinpath('web_static/fields.js').read_text(encoding='utf-8')
        groups=source.split('export const LABELS')[0]
        self.assertTrue(all(repr(key) in groups for key in BOOLS))

    def test_import_filename_cannot_write_outside_temp(self):
        with self.assertRaises(ValueError):
            import_preview({'filename':'../../source.xlsx','content_base64':base64.b64encode(b'not-zip').decode()})
