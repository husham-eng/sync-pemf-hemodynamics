import subprocess, sys
# usage: python3 iterate.py WORKDIR   (WORKDIR holds empulse_controller.kicad_pcb from gen_pcb.py)
W=sys.argv[1] if len(sys.argv)>1 else '.'
pri=[]; best=None
for it in range(8):
    r=subprocess.run(['python3','autoroute.py',f'{W}/empulse_controller.kicad_pcb',f'{W}/routed_{it}.kicad_pcb','|'.join(pri)],capture_output=True,text=True)
    line=[l for l in r.stdout.splitlines() if l.startswith('FAILNETS:')][0][9:]
    fails=[x for x in line.split('|') if x]
    print(it,'pri',pri,'fails',fails,flush=True)
    if best is None or len(fails)<best[0]: best=(len(fails),it)
    if not fails: break
    for f in fails:
        if f not in pri: pri.insert(0,f)
        else: pri.remove(f); pri.insert(0,f)
print('BEST',best)
