#!/usr/bin/env python3
"""Skill Arena — compare paired label-extraction runs. Python 3.9+, no dependencies."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
from urllib import request, parse, error

ROOT = Path(__file__).resolve().parent


def load(path):
    return json.loads(Path(path).read_text('utf-8'))


def require(test, msg):
    if not test:
        raise ValueError(msg)


def text(x):
    return isinstance(x, str) and 0 < len(x.strip()) <= 100000


def valid_labels(items):
    return isinstance(items, list) and all(text(x) for x in items) and len(items) == len(set(items))


def validate_suite(suite):
    require(isinstance(suite, dict) and text(suite.get('title')) and text(suite.get('task')), 'Missing title or task')
    cases = suite.get('cases')
    require(isinstance(cases, list) and cases, 'Provide at least one case')
    seen = set()
    for item in cases:
        require(isinstance(item, dict) and text(item.get('id')) and item['id'] not in seen, 'Bad or duplicate case ID')
        seen.add(item['id'])
        require(text(item.get('input')) and valid_labels(item.get('expected')) and item['expected'], 'Each case needs input and unique expected labels')
        require(text(item.get('name', item['id'])), 'Invalid case name')


def score(expected, labels):
    require(valid_labels(labels), 'The runner must return a list of unique nonempty strings in labels')
    hits = len(set(expected) & set(labels))
    return {'hits':hits,'scope':hits,'count':len(labels)}


def experiment(suite, skill, runner, model, repeats=1):
    validate_suite(suite)
    require(text(skill) and text(model) and type(repeats) is int and 1 <= repeats <= 100, 'Bad skill, model or repeats')
    results, costs = [], {}
    for index, item in enumerate(suite['cases']):
        case = dict(id=item['id'], name=item.get('name',item['id']), group='custom', total=len(item['expected'])*repeats,
                    expected=item['expected'], prompt=item['input'], a={'trials':[]}, b={'trials':[]})
        for rep in range(repeats):
            for arm in ('ab' if (index+rep)%2==0 else 'ba'):
                # Only these fields reach the runner. Never include labels or the answer key.
                payload = {'task':suite['task'], 'input':item['input'], 'skill':skill if arm=='b' else ''}
                start = time.perf_counter()
                try:
                    response = runner(payload)
                    seconds = time.perf_counter()-start
                    require(isinstance(response, dict), 'Runner output must be an object')
                    scores = score(item['expected'], response.get('labels'))
                    tokens = response.get('tokens')
                    require(tokens is None or type(tokens) is int and tokens>=0, 'Bad token count')
                except Exception as exc:
                    raise ValueError(f"{item['id']} arm {arm.upper()} trial {rep+1}: {exc}") from exc
                case[arm]['trials'].append(dict(labels=response['labels'],seconds=seconds,tokens=tokens,**scores))
        for arm in 'ab':
            for key in ('hits','scope','count'):
                case[arm][key]=sum(t[key] for t in case[arm]['trials'])
        results.append(case)
    for arm in 'ab':
        trials=[t for c in results for t in c[arm]['trials']]
        costs[arm]={k:statistics.mean(t[k] for t in trials) if all(t[k] is not None for t in trials) else None for k in ('seconds','tokens')}
    return dict(schema=1,kind='paired', title=suite['title'], model=model, repeats=repeats, cases=results,
                skill_sha256=hashlib.sha256(skill.encode()).hexdigest(),
                suite_sha256=hashlib.sha256(json.dumps(suite,sort_keys=True).encode()).hexdigest(),
                limits='Exact label matches, pooled over all trials. Repeats on one task are correlated. No significance test. Times include runner startup.',cost=costs)


def validate_report(data):
    require(isinstance(data,dict) and data.get('schema')==1 and data.get('kind') in ('archive','paired'), 'Invalid report type')
    require(text(data.get('title')) and text(data.get('model')) and text(data.get('limits')), 'Report metadata missing')
    require(type(data.get('repeats')) is int and data['repeats']>0,'Invalid repeats')
    require(isinstance(data.get('cases'),list) and data['cases'], 'Missing cases')
    if data['kind']=='archive':
        require(data == load(ROOT/'examples/receipts.json'), 'Archive must match the bundled, pinned replay')
    ids=set()
    for row in data['cases']:
        require(text(row['id']) and row['id'] not in ids and text(row['name']), 'Bad or duplicate case')
        ids.add(row['id'])
        require(type(row['total']) is int and row['total']>0, 'Bad case total')
        for arm in 'ab':
            r=row[arm]
            require(all(type(r[k]) is int and r[k]>=0 for k in ('hits','scope','count')), 'Bad counts')
            require(r['hits']<=row['total'] and r['scope']<=r['count'], 'Counts exceed totals')
            if data['kind']=='paired':
                require(valid_labels(row['expected']) and row['total']==len(row['expected'])*data['repeats'], 'Bad answer key')
                require(len(r['trials'])==data['repeats'], 'Unpaired trials')
                scores=[score(row['expected'],t['labels']) for t in r['trials']]
                for trial in r['trials']:
                    require(type(trial['seconds']) in (float,int) and math.isfinite(trial['seconds']) and trial['seconds']>=0,'Invalid duration')
                    require(trial['tokens'] is None or type(trial['tokens']) is int and trial['tokens']>=0,'Invalid tokens')
                require(all(sum(x[k] for x in scores)==r[k] for k in ('hits','scope','count')), 'Invalid aggregate')
            else:
                require(type(r['outside']) is list and len(r['outside'])==r['count']-r['scope'] and type(r['neutral']) is list, 'Inconsistent archive counts')
    for arm in 'ab':
        for k in ('seconds','tokens'):
            n=data['cost'][arm][k]
            if data['kind']=='paired':
                values = [trial[k] for row in data['cases'] for trial in row[arm]['trials']]
                require(n == (None if None in values else statistics.mean(values)), 'Incorrect cost average')
            require(n is None or type(n) in (int,float) and math.isfinite(n) and n>=0, 'Invalid costs')


def render(data):
    validate_report(data)
    raw = json.dumps(data, ensure_ascii=False,allow_nan=False).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    return (ROOT/'report.html').read_text('utf-8').replace('__ARENA_DATA__',raw)


def local_runner(script,timeout):
    script = str(Path(script).resolve(strict=True))
    def invoke(payload):
        p = subprocess.run([sys.executable,'-I',script], input=json.dumps(payload),text=True,
                           capture_output=True,timeout=timeout)
        if p.returncode:
            raise ValueError(f'Runner exited {p.returncode}. Check the adapter separately.')
        return json.loads(p.stdout)
    return invoke


def chat_runner(url,model,timeout):
    parsed=parse.urlsplit(url)
    require(parsed.hostname and not parsed.username and not parsed.password and
            (parsed.scheme=='https' or (parsed.scheme=='http' and parsed.hostname in ('localhost','127.0.0.1','::1'))),
            'Use HTTPS or local loopback HTTP')
    class NoRedirect(request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    opener=request.build_opener(NoRedirect)
    def invoke(payload):
        instructions=payload['task']+'\nReturn only a JSON object with a labels array of unique strings.'
        if payload['skill']: instructions+='\n\n'+payload['skill']
        body={'model':model,'temperature':0,'messages':[{'role':'system','content':instructions},{'role':'user','content':payload['input']}]}
        headers={'Content-Type':'application/json'}
        token=os.environ.get('ARENA_API_KEY')
        if token:headers['Authorization']='Bearer '+token
        req=request.Request(url,data=json.dumps(body).encode(),headers=headers)
        with opener.open(req,timeout=timeout) as res:
            raw=json.load(res)
        parsed=json.loads(raw['choices'][0]['message']['content'])
        return {'labels':parsed['labels'],'tokens':(raw.get('usage') or {}).get('total_tokens')}
    return invoke


def main():
    opts=argparse.ArgumentParser(description=__doc__)
    subs=opts.add_subparsers(dest='command',required=True)
    replay=subs.add_parser('report',help='Render an existing JSON report without running a model')
    replay.add_argument('input',type=Path)
    run=subs.add_parser('run',help='Execute a paired evaluation')
    run.add_argument('--suite',type=Path,required=True)
    run.add_argument('--skill',type=Path,required=True)
    run.add_argument('--model',required=True)
    run.add_argument('--repeat',type=int,default=1)
    run.add_argument('--timeout',type=int,default=60)
    group=run.add_mutually_exclusive_group(required=True)
    group.add_argument('--runner',type=Path,help='Trusted local Python adapter')
    group.add_argument('--endpoint',help='Explicit URL of a Chat Completions endpoint')
    for p in (run,replay): p.add_argument('--out',required=True,type=Path,help='New directory')
    args=opts.parse_args()
    try:
        require(not args.out.exists(),'Destination already exists. Pick a new directory.')
        if args.command=='report':
            data=load(args.input)
        else:
            require(args.timeout>0,'Timeout must be positive')
            runner=local_runner(args.runner,args.timeout) if args.runner else chat_runner(args.endpoint,args.model,args.timeout)
            data=experiment(load(args.suite),args.skill.read_text('utf-8'),runner,args.model,args.repeat)
        page=render(data)
        args.out.mkdir(parents=True,exist_ok=False)
        (args.out/'results.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n','utf-8')
        (args.out/'index.html').write_text(page,'utf-8')
        print(f"{len(data['cases'])} cases x {data['repeats']} repeats x 2 arms")
        for k in 'ab':
            print(k.upper(),*[sum(c[k][key] for c in data['cases']) for key in ('hits','scope','count')], '(hits, in scope, scored)')
        print(args.out/'index.html')
    except (ValueError,OSError,KeyError,TypeError,IndexError,AttributeError) as e:
        opts.error(str(e))


if __name__=='__main__': main()
