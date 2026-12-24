import sys,json
from pathlib import Path
import pandas as pd
root=Path(sys.argv[1]); c=pd.read_csv(root/'cases.csv'); p=pd.read_csv(root/'publications.csv')
assert json.loads((root/'COMPLETE.json').read_text())['cases']==len(c)
assert not c.duplicated(['case','method']).any()
assert c.groupby('case').method.nunique().eq(4).all()
assert c.groupby('case').payload_sha256.nunique().eq(1).all()
assert c.full_sanitized_support_exact.eq(1).all() and p.exact_prefix.eq(1).all()
assert c.groupby('case').f1.nunique().eq(1).all()
for m in ['runtime_ms','first_publication_ms','coordinator_work_ms','process_cpu_ms','updates_per_sec','mae','mse','rmse']:
    assert c[m].notna().all() and c[m].ge(0).all()
keys=['dataset','partition','providers','profile','seed']
x=c.pivot(index=keys,columns='method',values='runtime_ms')
r=pd.DataFrame({'async_at_rebuild_speedup':x.sync_rebuild/x.async_rebuild,'async_at_incremental_speedup':x.sync_incremental/x.async_incremental,'incremental_at_sync_speedup':x.sync_rebuild/x.sync_incremental,'incremental_at_async_speedup':x.async_rebuild/x.async_incremental,'joint_speedup':x.sync_rebuild/x.async_incremental})
r.to_csv(root/'paired_effects.csv')
r.groupby(level=keys[:-1]).agg(['mean','std','count']).to_csv(root/'paired_summary.csv')
c.groupby(keys[:-1]+['method']).agg({'runtime_ms':['mean','std','count'],'first_publication_ms':['mean','std'],'process_cpu_ms':'mean','coordinator_peak_rss_mib':'mean','http_success_body_bytes':'mean','updates_per_sec':'mean','f1':'mean','mae':'mean','mse':'mean','rmse':'mean','rule_f1':'mean'}).to_csv(root/'metric_summary.csv')
print(f'PASS {len(c)} measured trials; {len(r)} matched configurations')
