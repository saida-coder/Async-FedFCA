"""Reconstruct checkpoint outputs from exactness checks and independent oracles."""
import argparse
from pathlib import Path
import numpy as np,pandas as pd
from paired_common import *
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--system',required=True);a=ap.parse_args()
    d=Path(a.system);q=pd.read_csv(d/'checkpoints.csv');key=['dataset','partition','providers','seed'];cls=original_class()
    full,_=choose_rows(SRC/'source');data={}
    for ds,(r,l) in full.items():
        n=int(pd.read_csv(d/'cases.csv').query('dataset==@ds').n.iloc[0]);ids=np.random.default_rng(2026).choice(len(r),n,replace=False);data[ds]=(r[ids],l[ids])
    out=[]
    for (ds,dist,p,seed),g in q.groupby(key):
        rows,labels=data[ds];parts=make_parts(len(rows),labels,p,dist,seed,ds);noisy=np.empty_like(rows)
        for i,z in enumerate(parts):noisy[z]=sanitize(rows[z],seed,i)
        final=pred(raw_oracle(noisy),len(rows));rawfinal=pred(raw_oracle(rows),len(rows))
        seen=[];local=[]
        for j,new in enumerate(np.array_split(np.random.default_rng(seed).permutation(p),8),1):
            seen.extend(map(int,new));ids=np.concatenate([parts[i] for i in seen]);truth=pred(raw_oracle(noisy[ids]),len(ids));sub=g[g.checkpoint==j]
            need_actual=(sub.exact_sanitized==0).any()
            if need_actual:
                local=[]
                for i in seen:
                    if len(parts[i]):local.extend(to_original(contribution(i,parts[i],rows[parts[i]],seed)))
                legacy,_=original_publish(cls,local,len(ids))
            for r in sub.itertuples():
                observed=truth if r.exact_sanitized==1 else legacy
                _,_,f=score(observed,final);_,_,fr=score(observed,rawfinal)
                out.append(dict(dataset=ds,partition=dist,providers=p,seed=seed,method=r.method,checkpoint=j,coverage=len(ids)/len(rows),f1_vs_final_sanitized=f,f1_vs_final_raw=fr,cumulative_runtime_ms=float(g[(g.method==r.method)&(g.checkpoint<=j)].runtime_ms.sum())))
    df=pd.DataFrame(out);assert len(df)==len(q);df.to_csv(d/'convergence.csv',index=False)
if __name__=='__main__':main()
