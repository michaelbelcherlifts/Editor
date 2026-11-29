# Every creator-study attribute against reach, within creator (docs/techniques/scoreboard.md).
# Run from the repo root: uv run --with numpy --with scipy python data/creator-study/scripts/scoreboard.py
import json,glob,ast,numpy as np
from scipy.stats import spearmanr, rankdata
from collections import defaultdict
rows=[]
for f in glob.glob('data/creator-study/records/*.json'):
    d=json.load(open(f)); a=d['attributes']; a=ast.literal_eval(a) if isinstance(a,str) else a
    r=d.get('reach_vs_creator_median')
    if r in (None,'','None') or d.get('format')!='short': continue
    a=dict(a); a['c']=d['creator']; a['reach']=float(r); rows.append(a)
by=defaultdict(list)
for r in rows: by[r['c']].append(r)
skip={'reach','scanned_seconds','vertical','has_transcript','speech_v'}
out=[]
for k in rows[0]:
    if k in skip or not isinstance(rows[0][k],(int,float)): continue
    X=[];Y=[]
    for c,rs in by.items():
        rs=[r for r in rs if isinstance(r.get(k),(int,float))]
        if len(rs)<5: continue
        X+=list(rankdata([r[k] for r in rs])/len(rs)); Y+=list(rankdata([r['reach'] for r in rs])/len(rs))
    if len(X)<100 or np.std(X)==0: continue
    rho,p=spearmanr(X,Y); out.append((p,rho,k,len(X)))
for p,rho,k,n in sorted(out): print(f"| `{k}` | {rho:+.2f} | {p:.3f} | {n} |")
