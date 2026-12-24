"""Executed common-output quality evaluation. Baseline variants explicitly qualified."""
import argparse,csv,itertools,json,math,random,time
from pathlib import Path
import numpy as np
from paired_common import *
import baseline_adapters as B
from benchmark_section8 import globalstab
from collections import defaultdict
METHODS=['fedfpm_notebook','fedfim_notebook','feddp_fpm_reference','fedfca_original_kernel','async_fedfca','sync_fedfca_rebuild']
EPS_GRID=[EPS,.5,1.,2.,4.,8.]
SUPPORT_GRID=(.10,.20,.30,.40,.50)

def defined_score(out,truth):
    # Two empty sets are not evidence of successful discovery.
    if not out and not truth:return (float('nan'),)*3
    tp=len(out&truth);p=tp/len(out) if out else 0.;r=tp/len(truth) if truth else 0.
    return p,r,2*p*r/(p+r) if p+r else 0.

def evaluate_support_grid(s,out,raw,n):
    vals=[]
    for threshold in SUPPORT_GRID:
        limit=math.ceil(n*threshold-1e-12)
        # Preserve the published adapter output; evaluate at higher thresholds using returned estimates.
        detected={q for q in out if s[q]>=limit} if threshold>MIN_SUP else out
        reference={q for q in CAND if raw[q]>=limit}
        p,r,f=defined_score(detected,reference)
        vals.append(dict(minimum_support=threshold,precision=p,recall=r,f1=f,predicted_itemsets=len(detected),true_itemsets=len(reference),true_negatives=len(CANDSET-(detected|reference)),false_positives=len(detected-reference),false_negatives=len(reference-detected),true_positives=len(detected&reference)))
    return vals
CAND=list(map(int,CANDS));CANDSET=set(CAND)
# Capture per-candidate estimates without changing the supplied FFPA algorithm.
ffpa_src=B.notebook_cell('FedFPM (1).ipynb',0).replace('self.accepted = set()','self.accepted = set()\n        self.estimates = {}').replace('est_supports[candi] = est','est_supports[candi] = est\n                self.estimates[candi] = est')
B.load_nodes(ffpa_src,['FfpaHandler'],B.fpm)

def fpm_est(rows,groups,seed,eps):
    records=[B.ITEMS[int(rows[r])] for g in groups for r in g]
    data=B.fpm['ItemDataSet'](records);args=B.fpm['Args'](MIN_SUP,eps)
    args.num_participants=len(records);args.max_rounds=2;args.num_candidate=36
    random.seed(seed);np.random.seed(seed)
    h=B.fpm['FfpaHandler'](args,data);h.k=math.ceil(len(records)*MIN_SUP)
    out={B.mask(q) for q in h.run() if 0<len(q)<=2}
    s=np.zeros(K);s[0]=len(records)
    for q,x in h.estimates.items():
        m=B.mask(q)
        if m in CANDSET:s[m]=np.clip(x,0,len(records))
    return s,out

def fim_est(noisy,groups,seed,eps):
    data=B.fim['ItemDataSet']()
    for g in groups:
        c=B.fim['ItemClient']()
        for r in g:c.add_line(B.fim['Itemset'](B.ITEMS[int(noisy[r])]))
        data.add_line(c)
    args=B.fim['Args'](.2,MIN_SUP,len(groups),eps,data);random.seed(seed)
    solver=B.fim['NegFIN'](args,data);solver.runAlgorithm()
    out=set();s=np.zeros(K);s[0]=len(noisy)
    for x in solver.FPs:
        q=B.mask(x['data'])
        if q in CANDSET:out.add(q);s[q]=float(x['support'])*len(noisy)
    return s,out

def dp_est(rows,groups,seed,eps):
    B.BUDGET=eps*np.exp(-.55*np.arange(M));B.BUDGET/=np.exp(-.55*np.arange(M)).sum()
    rng=np.random.default_rng(seed+23083)
    s=np.sum([B.dp_tree(rows[g],rng) for g in groups],axis=0)
    s=np.clip(s,0,len(rows));s[0]=len(rows)
    return s,pred(s,len(rows))

def rules(s,n,frequent):
    r={}
    for i in range(M):
        for j in range(M):
            if i==j:continue
            x,y=1<<i,1<<j;q=x|y
            if q not in frequent or s[x]<=0 or s[y]<=0:continue
            co=min(1.,s[q]/s[x]);sup=s[q]/n;li=co/(s[y]/n)
            if sup>=MIN_SUP and co>=.6:r[(i,j)]=(float(sup),float(co),float(li))
    return r

