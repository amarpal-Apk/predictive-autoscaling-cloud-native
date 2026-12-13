"""Recompute central claims and check the academic package from the repository root."""

import csv, json, math, re, statistics
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote
root=Path('docs/academic')
data=Path('experiments/evaluation/20261212T094046Z-48958992647')
def rows(name): return list(csv.DictReader((data/name).open()))
trial=rows('trial-summary.csv')
paired=rows('paired-differences.csv')
assert len(trial)==24 and len({t['block'] for t in trial})==8
modes=defaultdict(set)
for row in trial: modes[row['block']].add(row['mode'])
assert all(x=={'FIXED','REACTIVE','PREDICTIVE'} for x in modes.values())
assert sum(int(t['attempted_requests']) for t in trial)==225750
assert sum(int(t['failed'])+int(t['dropped']) for t in trial)==0
occupancy=Counter()
violations=Counter()
for t in trial:
    occupancy[t['mode']]+=float(t['replica_seconds'])
    violations[t['mode']]+=int(t['violations'])
assert round(100*(1-occupancy['PREDICTIVE']/occupancy['REACTIVE']))==23
assert dict(violations)=={'FIXED':0,'REACTIVE':10,'PREDICTIVE':4}
assert sum(x['baseline']=='REACTIVE' and float(x['p95_ms_delta'])<0 for x in paired)==6
assert sum(x['baseline']=='REACTIVE' and float(x['replica_seconds_delta'])<0 for x in paired)==7
assert sum(x['baseline']=='FIXED' and float(x['p95_ms_delta'])<0 for x in paired)==2
assert all(t['predictive_first_up_reason']=='current_rate_guard_scale_up' for t in trial if t['mode']=='PREDICTIVE' and t['workload']!='constant')
for load in ('ramp-up','spike','periodic'):
    vals=[statistics.median(float(x['cpu_millicores']) for x in trial if x['workload']==load and x['mode']==mode) for mode in ('PREDICTIVE','REACTIVE')]
    assert vals[0]>vals[1]
forecast=rows('forecasts.csv')
for actual,n,all_pair,ramp_pair in [('actual_rps',542,(54.69,65.16),(64.42,29.64)),('offered_rps',567,(57.16,72.19),(68.67,34.55))]:
    limits={(x['block'],x['mode']):int(x['core_seconds']) for x in trial}
    begin=100 if actual=='actual_rps' else 105
    usable=[x for x in forecast if x[actual] and x['persistence_rps']
            and begin <= float(x['target_seconds']) < 100+limits[(x['block'],x['mode'])]]
    assert len(usable)==n
    for subset,expected in ((usable,all_pair),([x for x in usable if x['workload']=='ramp-up'],ramp_pair)):
        assert tuple(round(math.sqrt(statistics.mean((float(x[actual])-float(x[k]))**2 for x in subset)),2) for k in ('predicted_rps','persistence_rps'))==expected
print('Matched and forecast CSV checks passed.')
links=0
for src in root.glob('*.md'):
    content=src.read_text()
    for target in re.findall(r'\]\(([^)]+)\)',content):
        if target.startswith(('http://','https://')): continue
        relative,sep,anchor=target.partition('#')
        p=(src.parent/unquote(relative)).resolve() if relative else src.resolve()
        assert p.exists(), (src,target)
        if sep is not None and anchor and p.suffix=='.md':
            headings=re.findall(r'^#{1,6} (.+)$',p.read_text(), re.M)
            # GitHub slugs preserve letters, numbers, underscores and dashes.
            slugs=[re.sub(r'[^\w\- ]','',x.strip().lower()).replace(' ','-') for x in headings]
            assert unquote(anchor) in slugs, (src,target,slugs)
        links+=1
report=(root/'FINAL_PROJECT_REPORT.md').read_text()
chapters=re.findall(r'^## (\d+)\.',report,re.M)
assert chapters==[str(n) for n in range(1,25)]
body,refs=report.split('## 23. References')
assert set(re.findall(r'\[([A-Z]{3,13})\]',body))==set(re.findall(r'\*\*\[([A-Z]{3,13})\]\*\*',refs))
assert len(re.findall(r'^\d+\. \*\*',(root/'VIVA_QUESTIONS.md').read_text(),re.M))==40
print(f'{links} local links and headings, 24 report sections, 5 cited references and 40 viva answers checked.')

outline = (root / 'PRESENTATION_OUTLINE.md').read_text()
times = re.findall(r'^\*\*Time:\*\* (\d+):(\d+)–(\d+):(\d+)$', outline, re.M)
elapsed = 0
for first_m, first_s, last_m, last_s in times:
    assert int(first_m) * 60 + int(first_s) == elapsed
    elapsed = int(last_m) * 60 + int(last_s)
assert len(times) == 14 and elapsed == 900
assert len(list((root / 'diagrams').glob('*.mmd'))) == 7
for name in ('latency', 'replicas', 'resources', 'workload'):
    assert (data / (name + '.png')).read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
print('14 timed slides cover 15 minutes. Seven diagram sources and four archived chart assets are present.')
