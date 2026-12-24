"""Transport and local FCA summary. No external dependencies at providers."""
import json,socket,time,hashlib
MAX_FRAME=128*1024*1024

def encode(msg):
    return json.dumps(msg,separators=(",",":"),allow_nan=False).encode()+b"\n"

def receive(f):
    raw=f.readline(MAX_FRAME+1)
    if not raw or len(raw)>MAX_FRAME or not raw.endswith(b"\n"): raise ValueError("invalid frame")
    return json.loads(raw),len(raw)

def rpc(host,port,msg,timeout=120):
    raw=encode(msg); start=time.perf_counter_ns()
    with socket.create_connection((host,port),timeout=timeout) as sock:
        sock.settimeout(timeout);sock.sendall(raw)
        with sock.makefile("rb") as f: answer,nb=receive(f)
    rtt=(time.perf_counter_ns()-start)/1e6
    if not answer.get("ok"): raise RuntimeError(answer.get("error","server error"))
    return answer,len(raw),nb,rtt

def local_summary(rows,m):
    """All locally closed attribute masks with support counts, no object IDs."""
    lim=1<<m; s=[0]*lim
    for r in rows: s[r]+=1
    # Superset sum transform: support of every attribute subset.
    for j in range(m):
        bit=1<<j
        for lo in range(0,lim,bit*2):
            for k in range(lo,lo+bit): s[k]+=s[k+bit]
    return [[a,s[a]] for a in range(lim)
            if all(s[a]!=s[a|1<<j] for j in range(m) if not a>>j&1)]

def digest_payload(case,p,v,m,n,pairs):
    return hashlib.sha256(encode([case,p,v,m,n,pairs])).hexdigest()
