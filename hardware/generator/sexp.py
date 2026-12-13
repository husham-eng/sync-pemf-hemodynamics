import re
TOK = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')
class Q(str):  # quoted string
    pass
def parse(text):
    pos=0; stack=[[]]
    n=len(text)
    while pos<n:
        m=TOK.match(text,pos)
        if not m:
            if text[pos:].strip()=='' : break
            raise ValueError(text[pos:pos+50])
        pos=m.end()
        if m.group(1): stack.append([])
        elif m.group(2):
            x=stack.pop(); stack[-1].append(x)
        elif m.group(3) is not None: stack[-1].append(Q(m.group(3).replace('\\"','"').replace('\\\\','\\')))
        elif m.group(4) is not None: stack[-1].append(m.group(4))
    return stack[0]
def dump(x, ind=0):
    if isinstance(x,list):
        simple = all(not isinstance(e,list) for e in x)
        if simple:
            return '(' + ' '.join(dump(e) for e in x) + ')'
        parts=[]; s='('
        head=[]; i=0
        while i<len(x) and not isinstance(x[i],list):
            head.append(dump(x[i])); i+=1
        s+= ' '.join(head)
        for e in x[i:]:
            s+='\n'+'  '*(ind+1)+dump(e,ind+1)
        return s+')'
    if isinstance(x,Q):
        return '"'+x.replace('\\','\\\\').replace('"','\\"')+'"'
    if isinstance(x,float):
        s=('%.4f'%x).rstrip('0').rstrip('.')
        return '0' if s in ('-0','') else s
    return str(x)
def find(node, key):
    return [e for e in node if isinstance(e,list) and e and e[0]==key]
def find1(node,key):
    r=find(node,key); return r[0] if r else None
