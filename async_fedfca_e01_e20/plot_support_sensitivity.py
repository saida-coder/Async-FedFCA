"""Independent view of the exact per-threshold outcomes (nominal epsilon only)."""
import argparse
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from plot_all import DS,PART,ALL_METHODS,COLOR,MARK,LAB
p=argparse.ArgumentParser();p.add_argument('--root',required=True);a=p.parse_args()
root=Path(a.root);t=pd.read_csv(root/'quality/support_thresholds.csv')
t=t[t.epsilon_parameter.eq(.2)&t.providers.eq(150)]
g=t.groupby(['dataset','partition','method','minimum_support'],as_index=False).f1.agg(['mean','std','count']).reset_index()
g.to_csv(root/'Support_Sensitivity_F1.csv',index=False)
fig,axs=plt.subplots(4,3,figsize=(12,10.7))
for row in range(4):
 for col in range(3):
  ax=axs[row,col];ds=DS[(row%2)*3+col];part=PART[row//2]
  ax.set_title(ds.capitalize()+' | '+part,fontweight='semibold')
  for m in ALL_METHODS:
   z=g[(g.dataset==ds)&(g.partition==part)&(g.method==m)].sort_values('minimum_support')
   ax.errorbar(z.minimum_support,z['mean'],yerr=z['std'].fillna(0),color=COLOR[m],marker=MARK[m],ms=3.5,ls='-' if m=='async_fedfca' else '--',label=LAB[m],capsize=2)
  ax.set_xticks([.1,.2,.3,.4,.5]);ax.set_ylim(0,1.04);ax.set_xlabel('Minimum support');ax.set_ylabel('F1-score');ax.grid(axis='y',alpha=.16)
fig.suptitle('Support threshold sensitivity · Six methods',fontsize=17,fontweight='bold',y=.985)
fig.text(.5,.953,'Fixed ε = 0.2 · 150 providers · 5 seeds/point · fixed mined outputs, thresholded estimates',ha='center',fontsize=10)
h,l=axs[0,0].get_legend_handles_labels();fig.legend(h,l,ncol=3,loc='lower center',bbox_to_anchor=(.5,.015),frameon=False)
fig.subplots_adjust(top=.90,bottom=.10,wspace=.37,hspace=.57)
fig.savefig(root/'Support_Sensitivity_F1.pdf',bbox_inches='tight');plt.close(fig)
