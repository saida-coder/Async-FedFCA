"""Supplement: measured, fixed-schema support experiments; no Docker/network simulation claims.
Usage: python benchmark_section8.py --source ../original_fedfca/fedfca-framework-main --core ../async_fedfca_real --out results
"""
import argparse,csv,hashlib,itertools,json,math,os,platform,random,sys,time,tracemalloc
from pathlib import Path
import numpy as np
from sklearn.datasets import load_breast_cancer,load_wine,load_digits
M=8; K=1<<M; MASK=np.arange(K); BITS=1<<np.arange(M); SEEDS=range(42,47)
PROVIDERS=[50,100,150,200,250]; BUDGETS=[.1,.3,.5,.7,.9,1,3,5,7,9]
# Stable exact inclusion-exclusion over subsets of absent attributes.
START=[]; SX=[]; SY=[]; SIGN=[]
for x in range(K):
    START.append(len(SX))
    for y in range(K):
        if y&x==x:
            SX.append(x);SY.append(y);SIGN.append((-1)**((x^y).bit_count()))
SX=np.array(SX); SY=np.array(SY);SIGN=np.array(SIGN);START=np.array(START)
def support(rows):
    s=np.bincount(np.asarray(rows,dtype=np.int64),minlength=K)
    for bit in BITS:
        a=s.reshape(-1,2*bit);a[:,:bit]+=a[:,bit:]
    return s
def raw_oracle(rows): return np.array([np.count_nonzero((rows&a)==a) for a in MASK])
def closed(s):
    c=np.ones(K,dtype=bool)
    for b in BITS:
        ii=MASK[(MASK&b)==0];c[ii]&=s[ii]!=s[ii|b]
    return c
def stab(s):
    terms=SIGN*np.exp2(np.maximum(-1074,s[SY]-s[SX]).astype(float))
    v=np.add.reduceat(terms,START)
    return np.clip(v,0,1)
def globalstab(s):
    c=closed(s);return float(stab(s)[c].mean())
def scores(s,t):
    a,b=closed(s),closed(t); z=(a&b).sum();p=z/a.sum();r=z/b.sum()
    d=s/max(s[0],1)-t/max(t[0],1)
    return dict(precision=p,recall=r,f1=2*p*r/(p+r) if p+r else 0,jaccard=z/(a|b).sum(),mae=np.abs(d).mean(),mse=(d*d).mean(),rmse=np.sqrt((d*d).mean()),stability=globalstab(s))
