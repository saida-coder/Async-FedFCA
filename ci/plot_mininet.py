"""Plot measured Mininet results grouped by kernel qdisc profile, never app faults."""
import argparse
from pathlib import Path
import json
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('path');a=p.parse_args()
root=Path(a.path)
profiles=['baseline','delay','loss']
methods=['fedfca_original_kernel','sync_fedfca_rebuild','async_fedfca']
labels=['FedFCA kernel','Sync-FedFCA rebuild','Async-FedFCA']
frames=[]
for profile in profiles:
    folder=root/profile
    proof=json.loads((folder/'netem_config.json').read_text())
    assert proof['profile']==profile and len(proof['qdiscs'])==8
    assert all(('netem' in value)==(profile!='baseline') for value in proof['qdiscs'].values())
    d=pd.read_csv(folder/'cases.csv');assert len(d)==108 and set(d.execution_mode)=={'mininet'} and set(d.network_profile)=={'normal'}
    d['kernel_profile']=profile;frames.append(d)
df=pd.concat(frames,ignore_index=True);df.to_csv(root/'All_Mininet_Trials.csv',index=False)
cols=['dataset','partition','kernel_profile','providers','method']
for metric,label in [('total_ms','Average runtime (ms)'),('aggregation_ms','Aggregation time (ms)'),('provider_tcp_ms','Provider transport time (ms)')]:
    g=df.groupby(cols)[metric].agg(['mean','std','count']).reset_index()
    g.to_csv(root/(metric+'_grouped.csv'),index=False)
    for dataset in ['chess','wine']:
        fig,axs=plt.subplots(2,3,figsize=(12,6.8),sharex=True)
        for i,partition in enumerate(['IID','Non-IID']):
            for j,profile in enumerate(profiles):
                ax=axs[i,j];ax.set_title(f'{partition} | {profile}');ax.set_xlabel('Logical providers')
                ax.set_ylabel(label)
                for meth,lab,c,m in zip(methods,labels,['#285A93','#43866A','#BE482C'],['s','^','o']):
                    d=g[(g.dataset==dataset)&(g.partition==partition)&(g.kernel_profile==profile)&(g.method==meth)].sort_values('providers')
                    ax.errorbar(d.providers,d['mean'],yerr=d['std'],color=c,marker=m,capsize=2,label=lab)
                ax.grid(axis='y',alpha=.25);ax.set_xticks([50,150,250]);ax.set_ylim(bottom=0)
        h,l=axs[0,0].get_legend_handles_labels();fig.legend(h,l,loc='lower center',ncol=3)
        fig.suptitle(f'{dataset.title()} | Actual Mininet / Linux NetEm | {label}',fontweight='bold')
        fig.text(.5,.92,'Mean ± SD (3 seeds) | Baseline; 20 ms delay; 20 ms delay + 1% loss per configured qdisc',ha='center',fontsize=9)
        fig.subplots_adjust(top=.84,bottom=.13,wspace=.35,hspace=.32)
        fig.savefig(root/f'{dataset}_{metric}.pdf',bbox_inches='tight')
        fig.savefig(root/f'{dataset}_{metric}.png',dpi=200,bbox_inches='tight')
        plt.close(fig)
