"""Check target health and query only this Compose project's container series."""
import argparse,csv,json,time,urllib.parse,urllib.request
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--project',required=True);p.add_argument('--out',required=True)
p.add_argument('--wait',action='store_true');p.add_argument('--start');p.add_argument('--end')
a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
url='http://127.0.0.1:9090'
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def api(path,query=None):
    u=url+path+('?' + urllib.parse.urlencode(query) if query else '')
    with opener.open(u,timeout=90) as r:
        d=json.load(r)
    if d.get('status')!='success':raise RuntimeError(d)
    return d
if a.wait:
    for i in range(90):
        try:
            d=api('/api/v1/targets')
            (out/'prometheus_targets.json').write_text(json.dumps(d,indent=2))
            if any(t.get('health')=='up' and t.get('labels',{}).get('job')=='cadvisor' for t in d['data']['activeTargets']):
                # Require actual worker cAdvisor metrics, not simply a reachable exporter.
                q='container_memory_rss{container_label_com_docker_compose_project="'+a.project+'",container_label_com_docker_compose_service=~"worker[0-3]"}'
                series=api('/api/v1/query',{'query':q})['data']['result']
                names={x['metric'].get('container_label_com_docker_compose_service') for x in series}
                if names=={'worker0','worker1','worker2','worker3'}:
                    print('cAdvisor scrape verified for all 4 workers');break
        except Exception as exc:
            print('Waiting:',repr(exc),flush=True)
        time.sleep(1)
    else:raise SystemExit('No verified cAdvisor Compose worker metrics')
else:
    if not a.start or not a.end:raise SystemExit('--start and --end required')
    wanted={'worker0','worker1','worker2','worker3','benchmark'}
    metrics=['container_cpu_usage_seconds_total','container_memory_rss','container_network_receive_bytes_total','container_network_transmit_bytes_total']
    rows=[];summary={};issues=[]
    for metric in metrics:
        q=metric+'{container_label_com_docker_compose_project="'+a.project+'",container_label_com_docker_compose_service=~"worker[0-3]|benchmark"}'
        d=api('/api/v1/query_range',{'query':q,'start':a.start,'end':a.end,'step':'1'})
        (out/(metric+'.json')).write_text(json.dumps(d,indent=2))
        seen=set()
        for series in d['data']['result']:
            service=series['metric']['container_label_com_docker_compose_service'];seen.add(service)
            for ts,v in series['values']:
                rows.append([metric,service,ts,v,json.dumps(series['metric'],sort_keys=True)])
        summary[metric]={'series':len(d['data']['result']),'services':sorted(seen),'missing_services':sorted(wanted-seen)}
        # Network accounting can omit coordinator/individual containers depending on namespace and cAdvisor.
        # Mark this explicitly; only CPU and memory require all five containers.
        if metric in metrics[:2] and wanted-seen:issues.append(f'{metric}: missing services {wanted-seen}')
        if not seen:issues.append(f'{metric}: no matching samples')
    with (out/'container_samples.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['metric','service','unix_timestamp','value','labels_json']);w.writerows(rows)
    (out/'prometheus_summary.json').write_text(json.dumps({'metrics':summary,'samples':len(rows),'errors':issues},indent=2))
    print(json.dumps(summary,indent=2))
    if issues:raise SystemExit('; '.join(issues))
