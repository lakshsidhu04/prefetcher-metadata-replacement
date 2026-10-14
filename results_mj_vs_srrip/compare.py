import re,glob,os
def parse(f):
    s=open(f).read()
    d={}
    m=re.search(r"CPU 0 cumulative IPC: ([\d.]+)",s); d['ipc']=float(m.group(1)) if m else None
    for k in ["METADATA_LOOKUPS","METADATA_HITS","PREFETCHES_ISSUED","USEFUL_PREFETCHES"]:
        m=re.search(k+r": (\d+)",s); d[k]=int(m.group(1)) if m else None
    m=re.search(r"LLC LOAD\s+ACCESS:\s+(\d+)\s+HIT:\s+(\d+)\s+MISS:\s+(\d+)",s)
    d['llc_miss']=int(m.group(3)) if m else None
    return d
print(f"{'trace':28}{'IPC srrip':>10}{'IPC mj':>10}{'dIPC%':>8}{'LLC ld miss s':>14}{'mj':>10}{'useful s':>10}{'mj':>10}{'mdhit s':>9}{'mj':>9}")
for f in sorted(glob.glob('triangel_srrip/../triangel_srrip/*.txt')):
    t=os.path.basename(f)[:-4]
    a=parse(f); b=parse(f'triangel/{t}.txt')
    if None in (a['ipc'],b['ipc']): print(t,'incomplete'); continue
    print(f"{t[:27]:28}{a['ipc']:10.4f}{b['ipc']:10.4f}{100*(b['ipc']/a['ipc']-1):8.2f}{a['llc_miss']:14}{b['llc_miss']:10}{a['USEFUL_PREFETCHES']:10}{b['USEFUL_PREFETCHES']:10}{a['METADATA_HITS']:9}{b['METADATA_HITS']:9}")
