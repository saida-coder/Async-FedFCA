"""Run the same E19 matched methods on real Mininet veths and kernel NetEm."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
def cmd(host,args):
    p=host.popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    out,err=p.communicate(timeout=30)
    if p.returncode:raise RuntimeError(f'{host.name}: {args}: {err}')
    return out.strip()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='mininet_results');ap.add_argument('--profile',choices=['baseline','delay','loss'],default='delay');ap.add_argument('--max-rows',type=int,default=512);a=ap.parse_args()
    if os.geteuid()!=0:raise SystemExit('Linux root and Mininet/OVS/NetEm privileges required.')
    from mininet.net import Mininet
    from mininet.node import OVSBridge
    root=Path(__file__).resolve().parent;out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
    net=Mininet(controller=None,switch=OVSBridge,build=False);sw=net.addSwitch('s1');ctl=net.addHost('ctl',ip='10.0.0.1/24');net.addLink(ctl,sw)
    hosts=[];links=[]
    for j in range(4):
        h=net.addHost(f'w{j}',ip=f'10.0.0.{j+2}/24');link=net.addLink(h,sw);hosts.append(h);links.append(link)
    jobs=[];logs=[];env=dict(os.environ,MININET_RUN='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    try:
        net.build();net.start();config={}
        for h,link in zip(hosts,links):
            for obj,intf in [(h,link.intf1),(sw,link.intf2)]:
                if a.profile!='baseline':
                    args=['tc','qdisc','replace','dev',intf.name,'root','netem','delay','20ms']
                    if a.profile=='loss':args+=['loss','1%']
                    cmd(obj,args)
                state=cmd(obj,['tc','qdisc','show','dev',intf.name]);config[intf.name]=state
                if a.profile!='baseline' and 'netem' not in state:raise RuntimeError('qdisc attachment verification failed')
                if a.profile=='baseline' and 'netem' in state:raise RuntimeError('baseline has an unexpected NetEm qdisc')
        (out/'netem_config.json').write_text(json.dumps(dict(profile=a.profile,qdiscs=config),indent=2))
        for i,h in enumerate(hosts):
            f=(out/f'worker{i}.log').open('w');logs.append(f);jobs.append(h.popen([sys.executable,str(root/'worker.py')],env=env,stdout=f,stderr=f))
        f=(out/'benchmark.log').open('w');logs.append(f)
        p=ctl.popen([sys.executable,str(root/'benchmark_pair.py'),'--mode','mininet','--workers',','.join(f'10.0.0.{i+2}:8000' for i in range(4)),'--network','--kernel-network-only','--max-rows',str(a.max_rows),'--out',str(out)],env=env,stdout=f,stderr=f)
        rc=p.wait()
        if rc:raise RuntimeError(f'Mininet benchmark failed ({rc}); see benchmark.log')
    finally:
        for p in jobs:p.terminate()
        for p in jobs:
            try:p.wait(5)
            except subprocess.TimeoutExpired:p.kill()
        for f in logs:f.close()
        net.stop()
if __name__=='__main__':main()
