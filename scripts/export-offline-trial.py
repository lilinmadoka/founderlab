"""Export a self-contained, synthetic-only preview using the same app UI."""
import argparse, json, re, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from app import SAMPLE, demo_result
parser=argparse.ArgumentParser()
parser.add_argument('output',type=Path)
args=parser.parse_args()
html=re.sub(r'<title>[^<]+</title>','<title>FounderLab · Offline synthetic trial</title>',(root/'index.html').read_text(),count=1)
sample=dict(input=SAMPLE,output=demo_result(SAMPLE),mode='demo',runtime={'model':None,'disclosure':'Static synthetic case. No live model or network.'})
fixture=json.dumps(sample,ensure_ascii=True).replace('<','\\u003c')
js='''const trialFixture=__FIXTURE__;
const localReviews=new Map(), localDecisions=[];
async function api(path,data){
 if(path==='/api/status')return {model:'no model installed for this preview',api:'offline synthetic mode'};
 if(path==='/api/sample')return structuredClone(trialFixture.input);
 if(path.startsWith('/api/review/')){const r=localReviews.get(decodeURIComponent(path.slice('/api/review/'.length)));if(!r)throw Error('Review not found.');return r}
 if(path==='/api/history')return [...localDecisions].reverse();
 if(path==='/api/analyze'){
  if(data?.mode!=='demo'){
   await new Promise(resolve=>setTimeout(resolve,350));
   throw Error('Simulated model failure. This offline trial never runs inference. Inputs were kept and the previous review was closed.');
  }
  const r={...structuredClone(trialFixture),id:'trial-'+(localReviews.size+1),created:new Date().toISOString()};
  r.input.precommitment=String(data.precommitment||'').slice(0,2000);localReviews.set(r.id,r);return r;
 }
 const review=localReviews.get(data?.review_id);
 if(!review)throw Error('Load a sample before recording a decision.');
 if(path==='/api/export'){
  const decisions=localDecisions.filter(x=>x.review_id===review.id);
  if(!decisions.length)throw Error('Record a decision first.');
  return {project:'FounderLab',schema_version:3,exported:new Date().toISOString(),review,decisions,disclaimer:'Offline synthetic trial only. No live inference, network or time-saved claim.'};
 }
 if(path==='/api/decision'){
  const {choice,reason,revised_hypothesis,evidence_source_ids,challenges=[],experiment_selection,custom_experiment,stop_condition,experiment_result=''}=data;
  const allowed=new Set(review.input.evidence.map(x=>x.id));
  const len=(x,min,max=2000)=>typeof x==='string'&&x.trim().length>=min&&x.trim().length<=max;
  if(!['continue','revise','pause'].includes(choice)||!len(reason,20,4000)||(choice==='revise'&&!len(revised_hypothesis,8)))throw Error('Choose a decision and give a reason. A revision also needs an updated hypothesis.');
  if(!evidence_source_ids.length||evidence_source_ids.some(x=>!allowed.has(x)))throw Error('Choose at least one source driving your decision.');
  if(!len(stop_condition,10))throw Error('Write an observable stop or revisit condition.');
  if(!Array.isArray(challenges)||challenges.length>20||experiment_result.length>2000)throw Error('Invalid experiment result or too many corrections.');
  for(const challenge of challenges)if(!challenge||!['claim','omission'].includes(challenge.kind)||(!evidence_source_ids.includes(challenge.source_id)||!len(challenge.correction,10)||
   (challenge.kind==='claim'&&!review.output.claims[challenge.claim_index??-1])||
   (challenge.kind==='omission'&&review.output.claims.some(c=>c.source_id===challenge.source_id))))throw Error('Choose evidence used in your decision and a valid observation or uncited source, and explain the correction.');
  let experiment;
  if(typeof experiment_selection==='number'&&review.output.experiments[experiment_selection])experiment={kind:'suggested',index:experiment_selection,proposal:review.output.experiments[experiment_selection]};
  else if(experiment_selection==='custom'&&len(custom_experiment,10))experiment={kind:'custom',method:custom_experiment.trim()};
  else if(experiment_selection==='none'&&choice==='pause')experiment={kind:'none'};
  else throw Error('Choose an experiment, or pause and select no experiment.');
  const record={id:localDecisions.length+1,review_id:review.id,created:new Date().toISOString(),choice,reason:reason.trim(),revised_hypothesis:choice==='revise'?revised_hypothesis.trim():'',human_review:{evidence_source_ids,challenges,challenge:challenges[0]||null,experiment,experiment_result:experiment_result.trim(),stop_condition:stop_condition.trim()}};
  localDecisions.push(record);return record;
 }
 throw Error('Unknown trial action.');
}
'''.replace('__FIXTURE__',fixture)
a=html.index('/* ONLINE API START */');b=html.index('/* ONLINE API END */',a)
html=html[:a]+js+html[b:]
html=html.replace('<div id="status"', '<p class="notice" id="trial-banner"><strong>Offline synthetic trial.</strong> Choose Synthetic walkthrough to inspect a fictional case. No network or model is used. Download your decision before refreshing; history lasts only in this tab.</p><div id="status"')
html=html.replace('Analyze with local model</button>','Simulate model unavailable</button>')
html=html.replace("Configured: '+s.model+' · '+s.api+'. Start the model before live analysis.","Configured: '+s.model+' · '+s.api+'. No information leaves this page.")
html=html.replace('Inputs and reviews are stored on this server in SQLite. Evidence is sent only to the configured model endpoint. The demo is static, not a live model. Do not paste private customer data without authorization. No analytics, tracking, or outreach.','This standalone preview uses in-memory browser state only. No server, inference, analytics or network. Refreshing clears your history; export it before leaving.')
args.output.write_text(html,encoding='utf-8')
