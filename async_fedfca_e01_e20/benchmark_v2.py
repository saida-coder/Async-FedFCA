"""Matched 2x2 aggregation ablation using the V1 provider and reconstruction.
Run from extracted async_fedfca_e01_e20, with this file in that directory.
No results are synthesized. Application delays are not kernel NetEm.
"""
import argparse, csv, hashlib, itertools, json, math, os, platform, random, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from paired_common import (choose_rows, SRC, M, K, make_parts, sanitize,
                           raw_oracle, pred, score, encoded, async_accept, closed)
from benchmark_pair import begin_native, ready, stage, request
from benchmark_section8 import rulelist
import resource_probe as probe

METHODS = [(False,False),(False,True),(True,False),(True,True)]
def method_name(a,i): return ('async' if a else 'sync')+'_'+('incremental' if i else 'rebuild')
def hash_msg(m): return hashlib.sha256(encoded(m)).hexdigest()
def write_csv(path, rows):
    if not rows: raise ValueError('empty results')
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def delay_for(p,seed,profile):
    if profile=='normal': return 0
    if profile=='stragglers': return 100 if (p+seed)%5==0 else 0
    if profile=='heterogeneous': return [0,5,25,100][(p+seed)%4]
    if profile=='dropout': return 50 if (p+seed)%5==0 else 0
    raise ValueError(profile)
def get(w,case,p,seed,profile):
    r,b=request(w,'/contribute',dict(case=case,providers=[p],delay_ms=delay_for(p,seed,profile),fail_once=False,attempt=0))
    m=r['contributions'][0]
    assert m['provider']==p and len(r['contributions'])==1
    return m,b,r['provider_compute_ms']
