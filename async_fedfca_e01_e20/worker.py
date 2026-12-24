"""Actual HTTP/TCP provider process. Staging is outside measured runtime."""
import argparse,json,time,os,subprocess
import resource_probe as probe
from http.server import BaseHTTPRequestHandler,HTTPServer
from paired_common import encoded,contribution

class ProviderServer(HTTPServer):
    allow_reuse_address=True
    stage=None

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,x,status=200):
        b=encoded(x);self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.path=='/health':
            netem=os.environ.get('NETEM_ENABLE')=='1'
            qdisc=subprocess.check_output(['tc','qdisc','show','dev','eth0'],text=True).strip() if netem else None
            if netem and 'netem' not in qdisc:raise RuntimeError('NetEm not attached')
            self.reply({'ok':True,'netem_enabled':netem,'qdisc':qdisc})
        elif self.path=='/reset':self.server.cpu_start=probe.reset();self.reply({'ok':True})
        elif self.path=='/resources':self.reply(probe.read(self.server.cpu_start))
        else:self.reply({'error':'not found'},404)
    def do_POST(self):
        try:
            n=int(self.headers['Content-Length'])
            if not 0<=n<=100_000_000:raise ValueError('invalid body size')
            x=json.loads(self.rfile.read(n))
            if self.path=='/stage':
                self.server.stage=(x['case'],x['seed'],{int(i):z for i,z in x['providers'].items()})
                self.reply({'ok':True});return
            if self.path!='/contribute':raise ValueError('invalid endpoint')
            case,seed,stored=self.server.stage
            if case!=x['case']:raise ValueError('invalid case id')
            if x.get('delay_ms'):time.sleep(x['delay_ms']/1000)
            if x.get('fail_once') and x.get('attempt',0)==0:
                self.reply({'error':'injected transient failure'},503);return
            t=time.perf_counter_ns()
            results=[contribution(i,stored[i]['ids'],stored[i]['rows'],seed) for i in x['providers']]
            self.reply({'contributions':results,'provider_compute_ms':(time.perf_counter_ns()-t)/1e6})
        except Exception as e:self.reply({'error':str(e)},500)

def serve(host,port,ready=None):
    s=ProviderServer((host,port),Handler)
    if ready is not None:ready.send(s.server_port);ready.close()
    s.serve_forever()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--host',default='0.0.0.0');p.add_argument('--port',type=int,default=8000)
    a=p.parse_args();serve(a.host,a.port)
