"""Matched native Kafka experiment with actual broker transport.
Precomputed identical local summaries; one producer models logical providers.
Sync incremental barriers and Async consume each unique summary exactly once.
FedFCA uses original aggregation kernel with same frequent-itemset adapter.
No full protected framework or Docker execution is claimed.
"""
import argparse,csv,hashlib,itertools,json,math,sys,threading,time,uuid
from pathlib import Path
import numpy as np
from confluent_kafka import Producer,Consumer,TopicPartition
from confluent_kafka.admin import AdminClient,NewTopic

METHODS=['fedfca_original_kernel','sync_incremental','async_fedfca']
P=[50,100,150,200,250]
SEEDS=[42,43,44]
def run_arm(admin,bootstrap,case,method,wire,groups,truth,project):
    from paired_common import K, async_accept, original_publish, original_class, to_original, pred, encoded
    topic='fedfca-'+uuid.uuid4().hex
    # Topic creation, local contribution generation, consumer assignment and metadata preflight outside timer.
    admin.create_topics([NewTopic(topic,num_partitions=4,replication_factor=1)])[topic].result(timeout=30)
    producer=Producer({'bootstrap.servers':bootstrap,'enable.idempotence':True,'linger.ms':1,'acks':'all','message.timeout.ms':30000})
    consumer=Consumer({'bootstrap.servers':bootstrap,'group.id':topic,'enable.auto.commit':False,'auto.offset.reset':'earliest','fetch.wait.max.ms':50,'fetch.min.bytes':1,'enable.auto.offset.store':False})
    # Kafka Admin topic creation is asynchronous w.r.t. client metadata propagation.
    deadline=time.monotonic()+20
    while True:
        try:
            pm=producer.list_topics(topic,timeout=3).topics[topic]
            cm=consumer.list_topics(topic,timeout=3).topics[topic]
            assert not pm.error and not cm.error and len(pm.partitions)==len(cm.partitions)==4
            assert all(x.leader>=0 and not x.error for x in cm.partitions.values())
            for j in range(4):
                assert consumer.get_watermark_offsets(TopicPartition(topic,j),timeout=2,cached=False)==(0,0)
            break
        except Exception:
            if time.monotonic()>deadline:raise
            time.sleep(.2)
    consumer.assign([TopicPartition(topic,j,0) for j in range(4)])
    assert consumer.poll(.15) is None
    byid={i:payload for i,payload,duplicate in wire if not duplicate}
    total=len(wire)
    sent_errors=[];acked=set();offsets=set();reseeks=0;done=threading.Event();received={};visible=set();local=[];state=np.zeros(K,dtype=np.int64);n=0;checkpoint=0;pubs=0;first_ms=None;final_ms=None;duplicates=0;digest=hashlib.sha256();snapshots=[];cpu_ns=0;inc_accepted=0
    cls=original_class() if method==METHODS[0] else None
    def send():
        try:
            def ack(err,msg):
                if err is not None:sent_errors.append(str(err))
                else:acked.add((msg.partition(),msg.offset()))
            for i,payload,dup in wire:
                # Repeated logical providers deliberately use identical bytes and partition.
                producer.produce(topic,key=str(i).encode(),value=payload,partition=i%4,on_delivery=ack)
                producer.poll(0)
                # deterministic batch pacing: model arrivals, not a packet-loss simulation.
                if i%17==0 and not dup:time.sleep(.001)
            if producer.flush(30):sent_errors.append('producer flush timeout')
        except Exception as e:sent_errors.append(repr(e))
        finally:done.set()
    start=time.monotonic();last_received=start;thr=threading.Thread(target=send,daemon=True);thr.start()
    def publish():
        nonlocal pubs,first_ms,final_ms
        if method==METHODS[0]:out,_=original_publish(cls,local,n)
        else:out=pred(state,n)
        t=(time.monotonic()-start)*1000
        pubs+=1
        if first_ms is None:first_ms=t
        final_ms=t
        snapshots.append((len(visible),t))
        return out
    out=set();count=0
    try:
        while count<total:
            if time.monotonic()-start>60:raise TimeoutError(f'Kafka consumer incomplete {count}/{total}')
            if sent_errors:raise RuntimeError(sent_errors)
            msg=consumer.poll(.3)
            if msg is None:
                if done.is_set() and time.monotonic()-last_received>2:
                    if len(acked)!=total:raise RuntimeError(f'Kafka delivery ACK count mismatch: {len(acked)}/{total}')
                    missing=acked-offsets
                    if missing and reseeks<3:
                        for partition in sorted({p for p,_ in missing}):
                            offset=min(o for p,o in missing if p==partition)
                            consumer.seek(TopicPartition(topic,partition,offset))
                        reseeks+=1;last_received=time.monotonic()
                        print(f'Re-seek {reseeks}: {len(missing)} acknowledged offsets not yet consumed',flush=True)
                continue
            if msg.error():raise RuntimeError(msg.error())
            position=(msg.partition(),msg.offset())
            if position in offsets:continue
            offsets.add(position);last_received=time.monotonic();count+=1;payload=msg.value();i=int(msg.key())
            assert payload==byid[i], 'payload mismatch'
            obj=json.loads(payload)
            assert obj['provider']==i
            if i in received:
                duplicates+=1;continue
            received[i]=obj;cpu_start=time.process_time_ns()
            if method==METHODS[2]:
                async_accept(state,obj);inc_accepted+=1;n+=obj['n'];visible.add(i);out=publish()
            else:
                # Identical groups; synchronous incremental applies every contribution once
                # when the ordered group is fully received. Original recomputes at these barriers.
                while checkpoint<len(groups) and all(z in received for z in groups[checkpoint]):
                    for z in groups[checkpoint]:
                        m=received[z]
                        if method==METHODS[0]:local.extend(to_original(m))
                        else:async_accept(state,m);inc_accepted+=1
                        n+=m['n'];visible.add(z)
                    checkpoint+=1;out=publish()
            cpu_ns+=time.process_time_ns()-cpu_start
        thr.join(timeout=30)
        assert done.is_set() and not sent_errors and len(acked)==total and acked==offsets
        assert len(received)==len(byid) and len(visible)==len(byid)
        assert duplicates==total-len(byid)
        exact=int(out==truth)
        if method!=METHODS[0]:
            assert inc_accepted==len(byid) and exact
        elapsed=(time.monotonic()-start)*1000
        for i in sorted(received):digest.update(encoded(received[i]))
        # arrival and timing measured by real Kafka; input generation and topic creation excluded.
        return dict(**case,method=method,execution_mode='native-kafka',unique_messages=len(received),duplicates=duplicates,transport_reseeks=reseeks,acknowledged_messages=len(acked),publication_count=pubs,first_publication_ms=first_ms,final_publication_ms=final_ms,total_ms=elapsed,coordinator_cpu_ms=cpu_ns/1e6,application_payload_bytes=sum(len(w[1]) for w in wire),exact_sanitized=exact,contribution_sha256=digest.hexdigest(),broker=bootstrap,topic=topic),snapshots
    finally:
        consumer.close();thr.join(timeout=5)
        admin.delete_topics([topic])[topic].result(timeout=30)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--bootstrap',required=True);ap.add_argument('--project',required=True);ap.add_argument('--out',required=True);ap.add_argument('--smoke',action='store_true');a=ap.parse_args()
    project=Path(a.project).resolve();sys.path.insert(0,str(project))
    from paired_common import SRC,choose_rows,make_parts,sanitize,raw_oracle,pred,contribution,encoded
    from confluent_kafka import libversion
    root=Path(a.out);root.mkdir(parents=True,exist_ok=True)
    admin=AdminClient({'bootstrap.servers':a.bootstrap})
    meta=admin.list_topics(timeout=15);assert meta.brokers,'no broker metadata'
    (root/'broker_metadata.json').write_text(json.dumps(dict(brokers=[dict(id=k,host=v.host,port=v.port) for k,v in meta.brokers.items()],client_lib=libversion(),execution_mode='native-kafka',smoke=a.smoke),indent=2))
    data,_=choose_rows(SRC/'source')
    cases=list(itertools.product(['chess','wine'],P,['IID','Non-IID'],SEEDS))
    if a.smoke:cases=[('wine',50,'IID',42),('chess',100,'Non-IID',42)]
    rows_all=[];trace=[]
    with (root/'kafka_cases.csv').open('w',newline='') as f,(root/'publication_trace.jsonl').open('w') as tf:
        writer=None
        for ci,(ds,p,dist,seed) in enumerate(cases):
            rows,labels=data[ds];ids=np.random.default_rng(2026).choice(len(rows),min(512,len(rows)),replace=False);rows=rows[ids];labels=labels[ids]
            parts=make_parts(len(rows),labels,p,dist,seed,ds);san=np.empty_like(rows)
            for i,g in enumerate(parts):san[g]=sanitize(rows[g],seed,i)
            truth=pred(raw_oracle(san),len(rows))
            local={i:encoded(contribution(i,g,rows[g],seed)) for i,g in enumerate(parts)}
            order=list(map(int,np.random.default_rng(seed).permutation(p)))
            group=[list(map(int,z)) for z in np.array_split(order,8)]
            arrival=list(map(int,np.random.default_rng(seed+991).permutation(p)))
            wire=[]
            for i in arrival:
                wire.append((i,local[i],False))
                if i%7==0:wire.append((i,local[i],True))
            case=dict(dataset=ds,providers=p,partition=dist,seed=seed,n=len(rows),checkpoints=8,nominal_epsilon_bit=0.2)
            arm=METHODS[ci%3:]+METHODS[:ci%3];observed=[]
            for method in arm:
                r,snap=run_arm(admin,a.bootstrap,case,method,wire,group,truth,project);observed.append(r)
                if writer is None:writer=csv.DictWriter(f,fieldnames=list(r));writer.writeheader()
                writer.writerow(r);f.flush()
                tf.write(json.dumps({'case':case,'method':method,'publications':snap})+'\n');tf.flush()
            assert len({r['contribution_sha256'] for r in observed})==1
            print(f'{ci+1}/{len(cases)} {ds} p={p} {dist} seed={seed}: three real Kafka trials, same payload hash',flush=True)
    print(f'PASS {len(cases)} matched cases; {len(cases)*3} real Kafka trial outcomes',flush=True)
if __name__=='__main__':main()
