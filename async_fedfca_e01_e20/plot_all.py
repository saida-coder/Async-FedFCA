"""E01–E20: 20 figures, raw and grouped numerical values, checked data provenance."""
import argparse,json,math
from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.lines import Line2D
M0='fedfca_original_kernel';M1='async_fedfca';M2='sync_fedfca_rebuild'
OTHERS=['fedfpm_notebook','fedfim_notebook','feddp_fpm_reference']
LAB={M0:'FedFCA kernel',M1:'Async-FedFCA',M2:'Sync-FedFCA rebuild',OTHERS[0]:'FedFPM adapter',OTHERS[1]:'FedFIM adapter',OTHERS[2]:'FedDP-FPM inspired'}
COLOR={M0:'#285A93',M1:'#BE482C',M2:'#43866A',OTHERS[0]:'#8967AB',OTHERS[1]:'#D5A229',OTHERS[2]:'#65727D'}
MARK={M0:'s',M1:'o',M2:'^',OTHERS[0]:'D',OTHERS[1]:'v',OTHERS[2]:'x'}
ALL_METHODS=OTHERS+[M0,M2,M1]
def legend_handles(measured):
    return [Line2D([0],[0],color=COLOR[m] if m in measured else '#aaaaaa',marker=MARK[m] if m in measured else None,ls=('-' if m==M1 else '--') if m in measured else 'None',label=LAB[m]+('' if m in measured else ' (N/A)')) for m in ALL_METHODS]
DS=['chess','mushroom','wine','wisconsin','digits','synthetic'];PART=['IID','Non-IID'];P=[50,100,150,200,250]
KEY=['dataset','partition','providers','seed']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.titlesize':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
def validate(c,cp,expected,network=False):
    assert len(c)==expected*3 and len(cp)==expected*24
    keys=KEY+(['network_profile'] if network else [])
    assert not c.duplicated(keys+['method']).any()
    h=cp.pivot(index=keys+['checkpoint'],columns='method',values='contribution_sha256')
    assert len(h)==expected*8 and (h[M0]==h[M1]).all() and (h[M1]==h[M2]).all()
    assert cp[cp.method.isin([M1,M2])].exact_sanitized.eq(1).all()
def ratio(c,baseline):
    d=c.pivot(index=KEY,columns='method',values='total_ms')
    return pd.concat([d[baseline].div(d[m]).rename('speedup').reset_index().assign(method=m) for m in d.columns],ignore_index=True)
def group(df,x,y,extra=None):
    k=['dataset','partition',x,'method']+([] if extra is None else [extra])
    g=df.groupby(k,as_index=False)[y].agg(['mean','std','count']).reset_index()
    return g
