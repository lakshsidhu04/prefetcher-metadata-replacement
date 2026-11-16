import json, math, sys
D=json.load(open(sys.argv[1]))
def g(c,w,t): return D.get(c,{}).get(str(w),{}).get(t)
def pct(a,b): return 100*(a['ipc']/b['ipc']-1) if a and b else None
TR={'sph':'482.sphinx3-1522B','sop':'450.soplex-92B','mcf':'605.mcf_s-1644B','les':'437.leslie3d-273B','omn':'620.omnetpp_s-874B'}
# size sweep: sets -> dirs
def dirs(pol,s):
    c={ 'srrip':{16:'results_pred/p4?',},}
print('--- size sweep, IPC and gain over SRRIP same size')
cand={
 'srrip':['results_inst/srrip/sets{s}','results_pred/p5/srrip_s{s}','results_prof/sweep_srrip_s{s}','results_win/srrip' ],
 'mj':['results_mj/mj/sets{s}','results_pred/p5/mj_s{s}','results_prof/sweep_mj_s{s}','results_win/mockingjay'],
 'util':['results_pred/p4/util_s{s}','results_pred/p5/util_s{s}','results_prof/sweep_util_s{s}','results_pred/p5/util_s256'],
 'oracle':['results_inst/oracle/sets{s}','results_pred/p5/oracle_s{s}','results_prof/sweep_oracle_s{s}','results_win/oracle'],
 'oracle_reuse':['results_prof/sweep_oracle_reuse_s{s}'],
 'prof':['results_prof/sweep_prof_s{s}','results_prof/self'],
}
import os
print([k for k in D if 'p4' in k or 'inst' in k])
for t in ['sph','sop','mcf']:
    for s in [16,32,64,128,256,512,1024,2048,4096]:
        row={}
        for pol,cs in cand.items():
            for c in cs:
                cc=c.format(s=s)
                if '{s}' not in c and s!=256: continue
                v=g(cc,0,TR[t])
                if v: row[pol]=v['ipc']; break
        if row: print(t,s*16,{k:round(v,4) for k,v in row.items()}, {k:round(100*(v/row['srrip']-1),2) for k,v in row.items()} if 'srrip' in row else '')