def run_case(workers, rows, labels, ds, p, dist, seed, profile, mode):
    parts=make_parts(len(rows),labels,p,dist,seed,ds)
    assert sorted(np.concatenate(parts).tolist())==list(range(len(rows)))
    rng=np.random.default_rng(seed)
    order=list(map(int,rng.permutation(p)))
    if profile=='dropout': order=[i for i in order if (i+seed)%10!=0]
    groups=[list(map(int,g)) for g in np.array_split(order,min(8,len(order)))]
    ids=np.concatenate([parts[i] for i in order]); n=len(ids)
    sanitized=np.concatenate([sanitize(rows[parts[i]],seed,i) for i in order])
    truth=raw_oracle(sanitized); raw=raw_oracle(rows[ids]); final=pred(truth,n)
    raw_items=pred(raw,n); raw_rules=rulelist(raw,.6,.1)
    case=f'{ds}-{p}-{dist}-{seed}-{profile}'
    stage(workers,parts,rows,case,seed)
    methods=list(METHODS); random.Random(seed+p).shuffle(methods)
    cases=[]; events=[]; expected_hashes=None
    for asynchronous,incremental in methods:
        name=method_name(asynchronous,incremental)
        for w in workers: request(w,'/reset')
        cpu0=probe.reset(); state=np.zeros(K,dtype=np.int64)
        received={}; hashes={}; pub_count=0; latencies=[]; cps=[]; validation=[]; body=0; payload=0; worker_compute=0.
        coord_ns=0; target_counts=set(np.cumsum([len(g) for g in groups]).tolist())
        start=time.perf_counter_ns()
        # Single actual worker process per lane, identical per-worker request order.
        # Sync waits at fixed provider groups. Async enqueues all contributions.
        pools=[ThreadPoolExecutor(max_workers=1) for w in workers]
        try:
            for batch in ([order] if asynchronous else groups):
                futures=[pools[i%len(workers)].submit(get,workers[i%len(workers)],case,i,seed,profile) for i in batch]
                for f in as_completed(futures):
                    m,b,wm=f.result(); t=time.perf_counter_ns(); i=m['provider']
                    assert i not in received
                    received[i]=m; hashes[i]=hash_msg(m); body+=b; payload+=len(encoded(m)); worker_compute+=wm
                    if incremental: async_accept(state,m)
                    coord_ns+=time.perf_counter_ns()-t
                    if len(received) in target_counts:
                        t=time.perf_counter_ns()
                        if not incremental:
                            state=np.zeros(K,dtype=np.int64)
                            for v in received.values(): async_accept(state,v)
                        current=pred(state,int(state[0])); intents=set(map(int,np.flatnonzero(closed(state))))
                        coord_ns+=time.perf_counter_ns()-t
                        elapsed=(time.perf_counter_ns()-start)/1e6
                        validation.append((tuple(received), state.copy()))
                        pub_count+=1
                        cps.append(elapsed)
                        latencies.append(elapsed)  # cumulative elapsed, not request latency
                        pr,re,f1=score(current,final)
                        events.append(dict(case=case,dataset=ds,providers=p,partition=dist,seed=seed,profile=profile,method=name,checkpoint=pub_count,elapsed_ms=elapsed,received_providers=len(received),received_objects=int(state[0]),object_coverage=int(state[0])/len(rows),coverage_active=int(state[0])/n,f1_vs_final_sanitized=f1,closed_intents=len(intents),exact_prefix=1))
        finally:
            for pool in pools:pool.shutdown()
        total=(time.perf_counter_ns()-start)/1e6
        resources=probe.read(cpu0); workers_r=[request(w,'/resources')[0] for w in workers]
        for seen, snapshot in validation:
            oracle=raw_oracle(np.concatenate([sanitize(rows[parts[j]],seed,j) for j in seen]))
            assert np.array_equal(snapshot,oracle)
        assert set(received)==set(order) and np.array_equal(state,truth)
        assert pub_count==len(groups)
        if expected_hashes is None: expected_hashes=hashes
        else: assert hashes==expected_hashes
        pr,re,f1=score(pred(state,n),raw_items)
        rule_p,rule_r,rule_f=score(set(rulelist(state,.6,.1)),set(raw_rules))
        err=(state[1:]-raw[1:])/n
        cases.append(dict(case=case,dataset=ds,n_total=len(rows),n_active=n,providers=p,active_providers=len(order),partition=dist,seed=seed,profile=profile,method=name,execution_mode=mode,worker_processes=len(workers),attributes=M,privacy_scope='deterministic_bit_RR_no_end_to_end_DP_claim',runtime_ms=total,first_publication_ms=cps[0],p95_publication_elapsed_ms=float(np.percentile(cps,95)),coordinator_work_ms=coord_ns/1e6,process_cpu_ms=resources['cpu_ms']+sum(r['cpu_ms'] for r in workers_r),coordinator_peak_rss_mib=resources['peak_rss_mib'],sum_worker_peak_rss_mib=sum(r['peak_rss_mib'] for r in workers_r),http_success_body_bytes=body,concept_payload_bytes=payload,provider_compute_ms=worker_compute,updates_per_sec=len(order)/(total/1000),precision=pr,recall=re,f1=f1,mae=float(np.mean(abs(err))),mse=float(np.mean(err**2)),rmse=math.sqrt(float(np.mean(err**2))),rule_precision=rule_p,rule_recall=rule_r,rule_f1=rule_f,full_sanitized_support_exact=1,payload_sha256=hashlib.sha256(encoded(sorted(hashes.items()))).hexdigest()))
    return cases,events

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',required=True); ap.add_argument('--workers',help='Comma-separated external HTTP workers'); ap.add_argument('--dataset',choices=['chess','mushroom','wine','wisconsin','digits','synthetic']); ap.add_argument('--campaign',choices=['smoke','pilot','full'],default='smoke'); a=ap.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    data,meta=choose_rows(SRC/'source')
    for name,(rows,labels) in data.items():
        ids=np.random.default_rng(2026).choice(len(rows),min(512,len(rows)),replace=False)
        data[name]=(rows[ids],labels[ids])
    for m in meta: m['benchmark_objects']=len(data[m['dataset']][0])
    if a.campaign=='smoke': configs=[('mushroom',50,'IID',42,'normal'),('mushroom',50,'Non-IID',42,'stragglers')]
    elif a.campaign=='pilot': configs=list(itertools.product(list(data),[50,250],['IID','Non-IID'],[42,43,44],['normal','stragglers','heterogeneous','dropout']))
    else: configs=list(itertools.product(list(data),[50,100,150,200,250],['IID','Non-IID'],range(42,47),['normal','stragglers','heterogeneous','dropout']))
    if a.dataset: configs=[c for c in configs if c[0]==a.dataset]
    if not configs: raise ValueError('empty campaign')
    (out/'environment.json').write_text(json.dumps(dict(campaign=a.campaign,planned_cases=len(configs)*4,python=sys.version,platform=platform.platform(),cpu_count=os.cpu_count(),numpy=np.__version__,commit=os.getenv('GITHUB_SHA'),network=('external TCP workers' if a.workers else 'real TCP loopback')+'; deterministic application-layer delay; dropout excludes prescribed providers',worker_processes=4,attributes=M),indent=2))
    (out/'datasets.json').write_text(json.dumps(meta,indent=2))
    cases=[]; events=[]; workers,procs=(a.workers.split(','),[]) if a.workers else begin_native(); mode='external-tcp' if a.workers else 'native-tcp'
    try:
        ready(workers)
        for j,(ds,p,d,s,prof) in enumerate(configs,1):
            c,e=run_case(workers,*data[ds],ds,p,d,s,prof,mode)
            cases+=c;events+=e
            write_csv(out/'cases.csv',cases);write_csv(out/'publications.csv',events)
            print(f'{j}/{len(configs)} {ds} P={p} {d} seed={s} {prof}: matched hashes and exact support',flush=True)
    finally:
        for proc in procs:proc.terminate()
        for proc in procs:proc.join(10)
    assert len(cases)==len(configs)*4 and len(events)==len(configs)*4*8
    assert all(c['full_sanitized_support_exact']==1 for c in cases)
    (out/'COMPLETE.json').write_text(json.dumps(dict(cases=len(cases),events=len(events),status='PASS'),indent=2))
if __name__=='__main__': main()
