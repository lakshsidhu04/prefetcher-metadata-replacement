import json, math, sys
D=json.load(open(sys.argv[1]))
def g(cfg,w,t): return D.get(cfg,{}).get(str(w),{}).get(t)
base='results_win/srrip'
pts=[(w,t) for w in D[base] for t in D[base][w]]
print('points',len(pts))
def gm(cfg,ref=base,points=pts):
    s=0;n=0;miss=0
    for w,t in points:
        a=g(cfg,w,t); b=g(ref,w,t)
        if a and b: s+=math.log(a['ipc']/b['ipc']); n+=1
        else: miss+=1
    return (math.exp(s/n)-1)*100 if n else None, n, miss
P={'nopf':'results_win/nopf','MJ':'results_win/mockingjay','MJ-nobypass':'results_mj/mj_nobypass/sets256',
'util_w16':'results_win/util_sampled_w16','util_final':'results_pred/p5/util_s256','mj_util':'results_impl/hk/mjutil_s256',
'odmr':'results_impl/odmr/odmr_s256','oracle':'results_win/oracle'}
for k,c in P.items():
    r=gm(c); print(f'{k:12s} {r[0]:+.3f}% n={r[1]} miss={r[2]}')
print('srrip vs nopf', gm(base,'results_win/nopf'))
traces=sorted({t for w,t in pts})
print('\nper-trace average gain over SRRIP (all windows)')
print('trace', list(P))
for t in traces:
    row=[]
    for k,c in P.items():
        v=[g(c,w,t)['ipc']/g(base,w,t)['ipc']-1 for w,tt in pts if tt==t and g(c,w,t)]
        row.append(f'{100*sum(v)/len(v):+.2f}({len(v)})' if v else '-')
    print(t,row)
print('\nwindow 0 table')
W0={**P,'hawkeye':'results_impl/hk/hawkeye_s256','odmr_util':'results_impl/odmr/odmru_s256','prof':'results_prof/self','oracle_reuse':'results_impl/reuse/oracle_reuse_s256'}
for t in traces:
    b=g(base,0,t)
    print(t, f"ipc={b['ipc']:.4f} hits={b.get('METADATA_HITS')}", ' '.join(f"{k}={100*(g(c,0,t)['ipc']/b['ipc']-1):+.2f}" for k,c in W0.items() if g(c,0,t)))
# six-trace window-0 geomean for hawkeye comparisons
six=[('0',t) for t in traces if g('results_impl/hk/hawkeye_s256',0,t)]
print('\nhawkeye traces', [t for _,t in six])
for k in ['MJ','util_final','util_w16','mj_util','odmr','oracle']:
    print(k, gm(P[k],points=six))
for k in ['hawkeye','odmr_util']: print(k, gm(W0[k],points=six))
