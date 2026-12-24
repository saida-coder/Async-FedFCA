"""Fail on missing/wrong execution mode, mismatched data, or incomplete results."""
import argparse,csv,json
from pathlib import Path
import pandas as pd
p=argparse.ArgumentParser();p.add_argument('mode',choices=['docker','mininet','kafka']);p.add_argument('path');a=p.parse_args()
root=Path(a.path)
methods={'fedfca_original_kernel','sync_fedfca_rebuild','async_fedfca'}
def verify_tcp(folder,mode,count):
    c=pd.read_csv(folder/'cases.csv');cp=pd.read_csv(folder/'checkpoints.csv')
    env=json.loads((folder/'environment.json').read_text())
    assert env['execution_mode']==mode
    if mode=='docker-compose':assert env['docker_marker']
    if mode=='mininet':assert env['kernel_network_only']
    assert len(c)==count*3 and len(cp)==count*24,(len(c),len(cp))
    assert set(c.method)==methods and set(c.execution_mode)=={mode}
    assert c.epsilon_bit.eq(0.2).all(), 'wrong nominal epsilon'
    k=['dataset','partition','providers','seed','network_profile']
    assert not c.duplicated(k+['method']).any()
    h=cp.groupby(k+['checkpoint']).contribution_sha256.nunique()
    assert len(h)==count*8 and h.eq(1).all()
    assert c.final_exact_sanitized.eq(1).all()
    return len(c)
if a.mode=='docker':
    assert verify_tcp(root/'system','docker-compose',300)==900
    assert verify_tcp(root/'network','docker-compose',108)==324
    q=pd.read_csv(root/'quality'/'quality.csv');t=pd.read_csv(root/'quality'/'support_thresholds.csv')
    assert len(q)==3600 and q.epsilon_parameter.eq(0.2).sum()==1800
    assert set(q.epsilon_parameter)=={0.2,0.5,1.0,2.0,4.0,8.0}
    assert set(q.method)==methods|{'fedfpm_notebook','fedfim_notebook','feddp_fpm_reference'}
    assert len(t)==18000 and set(t.minimum_support)=={.1,.2,.3,.4,.5}
    key=['dataset','partition','providers','seed','epsilon_parameter','method']
    assert not t.duplicated(key+['minimum_support']).any()
    assert ((q.rmse**2-q.mse).abs()<1e-10).all()
    assert q.loc[q.rule_both_empty.eq(1),'rule_f1'].isna().all()
    for i in range(1,21):
        for suffix in ('.png','.pdf','_values.csv'):
            f=root/'figures'/f'E{i:02d}{suffix}'
            assert f.is_file() and f.stat().st_size>0, f
    print('PASS: 900 system trials, 324 application-fault trials, 20 figures, verified Docker provenance')
elif a.mode=='mininet':
    totals=[]
    for profile in ('baseline','delay','loss'):
        folder=root/profile
        q=json.loads((folder/'netem_config.json').read_text())
        assert q['profile']==profile and len(q['qdiscs'])==8
        assert all(('netem' in value)==(profile!='baseline') for value in q['qdiscs'].values())
        totals.append(verify_tcp(folder,'mininet',36))
    print(f'PASS: {sum(totals)} real Mininet trials (three kernel profiles)')
else:
    c=pd.read_csv(root/'kafka_cases.csv')
    assert len(c)==180 and c.exact_sanitized.eq(1).all()
    assert (c.acknowledged_messages==c.unique_messages+c.duplicates).all()
    assert c.groupby(['dataset','partition','providers','seed']).contribution_sha256.nunique().eq(1).all()
    print('PASS: 180 Kafka trials')
