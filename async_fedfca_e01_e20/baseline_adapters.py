"""Controlled federated frequent-itemset runtime pilot.
All six curves are measured implementations/components, not six upstream systems.
See README for adaptations, differing privacy mechanisms, and limits.
"""
import argparse, ast, csv, io, itertools, json, math, os, platform, random, sys, time, hashlib
from types import SimpleNamespace
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent;SRC=ROOT/'source'
sys.path[:0]=[str(SRC),str(SRC/'core')]
from benchmark_section8 import choose_rows,partition,support,raw_oracle,closed,stab,rr,M,K
from protocol import local_summary
from aggregator import reconstruct
P=[50,100,150,200,250];SEEDS=range(42,47); EPS=0.2; MIN_SUP=.1; MAX_ROWS=512
CANDS=np.array([a for a in range(1,K) if a.bit_count()<=2],dtype=np.int64)
METHODS=['fedfpm_notebook','fedfim_notebook','feddp_fpm_reference','original_fedfca_kernel','sync_fedfca_rebuild','async_fedfca']
def load_nodes(source,names,env):
    tree=ast.parse(source)
    nodes=[x for x in tree.body if isinstance(x,(ast.ClassDef,ast.FunctionDef)) and x.name in names]
    assert {x.name for x in nodes}==set(names)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'notebook_functions','exec'),env)
    return env
def notebook_cell(name,i):
    return ''.join(json.loads((SRC/name).read_text())['cells'][i]['source'])
fpm=load_nodes(notebook_cell('FedFPM (1).ipynb',0),
    ['ItemDataSet','sampleClients','printRound','Args','FfpaHandler'],
    dict(np=np,random=random,math=math,defaultdict=defaultdict,print=lambda *args,**kw:None))
class BoolList:
    @staticmethod
    def bitarray(seq):return list(seq)
fim=load_nodes(notebook_cell('FedFImvfinale.ipynb',0),['Itemset','ItemClient','ItemDataSet'],dict(np=np))
# Use the same externally bit-RR-perturbed data as the FCA variants, not the
# notebook's present-only removal mechanism (which is not full binary RR).
# All other NegFIN tree/threshold code remains the supplied notebook version.
fim.update(dict(math=math,np=np,random=random,datetime=datetime,bitarray=BoolList(),open=lambda *args,**kw:io.StringIO()))
src=notebook_cell('FedFImvfinale.ipynb',3).replace('draw = np.random.random_sample()','draw = 1.0')
load_nodes(src,['BMCTreeNode','clean_BMC_tree','FrequentItemsetTreeNode','NegFIN','Args'],fim)
orig=load_nodes((SRC/'original_fedfca_core.py').read_text(),['Aggregator'],{})
def to_items(mask):return tuple(j for j in range(M) if int(mask)&(1<<j))
ITEMS=[to_items(i) for i in range(K)]
def mask(itemset):return sum(1<<int(j) for j in set(itemset))
def pred(s,n):return set(int(i) for i in CANDS[s[CANDS]>=math.ceil(n*MIN_SUP)])
def metric(out,truth):
    tp=len(out&truth);p=tp/len(out) if out else float(not truth);r=tp/len(truth) if truth else float(not out);return p,r,2*p*r/(p+r) if p+r else 0
def wine_partition(n,labels,p,mode,seed):
    rng=np.random.default_rng(seed);perm=rng.permutation(n)
    if mode=='IID':return list(np.array_split(perm,p))
    parts=[[] for _ in range(p)]
    for label in np.unique(labels):
        ids=perm[labels[perm]==label]
        for obj,g in zip(ids,rng.choice(p,size=len(ids),p=rng.dirichlet(np.full(p,.2)))):parts[g].append(int(obj))
    return [np.asarray(g,dtype=np.int64) for g in parts]
def original_local(rows,ids):
    s=support(rows[ids]);st=stab(s)
    return [((frozenset(int(i)+1 for i in ids[(rows[ids]&a)==a]),
               frozenset(j+1 for j in range(M) if a&(1<<j))),float(st[a])) for a in np.flatnonzero(closed(s))]
def original_mine(payload,n):
    a=orig['Aggregator'].__new__(orig['Aggregator']);a.global_lattice=[]
    result=a.compute_global_lattice(payload)
    # Derive support from the union of original-kernel output extents that
    # imply each itemset. This is an adapter, not claimed exact.
    ext={int(q):set() for q in CANDS}
    for (e,intent),st in result:
        a=mask(j-1 for j in intent)
        for q in CANDS:
            if a&int(q)==int(q):ext[int(q)].update(e)
    threshold=math.ceil(n*MIN_SUP)
    return {q for q,e in ext.items() if len(e)>=threshold}
