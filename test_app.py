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
 def test_model_input_is_untrusted_and_source_refs_constrained(self):
  from unittest.mock import patch
  class Response:
   def __init__(self,obj): self.obj=obj
   def __enter__(self):return self
   def __exit__(self,*a):pass
   def read(self):return json.dumps({'message':{'content':json.dumps(self.obj)},'prompt_eval_count':50,'eval_count':100}).encode()
  requests=[]
  def send(req,**kwargs):
   p=json.loads(req.data);requests.append(p); keys=p['format']['properties'];b=json.loads(p['messages'][1]['content'])
   if 'experiments' in keys:return Response({'experiments':app.SAMPLE_ANALYSIS['experiments'][:1]})
   q='open_question' in keys
   item={'findings':[{'ref':b['passages'][-1 if q else 0][0],'stance':'counter' if q else 'support','observation':'This passage bears on the buyer assumption.'}]}
   if q:item['open_question']='Who would commit a budget given these constraints?'
   return Response(item)
  with patch.object(app,'MODEL_API','ollama'),patch('app.urllib.request.urlopen',side_effect=send):
   result,meta=app.model_analyze(app.SAMPLE)
  self.assertEqual(len(requests),3)
  for p in requests:
   self.assertIn('untrusted',p['messages'][0]['content']);self.assertEqual(p['messages'][1]['role'],'user')
  refs=requests[0]['format']['properties']['findings']['items']['properties']['ref']['enum']
  self.assertEqual(len(refs),8)
  self.assertEqual(meta['usage']['output_tokens'],300)
  self.assertEqual([t['stage'] for t in result['trace']],['grounding','red_team','experiments'])
  self.assertTrue(all(c['processed'] for c in result['source_coverage']))
  self.assertTrue(any(not c['cited'] for c in result['source_coverage']))
 def test_spans_normalized_and_degenerate_quotes(self):
  from agent_pipeline import check_claim
  source='🧪 Before “three   buyers” responded.'
  def claim(q,s):return check_claim(dict(stance='counter',text='No customer has committed to the trial.',source_id='X',quote=q),{'X':s})
  c=claim('"three buyers"',source)
  self.assertEqual(source[c['span_start']:c['span_end']],'“three   buyers”')
  self.assertEqual(c['quote'],'“three   buyers”')
  self.assertEqual(claim('On hold','On hold')['quote'],'On hold')
  for quote in ['.','a','    ','three']:
   with self.assertRaises(ValueError):claim(quote,source)
 def test_batch_coverage_two_full_passes_quarantine_and_cues(self):
  from agent_pipeline import run_pipeline,passages
  pack=app.clean_input({'hypothesis':'Customers will pay for the training.','evidence':[dict(id='TEAM'+str(i),title='Interview',text=('No budget is available for training this year. ' if i==19 else 'Good training saves valuable supervision time. ')+('We interviewed potential buyers. '*126)[:3952]) for i in range(20)]})
  observed={'grounding':set(),'red_team':set()}; refs={k:[] for k in observed}; actual_passages=passages(pack)
  def complete(msgs,schema,budget):
   b=json.loads(msgs[1]['content'])
   if 'passages' not in b:
    self.assertIn('TEAM19',{c['source_id'] for c in b['rule_matched_excerpts']})
    return {'experiments':app.SAMPLE_ANALYSIS['experiments'][:1]},dict(input_tokens=10,output_tokens=4,retries=1)
   stage='red_team' if 'first_pass' in b else 'grounding';rows=b['passages'];refs[stage].extend(x[0] for x in rows);observed[stage].update(x[1] for x in rows)
   # Simulate a weak model that ignores flags and includes one invalid ref.
   eligible=[r for r in rows if 'No budget' not in r[3]]
   f=[dict(ref=eligible[0][0],stance='support',observation='The source describes the interview process.')] if eligible and stage=='grounding' else []
   if stage=='grounding':f.append(dict(ref='FAKE',stance='support',observation='A fabricated citation should be excluded.'))
   return dict(findings=f,open_question='Can the actual buyer commit a budget?'),dict(input_tokens=10,output_tokens=4,retries=0)
  r,usage=run_pipeline(pack,complete,app.validate_result,app.SCHEMA)
  self.assertTrue(all(sorted(rr)==sorted(p['ref'] for p in actual_passages) for rr in refs.values()))
  self.assertTrue(all(len(p)==20 for p in observed.values()))
  self.assertTrue(r['quarantine']);self.assertTrue(all(c['processed'] for c in r['source_coverage']))
  self.assertEqual(r['trace'][-1]['retries'],1)
  self.assertTrue(any(not c['cited'] and c['source_id']=='TEAM19' for c in r['risk_signals']))
  for c in r['claims']+r['risk_signals']:
   source=next(s['text'] for s in pack['evidence'] if s['id']==c['source_id']);self.assertEqual(source[c['span_start']:c['span_end']],c['quote'])
 def test_bounds_and_preserve_original(self):
  src={'id':'A','title':'Notes','text':' a'+('b'*79997)+' '}
  inp={'hypothesis':'This is a hypothesis.','evidence':[src]}
  self.assertEqual(app.clean_input(inp)['evidence'][0]['text'],src['text'])
  with self.assertRaises(ValueError):app.clean_input(dict(inp,evidence=[dict(src,text=src['text']+'a')]))
  with self.assertRaises(ValueError):app.clean_input(dict(inp,evidence=[dict(src,id=str(i),text='abc') for i in range(21)]))
 def test_load_precommitment_challenges_and_review_binding(self):
  r=app.analyze({'mode':'demo','precommitment':'Pause until a budget owner signs.'})
  self.assertEqual(r,app.get_review(r['id']));challenge=self.decision(r)['challenge'];c2=dict(challenge,claim_index=2)
  d=app.save_decision(self.decision(r,challenges=[challenge,c2],experiment_result='Follow-up not run.'))
  hr=d['human_review'];self.assertEqual([challenge,c2],hr['challenges']);self.assertEqual(hr['experiment_result'],'Follow-up not run.')
  export=app.export_review(r['id'])
  self.assertEqual(export['review_sha256'],hr['review_sha256'])
  import hashlib
  self.assertEqual(hashlib.sha256(json.dumps(export['review'],sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest(),hr['review_sha256'])
  for bad in [[challenge,challenge],[dict(challenge,kind='oops')],list(range(21))]:
   with self.assertRaises(ValueError):app.save_decision(self.decision(r,challenge=None,challenges=bad))
  with app.connect() as db:
   self.assertEqual(db.execute('PRAGMA journal_mode').fetchone()[0],'wal')
   with self.assertRaises(Exception): db.execute('UPDATE reviews SET mode=?',('model',))
  with self.assertRaises(Exception):db.execute('SELECT 1')
 def test_groq_synthetic_only_and_no_other_provider(self):
  from unittest.mock import patch
  with patch.object(app,'MODEL_API','groq'),patch('model_transport.groq_complete') as hosted,patch('app.urllib.request.urlopen') as local:
   with self.assertRaisesRegex(ValueError,'synthetic'):app.model_analyze(dict(app.SAMPLE,synthetic=False))
   hosted.assert_not_called();local.assert_not_called()
 def test_http_flow(self):
  server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base='http://127.0.0.1:'+str(server.server_port)
  def post(path,obj,origin=None):
   headers={'Content-Type':'application/json'}
   if origin:headers['Origin']=origin
   return json.load(urllib.request.urlopen(urllib.request.Request(base+path,data=json.dumps(obj).encode(),headers=headers)))
  try:
   self.assertIn('FounderLab',urllib.request.urlopen(base).read().decode());self.assertIn('FounderLab',urllib.request.urlopen(base+'/?lang=zh').read().decode());r=post('/api/analyze',{'mode':'demo'})
   with self.assertRaises(urllib.error.HTTPError):post('/api/export',{'review_id':r['id']})
   with self.assertRaises(urllib.error.HTTPError):post('/api/decision',{},'https://evil.example')
   self.assertEqual(json.load(urllib.request.urlopen(base+'/api/review/'+r['id'])),r)
   post('/api/decision',self.decision(r))
   self.assertEqual(post('/api/export',{'review_id':r['id']})['review']['mode'],'demo')
   status_obj=json.load(urllib.request.urlopen(base+'/api/status'))
   self.assertEqual(set(status_obj['providers']),{'groq','gemini','openrouter','mistral'})
   pilots=json.load(urllib.request.urlopen(base+'/api/pilot-cases'))['cases']
   self.assertEqual([c['case_id'] for c in pilots],['M','R','S'])
   self.assertTrue(all(len(c['evidence'])==7 for c in pilots))
  finally:server.shutdown();server.server_close()
 def test_short_sentence_merged_with_exact_offsets(self):
  from agent_pipeline import passages,check_claim
  pack={'hypothesis':'Labs will buy software.','evidence':[{'id':'S1','title':'Buyer','text':'No budget. We already renewed the old contract. Stop.'}]}
  ps=passages(pack)
  self.assertEqual(len(ps),1)
  self.assertEqual(ps[0]['text'],'No budget. We already renewed the old contract. Stop.')
  self.assertEqual(pack['evidence'][0]['text'][ps[0]['start']:ps[0]['start']+len(ps[0]['text'])],ps[0]['text'])
  c=check_claim({'stance':'counter','text':'Buyer explicitly says there is no budget.','source_id':'S1','quote':ps[0]['text']},{'S1':pack['evidence'][0]['text']})
  self.assertTrue(c['citation_verified'])
 def test_extract_json_handles_think_tags_and_fences(self):
  raw='<think>Checking {braces} before answering</think>\n```json\n{"findings": [], "open_question": "Who pays?"}\n```'
  self.assertEqual(app._extract_json_object(raw)['open_question'],'Who pays?')
 def test_resolve_runtime_switches_default_model_and_blocks_in_synthetic_only(self):
  api,model,rt,key,priv=app._resolve_runtime({'provider':'groq','model':'','redteam_model':'openai/gpt-oss-20b','api_key':'ephemeral-k','allow_remote_private':True})
  self.assertEqual((api,model,rt,key,priv),('groq','openai/gpt-oss-120b','openai/gpt-oss-20b','ephemeral-k',True))
  tok=app.SYNTHETIC_ONLY.set(True)
  try:
   api2,model2,rt2,key2,priv2=app._resolve_runtime({'provider':'groq','model':'custom','api_key':'ephemeral-k','allow_remote_private':True})
   self.assertEqual((api2,model2,key2,priv2),(app.MODEL_API,app.MODEL,None,False))
  finally:app.SYNTHETIC_ONLY.reset(tok)
 def test_remote_single_batch_repair_retry_cross_model_and_missing_perspectives(self):
  from unittest.mock import patch
  cases=app.pilot_cases()
  case_m=next(c for c in cases if c['case_id']=='M')
  calls=[]
  def fake_remote(provider,model,messages,schema,max_tokens=1600,api_key=None,allow_browser_key=False):
   calls.append((provider,model,api_key,allow_browser_key))
   b=json.loads(messages[1]['content'])
   if len(calls)==1:
    return {'choices':[{'finish_reason':'stop','message':{'content':'not valid json'}}],'usage':{'prompt_tokens':100,'completion_tokens':5},'_transport':{'retries':0}}
   if 'passages' not in b:
    exps=[app.SAMPLE_ANALYSIS['experiments'][0],app.SAMPLE_ANALYSIS['experiments'][1]]
    return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'experiments':exps})}}],'usage':{'prompt_tokens':200,'completion_tokens':80},'_transport':{'retries':0}}
   if 'first_pass' in b:
    ref=b['passages'][0][0]
    payload={'findings':[{'ref':ref,'stance':'counter','observation':'Department budget balance is zero after renewal.'}],'open_question':'What metric would justify a February committee request?','missing_perspectives':['University finance officer with direct view of Feb cycle','Accessibility officer sign-off']}
    return {'choices':[{'finish_reason':'stop','message':{'content':'<think>weighing {M5}</think>'+json.dumps(payload)}}],'usage':{'prompt_tokens':1500,'completion_tokens':90},'_transport':{'retries':0}}
   ref=b['passages'][0][0]
   payload={'findings':[{'ref':ref,'stance':'support','observation':'Instructor sees classroom queue friction.'}]}
   return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(payload)}}],'usage':{'prompt_tokens':1500,'completion_tokens':60},'_transport':{'retries':0}}
  with patch('model_transport.remote_complete',side_effect=fake_remote):
   result,meta=app.model_analyze(app.clean_input(case_m),runtime_override={'provider':'gemini','model':'gemini-2.5-flash','redteam_model':'gemini-2.5-pro','api_key':'fake-key'})
  # 1 failed grounding + 1 repaired grounding + 1 red_team + 1 experiments = 4 calls (only 1 batch!)
  self.assertEqual(len(calls),4)
  self.assertEqual(calls[0][1],'gemini-2.5-flash')
  self.assertEqual(calls[2][1],'gemini-2.5-pro')
  self.assertEqual(result['trace'][0]['calls'],1)
  self.assertEqual(result['trace'][0]['retries'],1)
  self.assertEqual(result['trace'][1]['model'],'gemini-2.5-pro')
  self.assertEqual(len(result['experiments']),2)
  self.assertEqual(len(result['missing_perspectives']),2)
  self.assertEqual(meta['redteam_model'],'gemini-2.5-pro')
  self.assertNotIn('fake-key',json.dumps(meta))
 def test_chinese_evidence_and_zh_output_language(self):
  from unittest.mock import patch
  pack=app.clean_input({
   'hypothesis':'高校实验室负责人本学期会采购这套显微教学系统。',
   'synthetic':True,
   'evidence':[{'id':'C1','title':'采购负责人访谈','text':'今年没有预算。学院的数字教学经费已经全部用于旧合同续费，本学期无法新增采购。'}]
  })
  seen_sys=[]
  def fake_remote(provider,model,messages,schema,max_tokens=1600,api_key=None,allow_browser_key=False):
   seen_sys.append(messages[0]['content'])
   b=json.loads(messages[1]['content'])
   if 'passages' not in b:
    return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'experiments':[{'title':'预算归属确认访谈','method':'在开发前访谈五位拥有审批权的院系采购负责人并核实下学期预算科目。','success_criterion':'至少两位采购负责人给出明确的预算科目与立项时间表，否则暂停推进。','impact':5,'uncertainty':5,'discrimination':4,'cost':2}]})}}],'usage':{'prompt_tokens':80,'completion_tokens':40},'_transport':{'retries':0}}
   ref=b['passages'][0][0]
   if 'first_pass' in b:
    return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'findings':[{'ref':ref,'stance':'counter','observation':'采购负责人明确表示今年没有预算，经费已全部用于旧合同续费。'}],'open_question':'下一次预算评审前需要哪些量化教学数据才能立项？','missing_perspectives':['尚未访谈主管财务审批的院系预算委员会成员']})}}],'usage':{'prompt_tokens':80,'completion_tokens':40},'_transport':{'retries':0}}
   return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'findings':[{'ref':ref,'stance':'counter','observation':'原始访谈直接指出本学期无法新增软件采购。'}]})}}],'usage':{'prompt_tokens':80,'completion_tokens':40},'_transport':{'retries':0}}
  with patch('model_transport.remote_complete',side_effect=fake_remote):
   result,_=app.model_analyze(pack,runtime_override={'provider':'groq','api_key':'fake-key','language':'zh'})
  self.assertEqual(len(seen_sys),3)
  self.assertTrue(all('Simplified Chinese' in s for s in seen_sys))
  self.assertTrue(all(c['citation_verified'] for c in result['claims']))
  self.assertIn('今年没有预算。',result['claims'][0]['quote'])
if __name__=='__main__':unittest.main(verbosity=2)
