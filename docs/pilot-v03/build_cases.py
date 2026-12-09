"""Build the shared participant corpus; do not load assessor materials."""
import json, pathlib
here = pathlib.Path(__file__).resolve().parent
cases = []
for name in ("microscopy","restaurant","agency"):
    path = here / (name+".txt")
    if not path.exists():
        continue
    header,*sources = path.read_text().strip().split("\n## ")
    case_id,hypothesis = header.removeprefix("# ").split(" | ",1)
    evidence = []
    for source in sources:
        line, body = source.split("\n",1)
        sid,title = line.split(" | ",1)
        evidence.append(dict(id=sid,title=title,text=body.strip()))
    cases.append(dict(case_id=case_id,hypothesis=hypothesis,evidence=evidence,synthetic=True))
(here/"cases.json").write_text(json.dumps(cases,ensure_ascii=False,indent=2)+"\n")
print([(c["case_id"],len(c["evidence"]),sum(len(e["text"].split()) for e in c["evidence"])) for c in cases])
