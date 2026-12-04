"""Reconcile the frozen manifest, original JPEG bytes and published case verdicts."""
import collections,hashlib,json,sys
from pathlib import Path
stock=set(range(1,51))
a={12,16,19,26,30}
a.update(int(x) for x in sys.argv[1:])
reports={1:[1,2],2:[4,5],3:[6],4:[3,7],5:[8,9,10],6:[11,12,13],7:list(range(14,19)),8:[19,20]}
reports.update({i:list(range(21+2*(i-9),23+2*(i-9))) for i in range(9,24)})
owner={}
for r,nums in reports.items():
 for n in nums:
  assert n not in owner
  owner[n]=r
assert set(owner)==stock
raw=Path('dataset/F01_COHORT_50.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='fff2aa01f24a577491844f372966953ac58f119358a5b0cfc0fa7e71ca1166d5'
m=json.loads(raw);g=list(m['class_balance'])
fixtures=sorted(m['fixtures'],key=lambda f:(f['slot'],g.index(f['group'])))
rows=[]
for n,f in enumerate(fixtures,1):
 file=Path('dataset/frozen_photos')/f['photo']
 assert hashlib.sha256(file.read_bytes()).hexdigest()==f['sha256'],file
 rows.append(dict(order=n,photo=f['photo'],group=f['group'],title=f['title'],sha256=f['sha256'],verdict='accept' if n in a else 'reject',source_report=f'RESULTS-{owner[n]:03}.md'))
assert len(rows)==len(set(r['photo'] for r in rows))==50
counts={k:dict(collections.Counter(r['verdict'] for r in rows if r['group']==k)) for k in g}
summary={'total':len(rows),'accepted':len(a),'rejected':50-len(a),'untested':0,'target':m['acceptance_goal'],'accepted_ids':sorted(a),'per_group':counts}
print(summary)
Path('FINAL-STOCK-LEDGER.json').write_text(json.dumps({'summary':summary,'cases':rows},ensure_ascii=False,indent=2)+'\n')