# Public complete prefix tree over the schema: node mask removes largest bit
# to obtain parent. All paths are materialized to avoid leaking the tree shape.
DEPTH=np.array([i.bit_count() for i in range(K)])
PARENT=np.array([i^(1<<(i.bit_length()-1)) if i else 0 for i in range(K)])
LEVELS=[np.flatnonzero(DEPTH==d) for d in range(M+1)]
BUDGET=EPS*np.exp(-.55*np.arange(M));BUDGET/=np.exp(-.55*np.arange(M)).sum()
def dp_tree(rows,rng):
    if not len(rows):return np.zeros(K,dtype=float)
    z=np.bincount(rows,minlength=K).astype(float)
    for d in range(M,0,-1):
        ix=LEVELS[d];np.add.at(z,PARENT[ix],z[ix])
    # add/remove-record sensitivity one at each depth; root size treated public.
    for d in range(1,M+1):
        ix=LEVELS[d];z[ix]+=rng.laplace(0,1/BUDGET[d-1],len(ix));z[ix]=np.maximum(z[ix],0)
        totals=np.bincount(PARENT[ix],weights=z[ix],minlength=K)
        z[ix]*=np.minimum(1,z[PARENT[ix]]/np.maximum(totals[PARENT[ix]],1e-15))
    children=np.bincount(PARENT[1:],weights=z[1:],minlength=K)
    hist=np.maximum(z-children,0)
    for j in range(M):
        b=1<<j;q=hist.reshape(-1,2*b);q[:,:b]+=q[:,b:]
    return hist
def fpm_mine(rows,groups,seed):
    # Notebook's flat transactions are collected as logical client responses;
    # here all rows and all candidates are queried, with correct denominator.
    records=[ITEMS[int(rows[r])] for g in groups for r in g]
    data=fpm['ItemDataSet'](records)
    args=fpm['Args'](MIN_SUP,EPS);args.num_participants=len(records);args.max_rounds=2;args.num_candidate=36
    random.seed(seed);np.random.seed(seed)
    h=fpm['FfpaHandler'](args,data);h.k=math.ceil(len(records)*MIN_SUP)
    return {mask(q) for q in h.run() if 0<len(q)<=2}
def fim_mine(noisy,groups,seed):
    data=fim['ItemDataSet']()
    for g in groups:
        c=fim['ItemClient']()
        for r in g:c.add_line(fim['Itemset'](ITEMS[int(noisy[r])]))
        data.add_line(c)
    args=fim['Args'](.2,MIN_SUP,len(groups),EPS,data);random.seed(seed)
    solver=fim['NegFIN'](args,data);solver.runAlgorithm()
    return {mask(x['data']) for x in solver.FPs if 0<len(x['data'])<=2}
def run_method(method,rows,parts,order,checkpoints,seed):
    t=time.perf_counter_ns()
    noisy=rr(rows,EPS,seed+18061) if method in ('fedfim_notebook','original_fedfca_kernel','sync_fedfca_rebuild','async_fedfca') else None
    init_ms=(time.perf_counter_ns()-t)/1e6
    rng=np.random.default_rng(seed+23083)
    state=np.zeros(K,dtype=float if method=='feddp_fpm_reference' else np.int64)
    payload=[];seen=[];out=[]
    for j,group in enumerate(checkpoints):
        seen.extend([int(i) for i in group]);groups=[parts[i] for i in seen];n=sum(len(x) for x in groups)
        if n==0: # all-empty initial prefix, possible only in sparse partition
            out.append((0.,set(),0));continue
        t=time.perf_counter_ns()
        if method=='fedfpm_notebook':result=fpm_mine(rows,groups,seed*100+j)
        elif method=='fedfim_notebook':result=fim_mine(noisy,groups,seed*100+j)
        elif method=='feddp_fpm_reference':
            # Work only on newly available provider contributions.
            for i in group:state+=dp_tree(rows[parts[i]],rng)
            result=pred(state,n)
        elif method=='original_fedfca_kernel':
            for i in group:
                if len(parts[i]):payload.extend(original_local(noisy,parts[i]))
            result=original_mine(payload,n)
        elif method in ('sync_fedfca_rebuild','async_fedfca'):
            for i in group:
                g=parts[i];summary=local_summary(noisy[g].tolist(),M);payload.append((summary,len(g)))
                if method=='async_fedfca':state+=reconstruct(summary,M,len(g))
            if method=='sync_fedfca_rebuild':
                state=np.zeros(K,dtype=np.int64)
                for summary,num in payload:state+=reconstruct(summary,M,num)
            result=pred(state,n)
        else:raise ValueError(method)
        ms=(time.perf_counter_ns()-t)/1e6
        if method in ('sync_fedfca_rebuild','async_fedfca'):
            # Exact relative to identical sanitized input (outside timer).
            assert np.array_equal(state,raw_oracle(noisy[np.concatenate(groups)]))
        assert result<=set(CANDS)
        out.append((ms,result,n))
    return init_ms,out
