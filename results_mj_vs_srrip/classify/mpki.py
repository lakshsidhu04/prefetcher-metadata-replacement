import re,glob,os
rows=[]
for f in sorted(glob.glob('*.txt')):
    s=open(f).read()
    m=re.search(r"LLC TOTAL\s+ACCESS:\s+(\d+)\s+HIT:\s+(\d+)\s+MISS:\s+(\d+)",s)
    i=re.search(r"Finished CPU 0 instructions: (\d+).*IPC: ([\d.]+)",s)
    if not (m and i): print(f,'incomplete'); continue
    rows.append((int(m.group(3))*1000/int(i.group(1)),float(i.group(2)),f[:-len('.champsimtrace.xz.txt')]))
rows.sort(reverse=True)
print(f"{'trace':26}{'LLC MPKI':>10}{'IPC':>8}  memory-intensive (MPKI>=5)")
for mp,ipc,n in rows: print(f"{n:26}{mp:10.2f}{ipc:8.3f}  {'YES' if mp>=5 else 'no'}")
open('memory_intensive.txt','w').write("\n".join(n+'.champsimtrace.xz' for mp,ipc,n in rows if mp>=5)+"\n")
open('mpki.csv','w').write("trace,llc_mpki,ipc\n"+"\n".join(f"{n},{mp:.3f},{ipc}" for mp,ipc,n in rows)+"\n")
