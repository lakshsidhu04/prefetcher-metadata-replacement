import json, math, matplotlib
matplotlib.use('svg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
D=json.load(open('data.json'))
def g(c,w,t): return D.get(c,{}).get(str(w),{}).get(t)
INK='#0b0b0b'; INK2='#52514e'; MUTED='#8a8984'; GRID='#e4e3df'; SURF='#ffffff'
C={'SRRIP':'#9a9993','Mockingjay':'#2a78d6','Utility predictor':'#eb6834','Oracle':'#1baf7a','ODMR':'#eda100','other':'#bdbcb6'}
plt.rcParams.update({'font.family':'Helvetica','font.size':9,'axes.edgecolor':GRID,'axes.labelcolor':INK2,'xtick.color':INK2,'ytick.color':INK2,
 'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.color':GRID,'grid.linewidth':0.6,'svg.fonttype':'none','figure.facecolor':SURF,'axes.facecolor':SURF})
def save(f,name): f.savefig(f'fig/{name}.svg',bbox_inches='tight'); plt.close(f)
base='results_win/srrip'; pts=[(w,t) for w in D[base] for t in D[base][w]]
def gm(c):
    s=sum(math.log(g(c,w,t)['ipc']/g(base,w,t)['ipc']) for w,t in pts); return 100*(math.exp(s/len(pts))-1)
# F2 headline
rows=[('SRRIP (Triangel default)',None,'SRRIP',0.0),('Mockingjay','results_win/mockingjay','Mockingjay',None),('Mockingjay, no bypass','results_mj/mj_nobypass/sets256','Mockingjay',None),
('Utility predictor (first, 16-way)','results_win/util_sampled_w16','Utility predictor',None),('Utility predictor (final, BRRIP)','results_pred/p5/util_s256','Utility predictor',None),
('Reuse × utility (mj_util)','results_impl/hk/mjutil_s256','other',None),('ODMR (outcome-driven)','results_impl/odmr/odmr_s256','ODMR',None),('Utility oracle (upper bound)','results_win/oracle','Oracle',None)]
vals=[(n,(gm(c) if c else v),col) for n,c,col,v in rows]
f,ax=plt.subplots(figsize=(6.6,2.9))
y=range(len(vals))[::-1]
for yi,(n,v,col) in zip(y,vals):
    ax.barh(yi,v,height=0.62,color=C[col]); ax.text(v+0.02,yi,f'+{v:.2f}%',va='center',color=INK,fontsize=8.5)
ax.set_yticks(list(y)); ax.set_yticklabels([n for n,_,_ in vals],color=INK); ax.set_xlim(0,1.55)
ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_:f'+{x:.1f}%' if x else '0')); ax.grid(axis='y',visible=False)
ax.set_xlabel('Geometric-mean IPC gain over SRRIP, 42 trace-windows, 4,096-entry table'); ax.tick_params(axis='y',length=0)
save(f,'headline')
# F3 per-trace
traces=[('482.sphinx3-1522B','sphinx3'),('450.soplex-92B','soplex'),('437.leslie3d-273B','leslie3d'),('620.omnetpp_s-874B','omnetpp'),('605.mcf_s-1644B','mcf-1644B'),('605.mcf_s-665B','mcf-665B'),('623.xalancbmk_s-700B','xalancbmk'),('462.libquantum-1343B','libquantum')]
S=[('Mockingjay','results_win/mockingjay'),('Utility predictor','results_pred/p5/util_s256'),('ODMR','results_impl/odmr/odmr_s256'),('Oracle','results_win/oracle')]
f,ax=plt.subplots(figsize=(7.6,2.7)); W=0.19
for i,(n,c) in enumerate(S):
    xs=[];ys=[]
    for j,(t,_) in enumerate(traces):
        v=[g(c,w,t)['ipc']/g(base,w,t)['ipc']-1 for w,tt in pts if tt==t]
        xs.append(j+(i-1.5)*W*1.08); ys.append(100*sum(v)/len(v))
    ax.bar(xs,ys,width=W,color=C[n],label=n)
    if n=='Oracle':
        for x_,y_ in zip(xs,ys): ax.text(x_,y_+0.06,f'{y_:.1f}',ha='center',fontsize=7,color=INK2)
