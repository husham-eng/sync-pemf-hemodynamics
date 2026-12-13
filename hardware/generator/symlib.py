import copy, os
from sexp import parse, find, find1, Q
SYMDIR='/usr/share/kicad/symbols'
_cache={}
def lib(name):
    if name not in _cache:
        _cache[name]=parse(open(os.path.join(SYMDIR,name+'.kicad_sym')).read())[0]
    return _cache[name]
def raw(libname, sym):
    for e in find(lib(libname),'symbol'):
        if e[1]==sym: return e
    raise KeyError(libname+':'+sym)
def flat(libname, sym):
    s=copy.deepcopy(raw(libname,sym))
    ext=find1(s,'extends')
    if not ext: return s
    base=flat(libname, ext[1])
    b=copy.deepcopy(base); bname=b[1]
    b[1]=Q(sym)
    for sub in find(b,'symbol'):
        sub[1]=Q(sub[1].replace(bname, sym,1))
    props={p[1]:p for p in find(s,'property')}
    for i,e in enumerate(b):
        if isinstance(e,list) and e and e[0]=='property' and e[1] in props:
            b[i]=props.pop(e[1])
    # insert remaining new props after last property
    idx=max(i for i,e in enumerate(b) if isinstance(e,list) and e and e[0]=='property')
    for p in props.values():
        idx+=1; b.insert(idx,p)
    return b
def pins(symnode):
    """return list of dict(num,name,x,y,ang,unit,type,hidden)"""
    out=[]; name=symnode[1]
    for sub in find(symnode,'symbol'):
        parts=sub[1].rsplit('_',2); unit=int(parts[1]); style=int(parts[2])
        if style>1: continue
        for p in find(sub,'pin'):
            at=find1(p,'at'); nm=find1(p,'name'); nu=find1(p,'number')
            out.append(dict(num=str(nu[1]),name=str(nm[1]),x=float(at[1]),y=float(at[2]),ang=float(at[3]) if len(at)>3 else 0.0,
                            unit=unit,type=p[1],hidden=('hide' in p)))
    return out
def units(symnode):
    return sorted({int(s[1].rsplit('_',2)[1]) for s in find(symnode,'symbol')} - {0}) or [1]
