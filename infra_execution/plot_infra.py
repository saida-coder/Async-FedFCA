"""Generate figures from actual native Kafka and Prometheus outputs."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
M=['fedfca_original_kernel','sync_incremental','async_fedfca']
LABEL=['FedFCA kernel','Sync-FedFCA incremental','Async-FedFCA']
COLOR=['#285A93','#43866A','#BE482C']
MARK=['s','^','o']
KEY=['dataset','partition','providers','seed']
def kafka(src,out):
    c=pd.read_csv(src/'kafka_cases.csv')
    assert len(c)==180 and not c.duplicated(KEY+['method']).any()
    assert c.groupby(KEY).contribution_sha256.nunique().eq(1).all()
    assert c.groupby(KEY).application_payload_bytes.nunique().eq(1).all()
    assert c.exact_sanitized.eq(1).all()
    assert (c.acknowledged_messages==c.unique_messages+c.duplicates).all()
    fields=['total_ms','first_publication_ms','final_publication_ms','coordinator_cpu_ms','publication_count','application_payload_bytes','duplicates','exact_sanitized']
    g=c.groupby(['dataset','partition','providers','method'])[fields].agg(['mean','std','count']).reset_index()
    g.columns=['_'.join(a).rstrip('_') for a in g.columns];g.to_csv(out/'Kafka_All_Values.csv',index=False)
    sm=c.groupby('method')[fields].mean()
    pair=c.pivot(index=KEY,columns='method',values='total_ms');pair.to_csv(out/'Kafka_Paired_Runtimes.csv')
    summary={'total_trials':len(c),'matched_configurations':len(pair),'matching_payload_hashes':True,'all_final_itemsets_exact_sanitized':True,'means':sm.to_dict(orient='index'),'ratio_mean_fedfca_to_async_runtime':float(sm.loc[M[0],'total_ms']/sm.loc[M[2],'total_ms']),'ratio_mean_sync_to_async_first_publication':float(sm.loc[M[1],'first_publication_ms']/sm.loc[M[2],'first_publication_ms']),'proposed_faster_pairs':int((pair[M[2]]<pair[M[0]]).sum()),'total_app_duplicates_per_method':c.groupby('method').duplicates.sum().to_dict(),'total_unique_messages_per_method':c.groupby('method').unique_messages.sum().to_dict()}
    (out/'Kafka_Summary.json').write_text(json.dumps(summary,indent=2))
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    for field,title,y,file in [('total_ms','End-to-end Kafka runtime','Average runtime (ms)','Kafka_Runtime'),('first_publication_ms','First knowledge publication','First publication (ms)','Kafka_First_Publication'),('coordinator_cpu_ms','Coordinator computation','CPU time (ms)','Kafka_Coordinator_CPU')]:
        fig,axs=plt.subplots(2,2,figsize=(9.4,7.4))
        for ax,(ds,part) in zip(axs.flat,[('chess','IID'),('wine','IID'),('chess','Non-IID'),('wine','Non-IID')]):
            ax.set_title(f'{ds.title()} | {part}',fontweight='bold')
            for meth,lab,col,mark in zip(M,LABEL,COLOR,MARK):
                z=g.query('dataset==@ds and partition==@part and method==@meth').sort_values('providers')
                ax.errorbar(z.providers,z[field+'_mean'],yerr=z[field+'_std'],marker=mark,ms=4.5,lw=1.7,linestyle='-' if meth==M[2] else '--',capsize=2,color=col,label=lab)
            ax.set_xlabel('Number of logical providers');ax.set_ylabel(y);ax.set_ylim(bottom=0);ax.set_xticks([50,100,150,200,250]);ax.grid(axis='y',alpha=.2)
        fig.suptitle(title,fontsize=17,fontweight='bold',y=.97)
        fig.text(.5,.925,'Real Apache Kafka 4.1.0 | Native Linux | 3 seeds per point | Mean ± SD',ha='center',fontsize=10)
        h,l=axs[0,0].get_legend_handles_labels();fig.legend(h,l,loc='lower center',ncol=3,frameon=False,bbox_to_anchor=(.5,.01),fontsize=9)
        fig.subplots_adjust(top=.855,bottom=.13,wspace=.31,hspace=.37)
        fig.savefig(out/f'{file}.pdf',bbox_inches='tight');fig.savefig(out/f'{file}.png',dpi=240,bbox_inches='tight');plt.close(fig)
    return summary
def prometheus(src,out):
    s=pd.read_csv(src/'prometheus_samples.csv');meta=json.loads((src/'summary.json').read_text())
    assert meta['max_live_processes']>=5
    df=s.pivot(index='unix_timestamp',columns='metric',values='value').sort_index()
    df['seconds_since_first_sample']=df.index-df.index[0];df.to_csv(out/'Prometheus_Time_Series.csv')
    fig,axs=plt.subplots(3,1,figsize=(10,7.6),sharex=True)
    for ax,key,lab,scale,col in [(axs[0],'fedfca_native_process_tree_cpu_seconds','Live process CPU time (s)',1,'#285A93'),(axs[1],'fedfca_native_process_tree_rss_bytes','Summed live RSS (MiB)',2**20,'#BE482C'),(axs[2],'fedfca_native_process_tree_count','Number of live processes',1,'#43866A')]:
        ax.plot(df.seconds_since_first_sample,df[key]/scale,color=col,lw=1.25);ax.set_ylabel(lab);ax.grid(axis='y',alpha=.2);ax.set_ylim(bottom=0)
    axs[-1].set_xlabel('Seconds since first scrape sample')
    fig.suptitle('Native benchmark monitoring via Prometheus',fontsize=17,fontweight='bold',y=.97)
    fig.text(.5,.925,'Real Prometheus 2.55.1 | psutil process-tree exporter | Not container or cAdvisor metrics',ha='center',fontsize=10)
    fig.subplots_adjust(top=.86,bottom=.11,hspace=.25,left=.14,right=.97)
    fig.savefig(out/'Prometheus_Resource_Monitoring.pdf',bbox_inches='tight');fig.savefig(out/'Prometheus_Resource_Monitoring.png',dpi=240,bbox_inches='tight');plt.close(fig)
    return meta
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--results',default='results');ap.add_argument('--out',default='deliver');ap.add_argument('--prometheus-dir',default='prometheus_full');ap.add_argument('--kafka-only',action='store_true');a=ap.parse_args()
    r=Path(a.results);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    print(json.dumps(kafka(r/'kafka_full',out),indent=2))
    if not a.kafka_only:print(json.dumps(prometheus(r/a.prometheus_dir,out),indent=2))
if __name__=='__main__':main()