ax.axhline(0,color=MUTED,lw=0.8); ax.set_xticks(range(len(traces))); ax.set_xticklabels([b for _,b in traces],color=INK,fontsize=8.5); ax.grid(axis='x',visible=False)
ax.set_ylabel('Avg IPC gain over SRRIP (%)'); ax.legend(ncol=4,frameon=False,loc='upper right',fontsize=8,handlelength=1)
ax.set_ylim(-0.4,4.3); save(f,'pertrace')
# F4 size sweep, speedup over no prefetching
nopf={t:g('results_win/nopf',0,t)['ipc'] for t in D['results_win/nopf']['0']}
cand={'SRRIP':['results_inst/srrip/sets{s}','results_prof/sweep_srrip_s{s}','results_win/srrip'],
'Mockingjay':['results_mj/mj/sets{s}','results_pred/p5/mj_s{s}','results_prof/sweep_mj_s{s}','results_win/mockingjay'],
'Utility predictor':['results_pred/p4/util_s{s}','results_pred/p5/util_s{s}','results_prof/sweep_util_s{s}','results_pred/p5/util_s256'],
'Oracle':['results_inst/oracle/sets{s}','results_pred/p5/oracle_s{s}','results_prof/sweep_oracle_s{s}','results_win/oracle']}
f,axs=plt.subplots(1,3,figsize=(7.0,2.6))
for ax,(t,lab) in zip(axs,[('482.sphinx3-1522B','sphinx3'),('450.soplex-92B','soplex'),('605.mcf_s-1644B','mcf-1644B')]):
    for n,cs in cand.items():
        xs=[];ys=[]
        for s in [16,32,64,128,256,512,1024,2048,4096]:
            for c in cs:
                if '{s}' not in c and s!=256: continue
                v=g(c.format(s=s),0,t)
                if v: xs.append(s*16); ys.append(100*(v['ipc']/nopf[t]-1)); break
        ax.plot(xs,ys,color=C[n],lw=2,marker='o',ms=3.2,label=n,zorder=3 if n!='SRRIP' else 2)
    ax.set_xscale('log',base=2); ax.set_title(lab,color=INK,fontsize=9.5,loc='left')
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{int(x/1024)}K' if x>=1024 else f'{int(x)}'))
    ax.set_xticks([256,1024,4096,16384,65536] if lab!='mcf-1644B' else [256,1024,4096,8192])
    ax.axvline(4096,color=MUTED,lw=0.8,ls=(0,(3,3)))
axs[0].set_ylabel('IPC gain over no prefetching (%)'); axs[1].set_xlabel('Metadata table entries (log scale); dashed line = 4,096-entry default')
h,l=axs[0].get_legend_handles_labels(); f.legend(h,l,ncol=4,frameon=False,loc='upper center',bbox_to_anchor=(0.5,1.08),fontsize=8)
f.tight_layout(); save(f,'sweep')
# F5 regime
tr=[('482.sphinx3-1522B','sphinx3'),('450.soplex-92B','soplex'),('437.leslie3d-273B','leslie3d'),('620.omnetpp_s-874B','omnetpp'),('605.mcf_s-1644B','mcf-1644B'),('623.xalancbmk_s-700B','xalancbmk')]
f,ax=plt.subplots(figsize=(7.2,2.5)); W=0.36
for i,(n,c,col) in enumerate([('SRRIP, 262,144 entries (≈1 MB)','results_prof/profile','SRRIP'),('Oracle, 4,096 entries (≈16 KB)','results_win/oracle','Oracle')]):
    xs=[j+(i-0.5)*W*1.1 for j in range(len(tr))]; ys=[100*(g(c,0,t)['ipc']/nopf[t]-1) for t,_ in tr]
    ax.bar(xs,ys,width=W,color=C[col],label=n)
    for x_,y_ in zip(xs,ys): ax.text(x_,y_+1,f'{y_:.1f}',ha='center',fontsize=7.5,color=INK2)
ax.set_xticks(range(len(tr))); ax.set_xticklabels([b for _,b in tr],color=INK); ax.grid(axis='x',visible=False)
ax.set_ylabel('IPC gain over no prefetching (%)'); ax.legend(frameon=False,fontsize=8,loc='upper right'); ax.set_ylim(0,70)
save(f,'regime')
print('ok')
