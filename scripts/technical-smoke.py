"""Run synthetic evaluation cases through a locally started live FounderLab.

This measures technical behavior only, never human task-completion time.
"""
import argparse, json, re, time, urllib.error, urllib.request
from pathlib import Path

cli = argparse.ArgumentParser()
cli.add_argument('--base', default='http://127.0.0.1:8765')
cli.add_argument('--output', default='technical-smoke.json')
args = cli.parse_args()
data = (Path(__file__).resolve().parents[1]/'docs'/'synthetic-cases.md').read_text()
case_docs = re.split(r'^## ',data,flags=re.M)[1:]
base = args.base.rstrip('/')
rows = []
for c in case_docs:
    heading = c.splitlines()[0]
    hypo = re.search(r'^Hypothesis: (.+)',c,re.M).group(1)
    evidence = [dict(id=sid,title='Synthetic ' + title,text=body) for sid,title,body in re.findall(r'^- ([A-Z][0-9]+) · ([^:]+): “(.+)”\s*$',c,re.M)]
    if not evidence:
        raise SystemExit('No fixture sources for '+heading)
    start=time.perf_counter()
    req=urllib.request.Request(base+'/api/analyze',data=json.dumps(dict(hypothesis=hypo,evidence=evidence,synthetic=True)).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=190) as r:
            raw=json.load(r)
            sources={i['id']:i['text'] for i in evidence}
            claims=raw['output']['claims']
            assert raw['mode']=='model'
            assert all(i['quote'] in sources[i['source_id']] for i in claims)
            result=dict(success=True,count=len(claims),runtime=raw['runtime'],claims=claims)
    except urllib.error.HTTPError as exc:
        result=dict(success=False,reason=exc.read().decode()[:500])
    row=dict(case=heading,seconds=round(time.perf_counter()-start,2),**result)
    rows.append(row)
    print(json.dumps(row,ensure_ascii=False),flush=True)
Path(args.output).write_text(json.dumps({'synthetic':True,'measurement':'technical latency only, not human time saved','runs':rows},ensure_ascii=False,indent=2)+'\n')
if not all(r['success'] for r in rows):
    raise SystemExit(1)
