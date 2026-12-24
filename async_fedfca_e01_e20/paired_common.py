"""Matched worker-side contributions and common itemset projection."""
import ast, json, math, sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'source'
sys.path[:0]=[str(SRC),str(SRC/'core')]
from benchmark_section8 import choose_rows,partition,support,raw_oracle,closed,stab,rr,M,K
from aggregator import reconstruct
EPS=0.2
MIN_SUP=.1
CANDS=np.array([a for a in range(1,K) if a.bit_count()<=2],dtype=np.int64)
CSET=set(map(int,CANDS))

def encoded(x):
    return json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False).encode()

def make_parts(n,labels,p,mode,seed,ds):
    if ds!='wine' and p<=n:return partition(n,labels,p,mode,seed)
    rng=np.random.default_rng(seed);perm=rng.permutation(n)
    if mode=='IID':return list(np.array_split(perm,p))
    groups=[[] for _ in range(p)]
    for label in np.unique(labels):
        ids=perm[labels[perm]==label]
        for obj,g in zip(ids,rng.choice(p,len(ids),p=rng.dirichlet(np.full(p,.2)))):groups[g].append(int(obj))
    return [np.array(g,dtype=np.int64) for g in groups]

def sanitize(x,seed,provider):
    return rr(x,EPS,seed*100000+provider)

def contribution(provider,ids,rows,seed):
    ids=np.asarray(ids,dtype=np.int64);noisy=sanitize(np.asarray(rows,dtype=np.int64),seed,provider)
    s=support(noisy);st=stab(s)
    # Identical payload for both kernels. Object identifiers are experimental
    # pseudonyms, not a privacy claim. The async kernel only uses support counts.
    concepts=[[int(a),[int(i)+1 for i in ids[(noisy&a)==a]],float(st[a])] for a in np.flatnonzero(closed(s))]
    return dict(provider=int(provider),n=int(len(ids)),concepts=concepts)

def pred(s,n):
    return {int(q) for q in CANDS if s[q]>=math.ceil(n*MIN_SUP)} if n else set()

def score(out,truth):
    tp=len(out&truth);precision=tp/len(out) if out else float(not truth);recall=tp/len(truth) if truth else float(not out)
    return precision,recall,2*precision*recall/(precision+recall) if precision+recall else 0

def original_class():
    file=SRC/'original_fedfca_core.py'
    tree=ast.parse(file.read_text())
    node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Aggregator')
    env={}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(file),'exec'),env)
    return env['Aggregator']

def to_original(message):
    if not message['n']:return []
    return [((frozenset(e),frozenset(j+1 for j in range(M) if a&(1<<j))),st) for a,e,st in message['concepts']]

def original_details(cls,local,n):
    if not n:return np.zeros(K),[],0
    agg=cls.__new__(cls);agg.global_lattice=[]
    output=agg.compute_global_lattice(local)
    ext={q:set() for q in CSET}
    for (e,intent),st in output:
        a=sum(1<<(j-1) for j in intent)
        for q in ext:
            if a&q==q:ext[q].update(e)
    s=np.zeros(K);s[0]=n
    for q,e in ext.items():s[q]=len(e)
    return s,[float(st) for (_,intent),st in output],len(output)

def original_publish(cls,local,n):
    s,st,count=original_details(cls,local,n)
    return pred(s,n),count

def async_accept(state,message):
    pairs=[[a,len(e)] for a,e,_ in message['concepts']]
    state+=reconstruct(pairs,M,message['n'])
