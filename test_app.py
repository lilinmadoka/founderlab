import copy,json,tempfile,unittest,threading,urllib.request,urllib.error
from pathlib import Path
import app

class FounderLabTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();app.DB=Path(self.tmp.name)/'test.db'
 def tearDown(self):self.tmp.cleanup()
 def test_demo_is_explicit_and_citations_match(self):
  r=app.analyze({'mode':'demo'});self.assertEqual(r['mode'],'demo');self.assertIsNone(r['runtime']['model']);self.assertTrue(r['input']['synthetic'])
  self.assertTrue(all(c['citation_verified'] for c in r['output']['claims']))
 def test_uncited_sources_visible_not_invented(self):
  x=copy.deepcopy(app.SAMPLE_ANALYSIS);x['claims']=x['claims'][:1]
  r=app.validate_result(x,app.SAMPLE)
  self.assertEqual(len(r['source_coverage']),3)
  self.assertEqual(r['source_coverage'][1]['status'],'not assessed by model')
  self.assertEqual(len(r['claims']),1)
 def test_bad_quote_rejected(self):
  x=copy.deepcopy(app.SAMPLE_ANALYSIS);x['claims'][0]['quote']='invented evidence'
  with self.assertRaisesRegex(ValueError,'Citation validation'):app.validate_result(x,app.SAMPLE)
 def test_bad_source_rejected(self):
  x=copy.deepcopy(app.SAMPLE_ANALYSIS);x['claims'][0]['source_id']='MISSING'
  with self.assertRaises(ValueError):app.validate_result(x,app.SAMPLE)
 def test_duplicate_source_rejected(self):
  x=copy.deepcopy(app.SAMPLE);x['evidence'].append(x['evidence'][0])
  with self.assertRaises(ValueError):app.clean_input(x)
 def test_export_requires_human(self):
  r=app.analyze({'mode':'demo'})
  with self.assertRaisesRegex(ValueError,'locked'):app.export_review(r['id'])
 def test_human_reason_and_revision_required(self):
  r=app.analyze({'mode':'demo'})
  for d in [{'review_id':r['id'],'choice':'continue','reason':'yes'},{'review_id':r['id'],'choice':'revise','reason':'The budget evidence contradicts the buyer assumption.'}]:
   with self.assertRaises(ValueError):app.save_decision(d)
 def test_append_only_and_export(self):
  r=app.analyze({'mode':'demo'});d={'review_id':r['id'],'choice':'pause','reason':'S3 shows no budget, so I will first interview authorized buyers.'}
  a=app.save_decision(d);b=app.save_decision(d);self.assertEqual(b['previous_hash'],a['record_hash']);self.assertEqual(len(app.export_review(r['id'])['decisions']),2)
  with app.connect() as db:
   with self.assertRaises(Exception):db.execute('DELETE FROM decisions')
 def test_priority_deterministic(self):
  r=app.validate_result(app.SAMPLE_ANALYSIS,app.SAMPLE);self.assertEqual(r['experiments'][0]['priority'],50)
 def test_bad_score_rejected(self):
  x=copy.deepcopy(app.SAMPLE_ANALYSIS);x['experiments'][0]['cost']=0
  with self.assertRaises(ValueError):app.validate_result(x,app.SAMPLE)
 def test_html_is_not_inserted_as_markup(self):
  html=(app.ROOT/'index.html').read_text();self.assertNotIn('innerHTML',html);self.assertIn('textContent',html)
 def test_model_failure_does_not_save_demo(self):
  from unittest.mock import patch
  with patch('app.urllib.request.urlopen',side_effect=OSError('offline')):
   with self.assertRaisesRegex(ValueError,'no demo'):app.analyze(app.SAMPLE)
  with app.connect() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM reviews').fetchone()[0],0)
 def test_model_input_is_untrusted_and_source_ids_constrained(self):
  from unittest.mock import patch
  class Response:
   def __enter__(self):return self
   def __exit__(self,*a):pass
   def read(self):return json.dumps({'message':{'content':json.dumps(app.SAMPLE_ANALYSIS)},'prompt_eval_count':50,'eval_count':100}).encode()
  old=app.MODEL_API;app.MODEL_API='ollama'
  try:
   with patch('app.urllib.request.urlopen',return_value=Response()) as call:
    result,meta=app.model_analyze(app.SAMPLE)
    payload=json.loads(call.call_args.args[0].data)
    self.assertEqual(payload['format']['properties']['claims']['items']['properties']['source_id']['enum'],['S1','S2','S3'])
    self.assertEqual(payload['messages'][1]['role'],'user')
    self.assertIn('untrusted',payload['messages'][0]['content'])
    self.assertEqual(meta['usage']['output_tokens'],100)
  finally:app.MODEL_API=old
 def test_http_flow(self):
  server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base='http://127.0.0.1:'+str(server.server_port)
  def post(path,obj,origin=None):
   headers={'Content-Type':'application/json'}
   if origin:headers['Origin']=origin
   return json.load(urllib.request.urlopen(urllib.request.Request(base+path,data=json.dumps(obj).encode(),headers=headers)))
  try:
   self.assertIn('FounderLab',urllib.request.urlopen(base).read().decode());r=post('/api/analyze',{'mode':'demo'})
   with self.assertRaises(urllib.error.HTTPError):post('/api/export',{'review_id':r['id']})
   with self.assertRaises(urllib.error.HTTPError):post('/api/decision',{},'https://evil.example')
   post('/api/decision',{'review_id':r['id'],'choice':'continue','reason':'Continue only with a buyer interview, because S3 leaves payment uncertain.'})
   self.assertEqual(post('/api/export',{'review_id':r['id']})['review']['mode'],'demo')
  finally:server.shutdown();server.server_close()
if __name__=='__main__':unittest.main(verbosity=2)
