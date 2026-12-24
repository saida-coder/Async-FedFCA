"""Paired same-condition benchmark, native TCP or real Docker Compose.
Docker mode refuses to run unless the process sees a Docker container marker.
"""
import argparse,csv,hashlib,itertools,json,math,multiprocessing as mp,os,platform,sys,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
import numpy as np
import resource_probe as probe
from urllib.error import HTTPError,URLError
from paired_common import *
from benchmark_section8 import globalstab
from worker import serve

METHODS=['fedfca_original_kernel','async_fedfca','sync_fedfca_rebuild']
PROVIDERS=[50,100,150,200,250];SEEDS=range(42,47)
def request(worker,path,body=None):
    data=encoded(body) if body is not None else None
    req=Request('http://'+worker+path,data=data,headers={'Content-Type':'application/json'},method='POST' if data is not None else 'GET')
    with build_opener(ProxyHandler({})).open(req,timeout=30) as r:response=r.read()
    out=json.loads(response)
    if 'error' in out:raise RuntimeError(out['error'])
    return out,(len(data) if data else 0)+len(response)

def begin_native():
    workers=[];procs=[]
    for i in range(4):
        a,b=mp.Pipe(duplex=False)
        p=mp.Process(target=serve,args=('127.0.0.1',0,b),daemon=True);p.start();b.close()
        if not a.poll(30):raise RuntimeError('provider startup timeout')
        workers.append('127.0.0.1:'+str(a.recv()));a.close();procs.append(p)
    return workers,procs

def ready(workers):
    for w in workers:
        for k in range(60):
            try:request(w,'/health');break
            except Exception:
                if k==59:raise
                time.sleep(.25)

def stage(workers,parts,rows,case,seed):
    for j,w in enumerate(workers):
        providers={str(i):{'ids':g.tolist(),'rows':rows[g].tolist()} for i,g in enumerate(parts) if i%len(workers)==j}
        request(w,'/stage',dict(case=case,seed=seed,providers=providers))

def get_contribution(worker,case,subset,profile,j,checkpoint):
    # Deterministic application-layer profile; not a packet-loss model.
    delay=0 if profile=='normal' else (2+10*((j+checkpoint)%4==0))
    fail=profile=='delay_retry' and (j+checkpoint)%5==0
    retries=0
    for attempt in range(4):
        try:
            r,b=request(worker,'/contribute',dict(case=case,providers=subset,delay_ms=delay,fail_once=fail,attempt=attempt))
            return r,b,retries
        except (HTTPError,URLError,TimeoutError):
            retries+=1
            if attempt==3:raise
            time.sleep(.005)
def round_fetch(pool,workers,case,group,on_arrival=None,profile='normal',checkpoint=0):
    ordered=list(map(int,group));fs=[]
    for j,w in enumerate(workers):
        subset=[i for i in ordered if i%len(workers)==j]
        if subset:fs.append(pool.submit(get_contribution,w,case,subset,profile,j,checkpoint))
    msgs={};bytes_total=0;worker_ms=0.;accept_ns=0;retries=0
    start=time.perf_counter_ns();first_ms=None;arrival=[]
    for f in as_completed(fs):
        r,b,retry=f.result();retries+=retry;bytes_total+=b;worker_ms+=r['provider_compute_ms']
        for m in r['contributions']:
            assert m['provider'] not in msgs;msgs[m['provider']]=m
            if on_arrival is not None:
                t=time.perf_counter_ns();on_arrival(m);accept_ns+=time.perf_counter_ns()-t
                arrival.append((time.perf_counter_ns()-start)/1e6)
                if first_ms is None:first_ms=arrival[-1]
    assert set(msgs)==set(ordered)
    return [msgs[i] for i in ordered],bytes_total,worker_ms,accept_ns,retries,first_ms,arrival
