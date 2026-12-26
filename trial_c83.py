"""Reproduce the stock initial visibility branch and trace final filter membership."""
from trial_c8 import Script,UI,TITLE,constants,op,call,field,check,widget,literal

def trace(raw):
    s=Script(widget(raw))
    old=s.original['Show']
    init=s.original['InitContent']
    resume=len(old)-len(Script(raw).original['Show'])+7
    i=old.index(op(14,27),old.index(op(15,4)))-3
    check(old[i:i+5]==init[150:155] and old.count(op(28,resume))==2,'widget hide')
    # Preserve the original ShouldShowRequest -> append/show or hide path.
    visible=init[131:150]
    visible[5]=op(28,i+19)
    visible[-1]=op(32,i+24)
    code=[op(28,resume+19) if w==op(28,resume) else w for w in old]
    s.replace('Show',code[:i]+visible+code[i:])
    fn='UpdateLastFilteredRequests'
    code=s.original[fn].copy()
    check(code[128]==op(32,38) and code[41]==op(28,129) and not constants(s,fn),'filter loop')
    # Jump out of line after each controller, leaving stock branch targets intact.
    code[123]=op(32,len(code))
    extra=[]
    def string(b):
        extra.append(field(1,4)+field(5,s.append(6,b)))
        return op(5,len(extra)-1)
    def mark(b):
        return [op(8),string(b'RoadCraft C8.3 '+b),op(7,1),op(3,1),op(16,493),op(1)]
    # Only inspect the custom row. Before the loop increment, -5 is the box and -6 the request.
    code += [op(6,-6),op(2),op(60,8),op(28,0)]
    resume_guard=len(code)-1
    code += [op(6,-6),op(10,15),string(TITLE),op(60,7),op(28,0)]
    title_guard=len(code)-1
    for test,label in [([op(6),op(10,70),op(6,-5),*call(18,1)],b'in list'),
                       ([op(6,-6),*call(32)],b'finished'),
                       ([op(6,-6),*call(41)],b'filtered')]:
        code+=test
        code+=[op(28,len(code)+8),*mark(label),op(32,0)]
    code+=mark(b'unavailable')
    for j in [resume_guard,title_guard]:code[j]=op(28,len(code))
    code=[op(32,len(code)) if w==op(32,0) else w for w in code]
    code += [op(6,-4),op(32,124)]
    s.replace(fn,code,extra)
    # Stock also classifies exhausted rewards as completion. The test road
    # has no campaign payout. Check the actual request stored under our key.
    fn='ShouldShowRequest'
    code=s.original[fn].copy()
    check(len(constants(s,fn))==4 and code[97:100]==[op(4),op(72,-3),op(1)]
          and code[135:139]==[op(6,-1),*call(32)] and code[161]==op(6),'filter shape')
    code[97]=op(32,len(code))
    lookup=constants(s,'InitContent')[2:4]+[literal(s)]
    start=len(code)
    code += [op(9,4),op(5,5),*call(7,1),*call(10),*call(15),
             op(2),op(5,6),*call(7,2),op(6,-1),op(60,7),op(28,0)]
    code += [op(4,1),op(72,-3),op(1),op(6,-1),*call(32),op(72,-4),op(1),op(32,161)]
    code[start+18]=op(28,len(code))
    code += [op(4),op(32,98)]
    s.replace(fn,code,lookup)
    return s.encode()

def build(z):
    from trial_diag import GAME,SSL,zipfile
    p,=[n for n in z.namelist() if n.endswith('/'+UI+'_release.sslbin')]
    with zipfile.ZipFile(GAME/SSL) as release:
        raw=release.read(p)
    check(z.read(p)==widget(raw),'expected C8.2 widget')
    return {p:trace(raw)}

if __name__=='__main__':
    from trial_diag import LAB,SSL,GAME,exclusive,upgrade,zipfile
    from trial_c8_run import verify
    with exclusive(LAB):
        verify()
        upgrade('c83',build)
        verify()