def run_case(rows,labels,ds,p,part,seed):
    parts=wine_partition(len(rows),labels,p,part,seed) if p>len(rows) or ds=='wine' else partition(len(rows),labels,p,part,seed)
    assert sorted(np.concatenate(parts).tolist())==list(range(len(rows)))
    order=np.random.default_rng(seed).permutation(p);checkpoints=np.array_split(order,8)
    truth=[];seen=[]
    for group in checkpoints:
        seen.extend([int(i) for i in group]);ids=np.concatenate([parts[i] for i in seen]);truth.append(pred(raw_oracle(rows[ids]),len(ids)) if len(ids) else set())
    all_runs=[];checkrows=[];outputs={}
    for method in METHODS[seed%len(METHODS):]+METHODS[:seed%len(METHODS)]:
        init,cp=run_method(method,rows,parts,order,checkpoints,seed)
        outputs[method]=cp
        for j,(ms,out,n) in enumerate(cp):
            pp,rec,f=metric(out,truth[j]);checkrows.append(dict(dataset=ds,partition=part,providers=p,seed=seed,method=method,checkpoint=j+1,n=n,runtime_ms=ms,predicted=len(out),truth=len(truth[j]),precision=pp,recall=rec,f1=f,exact_raw=int(out==truth[j])))
        pp,rec,f=metric(cp[-1][1],truth[-1])
        all_runs.append(dict(dataset=ds,partition=part,providers=p,active_providers=sum(len(g)>0 for g in parts),seed=seed,method=method,n=len(rows),attributes=M,minsup=MIN_SUP,epsilon_parameter=EPS,checkpoints=8,total_ms=init+sum(x[0] for x in cp),privacy_preparation_ms=init,final_precision=pp,final_recall=rec,final_f1=f,exact_raw=int(cp[-1][1]==truth[-1])))
    assert [x[1] for x in outputs['sync_fedfca_rebuild']]==[x[1] for x in outputs['async_fedfca']]
    return all_runs,checkrows
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--smoke',action='store_true');ap.add_argument('--max-rows',type=int,default=MAX_ROWS);a=ap.parse_args()
    full,meta=choose_rows(SRC/'source');data={}
    for ds,(r,l) in full.items():
        ids=np.random.default_rng(2026).choice(len(r),min(len(r),a.max_rows),replace=False);data[ds]=(r[ids],l[ids])
    for m in meta:m.update(benchmark_objects=len(data[m['dataset']][0]),sampling_seed=2026,max_rows=a.max_rows)
    (ROOT/'datasets.json').write_text(json.dumps(meta,indent=2))
    (ROOT/'environment.json').write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),numpy=np.__version__,cpu_count=os.cpu_count(),mode='single host sequential logical providers; measured CPU-side wall clock; no physical network/crypto',max_rows=a.max_rows),indent=2))
    cases=list(itertools.product(data,P,['IID','Non-IID'],SEEDS))
    if a.smoke:cases=[('wine',250,'Non-IID',42),('chess',50,'IID',42),('synthetic',250,'IID',42)]
    suffix='_smoke' if a.smoke else '';start=time.monotonic()
    with (ROOT/f'cases{suffix}.csv').open('w',newline='') as f,(ROOT/f'checkpoints{suffix}.csv').open('w',newline='') as g:
        cw=pw=None
        for i,(ds,p,part,seed) in enumerate(cases,1):
            d,cp=run_case(*data[ds],ds,p,part,seed)
            if cw is None:cw=csv.DictWriter(f,fieldnames=list(d[0]));cw.writeheader();pw=csv.DictWriter(g,fieldnames=list(cp[0]));pw.writeheader()
            cw.writerows(d);pw.writerows(cp);f.flush();g.flush()
            print(f'{i}/{len(cases)} {ds} {part} P={p} seed={seed} {time.monotonic()-start:.1f}s',flush=True)
    print(f'PASS {len(cases)} matched configs; {len(cases)*len(METHODS)} measured runtimes; {len(cases)*len(METHODS)*8} utility evaluations',flush=True)
if __name__=='__main__':main()