def run_case(workers,pool,cls,rows,labels,ds,p,dist,seed,mode,profile="normal"):
    parts=make_parts(len(rows),labels,p,dist,seed,ds)
    assert sorted(np.concatenate(parts).tolist())==list(range(len(rows)))
    order=np.random.default_rng(seed).permutation(p);checkpoints=np.array_split(order,8)
    case=f'{ds}-{p}-{dist}-{seed}-{profile}'
    stage(workers,parts,rows,case,seed)
    sanitized=np.empty_like(rows)
    for i,g in enumerate(parts):sanitized[g]=sanitize(rows[g],seed,i)
    truth=[];raw_truth=[];expected_support=[];seen=[]
    for new in checkpoints:
        seen.extend(map(int,new));ids=np.concatenate([parts[i] for i in seen]);n=len(ids)
        v=raw_oracle(sanitized[ids]);expected_support.append(v);truth.append(pred(v,n));raw_truth.append(pred(raw_oracle(rows[ids]),n))
    all_cases=[];all_cp=[];hashes={}
    offset=(seed+p//50+(dist=='IID'))%3;methods=METHODS[offset:]+METHODS[:offset]
    for method in methods:
        for w in workers:request(w,'/reset')
        cpu_start=probe.reset();coord_cpu=0.;local=[];sync_payload=[];retries_total=0;payload_bytes=0;state=np.zeros(K,dtype=np.int64);n=0;nbytes=0;times=[];nettimes=[];aggtimes=[];worker_times=[];outs=[];digests=[];accepted=set()
        for j,new in enumerate(checkpoints):
            # Clock includes provider computation, requests, parsing, and coordinator work.
            cstart=time.process_time_ns();start=time.perf_counter_ns()
            msgs,wire,worker_ms,accept_ns,retries,first,arrivals=round_fetch(pool,workers,case,new, (lambda m:async_accept(state,m)) if method==METHODS[1] else None,profile,j)
            mid=time.perf_counter_ns()
            for m in msgs:
                assert m['provider'] not in accepted;accepted.add(m['provider']);n+=m['n']
                if method==METHODS[0]:local.extend(to_original(m))
                if method==METHODS[2]:sync_payload.append(m)
            if method==METHODS[0]:
                supp,reported,count=original_details(cls,local,n);out=pred(supp,n);stability=float(np.mean(reported)) if reported else 0.
            else:
                if method==METHODS[2]:
                    state=np.zeros(K,dtype=np.int64)
                    for m in sync_payload:async_accept(state,m)
                out=pred(state,n);count=int(closed(state).sum());stability=globalstab(state)

            end=time.perf_counter_ns();coord_cpu+=(time.process_time_ns()-cstart)/1e6
            times.append((end-start)/1e6);nettimes.append((mid-start-accept_ns)/1e6);aggtimes.append((end-mid+accept_ns)/1e6);worker_times.append(worker_ms);nbytes+=wire;retries_total+=retries;payload_bytes+=len(encoded(msgs))
            # Hash and quality checks excluded from timer.
            digests.append(hashlib.sha256(encoded(msgs)).hexdigest())
            if method!=METHODS[0]:assert np.array_equal(state,expected_support[j])
            pr,re,f1=score(out,truth[j]);_,_,raw_f1=score(out,raw_truth[j]);outs.append(out)
            all_cp.append(dict(dataset=ds,partition=dist,providers=p,seed=seed,method=method,execution_mode=mode,network_profile=profile,checkpoint=j+1,accepted_providers=len(accepted),n=n,runtime_ms=times[-1],provider_tcp_ms=nettimes[-1],aggregation_ms=aggtimes[-1],sum_worker_compute_ms=worker_ms,body_bytes=wire,contribution_sha256=digests[-1],f1_sanitized=f1,f1_raw=raw_f1,exact_sanitized=int(out==truth[j]),n_itemsets=len(out),reported_mean_stability=stability,oracle_sanitized_mean_stability=globalstab(expected_support[j]),concepts=count,retries=retries,first_accept_ms=first if first is not None else times[-1],mean_accept_ms=float(np.mean(arrivals)) if arrivals else times[-1]))
        assert len(accepted)==p and n==len(rows)
        res=probe.read(cpu_start);wres=[request(w,'/resources')[0] for w in workers]
        hashes[method]=digests
        pr,re,f1=score(outs[-1],truth[-1]);_,_,raw_f1=score(outs[-1],raw_truth[-1])
        all_cases.append(dict(dataset=ds,partition=dist,providers=p,active_providers=sum(len(g)>0 for g in parts),seed=seed,method=method,execution_mode=mode,network_profile=profile,n=len(rows),attributes=M,epsilon_bit=EPS,minimum_support=MIN_SUP,checkpoints=8,total_ms=sum(times),provider_tcp_ms=sum(nettimes),aggregation_ms=sum(aggtimes),sum_worker_compute_ms=sum(worker_times),body_bytes=nbytes,final_f1_sanitized=f1,final_f1_raw=raw_f1,final_exact_sanitized=int(outs[-1]==truth[-1]),cpu_ms=coord_cpu+sum(r['cpu_ms'] for r in wres),coordinator_peak_rss_mib=res['peak_rss_mib'],sum_worker_peak_rss_mib=sum(r['peak_rss_mib'] for r in wres),concept_payload_bytes=payload_bytes,retries=retries_total,final_reported_mean_stability=stability,final_oracle_sanitized_mean_stability=globalstab(expected_support[-1])))
    assert hashes[METHODS[0]]==hashes[METHODS[1]]==hashes[METHODS[2]],'different provider contributions'
    assert all_cases[0]['body_bytes']>0 and all_cases[1]['body_bytes']>0
    # Body byte counts can differ slightly because measured provider_compute_ms
    # is included in responses; exact concept payload hashes are identical.
    return all_cases,all_cp

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['native-tcp','docker-compose','mininet'],required=True);ap.add_argument('--workers',default='worker0:8000,worker1:8000,worker2:8000,worker3:8000');ap.add_argument('--out',default='results');ap.add_argument('--max-rows',type=int,default=512);ap.add_argument('--smoke',action='store_true');ap.add_argument('--network',action='store_true');ap.add_argument('--kernel-network-only',action='store_true',help='Representative network matrix without application fault injection');a=ap.parse_args()
    if a.mode=='docker-compose' and not Path('/.dockerenv').exists():raise SystemExit('Docker container marker not found; refusing Docker-labelled results')
    if a.mode=='mininet' and os.environ.get('MININET_RUN')!='1':raise SystemExit('Launch through mininet_matched.py')
    if a.kernel_network_only and not a.network:raise SystemExit('--kernel-network-only requires --network')
    if a.max_rows<0:raise SystemExit('--max-rows must be nonnegative (0=full datasets)')
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    procs=[]
    try:
        if a.mode=='native-tcp':workers,procs=begin_native()
        else:workers=a.workers.split(',')
        assert len(workers)==4
        ready(workers);cls=original_class();worker_health=[request(w,'/health')[0] for w in workers]
        source,meta=choose_rows(SRC/'source')
        data={}
        for name,(rows,labels) in source.items():
            ids=np.random.default_rng(2026).choice(len(rows),min(a.max_rows,len(rows)) if a.max_rows else len(rows),replace=False)
            data[name]=(rows[ids],labels[ids])
        for m in meta:m['benchmark_objects']=len(data[m['dataset']][0])
        (out/'datasets.json').write_text(json.dumps(meta,indent=2))
        (out/'environment.json').write_text(json.dumps(dict(execution_mode=a.mode,docker_marker=Path('/.dockerenv').exists(),python=sys.version,platform=platform.platform(),cpu_count=os.cpu_count(),numpy=np.__version__,worker_count=len(workers),worker_health=worker_health,logical_providers=PROVIDERS,seeds=list(SEEDS),max_rows=a.max_rows,epsilon_bit=EPS,min_support=MIN_SUP,checkpoints=8,smoke=a.smoke,kernel_network_only=a.kernel_network_only,source_sha256=hashlib.sha256((SRC/'original_fedfca_core.py').read_bytes()).hexdigest()),indent=2))
        cases=list(itertools.product(data,PROVIDERS,['IID','Non-IID'],SEEDS))
        if a.smoke:cases=[('wine',250,'Non-IID',42),('chess',50,'IID',42),('synthetic',250,'IID',42)]
        profiles=['normal']
        if a.network:
            cases=list(itertools.product(['chess','wine'],[50,150,250],['IID','Non-IID'],[42,43,44]));profiles=['normal'] if a.kernel_network_only else ['normal','delay','delay_retry']
        cases=[(*c,prof) for c in cases for prof in profiles]
        start=time.monotonic()
        with ThreadPoolExecutor(max_workers=4) as pool,(out/'cases.csv').open('w',newline='') as f,(out/'checkpoints.csv').open('w',newline='') as g:
            w=cw=None
            for i,(ds,p,dist,seed,prof) in enumerate(cases,1):
                vals,cp=run_case(workers,pool,cls,*data[ds],ds,p,dist,seed,a.mode,prof)
                if w is None:w=csv.DictWriter(f,fieldnames=list(vals[0]));w.writeheader();cw=csv.DictWriter(g,fieldnames=list(cp[0]));cw.writeheader()
                w.writerows(vals);cw.writerows(cp);f.flush();g.flush()
                print(f'{i}/{len(cases)} {ds} {dist} P={p} seed={seed} {prof} {time.monotonic()-start:.1f}s; identical contribution hashes',flush=True)
        print(f'PASS: {len(cases)} pairs, {len(cases)*3} executions, {len(cases)*24} checkpoint outcomes',flush=True)
    finally:
        for p in procs:p.terminate()
        for p in procs:p.join(10)
if __name__=='__main__':main()
