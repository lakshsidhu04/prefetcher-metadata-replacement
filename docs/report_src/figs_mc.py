"""Figure 12.1: 4-core weighted-speedup gain over SRRIP per mix (from Champsim/results_mc raw outputs)."""
import math, os, sys
import matplotlib
matplotlib.use('svg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
sys.path.insert(0, '/Users/lakshsidhu/ACA/Champsim/results_mc')
import summarize as S

INK='#0b0b0b'; INK2='#52514e'; MUTED='#8a8984'; GRID='#e4e3df'; SURF='#ffffff'
plt.rcParams.update({'font.family':'Helvetica','font.size':9,'axes.edgecolor':GRID,'axes.labelcolor':INK2,'xtick.color':INK2,'ytick.color':INK2,
 'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.color':GRID,'grid.linewidth':0.6,'svg.fonttype':'none','figure.facecolor':SURF,'axes.facecolor':SURF})
POL=[('mj','Mockingjay','#2a78d6'),('util','Utility predictor','#eb6834'),('odmr','ODMR','#eda100'),('mj_util','Reuse × utility','#7a5bc2')]
LAB={'mix1':'mix1\n(sphinx3, soplex)','mix6':'mix6\n(none)','mix3':'mix3\n(soplex)','mix5':'mix5\n(sphinx3, soplex)','mix2':'mix2\n(sphinx3)','mix4':'mix4\n(4 × sphinx3)'}
ms=S.mixes(); ws={}
for m,tr in ms:
    al=[S.alone(t) for t in tr]
    for c in ['srrip']+[p for p,_,_ in POL]:
        v=S.roi_ipcs(os.path.join(S.R,c,m+'.txt')); ws[(m,c)]=sum(v[i]/al[i] for i in range(4))
order=['mix6','mix3','mix1','mix2','mix5','mix4']
f,ax=plt.subplots(figsize=(7.6,2.9)); W=0.19
for i,(p,n,col) in enumerate(POL):
    xs=[j+(i-1.5)*W*1.08 for j in range(len(order))]
    ys=[100*(ws[(m,p)]/ws[(m,'srrip')]-1) for m in order]
    ax.bar(xs,ys,width=W,color=col,label=n)
    for x_,y_ in zip(xs,ys):
        if abs(y_)>=0.6: ax.text(x_,y_+0.05,f'{y_:.1f}',ha='center',fontsize=6.8,color=INK2)
gx=len(order)+0.35
for i,(p,n,col) in enumerate(POL):
    g=100*(math.exp(sum(math.log(ws[(m,p)]/ws[(m,'srrip')]) for m in order)/len(order))-1)
    ax.bar(gx+(i-1.5)*W*1.08,g,width=W,color=col)
    ax.text(gx+(i-1.5)*W*1.08,g+0.05+0.22*(i%2),f'{g:.2f}',ha='center',fontsize=6.8,color=INK)
ax.axvline(len(order)-0.32,color=MUTED,lw=0.8,ls=(0,(3,3)))
ax.axhline(0,color=MUTED,lw=0.8)
ax.set_xticks(list(range(len(order)))+[gx]); ax.set_xticklabels([LAB[m] for m in order]+['geomean\n(6 mixes)'],color=INK,fontsize=7.6)
ax.grid(axis='x',visible=False); ax.tick_params(axis='x',length=0)
ax.yaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{x:+.0f}%' if x else '0'))
ax.set_ylabel('Weighted-speedup gain over SRRIP'); ax.set_ylim(-0.3,3.9)
ax.legend(ncol=4,frameon=False,loc='upper left',fontsize=8,handlelength=1)
f.savefig('fig/multicore.svg',bbox_inches='tight'); plt.close(f)
print('ok')
