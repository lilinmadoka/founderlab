#!/usr/bin/env python3
"""FounderLab: local, evidence-first hypothesis review. Standard library only."""
import traceback
from contextlib import contextmanager
from contextvars import ContextVar
import argparse, datetime, hashlib, json, os, re, secrets, sqlite3, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('FOUNDERLAB_DB', str(ROOT / 'founderlab.sqlite3')))
REQUEST_DB = ContextVar('founderlab_request_db', default=None)
SYNTHETIC_ONLY = ContextVar('founderlab_synthetic_only', default=False)
MODEL = os.environ.get('FOUNDERLAB_MODEL', 'qwen3:4b')
REDTEAM_MODEL = os.environ.get('FOUNDERLAB_REDTEAM_MODEL', '').strip()
MODEL_URL = os.environ.get('FOUNDERLAB_MODEL_URL', 'http://127.0.0.1:11434').rstrip('/')
MODEL_API = os.environ.get('FOUNDERLAB_MODEL_API', 'ollama')
MODEL_CONTEXT = int(os.environ.get('FOUNDERLAB_MODEL_CONTEXT', '4096'))
LOCK = threading.Lock()
REMOTE_APIS = ('groq', 'gemini', 'openrouter', 'mistral')

SCHEMA = {"type": "object", "properties": {
    "claims": {"type": "array", "minItems": 1, "maxItems": 24, "items": {"type": "object", "properties": {"stance": {"type": "string", "enum": ["support", "counter", "unknown"]}, "text": {"type": "string"}, "source_id": {"type": "string"}, "quote": {"type": "string"}}, "required": ["stance", "text", "source_id", "quote"], "additionalProperties": False}},
    "unknowns": {"type": "array", "minItems": 1, "maxItems": 6, "items": {"type": "string"}},
    "experiments": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"type": "object", "properties": {"title": {"type": "string"}, "method": {"type": "string"}, "success_criterion": {"type": "string"}, "impact": {"type": "integer", "minimum": 1, "maximum": 5}, "uncertainty": {"type": "integer", "minimum": 1, "maximum": 5}, "discrimination": {"type": "integer", "minimum": 1, "maximum": 5}, "cost": {"type": "integer", "minimum": 1, "maximum": 5}}, "required": ["title", "method", "success_criterion", "impact", "uncertainty", "discrimination", "cost"], "additionalProperties": False}}
}, "required": ["claims", "unknowns", "experiments"], "additionalProperties": False}

SAMPLE = {
    'hypothesis': 'University lab managers will pay for an AI microscopy training platform to reduce onboarding time.',
    'evidence': [
        {'id': 'S1', 'title': 'Synthetic student interview', 'text': 'I find the microscope controls confusing. I would try a free simulator before my first lab session. I do not control the lab budget.'},
        {'id': 'S2', 'title': 'Synthetic lab manager interview', 'text': 'New students need two supervised sessions. We already use a free training manual. A new software purchase requires department approval and evidence of reduced supervision time.'},
        {'id': 'S3', 'title': 'Synthetic procurement note', 'text': 'The department has not allocated budget for training software this year. The next budget review is in six months.'}],
    'synthetic': True}

SAMPLE_ANALYSIS = {
    'claims': [
        {'stance': 'support', 'text': 'A student reports difficulty with controls, suggesting a training need, not willingness to pay.', 'source_id': 'S1', 'quote': 'I find the microscope controls confusing.'},
        {'stance': 'counter', 'text': 'The interested student is not the buyer.', 'source_id': 'S1', 'quote': 'I do not control the lab budget.'},
        {'stance': 'counter', 'text': 'Procurement and proof of reduced supervision are prerequisites, not yet achieved.', 'source_id': 'S2', 'quote': 'A new software purchase requires department approval and evidence of reduced supervision time.'},
        {'stance': 'counter', 'text': 'No current software budget is allocated in this fictional case.', 'source_id': 'S3', 'quote': 'The department has not allocated budget for training software this year.'}],
    'unknowns': ['Would an authorized buyer commit budget at a specific price?', 'Does simulator training reduce real supervision time without worsening safety or errors?'],
    'experiments': [
        {'title': 'Interview budget owners before building', 'method': 'Ask five authorized department buyers about the last training purchase, approval path, and a concrete pilot offer. Do not treat polite interest as a purchase commitment.', 'success_criterion': 'Proposed threshold: at least two buyers agree to a documented, budget-linked pilot discussion. Revisit this threshold with the founder before testing.', 'impact': 5, 'uncertainty': 5, 'discrimination': 4, 'cost': 2},
        {'title': 'Measure supervision in a small safe pilot', 'method': 'With instructor approval, compare existing training against a prototype using a pre-defined task; record supervision minutes and errors. No unsupervised equipment use.', 'success_criterion': 'Proposed threshold: lower supervision time with no increased errors; choose sample size and acceptable difference before running.', 'impact': 4, 'uncertainty': 4, 'discrimination': 4, 'cost': 4}]}


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def review_content(row):
    return dict(id=row['id'], created=row['created'], input=json.loads(row['input']), output=json.loads(row['output']), mode=row['mode'])