def run_case(cls,rows,labels,ds,p,dist,seed,eps):
    groups=make_parts(len(rows),labels,p,dist,seed,ds);n=len(rows)
    noisy=np.empty_like(rows)
    for i,g in enumerate(groups):noisy[g]=rr(rows[g],eps,seed*100000+i)
    raw=raw_oracle(rows);san=raw_oracle(noisy);truth=pred(raw,n);truth_rules=rules(raw,n,truth)
    local=[];async_s=np.zeros(K,dtype=np.int64);payload=[]
    for i,g in enumerate(groups):
        if len(g):
            s=support(noisy[g]);st=stab(s)
            msg=dict(provider=i,n=len(g),concepts=[[int(a),[int(x)+1 for x in g[(noisy[g]&a)==a]],float(st[a])] for a in np.flatnonzero(closed(s))])
            local.extend(to_original(msg));async_accept(async_s,msg);payload.append(msg)
    assert np.array_equal(async_s,san)
    orig,_,_=original_details(cls,local,n)
    # Actual synchronous full rebuild from the same provider messages.
    sync_s=np.zeros(K,dtype=np.int64)
    for msg in payload:async_accept(sync_s,msg)
    assert np.array_equal(sync_s,san)
    results={METHODS[0]:fpm_est(rows,groups,seed,eps),METHODS[1]:fim_est(noisy,groups,seed,eps),
             METHODS[2]:dp_est(rows,groups,seed,eps),METHODS[3]:(orig,pred(orig,n)),METHODS[4]:(async_s,pred(async_s,n)),METHODS[5]:(sync_s,pred(sync_s,n))}
    records=[];support_rows=[];rule_rows=[];threshold_rows=[]
    for method,(s,out) in results.items():
        delta=(s[CANDS]-raw[CANDS])/n;pr,re,f=defined_score(out,truth);rp,rr_,rf=defined_score(set(rules(s,n,out)),set(truth_rules));rs=rules(s,n,out);shared=set(rs)&set(truth_rules)
        confidence_error=float(np.mean([abs(rs[k][1]-truth_rules[k][1]) for k in shared])) if shared else float('nan')
        lift_error=float(np.mean([abs(rs[k][2]-truth_rules[k][2]) for k in shared])) if shared else float('nan')
        rule_support_error=float(np.mean([abs(rs[k][0]-truth_rules[k][0]) for k in shared])) if shared else float('nan')
        base=dict(dataset=ds,providers=p,partition=dist,seed=seed,epsilon_parameter=eps,method=method,n=n,active_providers=sum(bool(len(g)) for g in groups),execution_mode='native-compute')
        grid=evaluate_support_grid(s,out,raw,n)
        threshold_rows.extend(dict(**base,**row) for row in grid)
        means={metric:float(np.nanmean([row[metric] for row in grid])) if any(np.isfinite(row[metric]) for row in grid) else float('nan') for metric in ('precision','recall','f1')}
        records.append(dict(**base,**means,precision_at_010=pr,recall_at_010=re,f1_at_010=f,defined_thresholds=sum(np.isfinite(row['f1']) for row in grid),rule_both_empty=int(not rs and not truth_rules),mae=float(np.abs(delta).mean()),mse=float((delta**2).mean()),rmse=float(np.sqrt((delta**2).mean())),predicted_itemsets=len(out),true_itemsets=len(truth),rule_precision=rp,rule_recall=rr_,rule_f1=rf,predicted_rules=len(rs),true_rules=len(truth_rules),matched_rules=len(shared),matched_rule_support_mae=rule_support_error,matched_rule_confidence_mae=confidence_error,matched_rule_lift_mae=lift_error))
        for q in CAND:support_rows.append(dict(**base,mask=q,estimated_support=float(s[q]/n),raw_support=float(raw[q]/n),sanitized_support=float(san[q]/n),predicted=int(q in out),truth=int(q in truth)))
        for i,j in sorted(set(rs)|set(truth_rules)):
            k=(i,j);a=rs.get(k,(float('nan'),)*3);b=truth_rules.get(k,(float('nan'),)*3)
            rule_rows.append(dict(**base,antecedent=i,consequent=j,predicted=int(k in rs),truth=int(k in truth_rules),estimated_support=a[0],estimated_confidence=a[1],estimated_lift=a[2],raw_support=b[0],raw_confidence=b[1],raw_lift=b[2]))
    return [records,support_rows,rule_rows,threshold_rows]

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='results/quality');ap.add_argument('--max-rows',type=int,default=512);ap.add_argument('--smoke',action='store_true');a=ap.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    full,meta=choose_rows(SRC/'source');data={}
    for ds,(r,l) in full.items():
        ids=np.random.default_rng(2026).choice(len(r),min(len(r),a.max_rows) if a.max_rows else len(r),replace=False);data[ds]=(r[ids],l[ids])
    cls=original_class()
    cases=list(itertools.product(data,[50,100,150,200,250],['IID','Non-IID'],range(42,47),[EPS]))
    cases+=list(itertools.product(data,[150],['IID','Non-IID'],range(42,47),[e for e in EPS_GRID if e!=EPS]))
    if a.smoke:cases=[('wine',250,'Non-IID',42,EPS),('chess',50,'IID',42,EPS),('synthetic',150,'IID',42,.5)]
    (out/'environment.json').write_text(json.dumps(dict(mode='native-compute inside container' if Path('/.dockerenv').exists() else 'native-compute',smoke=a.smoke,nominal_epsilon=EPS,privacy_grid=EPS_GRID,support_grid=SUPPORT_GRID,quality_score='mean across predefined support thresholds; undefined both-empty excluded; epsilon never pooled',privacy_providers=150,max_rows=a.max_rows),indent=2))
    files=[(out/x).open('w',newline='') for x in ['quality.csv','support_estimates.csv','rule_estimates.csv','support_thresholds.csv']]
    writers=[None]*4;start=time.monotonic()
    try:
        for i,(ds,p,dist,seed,eps) in enumerate(cases,1):
            data_rows=run_case(cls,*data[ds],ds,p,dist,seed,eps)
            for j,z in enumerate(data_rows):
                if not z:continue
                if writers[j] is None:writers[j]=csv.DictWriter(files[j],fieldnames=list(z[0]));writers[j].writeheader()
                writers[j].writerows(z);files[j].flush()
            print(f'{i}/{len(cases)} {ds} {dist} P={p} seed={seed} eps={eps} {time.monotonic()-start:.1f}s',flush=True)
    finally:
        for f in files:f.close()
    print(f'PASS {len(cases)} matched configurations x {len(METHODS)} methods',flush=True)
if __name__=='__main__':main()
