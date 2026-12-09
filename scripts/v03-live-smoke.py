#!/usr/bin/env python3
"""Replay fictional long notes through a configured real provider; no time-saved claims."""
import argparse
import json
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

parser = argparse.ArgumentParser()
parser.add_argument('--base', default='http://127.0.0.1:8765')
parser.add_argument('--cases', type=Path, default=Path(__file__).resolve().parents[1] / 'docs/pilot-v03/cases.json')
parser.add_argument('--case', action='append', help='Run only the selected case ID(s)')
parser.add_argument('--output', type=Path, default=Path('v03-live-smoke.json'))
parser.add_argument('--timeout', type=int, default=420)
args = parser.parse_args()

def post(path, payload):
    req = Request(args.base.rstrip('/') + path,
                  data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
                  headers={'Content-Type':'application/json'})
    with urlopen(req, timeout=args.timeout) as res:
        return json.load(res)

cases = json.loads(args.cases.read_text(encoding='utf-8'))
if isinstance(cases,dict): cases=cases['cases']
cases=[c for c in cases if not args.case or c['case_id'] in args.case]
if not cases: raise SystemExit('No matching case IDs.')
summary=[]
for case in cases:
    assert case.get('synthetic') is True, 'Technical smoke only accepts explicitly synthetic cases.'
    started=time.perf_counter()
    row={'case':case['case_id'],'sources':len(case['evidence']),
         'words':sum(len(s['text'].split()) for s in case['evidence'])}
    try:
        run=post('/api/analyze', {k:case[k] for k in ('hypothesis','evidence','synthetic')})
        if run['mode']!='model': raise ValueError('Expected actual model mode, not a fixture.')
        data={s['id']:s['text'] for s in run['input']['evidence']}
        result=run['output']
        claims=result.get('claims',[])
        exact=[]
        for c in claims:
            text=data.get(c['source_id'],'')
            a,b=c.get('span_start'),c.get('span_end')
            exact.append(type(a) is int and type(b) is int and 0 <= a < b <= len(text) and text[a:b]==c.get('quote'))
        stages=result.get('trace',run.get('trace',[]))
        cover=result.get('source_coverage',[])
        accepted_sources=sorted({c['source_id'] for c in claims})
        accepted_counter_sources=sorted({c['source_id'] for c in claims if c.get('stance')=='counter'})
        row.update(success=bool(claims) and all(exact) and bool(stages),
                   processed=sum(bool(s.get('processed')) for s in cover), cited=len(accepted_sources),
                   exact_spans=sum(exact), claims=len(claims), cited_source_ids=accepted_sources,
                   counter_source_ids=accepted_counter_sources,
                   quarantined=len(result.get('quarantine',[])),
                   rule_cue_source_ids=sorted({x['source_id'] for x in result.get('risk_signals',[])}),
                   exact_rule_cues=sum(data[x['source_id']][x['span_start']:x['span_end']]==x['quote']
                                      for x in result.get('risk_signals',[])),
                   stages=stages, runtime=run.get('runtime',{}))
    except HTTPError as error:
        try:
            why=json.loads(error.read(8192)).get('error','not available')
        except (ValueError, AttributeError):
            why='Provider or application failure'
        row.update(success=False,http_status=error.code,error=why)
    except (URLError, TimeoutError, OSError, KeyError, ValueError, TypeError) as error:
        row.update(success=False,error=type(error).__name__+': '+str(error)[:400])
    row['elapsed_s']=round(time.perf_counter()-started,2)
    summary.append(row)
    print(json.dumps(row,ensure_ascii=False),flush=True)
    args.output.write_text(json.dumps({'kind':'synthetic software smoke only; not human task time, quality, or market validation',
                                       'runs':summary},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
raise SystemExit(0 if all(r['success'] for r in summary) else 1)
