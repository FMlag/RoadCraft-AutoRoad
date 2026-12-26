"""Supply the empty domain and zone-cell arrays required by RoadPlan's lifecycle."""
from trial_c8 import constants
from trial_ssl import Script,CONTAINER,EXPECTED,digest,op,check

def init_arrays(raw):
    check(digest(raw)==EXPECTED[CONTAINER+'_debug'],'container build')
    s=Script(raw)
    old=s.original['DbgInit']
    check(old[490:493]==[op(6,-13),op(73,11),op(1)],'expected zones assignment')
    extra=[]
    code=[]
    base=len(constants(s,'DbgInit'))
    for helper,slot in [('GetDomainsControllers',12),('GetZoneCells',14)]:
        check(s.original[helper][1]==op(70,0),'expected array constructor')
        code.extend([op(70,base+len(extra)),op(6,-13),op(73,slot),op(1)])
        extra.append(constants(s,helper)[0])
    def shift(w):
        if w&255 in (28,29,30,31,32) and (w>>8)-0x800000>=493:
            return w+256*len(code)
        return w
    changed=list(map(shift,old))
    s.replace('DbgInit',changed[:493]+code+changed[493:],extra)
    return s.encode()

def build(z):
    p,=[n for n in z.namelist() if n.endswith('/'+CONTAINER+'_release.sslbin')]
    return {p:init_arrays(z.read(p))}

if __name__=='__main__':
    from trial_c8_run import verify
    from trial_diag import exclusive,upgrade,LAB
    with exclusive(LAB):
        verify()
        upgrade('c82',build)
        verify()
