"""Rebuild the public example from a pinned, local Show Receipts checkout."""
import argparse
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

REV = 'a3c6214c6e8dbaab0e1b23c94ff5d621d03f465e'
BASE = 'https://github.com/panglezym/show-receipts/blob/' + REV + '/eval/'
CASES = [('data-query', 'Data query', '问数'), ('medical-order', 'Medical orders', '医嘱'),
         ('chronic-patient', 'Chronic care', '慢愈'), ('seat-booking', 'Seat booking', '座位'),
         ('ledger-cli', 'Ledger CLI', '记账'), ('trip-planner-agent', 'Trip planner', '旅行')]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def extract(path):
    def read(name):
        return subprocess.check_output(['git', '-C', str(path), 'show', REV + ':eval/' + name]).decode()

    scores = read('round2/结果.md')
    keys = json.loads(read('labels.json'))['cases']
    results = []
    totals = []
    for index, (slug, name, label) in enumerate(CASES):
        key = keys[slug] if slug in keys else json.loads(read('round2/keys/' + slug + '.json'))
        core = len(key['core'])
        row = re.search(r'^\| ' + label + r'[^|]+\| (\d+) \| (\d+) \| (\d+) \|', scores, re.M)
        require(row and int(row[1]) == core, 'Missing or inconsistent key for ' + slug)
        record = {'id': slug, 'name': name, 'group': 'original' if index < 3 else 'held-out',
                  'total': core, 'note': 'The baseline noticed static badges but missed the unsupported launch claim (DQ2).' if index == 0 else 'Both reviews found every core issue in this case.'}
        for arm, letter in enumerate('AB'):
            file = f'round2/runs/{slug}_{letter}.md'
            ids = [int(n) for n in re.findall(r'^(\d+)\.\s+', read(file), re.M)]
            require(ids and ids == list(range(1,len(ids)+1)), 'Check report numbering: ' + file)
            outside, neutral = scores.split('**' + letter + ' 组范围外**：')[1].split('**' + letter + ' 组中性**：')
            outside_line = next(line for line in outside.splitlines() if label in line)
            excluded = [int(n) for n in re.findall(r'#(\d+)', outside_line)]
            ignored = [int(n) for n in re.findall(label + r' #(\d+)', neutral.splitlines()[0])]
            require(set(excluded+ignored) <= set(ids) and len(set(excluded+ignored)) == len(excluded+ignored), file)
            record['ab'[arm]] = dict(hits=int(row[arm+2]), scope=len(ids)-len(excluded)-len(ignored),
                                     count=len(ids)-len(ignored), outside=excluded, neutral=ignored, url=BASE+file)
        results.append(record)
    for arm in 'ab':
        totals += [sum(c[arm][k] for c in results) for k in ('hits','scope','count')]
    require(totals == [49,73,101,50,80,88] and sum(c['total'] for c in results) == 50, str(totals))
    return dict(schema=1, kind='archive', title='Show Receipts', model='Haiku', repeats=1,
                cases=results, revision=REV, source=BASE+'round2/'+quote('结果.md'),
                protocol=BASE+'round2/'+quote('预注册.md'),
                cost={'a':{'seconds':100,'tokens':90000}, 'b':{'seconds':151,'tokens':108000}},
                limits='One trial per condition per case. One scorer, three reused examples and three synthetic ones. The skill was applied manually. The original scorer flagged an ambiguous false alarm in Trip planner B, item 14.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout',type=Path)
    args = parser.parse_args()
    print(json.dumps(extract(args.checkout),indent=2,ensure_ascii=False))
