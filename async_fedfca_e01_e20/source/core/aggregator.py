"""TCP coordinator: validates immutable batch summaries and publishes 3 policies."""
import argparse,socketserver,threading,time,traceback
import numpy as np
from protocol import receive,encode,digest_payload

POLICIES=("async","prefix","sync")

def reconstruct(pairs,m,n):
    """Support(X) = max support(Y) over locally closed supersets Y of X."""
    lim=1<<m; s=np.full(lim,-1,dtype=np.int64)
    for a,v in pairs:
        if not (isinstance(a,int) and isinstance(v,int) and 0<=a<lim and 0<=v<=n and s[a]<0):
            raise ValueError("invalid local summary pair")
        s[a]=v
    if s[-1]<0: raise ValueError("missing top attribute mask")
    for j in range(m):
        b=1<<j
        a=s.reshape(-1,2*b)
        np.maximum(a[:,:b],a[:,b:],out=a[:,:b])
    if s[0]!=n or np.min(s)<0:raise ValueError("inconsistent declared object count")
    # Internal structural validation, not cryptographic or source-row authentication.
    if publication(s,m)["pairs"]!=pairs:raise ValueError("noncanonical/inconsistent local intent list")
    return s

def publication(s,m):
    lim=1<<m;a=np.arange(lim);closed=np.ones(lim,dtype=bool)
    for j in range(m):
        bit=1<<j; no=(a&bit)==0
        closed[no]&=(s[a[no]]!=s[a[no]|bit])
    return {"pairs":[[int(k),int(s[k])] for k in a[closed]],
            "rules":[[int(s[1<<i]),int(s[(1<<i)|(1<<j)])] for i in range(m) for j in range(m) if i!=j]}

def target(received,p,k,policy):
    if policy=="async": return set(received)
    prefix=[]
    for i in range(p):
        v=0
        while v<k and (i,v+1) in received:v+=1
        prefix.append(v)
    if policy=="sync":prefix=[min(prefix)]*p
    return {(i,v) for i in range(p) for v in range(1,prefix[i]+1)}

class Case:
    def __init__(self,msg):
        self.id=msg["case"];self.p=msg["providers"];self.k=msg["batches"];self.m=msg["m"]
        self.n=msg["n"];self.start=None;self.received={};self.ready={};self.done={};self.events=[]
        self.visible={pol:set() for pol in POLICIES}
        self.support={pol:np.zeros(1<<self.m,dtype=np.int64) for pol in POLICIES}
    def batch(self,msg,wire_bytes):
        began=time.perf_counter_ns()
        if self.start is None:raise ValueError("case hasn't started")
        p,v,m,n=msg["provider"],msg["version"],msg["m"],msg["n"];key=p,v
        if not (0<=p<self.p and 1<=v<=self.k and m==self.m and n>0):raise ValueError("unknown batch/schema")
        dig=digest_payload(self.id,p,v,m,n,msg["pairs"])
        if dig!=msg["digest"]:raise ValueError("digest mismatch")
        duplicate=key in self.received
        recv_ms=(time.time_ns()-self.start)/1e6
        if duplicate:
            if self.received[key][0]!=dig:raise ValueError("conflicting retry")
        else:
            support=reconstruct(msg["pairs"],m,n)
            self.received[key]=(dig,support)
        event={"provider":p,"version":v,"duplicate":int(duplicate),"receive_ms":recv_ms,
               "wire_bytes":wire_bytes,"received_objects":sum(int(s[0]) for _,s in self.received.values()),
               "received_batches":len(self.received),"policies":{}}
        # Same actual network arrivals feed every policy. Rotate compute order.
        i=len(self.events)%len(POLICIES); order=POLICIES[i:]+POLICIES[:i]
        for pol in order:
            t=time.perf_counter_ns();desired=target(self.received,self.p,self.k,pol)
            new=desired-self.visible[pol]; snapshot=None
            for z in sorted(new): self.support[pol]+=self.received[z][1]
            if new:
                self.visible[pol]=desired;snapshot=publication(self.support[pol],m)
            elapsed=(time.perf_counter_ns()-t)/1e6
            event["policies"][pol]={"published_objects":int(self.support[pol][0]),"published_batches":len(desired),
                  "new_batches":[list(z) for z in sorted(new)],"publication_ms":(time.time_ns()-self.start)/1e6 if new else None,
                  "processing_ms":elapsed,"snapshot":snapshot}
        event["coordinator_ms"]=(time.perf_counter_ns()-began)/1e6
        self.events.append(event)
        return {"ok":True,"duplicate":duplicate}
    def dispatch(self,msg,wire_bytes):
        if msg["case"]!=self.id:raise ValueError("stale/unknown case")
        op=msg["op"];p=msg.get("provider")
        if op in ("ready","done") and not (isinstance(p,int) and 0<=p<self.p):raise ValueError("unknown provider")
        if op=="ready":self.ready[p]=msg["pid"];return {"ok":True}
        if op=="start":
            if len(self.ready)!=self.p or self.start is not None:raise ValueError("start barrier not ready")
            self.start=msg["epoch_ns"];return {"ok":True}
        if op=="batch":return self.batch(msg,wire_bytes)
        if op=="done":self.done[p]=msg;return {"ok":True}
        if op=="status":return {"ok":True,"ready":len(self.ready),"done":len(self.done),"received":len(self.received)}
        if op=="fetch":
            if len(self.done)!=self.p or len(self.received)!=self.p*self.k:raise ValueError("case incomplete")
            return {"ok":True,"events":self.events,"providers":list(self.done.values()),"provider_pids":self.ready}
        raise ValueError("unknown operation")

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True;daemon_threads=True;request_queue_size=256
    def __init__(self,addr):
        super().__init__(addr,Handler);self.lock=threading.Lock();self.case=None
    def dispatch(self,msg,wire_bytes):
        with self.lock:
            if msg.get("op")=="ping":return {"ok":True}
            if msg.get("op")=="init":
                if self.case is not None and len(self.case.done)!=self.case.p:raise ValueError("previous case unfinished")
                self.case=Case(msg);return {"ok":True}
            if self.case is None:raise ValueError("no active case")
            return self.case.dispatch(msg,wire_bytes)
class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            msg,n=receive(self.rfile);out=self.server.dispatch(msg,n)
        except Exception as e:
            out={"ok":False,"error":str(e)}
        self.wfile.write(encode(out))
def main():
    a=argparse.ArgumentParser();a.add_argument("--host",default="0.0.0.0");a.add_argument("--port",type=int,default=8765);args=a.parse_args()
    with Server((args.host,args.port)) as server:server.serve_forever()
if __name__=="__main__":main()