def create(figdir,pdf,ident,title,df,x,y,methods,ylab,subtitle,ylim=None,xticks=None):
    g=group(df[df.method.isin(methods)],x,y);g.to_csv(figdir/f'{ident}_values.csv',index=False)
    fig,axs=plt.subplots(4,3,figsize=(12,10.7))
    for row in range(4):
        for col in range(3):
            ax=axs[row,col];ds=DS[(row%2)*3+col];part=PART[row//2]
            ax.set_title(ds.capitalize()+' | '+part,fontweight='semibold')
            for m in methods:
                z=g[(g.dataset==ds)&(g.partition==part)&(g.method==m)].sort_values(x)
                if z.empty:continue
                ax.errorbar(z[x],z['mean'],yerr=z['std'].fillna(0),lw=1.4,marker=MARK[m],ms=3.1,color=COLOR[m],label=LAB[m],capsize=1.8,ls='-' if m==M1 else '--',alpha=.96)
            if x=='epsilon_parameter':
                ax.set_xscale('log',base=2)
                ax.set_xticks([.2,.5,1,2,4,8],labels=['0.2','0.5','1','2','4','8'])
                ax.minorticks_off()
            elif xticks is not None:ax.set_xticks(xticks)
            if ylim:ax.set_ylim(*ylim)
            else:ax.set_ylim(bottom=0)
            ax.set_ylabel(ylab);ax.set_xlabel({'providers':'Number of providers','epsilon_parameter':'Mechanism epsilon parameter','checkpoint':'Publication checkpoint'}[x]);ax.grid(axis='y',alpha=.18)
    fig.suptitle(f'{ident} · {title}',fontsize=17,fontweight='bold',y=.985)
    fig.text(.5,.953,subtitle,ha='center',fontsize=10)
    fig.legend(handles=legend_handles(methods),ncol=3,loc='lower center',bbox_to_anchor=(.5,.015),frameon=False)
    fig.subplots_adjust(top=.90,bottom=.10,wspace=.37,hspace=.57)
    fig.savefig(figdir/f'{ident}.png',dpi=240,bbox_inches='tight');fig.savefig(figdir/f'{ident}.pdf',bbox_inches='tight');pdf.savefig(fig,bbox_inches='tight');plt.close(fig)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',default='results');ap.add_argument('--prior-pair',default=None);a=ap.parse_args();root=Path(a.root);figdir=root/'figures';figdir.mkdir(parents=True,exist_ok=True)
    c=pd.read_csv(root/'system/cases.csv');assert np.isclose(c.epsilon_bit,.2).all();cp=pd.read_csv(root/'system/checkpoints.csv');validate(c,cp,300)
    mode=c.execution_mode.unique();assert len(mode)==1;mode=mode[0];label='Docker Compose' if mode=='docker-compose' else 'Native TCP, not Docker'
    q=pd.read_csv(root/'quality/quality.csv');assert len(q)==3600
    assert len(pd.read_csv(root/'quality/support_estimates.csv'))==3600*36
    net=pd.read_csv(root/'network/cases.csv');assert np.isclose(net.epsilon_bit,.2).all();ncp=pd.read_csv(root/'network/checkpoints.csv');validate(net,ncp,108,True);assert set(net.execution_mode)=={mode}
    conv=pd.read_csv(root/'system/convergence.csv');assert len(conv)==7200
    pair=c[c.method.isin([M0,M1])].copy();rtlabel=label+' · epsilon bit = 0.2'
    if a.prior_pair:
        raise SystemExit('Do not mix a prior two-method campaign with the revised six-method evaluation')
        pair=pd.read_csv(Path(a.prior_pair)/'cases.csv');assert len(pair)==600 and np.isclose(pair.epsilon_bit,.2).all()
        assert set(pair.execution_mode)=={'native-tcp'} and mode=='native-tcp'
        rtlabel='Native TCP paired runtime campaign, not Docker · epsilon bit = 0.2'
    c['throughput']=1000*c.providers/c.total_ms;c['payload_kib']=c.concept_payload_bytes/1024
    pair['payload_kib']=pair.get('concept_payload_bytes',pair.body_bytes)/1024
    q0=q[np.isclose(q.epsilon_parameter,.2)].copy();assert len(q0)==1800
    qm=ALL_METHODS;sysm=[M0,M2,M1];pairm=sysm;pair=c.copy()
    cp['aggregation_latency']=cp.runtime_ms;up=cp[cp.checkpoint>1]
    # aggregate per seed for metrics observed at multiple checkpoints
    gcp=cp.groupby(KEY+['method'],as_index=False).agg(aggregation_latency=('aggregation_latency','mean'))
    gup=up.groupby(KEY+['method'],as_index=False).agg(incremental_update_ms=('aggregation_ms','mean'))
    cv=conv.groupby(['dataset','partition','seed','method','checkpoint'],as_index=False).f1_vs_final_sanitized.mean()
    privacy=q[q.providers==150];assert len(privacy)==2160
    sub=f'{label} · epsilon bit = 0.2 · 5 seeds/point · mean ± sample SD'
    suq='In-process quality adapters · epsilon parameter = 0.2 · 5 seeds/point · mean ± SD'
    score_sub=suq+' · support thresholds .10/.20/.30/.40/.50'
    def line(*args,**kw):create(figdir,pdf,*args,**kw)
    with PdfPages(root/'Async_FedFCA_E01_E20_Experimental_Results.pdf') as pdf:
        line('E01','Average runtime',pair,'providers','total_ms',pairm,'Average runtime (ms)',rtlabel+' · mean ± SD',xticks=P)
        line('E02','Speedup relative to FedFCA',ratio(pair,M0),'providers','speedup',sysm,'Paired speedup (×)',rtlabel+' · per-seed FedFCA/method ratio',xticks=P)
        line('E03','CPU consumption',c,'providers','cpu_ms',pairm,'CPU time (ms)',sub+' · coordinator + four workers',xticks=P)
        line('E04','Peak coordinator memory',c,'providers','coordinator_peak_rss_mib',pairm,'Peak RSS (MiB)',sub+' · per-trial Linux VmHWM',xticks=P)
        line('E05','Concept communication cost',c,'providers','payload_kib',pairm,'Payload (KiB)',sub+' · intentionally identical concept payloads',xticks=P)
        line('E06','Request-to-publication latency',gcp,'providers','aggregation_latency',sysm,'Latency (ms/checkpoint)',sub+' · includes provider compute and TCP',xticks=P)
        line('E07','Update throughput',c,'providers','throughput',sysm,'Logical updates/s',sub+' · includes empty provider messages',xticks=P)
        for ident,title,col in [('E08','Precision','precision'),('E09','Recall','recall'),('E10','F1-score','f1'),('E11','Mean absolute error','mae'),('E12','Mean squared error','mse'),('E13','Root mean squared error','rmse')]:
            line(ident,title,q0,'providers',col,qm,title if ident in ['E08','E09','E10'] else col.upper(),score_sub if ident in ['E08','E09','E10'] else suq,ylim=(0,1.04) if ident in ['E08','E09','E10'] else None,xticks=P)
        line('E14','Privacy-utility parameter sweep',privacy,'epsilon_parameter','f1',qm,'F1-score','P=150 · Mean over fixed support grid; epsilon semantics differ · mean ± SD',ylim=(0,1.04),xticks=[.2,.5,1,2,4,8])
        line('E15','Reported global concept stability',c,'providers','final_reported_mean_stability',pairm,'Mean stability',sub+' · different reported concept sets; descriptive only',ylim=(0,1.04),xticks=P)
        line('E16','Incremental coordinator update time',gup,'providers','incremental_update_ms',sysm,'Coordinator update (ms)',sub+' · checkpoints 2–8',xticks=P)
        line('E17','Speedup relative to synchronous rebuild',ratio(c,M2),'providers','speedup',sysm,'Paired speedup (×)',sub+' · includes incremental-reuse effect',xticks=P)
        line('E18','Convergence toward final sanitized itemsets',cv,'checkpoint','f1_vs_final_sanitized',sysm,'F1 vs final itemsets',sub+' · provider counts pooled within each seed; final equality is the correctness target',ylim=(0,1.04),xticks=list(range(1,9)))
        # Network robustness: profiles with actual TCP service delay/HTTP retry.
        net['coverage']=net.final_exact_sanitized
        gn=group(net,'providers','total_ms','network_profile');gn.to_csv(figdir/'E19_values.csv',index=False)
        net.groupby(['dataset','partition','providers','method','network_profile'],as_index=False).agg(mean_retries=('retries','mean'),final_exact_fraction=('final_exact_sanitized','mean')).to_csv(figdir/'E19_retries_correctness.csv',index=False)
        fig,axs=plt.subplots(4,3,figsize=(12,10.7))
        for row,(ds,part) in enumerate([(x,y) for x in ['chess','wine'] for y in PART]):
            for j,pr in enumerate(['normal','delay','delay_retry']):
                ax=axs[row,j];ax.set_title(ds.capitalize()+' | '+part+' | '+pr.replace('_',' + '),fontweight='semibold')
                for m in sysm:
                    z=gn[(gn.dataset==ds)&(gn.partition==part)&(gn.network_profile==pr)&(gn.method==m)].sort_values('providers')
                    ax.errorbar(z.providers,z['mean'],yerr=z['std'],color=COLOR[m],marker=MARK[m],ms=3,label=LAB[m],capsize=2)
                ax.set_xticks([50,150,250]);ax.set_ylim(bottom=0);ax.set_ylabel('Runtime (ms)');ax.set_xlabel('Number of providers');ax.grid(axis='y',alpha=.18)
        fig.suptitle('E19 · Network robustness under TCP application-layer faults',fontsize=16,fontweight='bold',y=.985)
        fig.text(.5,.953,label+' · epsilon bit = 0.2 · 3 seeds · delayed responses and transient HTTP failures, not NetEm',ha='center')
        fig.legend(handles=legend_handles(sysm),loc='lower center',ncol=3,frameon=False)
        fig.subplots_adjust(top=.90,bottom=.09,wspace=.37,hspace=.57)
        fig.savefig(figdir/'E19.png',dpi=240,bbox_inches='tight');fig.savefig(figdir/'E19.pdf',bbox_inches='tight');pdf.savefig(fig,bbox_inches='tight');plt.close(fig)
        line('E20','Association rule discovery',q0,'providers','rule_f1',qm,'Rule F1-score',suq+' · support .10; confidence .60; both-empty excluded',ylim=(0,1.04),xticks=P)
    availability=[]
    for i in range(1,21):
        for m in ALL_METHODS:
            applicable=(8<=i<=14 or i==20 or m in sysm)
            availability.append(dict(experiment=f'E{i:02d}',method=m,status='measured' if applicable else 'N/A',reason='' if applicable else 'No validated equivalent networked implementation for this adapter; cannot use local compute as a Docker/NetEm measurement'))
    pd.DataFrame(availability).to_csv(root/'Method_Availability.csv',index=False)
    mean=pair.groupby('method').total_ms.mean()
    s=dict(nominal_epsilon=0.2,system_epsilon_bit=0.2,system_execution_mode=mode,runtime_campaign=rtlabel,runtime_executions=len(pair),system_executions=len(c),quality_executions=len(q),network_executions=len(net),runtime_mean_ms=mean.to_dict(),runtime_speedup=float(mean[M0]/mean[M1]),proposed_faster_pairs=int((ratio(pair,M0).query('method == @M1').speedup>1).sum()),mean_cpu_ms=c.groupby('method').cpu_ms.mean().to_dict(),mean_peak_coordinator_rss_mib=c.groupby('method').coordinator_peak_rss_mib.mean().to_dict(),nominal_quality_means=q0.groupby('method')[['precision','recall','f1','mae','mse','rmse','rule_f1']].mean().to_dict(),network_exact_fraction=net.groupby('method').final_exact_sanitized.mean().to_dict(),checkpoint_exact_fraction=cp.groupby('method').exact_sanitized.mean().to_dict())
    (root/'Summary.json').write_text(json.dumps(s,indent=2));print(json.dumps(s,indent=2))
if __name__=='__main__':main()