def choose_rows(src):
    data={}; metadata=[]
    for name in ('chess','mushroom'):
        p=src/'prepared_federated_datasets'/'_raw_data'/f'{name}_example.dat'
        tx=[set(map(int,line.split())) for line in p.read_text().splitlines() if line.strip()]
        universe=sorted(set.union(*tx));attrs=sorted(universe,key=lambda a:(abs(sum(a in t for t in tx)/len(tx)-.5),a))[:M]
        rows=np.array([sum(1<<j for j,a in enumerate(attrs) if a in t) for t in tx],np.int64)
        data[name]=(rows,(rows&1));metadata.append(dict(dataset=name,objects=len(rows),original_features=len(universe),projected_features=M,features=attrs,source=str(p.relative_to(src)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    for name,loader in [('wine',load_wine),('wisconsin',load_breast_cancer),('digits',load_digits)]:
        d=loader();x=np.asarray(d.data); sel=np.argsort(-x.std(axis=0),kind='stable')[:M] if name=='digits' else np.arange(M);med=np.median(x[:,sel],axis=0);a=x[:,sel]>med
        rows=(a@BITS).astype(np.int64);data[name]=(rows,d.target);metadata.append(dict(dataset=name,objects=len(rows),original_features=x.shape[1],projected_features=M,features=sel.tolist(),thresholds=med.tolist(),source=f'sklearn.datasets.{loader.__name__}'))
    rng=np.random.default_rng(2026);rows=((rng.random((10000,M))<.35)@BITS).astype(np.int64);data['synthetic']=(rows,rows&1);metadata.append(dict(dataset='synthetic',objects=len(rows),original_features=M,projected_features=M,source='Bernoulli(.35), seed 2026'))
    return data,metadata
def partition(n,labels,p,mode,seed,alpha=.2):
    rng=np.random.default_rng(seed);perm=rng.permutation(n); parts=[[int(i)] for i in perm[:p]]
    remaining=perm[p:]
    if mode=='IID':
        for j,a in enumerate(np.array_split(remaining,p)):parts[j].extend(a.tolist())
    else:
        for label in np.unique(labels):
            ids=remaining[labels[remaining]==label];assign=rng.choice(p,len(ids),p=rng.dirichlet(np.full(p,alpha)))
            for i,g in zip(ids,assign):parts[g].append(int(i))
    return [np.asarray(g,dtype=np.int64) for g in parts]
def rr(rows,eps,seed):
    rng=np.random.default_rng(seed);flips=(rng.random((len(rows),M))<1/(1+np.exp(eps)))@BITS
    return rows^flips.astype(np.int64)
def rows_metrics(d,**kw):return {**kw,**d}
def write(path,rows):
    if not rows:return
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def filtered(s,theta):
    # Restricted reporting retains exact local support for released intents;
    # this approximate lower bound is NOT passed to the exact service.
    c=closed(s); keep=c&(stab(s)>=theta);keep[-1]=True
    a=np.where(keep,s,0)
    for b in BITS:
        z=a.reshape(-1,2*b);np.maximum(z[:,:b],z[:,b:],out=z[:,:b])
    a[0]=s[0]
    return a,int(keep.sum())
def rulelist(s,conf,minsup=.05):
    n=int(s[0]);out={}
    if not n:return out
    for i in range(M):
        for j in range(M):
            if i==j:continue
            a,b,ab=s[1<<i],s[1<<j],s[(1<<i)|(1<<j)]
            if a>0 and b>0 and ab/n>=minsup and ab/a>=conf:out[(i,j)]=(ab/n,ab/a,ab*n/(a*b))
    return out
def setscore(a,b):
    inter=len(a&b);P=inter/len(a) if a else float(not b);R=inter/len(b) if b else float(not a)
    return P,R,2*P*R/(P+R) if P+R else 0
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',required=True);ap.add_argument('--core',required=True);ap.add_argument('--out',default='results');ap.add_argument('--skip',nargs='*',default=[]);a=ap.parse_args();sys.path.insert(0,str(Path(a.core).resolve()))
    from protocol import local_summary,encode,digest_payload
    from aggregator import reconstruct,publication
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True);data,metadata=choose_rows(Path(a.source));(out/'datasets.json').write_text(json.dumps(metadata,indent=2));(out/'environment.json').write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),numpy=np.__version__,processor=platform.processor(),cpu_count=os.cpu_count(),seeds=list(SEEDS),m=M),indent=2))
    scale=[];utility=[];participation=[];pruning=[];schedules=[];div=[];drop=[];dyn=[];rules=[];itemsets=[];heterogeneity=[];ablation=[]
    for name,(rows,labels) in data.items():
      if name in a.skip:continue
      raw=raw_oracle(rows);assert np.array_equal(support(rows),raw)
      for mode,seed,p in itertools.product(['IID','Non-IID'],SEEDS,PROVIDERS):
        if p>len(rows):continue
        parts=partition(len(rows),labels,p,mode,seed);batches=[(i,v,g) for i,pp in enumerate(parts) for v,g in enumerate(np.array_split(pp,min(2,len(pp))),1)]
        rng=np.random.default_rng(seed);order=rng.permutation(len(batches));messages=[];local_ms=0
        for i,v,g in batches:
          t=time.perf_counter_ns();pairs=local_summary(rows[g].tolist(),M);local_ms+=(time.perf_counter_ns()-t)/1e6
          messages.append((pairs,len(g),len(encode(dict(case='section8',provider=i,version=v,m=M,n=len(g),pairs=pairs,digest=digest_payload('section8',i,v,M,len(g),pairs))))))
        # Same schedule and same eight publication checkpoints. Rotate order across seeds.
        checkpoints=[z for z in np.array_split(order,8) if len(z)];tm={};cpu={};final={}
        def run(method,measure=False):
            st=np.zeros(K,dtype=np.int64);seen=[];t=time.perf_counter_ns();ct=time.process_time_ns()
            for ids in checkpoints:
                seen.extend(ids)
                if method=='incremental':
                    for x in ids:st+=reconstruct(messages[x][0],M,messages[x][1])
                else:
                    st=np.zeros(K,dtype=np.int64)
                    for x in seen:st+=reconstruct(messages[x][0],M,messages[x][1])
                publication(st,M)
            return st,(time.perf_counter_ns()-t)/1e6,(time.process_time_ns()-ct)/1e6
        methods=['incremental','rebuild'] if seed%2==0 else ['rebuild','incremental']
        for method in methods:
            st,wall,cp=run(method);assert np.array_equal(st,raw);tm[method]=wall;cpu[method]=cp
        # Independent Python allocation measurement, not timed benchmark; once each case.
        peaks={}
        for method in methods:
            if seed==42:
                tracemalloc.start();run(method);peaks[method]=tracemalloc.get_traced_memory()[1];tracemalloc.stop()
            else:peaks[method]=float('nan')
        for method in ['incremental','rebuild']:
            scale.append(dict(dataset=name,partition=mode,seed=seed,providers=p,method=method,n=len(rows),messages=len(messages),checkpoints=len(checkpoints),wall_ms=tm[method],cpu_ms=cpu[method],local_ms=local_ms,peak_python_bytes=peaks[method],payload_bytes=sum(z[2] for z in messages),throughput=len(messages)/(tm[method]/1000),speedup=tm['rebuild']/tm[method],exact=1))
        # Quality at fixed per-bit epsilon .5, matched same perturbed bits; final equal.
        noisy=rr(rows,.5,seed);sup=support(noisy);assert np.array_equal(sup,raw_oracle(noisy))
        # Partition-aware exact check via true local closed summaries and reconstruction.
        got=sum((reconstruct(local_summary(noisy[g].tolist(),M),M,len(g)) for g in parts),np.zeros(K,dtype=np.int64));assert np.array_equal(got,sup)
        for method,s in [('Async exact',raw),('Async RR',got),('Sync RR',sup)]:
            utility.append(rows_metrics(scores(s,raw),dataset=name,partition=mode,seed=seed,providers=p,method=method,epsilon=.5))
      # fixed 50 providers, actual bit-RR and matched noisy truth; all five seeds and both distributions.
      for mode,seed in itertools.product(['IID','Non-IID'],SEEDS):
        parts=partition(len(rows),labels,50,mode,seed); rng=np.random.default_rng(seed);ordp=rng.permutation(50)
        sp=[support(rows[g]) for g in parts]
        for rate in [25,50,75,100]:
            ids=ordp[:round(50*rate/100)];s=sum((sp[i] for i in ids),np.zeros(K,dtype=np.int64));participation.append(rows_metrics(scores(s,raw),dataset=name,partition=mode,seed=seed,participation=rate,coverage=s[0]/raw[0]))
        for eps in BUDGETS:
            noisy=rr(rows,eps,seed);local=[support(noisy[g]) for g in parts];truth=raw_oracle(noisy);assert np.array_equal(sum(local),truth)
            # Exact stability and exact support aggregation at theta=0; heuristic at higher thresholds.
            for theta in [0,.5,.8]:
                tmp=[filtered(s,theta) for s in local];s=sum((z[0] for z in tmp),np.zeros(K,dtype=np.int64))
                if theta==0:assert np.array_equal(s,truth)
                pruning.append(rows_metrics(scores(s,raw),dataset=name,partition=mode,seed=seed,epsilon=eps,theta=theta,reported_intents=sum(z[1] for z in tmp),support_exact_to_noisy=int(np.array_equal(s,truth)),stability_defined=int(theta==0)))
                # An inconsistent heuristic vector is not a valid context; stability is withheld for theta>0.
                if theta>0:pruning[-1]['stability']=float('nan')
            # rule and itemset evaluations on common full-dimensional subset universe (8 attrs)
            for conf in [.5,.7,.9]:
                a1,b1=rulelist(truth,conf),rulelist(raw,conf);pp,rec,f1=setscore(set(a1),set(b1));common=set(a1)&set(b1)
                rules.append(dict(dataset=name,partition=mode,seed=seed,epsilon=eps,confidence=conf,precision=pp,recall=rec,f1=f1,matched_rules=len(common),support_error=np.mean([abs(a1[k][0]-b1[k][0]) for k in common]) if common else float('nan'),confidence_error=np.mean([abs(a1[k][1]-b1[k][1]) for k in common]) if common else float('nan'),lift_error=np.mean([abs(a1[k][2]-b1[k][2]) for k in common]) if common else float('nan')))
            for minsup in [.003,.005,.01,.05,.1]:
                universe=[i for i in range(1,K) if i.bit_count()<=2];a2={i for i in universe if truth[i]>=math.ceil(minsup*truth[0])};b2={i for i in universe if raw[i]>=math.ceil(minsup*raw[0])}; pp,rec,f1=setscore(a2,b2)
                itemsets.append(dict(dataset=name,partition=mode,seed=seed,epsilon=eps,min_support=minsup,method='Async RR',precision=pp,recall=rec,f1=f1))
        # Dynamic insertions: measured computation only with varying checkpoint rates (batch groups).
        chunks=[g for g in np.array_split(rng.permutation(len(rows)),100) if len(g)]
        vectors=[support(rows[g]) for g in chunks]
        for rate in [1,10,50,100]:
            # Group rate is commits/publication, not time-controlled arrival.
            accum=np.zeros(K,dtype=np.int64);t=time.perf_counter_ns();seen=[]
            for i in range(0,len(vectors),rate):
                for v in vectors[i:i+rate]:accum+=v
                publication(accum,M)
            t1=(time.perf_counter_ns()-t)/1e6
            t=time.perf_counter_ns()
            for i in range(0,len(vectors),rate):
                rebuild=support(rows[np.concatenate(chunks[:i+rate])]);publication(rebuild,M)
            t2=(time.perf_counter_ns()-t)/1e6;assert np.array_equal(rebuild,accum) and np.array_equal(accum,raw)
            dyn.append(dict(dataset=name,partition=mode,seed=seed,batches_per_publication=rate,incremental_ms=t1,recompute_ms=t2,exact=1))
        # Real executed correctness schedules using support additions, not elapsed network simulation.
        batches=[(i,v,support(rows[g])) for i,part in enumerate(parts) for v,g in enumerate(np.array_split(part,min(2,len(part))),1)]
        for reorder in [0,.25,.5,1]:
          base=sorted(range(len(batches)),key=lambda i:(batches[i][1],batches[i][0])); seq=base.copy();k=int(reorder*len(seq)); idx=rng.choice(len(seq),k,replace=False); subset=[seq[i] for i in idx]; rng.shuffle(subset)
          for i,x in zip(idx,subset):seq[i]=x
          for duplicate_rate in [0,.1,.25,.5]:
            stream=seq.copy();dups=rng.choice(seq,int(duplicate_rate*len(seq)),replace=True).tolist()
            for dd in dups:stream.insert(int(rng.integers(0,len(stream)+1)),int(dd))
            s=np.zeros(K,dtype=np.int64);naive=s.copy();seen=set();correct=0;numdup=0
            for step,ix in enumerate(stream,1):
                pp,v,b=batches[ix];naive+=b
                if (pp,v) in seen:numdup+=1;correct+=1
                else:s+=b;seen.add((pp,v))
                if reorder==.5 and duplicate_rate==.25 and (step%10==0 or step==len(stream)):
                    observed=sum((b for p,v,b in batches if (p,v) in seen),np.zeros(K,dtype=np.int64));assert np.array_equal(observed,s);div.append(dict(dataset=name,partition=mode,seed=seed,event=step,progress=step/len(stream),accepted_divergence=1-scores(s,observed)['jaccard'],full_divergence=1-scores(s,raw)['jaccard'],object_coverage=s[0]/raw[0]))
            assert np.array_equal(s,raw)
            schedules.append(dict(dataset=name,partition=mode,seed=seed,reorder_fraction=reorder,duplicate_rate=duplicate_rate,order_independent=int(np.array_equal(s,raw)),duplicate_tests=numdup,duplicate_correct=correct,naive_exact=int(np.array_equal(naive,raw)),accepted_batches=len(seen)))
        # Delayed-provider and dropout schedules. Virtual arrivals are explicitly modelled, not measured TCP time.
        for strag in [0,.1,.25,.5]:
            latency=rng.uniform(0,100,50);chosen=rng.choice(50,int(strag*50),replace=False);latency[chosen]+=500
            for deadline in [100,250,600]:
                ids=np.flatnonzero(latency<=deadline);s=sum((sp[i] for i in ids),np.zeros(K,dtype=np.int64));heterogeneity.append(dict(dataset=name,partition=mode,seed=seed,straggler_fraction=strag,deadline_ms=deadline,available_providers=len(ids),coverage=s[0]/raw[0],f1=scores(s,raw)['f1'],all_provider_completion_ms=float(latency.max())))
        for rate in [0,.1,.2,.3,.5]:
            ids=ordp[:round(50*(1-rate))];s=sum((sp[i] for i in ids),np.zeros(K,dtype=np.int64));restored=s+sum((sp[i] for i in ordp[len(ids):]),np.zeros(K,dtype=np.int64));assert np.array_equal(restored,raw)
            drop.append(dict(dataset=name,partition=mode,seed=seed,dropout=rate,available=len(ids),available_coverage=s[0]/raw[0],partial_f1=scores(s,raw)['f1'],rejoin_exact=int(np.array_equal(restored,raw))))
      print('finished',name,flush=True)
      for fname,obj in [('scale',scale),('quality',utility),('participation',participation),('privacy_pruning',pruning),('schedules',schedules),('divergence',div),('dropout',drop),('dynamic',dyn),('rules',rules),('itemsets',itemsets),('stragglers',heterogeneity)]:write(out/(fname+'.csv'),obj)
    print(json.dumps({k:len(v) for k,v in [('scale',scale),('quality',utility),('participation',participation),('privacy_pruning',pruning),('schedules',schedules),('divergence',div),('dropout',drop),('dynamic',dyn),('rules',rules),('itemsets',itemsets),('stragglers',heterogeneity)]}),flush=True)
if __name__=='__main__':main()