def review_digest(content):
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()


_schema_lock = threading.Lock()
_initialized = set()


@contextmanager
def connect():
    path = REQUEST_DB.get() or DB
    existed = path.exists()
    db = sqlite3.connect(path, timeout=12)
    db.row_factory = sqlite3.Row
    try:
        with _schema_lock:
            key = (str(path.resolve()), path.stat().st_ino)
            if not existed or key not in _initialized:
                db.execute('PRAGMA journal_mode=WAL')
                init_schema(db)
                _initialized.add(key)
        with db:
            yield db
    finally:
        db.close()


def forget_request_db(path):
    name = str(path.resolve())
    with _schema_lock:
        _initialized.difference_update({key for key in _initialized if key[0] == name})


def init_schema(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY, created TEXT NOT NULL, input TEXT NOT NULL, output TEXT NOT NULL, mode TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY AUTOINCREMENT, review_id TEXT NOT NULL, created TEXT NOT NULL, choice TEXT NOT NULL, reason TEXT NOT NULL, revised_hypothesis TEXT NOT NULL, previous_hash TEXT NOT NULL, record_hash TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS decision_details(decision_id INTEGER PRIMARY KEY, details TEXT NOT NULL);
    CREATE TRIGGER IF NOT EXISTS no_review_update BEFORE UPDATE ON reviews BEGIN SELECT RAISE(ABORT,'append-only review'); END;
    CREATE TRIGGER IF NOT EXISTS no_review_delete BEFORE DELETE ON reviews BEGIN SELECT RAISE(ABORT,'append-only review'); END;
    CREATE TRIGGER IF NOT EXISTS no_details_update BEFORE UPDATE ON decision_details BEGIN SELECT RAISE(ABORT,'append-only review detail'); END;
    CREATE TRIGGER IF NOT EXISTS no_details_delete BEFORE DELETE ON decision_details BEGIN SELECT RAISE(ABORT,'append-only review detail'); END;
    CREATE TRIGGER IF NOT EXISTS no_decision_update BEFORE UPDATE ON decisions BEGIN SELECT RAISE(ABORT,'append-only history'); END;
    CREATE TRIGGER IF NOT EXISTS no_decision_delete BEFORE DELETE ON decisions BEGIN SELECT RAISE(ABORT,'append-only history'); END;''')


def clean_input(data):
    hypothesis = data.get('hypothesis', '')
    if not isinstance(hypothesis, str) or not 8 <= len(hypothesis.strip()) <= 2000:
        raise ValueError('Enter a hypothesis of 8–2,000 characters.')
    evidence = data.get('evidence')
    if not isinstance(evidence, list) or not 1 <= len(evidence) <= 20:
        raise ValueError('Supply 1–20 evidence sources.')
    seen = set()
    out = []
    for item in evidence:
        if not isinstance(item, dict):
            raise ValueError('Each source must be an object.')
        sid = item.get('id', '')
        title = item.get('title', '')
        body = item.get('text', '')
        if not isinstance(sid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', sid) or sid in seen:
            raise ValueError('Source IDs must be unique letters, numbers, underscores or hyphens (1–32 characters).')
        if not isinstance(title, str) or not 1 <= len(title) <= 200:
            raise ValueError('Each source needs a title (1–200 characters).')
        if not isinstance(body, str) or not 1 <= len(body) <= 80000 or not body.strip():
            raise ValueError('Source text must be 1–80,000 characters.')
        seen.add(sid)
        out.append({'id': sid, 'title': title, 'text': body})
    if sum(len(x['text']) for x in out) > 80000:
        raise ValueError('Evidence exceeds 80,000 characters.')
    pre = data.get('precommitment', '')
    if not isinstance(pre, str) or len(pre) > 2000:
        raise ValueError('Precommitment must be at most 2,000 characters.')
    return {'hypothesis': hypothesis.strip(), 'evidence': out, 'synthetic': data.get('synthetic') is True, 'precommitment': pre.strip()}


def validate_result(result, data):
    if not isinstance(result, dict):
        raise ValueError('Model output is not a JSON object.')
    sources = {s['id']: s['text'] for s in data['evidence']}
    claims = result.get('claims')
    unknowns = result.get('unknowns')
    experiments = result.get('experiments')
    if not isinstance(claims, list) or not 1 <= len(claims) <= 240:
        raise ValueError('Model must return 1–240 cited observations.')
    from agent_pipeline import check_claim, meaningful
    clean = [check_claim(c, sources) for c in claims]
    if not isinstance(unknowns, list) or not 1 <= len(unknowns) <= 6 or any(not meaningful(x, 8) or len(x) > 1000 for x in unknowns):
        raise ValueError('Model must supply 1–6 bounded unknowns.')
    if not isinstance(experiments, list) or not 1 <= len(experiments) <= 3:
        raise ValueError('Model must supply 1–3 experiments.')
    ex = []
    for e in experiments:
        if not isinstance(e, dict):
            raise ValueError('Invalid experiment.')
        item = {}
        for key in ('title', 'method', 'success_criterion'):
            if not meaningful(e.get(key), 5 if key == 'title' else 12):
                raise ValueError('Invalid experiment ' + key)
            item[key] = e[key]
        for key in ('impact', 'uncertainty', 'discrimination', 'cost'):
            if type(e.get(key)) is not int or not 1 <= e[key] <= 5:
                raise ValueError('Experiment scores must be integers 1–5.')
            item[key] = e[key]
        item['priority'] = round(item['impact'] * item['uncertainty'] * item['discrimination'] / item['cost'], 2)
        ex.append(item)
    ex.sort(key=lambda x: x['priority'], reverse=True)
    coverage = [{'processed': False, 'stages': [], 'cited': any(c['source_id'] == sid for c in clean), 'source_id': sid, 'title': next(x['title'] for x in data['evidence'] if x['id'] == sid), 'status': 'cited in this review' if any(c['source_id'] == sid for c in clean) else 'not cited in this review'} for sid in sources]
    return {'claims': clean, 'source_coverage': coverage, 'unknowns': unknowns, 'experiments': ex, 'warning': 'Exact quotation checks verify traceability, not truth or whether an observation follows from its quote. Review every claim. Priority is an unvalidated heuristic, not a probability.'}


def _extract_json_object(content):
    s = re.sub(r'<think>[\s\S]*?</think>', '', content or '', flags=re.IGNORECASE).strip()
    fenced = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', s, flags=re.IGNORECASE)
    if fenced:
        s = fenced.group(1).strip()
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        a = s.find('{')
        b = s.rfind('}')
        if a >= 0 and b > a:
            return json.loads(s[a:b + 1])
        raise


def _resolve_runtime(override):
    """Resolve active provider/model/key without ever persisting credentials."""
    from model_transport import PROVIDERS
    api = MODEL_API
    model = MODEL
    redteam_model = REDTEAM_MODEL
    api_key = None
    allow_remote_private = False
    if isinstance(override, dict) and not SYNTHETIC_ONLY.get():
        cand_api = (override.get('provider') or '').strip().lower()
        if cand_api and cand_api != 'default':
            if cand_api != api:
                model = PROVIDERS[cand_api]['default_model'] if cand_api in PROVIDERS else ''
            api = cand_api
        cand_model = (override.get('model') or '').strip()
        if cand_model:
            model = cand_model
        cand_rt = (override.get('redteam_model') or '').strip()
        if cand_rt:
            redteam_model = cand_rt
        cand_key = (override.get('api_key') or '').strip()
        if cand_key:
            api_key = cand_key
        allow_remote_private = override.get('allow_remote_private') is True
    return api, model, redteam_model, api_key, allow_remote_private


def model_analyze(data, runtime_override=None):
    from agent_pipeline import run_pipeline
    from model_transport import PROVIDERS, groq_complete, remote_complete
    api, model, redteam_model, api_key, allow_remote_private = _resolve_runtime(runtime_override)
    output_language = 'zh' if isinstance(runtime_override, dict) and str(runtime_override.get('language') or '').lower().startswith('zh') else 'en'
    if api not in ('ollama', 'openai', *REMOTE_APIS):
        raise ValueError('Unknown configured model provider.')
    if api in REMOTE_APIS and not data.get('synthetic') and not (allow_remote_private and not SYNTHETIC_ONLY.get()):
        raise ValueError(f'Hosted {api} mode accepts explicitly synthetic evidence unless you explicitly acknowledge sending non-synthetic notes to the external free API.')
    if api in PROVIDERS and not model:
        model = PROVIDERS[api]['default_model']

    def make_completer(chosen_model):
        def complete(messages, schema, max_tokens):
            repair_retries = 0
            cur_messages = list(messages)
            for attempt in range(2):
                if api in REMOTE_APIS:
                    if api == 'groq' and not api_key:
                        raw = groq_complete(chosen_model, cur_messages, schema, max_tokens=max_tokens)
                    else:
                        raw = remote_complete(api, chosen_model, cur_messages, schema, max_tokens=max_tokens, api_key=api_key, allow_browser_key=not SYNTHETIC_ONLY.get())
                else:
                    if api == 'openai':
                        url = MODEL_URL + '/v1/chat/completions'
                        payload = {'model': chosen_model, 'messages': cur_messages, 'temperature': 0, 'max_tokens': max_tokens, 'response_format': {'type': 'json_object', 'schema': schema}}
                    else:
                        url = MODEL_URL + '/api/chat'
                        payload = {'model': chosen_model, 'messages': cur_messages, 'stream': False, 'format': schema, 'think': False, 'options': {'temperature': 0, 'num_predict': max_tokens, 'num_ctx': MODEL_CONTEXT}}
                    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
                    try:
                        with urllib.request.urlopen(req, timeout=180) as response:
                            raw = json.load(response)
                    except Exception as exc:
                        raise ValueError('Configured local model unavailable. No review saved; no demo or fabricated AI response is substituted.') from exc
                try:
                    if raw.get('truncated') is True:
                        raise ValueError('Input was truncated.')
                    if api in ('openai', *REMOTE_APIS):
                        choice = raw['choices'][0]
                        if choice.get('finish_reason') == 'length':
                            raise ValueError('Response was truncated.')
                        content = choice['message']['content']
                    else:
                        if (raw.get('prompt_eval_count') or 0) >= MODEL_CONTEXT - max_tokens:
                            raise ValueError('Input too close to the local context limit; no source coverage claimed.')
                        if raw.get('done_reason') == 'length':
                            raise ValueError('Response was truncated.')
                        content = raw['message']['content']
                    parsed = _extract_json_object(content)
                    if not isinstance(parsed, dict):
                        raise ValueError('JSON root is not an object.')
                    usage = raw.get('usage') or {}
                    return parsed, {
                        'model': chosen_model,
                        'input_tokens': usage.get('prompt_tokens', raw.get('prompt_eval_count')),
                        'output_tokens': usage.get('completion_tokens', raw.get('eval_count')),
                        'retries': raw.get('_transport', {}).get('retries', 0) + repair_retries,
                    }
                except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                    if attempt == 0 and api in REMOTE_APIS:
                        repair_retries += 1
                        cur_messages = list(messages) + [
                            {'role': 'user', 'content': 'Your previous reply was not a single valid JSON object matching the schema. Return ONLY the valid JSON object with no extra text.'}
                        ]
                        continue
                    raise ValueError('Model reply incomplete or not valid JSON; no review saved.') from exc
        return complete

    if api in PROVIDERS:
        batch_budget = PROVIDERS[api]['context_budget']
    else:
        batch_budget = 24000 if MODEL_CONTEXT >= 16384 else (8000 if MODEL_CONTEXT >= 8192 else 3700)

    primary_fn = make_completer(model)
    redteam_fn = make_completer(redteam_model) if redteam_model and redteam_model != model else None
    result, usage = run_pipeline(data, primary_fn, validate_result, SCHEMA, batch_budget=batch_budget, complete_redteam=redteam_fn, output_language=output_language)
    meta = {
        'model': model,
        'redteam_model': redteam_model or None,
        'provider': api,
        'endpoint': PROVIDERS[api]['label'] if api in PROVIDERS else MODEL_URL,
        'usage': usage,
        'network': f"Sent to {PROVIDERS[api]['label']}" if api in PROVIDERS else 'Operator-configured local model endpoint',
    }
    return result, meta


def demo_result(data):
    from agent_pipeline import passages
    from risk_cues import find_risk_cues
    result = validate_result(SAMPLE_ANALYSIS, data)
    spans = {(c['source_id'], c['span_start'], c['span_end']) for c in result['claims']}
    cues = [dict(c, kind=c['category'], stage='rule_cue', cited=(c['source_id'], c['span_start'], c['span_end']) in spans) for c in find_risk_cues(passages(data))]
    return dict(result, trace=[], quarantine=[], missing_perspectives=[], risk_signals=cues)


def pilot_cases():
    path = ROOT / 'docs' / 'pilot-v03' / 'cases.json'
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding='utf-8'))
    cases = raw.get('cases', raw) if isinstance(raw, dict) else raw
    return [
        {
            'case_id': c['case_id'],
            'label': c.get('label', c['case_id']),
            'hypothesis': c['hypothesis'],
            'evidence': c['evidence'],
            'synthetic': True,
            'words': sum(len(s['text'].split()) for s in c['evidence']),
        }
        for c in cases
    ]


def analyze(data):
    demo = data.get('mode') == 'demo'
    if SYNTHETIC_ONLY.get() and not demo and data.get('synthetic') is not True:
        raise ValueError('This temporary judge preview is synthetic-only. Use the local app for real interviews.')
    runtime_override = data.get('runtime_config')
    if demo:
        cleaned = clean_input(dict(SAMPLE, precommitment=data.get('precommitment', '')))
        result = demo_result(cleaned)
        meta = {'model': None, 'provider': None, 'usage': None, 'disclosure': 'Static synthetic walkthrough. No model was called. Not performance evidence.'}
    else:
        cleaned = clean_input(data)
        result, meta = model_analyze(cleaned, runtime_override=runtime_override)
    rid = secrets.token_hex(12)
    record = {'id': rid, 'created': now(), 'input': cleaned, 'output': result, 'mode': 'demo' if demo else 'model', 'runtime': meta}
    with LOCK, connect() as db:
        db.execute('INSERT INTO reviews VALUES (?,?,?,?,?)', (rid, record['created'], json.dumps(cleaned), json.dumps({'result': result, 'runtime': meta}), record['mode']))
    return dict(record, trace=result.get('trace', []))


def decision_details(data, evidence, result, choice):
    source_ids = {s['id'] for s in evidence}
    ids = data.get('evidence_source_ids')
    if not isinstance(ids, list) or not 1 <= len(ids) <= len(source_ids) or any(not isinstance(s, str) or s not in source_ids for s in ids) or len(ids) != len(set(ids)):
        raise ValueError('Select at least one valid, distinct source that shaped your decision.')
    supplied = data.get('challenges', [data['challenge']] if data.get('challenge') is not None else [])
    if not isinstance(supplied, list) or len(supplied) > 20:
        raise ValueError('Send up to 20 review challenges.')
    if 'challenges' in data and data.get('challenge') is not None and (not supplied or data['challenge'] != supplied[0]):
        raise ValueError('Legacy challenge conflicts with the challenge list.')
    challenges = []
    for challenge in supplied:
        if not isinstance(challenge, dict) or challenge.get('kind') not in ('claim', 'omission'):
            raise ValueError('Choose whether you are correcting an observation or adding a missed source.')
        kind = challenge['kind']
        idx = challenge.get('claim_index')
        sid = challenge.get('source_id')
        correction = challenge.get('correction')
        if not isinstance(sid, str) or sid not in ids or not isinstance(correction, str) or not 10 <= len(correction.strip()) <= 2000:
            raise ValueError('For a correction, choose a source selected in your decision and explain what changes (10–2,000 characters).')
        if kind == 'claim' and (type(idx) is not int or not 0 <= idx < len(result['claims'])):
            raise ValueError('Select an observation from this review to correct.')
        if kind == 'omission' and (idx is not None or any(c['source_id'] == sid for c in result['claims'])):
            raise ValueError('For a missed source, choose one not cited in this review.')
        challenge = {'kind': kind, 'claim_index': idx, 'source_id': sid, 'correction': correction.strip()}
        if challenge in challenges:
            raise ValueError('Duplicate review challenge.')
        challenges.append(challenge)
    challenge = challenges[0] if challenges else None
    selection = data.get('experiment_selection')
    stop = data.get('stop_condition')
    if not isinstance(stop, str) or not 10 <= len(stop.strip()) <= 2000:
        raise ValueError('State an observable stop or revisit condition (10–2,000 characters).')
    if type(selection) is int and 0 <= selection < len(result['experiments']):
        experiment = {'kind': 'suggested', 'index': selection, 'proposal': result['experiments'][selection]}
    elif selection == 'custom':
        text = data.get('custom_experiment')
        if not isinstance(text, str) or not 10 <= len(text.strip()) <= 2000:
            raise ValueError('Describe your own experiment (10–2,000 characters).')
        experiment = {'kind': 'custom', 'method': text.strip()}
    elif selection == 'none' and choice == 'pause':
        experiment = {'kind': 'none'}
    else:
        raise ValueError('Choose a proposed experiment, write your own, or choose no experiment for a pause.')
    outcome = data.get('experiment_result', '')
    if not isinstance(outcome, str) or len(outcome) > 2000:
        raise ValueError('Experiment result must be at most 2,000 characters.')
    return {'experiment_result': outcome.strip(), 'evidence_source_ids': ids, 'challenge': challenge, 'challenges': challenges, 'experiment': experiment, 'stop_condition': stop.strip()}


def save_decision(data):
    rid = data.get('review_id')
    choice = data.get('choice')
    reason = data.get('reason', '')
    revised = data.get('revised_hypothesis', '')
    if choice not in ('continue', 'revise', 'pause'):
        raise ValueError('Choose continue, revise, or pause.')
    if not isinstance(reason, str) or not 20 <= len(reason.strip()) <= 4000:
        raise ValueError('Record your own reasoning (20–4,000 characters), including the evidence and uncertainty that matter.')
    if not isinstance(revised, str) or len(revised) > 2000 or (choice == 'revise' and len(revised.strip()) < 8):
        raise ValueError('A revised hypothesis is required when choosing revise.')
    with LOCK, connect() as db:
        db.execute('BEGIN IMMEDIATE')
        review = db.execute('SELECT * FROM reviews WHERE id=?', (rid,)).fetchone()
        if not review:
            raise ValueError('Review not found. Analyze evidence first.')
        prior = json.loads(review['output'])
        result = prior.get('result', prior)
        details = decision_details(data, json.loads(review['input'])['evidence'], result, choice)
        details['review_sha256'] = review_digest(review_content(review))
        prev = db.execute('SELECT record_hash FROM decisions ORDER BY id DESC LIMIT 1').fetchone()
        prev = prev[0] if prev else ''
        row = {'review_id': rid, 'created': now(), 'choice': choice, 'reason': reason.strip(), 'revised_hypothesis': revised.strip() if choice == 'revise' else '', 'previous_hash': prev}
        h = hashlib.sha256(json.dumps(dict(row, human_review=details), sort_keys=True).encode()).hexdigest()
        cur = db.execute('INSERT INTO decisions(review_id,created,choice,reason,revised_hypothesis,previous_hash,record_hash) VALUES (?,?,?,?,?,?,?)', tuple(row.values()) + (h,))
        db.execute('INSERT INTO decision_details VALUES (?,?)', (cur.lastrowid, json.dumps(details, ensure_ascii=False)))
        return dict(row, id=cur.lastrowid, record_hash=h, human_review=details)


def decision_view(row):
    data = dict(row)
    detail = data.pop('details', None)
    return dict(data, human_review=json.loads(detail) if detail else None)


def history():
    with connect() as db:
        return [decision_view(row) for row in db.execute('SELECT d.*,x.details FROM decisions d LEFT JOIN decision_details x ON x.decision_id=d.id ORDER BY d.id DESC LIMIT 100')]


def get_review(rid):
    with connect() as db:
        row = db.execute('SELECT * FROM reviews WHERE id=?', (rid,)).fetchone()
    if not row:
        return None
    saved = json.loads(row['output'])
    result = saved.get('result', saved)
    return dict(id=row['id'], created=row['created'], mode=row['mode'], input=json.loads(row['input']), output=result, runtime=saved.get('runtime', {}), trace=result.get('trace', []))


def export_review(rid):
    with connect() as db:
        r = db.execute('SELECT * FROM reviews WHERE id=?', (rid,)).fetchone()
        d = db.execute('SELECT d.*,x.details FROM decisions d LEFT JOIN decision_details x ON x.decision_id=d.id WHERE d.review_id=? ORDER BY d.id', (rid,)).fetchall()
        if not r or not d:
            raise ValueError('Export is locked until a human decision and rationale are recorded.')
        return {'project': 'FounderLab', 'schema_version': 3, 'exported': now(), 'review': review_content(r), 'review_sha256': review_digest(review_content(r)), 'decisions': [decision_view(x) for x in d], 'disclaimer': 'Decision support only. Synthetic walkthroughs are not real customer validation. No external action has been taken.'}


class Handler(BaseHTTPRequestHandler):
    def reply(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        length = int(self.headers.get('Content-Length', '0'))
        if length < 1 or length > 1200000:
            raise ValueError('Request size limit exceeded.')
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError('JSON object required.')
        return data

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        if path == '/':
            body = (ROOT / 'index.html').read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)
        elif path.startswith('/api/review/'):
            r = get_review(path[len('/api/review/'):])
            self.reply(r if r else {'error': 'Review not found'}, 200 if r else 404)
        elif path == '/api/status':
            from model_transport import PROVIDERS
            self.reply({
                'schema_version': 3,
                'hosted_synthetic_only': SYNTHETIC_ONLY.get(),
                'remote_default': MODEL_API in REMOTE_APIS,
                'model': MODEL,
                'api': MODEL_API,
                'endpoint': PROVIDERS[MODEL_API]['label'] if MODEL_API in PROVIDERS else MODEL_URL,
                'providers': {k: {'label': v['label'], 'default_model': v['default_model'], 'default_redteam_model': v.get('default_redteam_model', '')} for k, v in PROVIDERS.items()},
                'storage': 'Local SQLite. No external analytics. Text is sent only to the chosen model endpoint; browser API keys stay in memory only.',
            })
        elif path == '/api/sample':
            self.reply(SAMPLE)
        elif path == '/api/pilot-cases':
            self.reply({'cases': pilot_cases()})
        elif path == '/api/history':
            self.reply(history())
        else:
            self.reply({'error': 'Not found'}, 404)

    def do_POST(self):
        origin = self.headers.get('Origin')
        host = self.headers.get('Host')
        if origin and origin not in ('http://' + host, 'https://' + host):
            return self.reply({'error': 'Cross-origin request rejected'}, 403)
        if 'application/json' not in self.headers.get('Content-Type', ''):
            return self.reply({'error': 'JSON required'}, 415)
        try:
            data = self._read_json_body()
            if self.path == '/api/analyze':
                out = analyze(data)
            elif self.path == '/api/decision':
                out = save_decision(data)
            elif self.path == '/api/export':
                out = export_review(data.get('review_id'))
            else:
                return self.reply({'error': 'Not found'}, 404)
            self.reply(out)
        except (ValueError, TypeError, KeyError) as exc:
            self.reply({'error': str(exc)}, 400)
        except Exception:
            traceback.print_exc()
            self.reply({'error': 'Internal error; no result claimed. Check local server logs.'}, 500)

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    with connect():
        pass
    print(f'FounderLab at http://{args.host}:{args.port}', flush=True)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == '__main__':
    main()
