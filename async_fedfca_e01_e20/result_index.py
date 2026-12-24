"""Build a normalized long-form table of all 20 plot datasets."""
import argparse,json
from pathlib import Path
import pandas as pd
METRICS=[
('E01','Runtime','average_runtime','ms','runtime campaign'),('E02','Speedup vs FedFCA','speedup','ratio','paired runtime campaign'),
('E03','CPU consumption','cpu_time','ms','instrumented system'),('E04','Peak memory','coordinator_peak_rss','MiB','instrumented system'),('E05','Communication cost','concept_payload','KiB','instrumented system'),('E06','Aggregation latency','request_to_publication','ms/checkpoint','instrumented system'),('E07','Update throughput','logical_updates_per_second','updates/s','instrumented system'),
('E08','Precision','mean_precision_over_support_grid','ratio','quality'),('E09','Recall','mean_recall_over_support_grid','ratio','quality'),('E10','F1-score','mean_f1_over_support_grid','ratio','quality'),('E11','MAE','normalized_support_MAE','fraction','quality'),('E12','MSE','normalized_support_MSE','fraction squared','quality'),('E13','RMSE','normalized_support_RMSE','fraction','quality'),('E14','Privacy-utility','mean_f1_over_support_grid','ratio','quality epsilon sweep'),('E15','Reported concept stability','mean_reported_stability','ratio','instrumented system'),('E16','Incremental update time','coordinator_update','ms','instrumented system'),('E17','Asynchronous/incremental speedup vs rebuild','speedup','ratio','instrumented system'),('E18','Convergence','f1_vs_final_sanitized','ratio','convergence reconstruction'),('E19','Network robustness','runtime','ms','application-layer TCP faults'),('E20','Association rule discovery','rule_f1','ratio','quality')]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',default='results');a=ap.parse_args();root=Path(a.root);tables=[];ix=[]
    for exp,title,metric,unit,source in METRICS:
        df=pd.read_csv(root/'figures'/f'{exp}_values.csv');axis='epsilon_parameter' if exp=='E14' else 'checkpoint' if exp=='E18' else 'providers'
        df=df.rename(columns={axis:'x_value','count':'n_observations'});df['x_dimension']=axis;df['experiment']=exp;df['metric']=metric;df['unit']=unit;df['source_campaign']=source
        if 'network_profile' not in df.columns:df['network_profile']='not_applicable'
        cols=['experiment','metric','unit','source_campaign','dataset','partition','x_dimension','x_value','method','network_profile','mean','std','n_observations']
        tables.append(df[cols]);ix.append(dict(experiment=exp,title=title,metric=metric,unit=unit,source_campaign=source,grouped_points=len(df),figure=f'figures/{exp}.png',values=f'figures/{exp}_values.csv'))
    pd.concat(tables,ignore_index=True).to_csv(root/'Async_FedFCA_E01_E20_All_Values.csv',index=False)
    pd.DataFrame(ix).to_csv(root/'Experiment_Index.csv',index=False)
if __name__=='__main__':main()
