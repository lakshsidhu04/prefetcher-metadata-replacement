import os, re, json, sys
B='/Users/lakshsidhu/ACA/Champsim'
out={}
for root,dirs,files in os.walk(B):
    if '/results' not in root or 'regression' in root or 'logs' in root or 'cancelled' in root: continue
    m=re.search(r'/skip(\d+)$',root)
    if not m: continue
    cfg=os.path.relpath(os.path.dirname(root),B)
    for f in files:
        if not f.endswith('.txt'): continue
        t=open(os.path.join(root,f),errors='ignore').read()
        ipc=re.search(r'CPU 0 cumulative IPC: ([\d.]+) instructions: (\d+)',t)
        if not ipc or int(ipc.group(2))<100000000: continue
        d={'ipc':float(ipc.group(1))}
        for k in ['METADATA_LOOKUPS','METADATA_HITS','PREFETCHES_ISSUED','USEFUL_PREFETCHES','ORPHANED_HITS','METADATA_BYPASSES','REDUNDANT_PREFETCHES','WASTED_PREFETCHES']:
            mm=re.search(k+r':\s*(\d+)',t)
            if mm: d[k]=int(mm.group(1))
        fl=re.search(r'FILTER_TRAIN_EVENTS:?\s*(\d+).*?FILTER_REUSE_BLOCKED:?\s*(\d+)',t,re.S)
        if fl: d['filter_events']=int(fl.group(1)); d['filter_blocked']=int(fl.group(2))
        out.setdefault(cfg,{}).setdefault(m.group(1),{})[f[:-4]]=d
json.dump(out,open(sys.argv[1],'w'),indent=0)
for c in sorted(out): print(c, {k:len(v) for k,v in out[c].items()})
