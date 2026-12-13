import sys
from sexp import parse, find, find1
from design import COMPONENTS
n=parse(open(sys.argv[1]).read())[0]
nets=find1(n,'nets')
got={}
for net in find(nets,'net'):
    name=find1(net,'name')[1]
    for node in find(net,'node'):
        ref=find1(node,'ref')[1]; pin=find1(node,'pin')[1]
        if ref.startswith('#'): continue
        got[(ref,pin)]=name
err=0
for c in COMPONENTS:
    for p,net in c['pins'].items():
        g=got.get((c['ref'],p))
        if net is None:
            if g and not g.startswith('unconnected'): print('NC but got',c['ref'],p,g); err+=1
            continue
        exp=net
        if g is None or g.lstrip('/')!=exp: print('MISMATCH',c['ref'],p,exp,g); err+=1
# single-pin nets
from collections import Counter
cnt=Counter(v for v in got.values())
for k,v in cnt.items():
    if v==1 and not k.startswith('unconnected'): print('single-pin net',k)
print('errors',err,'nets',len(cnt))
