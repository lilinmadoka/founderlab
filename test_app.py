import copy,json,tempfile,unittest,threading,urllib.request,urllib.error
from pathlib import Path
import app

class FounderLabTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();app.DB=Path(self.tmp.name)/'test.db'
 def tearDown(self):self.tmp.cleanup()
 def decision(self,r,**changes):
  out={'review_id':r['id'],'choice':'revise','reason':'S3 shows no budget. The behavior of the actual purchaser still needs validation.',
       'revised_hypothesis':'A university budget owner will approve a test before the upcoming review.',
       'evidence_source_ids':['S1','S3'],'challenge':{'kind':'claim','claim_index':0,'source_id':'S3','correction':'Student interest does not clear the explicit procurement constraint.'},
       'experiment_selection':0,'stop_condition':'Pause if no budget owner can describe a funded next step.'}
  out.update(changes);return out
 def test_demo_is_explicit_and_citations_match(self):
  r=app.analyze({'mode':'demo'});self.assertEqual(r['mode'],'demo');self.assertIsNone(r['runtime']['model']);self.assertTrue(r['input']['synthetic'])
  self.assertTrue(all(c['citation_verified'] for c in r['output']['claims']))
 def test_uncited_sources_visible_not_invented(self):
  x=copy.deepcopy(app.SAMPLE_ANALYSIS);x['claims']=x['claims'][:1]
  r=app.validate_result(x,app.SAMPLE)
  self.assertEqual(len(r['source_coverage']),3)
  self.assertEqual(r['source_coverage'][1]['status'],'not cited in this review')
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
  r=app.analyze({'mode':'demo'});d=self.decision(r,choice='pause',experiment_selection='none')
  a=app.save_decision(d);b=app.save_decision(d);self.assertEqual(b['previous_hash'],a['record_hash']);self.assertEqual(len(app.export_review(r['id'])['decisions']),2)
  with app.connect() as db:
   with self.assertRaises(Exception):db.execute('DELETE FROM decisions')
 def test_export_preserves_original_and_human_corrections(self):
  r=app.analyze({'mode':'demo'})
  d=app.save_decision(self.decision(r));e=app.export_review(r['id'])
  self.assertEqual(e['review']['output']['result']['claims'][0],r['output']['claims'][0])
  self.assertEqual(e['decisions'][0]['human_review'],d['human_review'])
  self.assertEqual(d['human_review']['challenge']['source_id'],'S3')
  self.assertEqual(d['human_review']['experiment']['proposal'],r['output']['experiments'][0])
 def test_rejects_invalid_evidence_or_experiment(self):
  r=app.analyze({'mode':'demo'})
  for bad in ({'evidence_source_ids':[]},{'evidence_source_ids':['S1','BAD']},{'evidence_source_ids':['S3','S3']},
              {'experiment_selection':99},{'experiment_selection':'none'},{'stop_condition':'no'}, {'experiment_selection':'custom','custom_experiment':'x'},
              {'challenge':{'kind':'claim','claim_index':12,'source_id':'S3','correction':'That wording does not follow from the source.'}},
              {'challenge':{'kind':'omission','claim_index':None,'source_id':'S3','correction':'This source is actually cited in the synthetic review.'}}):
   with self.subTest(bad=bad):
    with self.assertRaises(ValueError):app.save_decision(self.decision(r,**bad))
 def test_uncited_source_is_recorded_as_omission(self):
  from unittest.mock import patch
  sparse=copy.deepcopy(app.SAMPLE_ANALYSIS);sparse['claims']=sparse['claims'][:1]
  with patch('app.model_analyze',return_value=(app.validate_result(sparse,app.SAMPLE),{})):r=app.analyze(app.SAMPLE)
  d=app.save_decision(self.decision(r,challenge={'kind':'omission','claim_index':None,'source_id':'S3','correction':'The procurement note explicitly states there is no budget this year.'}))
  self.assertEqual(d['human_review']['challenge']['kind'],'omission')
 def test_legacy_export_keeps_version(self):
  r=app.analyze({'mode':'demo'})
  with app.connect() as db:db.execute('INSERT INTO decisions(review_id,created,choice,reason,revised_hypothesis,previous_hash,record_hash) VALUES (?,?,?,?,?,?,?)',(r['id'],'old','pause','legacy reason','','','old-hash'))
  self.assertIsNone(app.export_review(r['id'])['decisions'][0]['human_review'])
  self.assertEqual(app.save_decision(self.decision(r))['previous_hash'],'old-hash')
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
   post('/api/decision',self.decision(r))
   self.assertEqual(post('/api/export',{'review_id':r['id']})['review']['mode'],'demo')
  finally:server.shutdown();server.server_close()
if __name__=='__main__':unittest.main(verbosity=2)
