"""Small English string-pattern cues for human review, never inferred conclusions."""
import re

_PATTERNS = (
    ('budget_or_procurement', re.compile(
        r"\b(?:no|without|lacks?|unfunded|(?:has|have|had)\s+not|not\s+(?:yet\s+)?(?:approved|allocated)|did\s+not\s+(?:allocate|approve))\b"
        r"[^.;\n]{0,58}\b(?:budget|funding|appropriation|purchase order|procurement line|cost centre|cost center)\b"
        r"|\b(?:budget|funding)\b[^.;\n]{0,46}\b(?:frozen|committed|exhausted|closed|unavailable|not available)\b"
        r"|\b(?:amount|balance|budget|funds)\s+available\b[^.;\n]{0,80}\b(?:is|was)\s+(?:zero|0)\b"
        r"|\b(?:cannot|can[’']t|unable to)\s+place\b[^.;\n]{0,50}\b(?:order|requisition)\b",
        re.I)),
    ('buyer_authority', re.compile(
        r"\b(?:can(?:not|'t|’t)|do(?:es)?\s+not|don['’]t|doesn['’]t|unable to|not authorized to)\b"
        r"[^.;\n]{0,46}\b(?:approve|sign|authorize|buy|purchase|control the budget)\b"
        r"|\b(?:only|requires?)\s+(?:the\s+)?(?:buyer|procurement|department head|budget owner)\b",
        re.I)),
    ('unmeasured_or_uncommitted', re.compile(
        r"\b(?:not\s+(?:yet\s+)?measured|never measured|no\s+(?:measured\s+)?baseline|"
        r"not\s+(?:yet\s+)?(?:purchased|committed)|no\s+(?:purchase|signed contract|paid pilot|buying commitment)|"
        r"did\s+not\s+measure|unable\s+to\s+measure)\b", re.I)),
    ('blocked_operational_step', re.compile(
        r"\b(?:still|must|requires?)\b[^.;\n]{0,55}\bmanually\b"
        r"|\b(?:no|not\s+allowed\s+to)\b[^.;\n]{0,36}\b(?:export|integrat(?:e|ion)|upload)\b"
        r"|\b(?:entry|entered|typed|translated|mapped|input|updated)\s+by hand\b"
        r"|\b(?:feed|api|export)\b[^.;\n]{0,50}\b(?:does not|did not|cannot)\s+(?:return|contain|include|record)\b",
        re.I)),
)

def find_risk_cues(units, limit=12):
    """Return exact presented passages selected by explainable wording rules.

    A match can be irrelevant or even support the hypothesis in context. English
    only; omission does not imply no risk. Never change model stance/coverage.
    """
    seen=set(); candidates=[]
    for rank, (category, pattern) in enumerate(_PATTERNS):
        for u in units:
            s=u['text']
            if u['ref'] in seen or not pattern.search(s):
                continue
            seen.add(u['ref'])
            candidates.append((rank,{
                'ref':u['ref'],'source_id':u['source_id'],'category':category,
                'quote':s,'span_start':u['start'],'span_end':u['start']+len(s),
            }))
    # Keep direct budget signals first, then spread attention across sources.
    chosen=[]; sources=set()
    for _, cue in candidates:
        if cue['source_id'] in sources:continue
        chosen.append(cue);sources.add(cue['source_id'])
    picked={c['ref'] for c in chosen}
    chosen.extend(c for _,c in candidates if c['ref'] not in picked)
    return chosen[:min(max(limit,0),20)]
