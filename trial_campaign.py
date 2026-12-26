"""One-shot private campaign test. Only use in the disposable test game tree."""
from trial_ssl import Script,check,fields,field,pack,digest,op,call
from runtime_scan import methods

APP='application_mode_rb_simple'
SESSION='game_session'
START='game_startup_fsm_state_initial'
CONNECT='game_startup_fsm_state_connect_to_host'
PIN={
    APP:'03488681b17005d5dfad8546b98cb235da97c7a36534446a8b18ba6bc7b0c024',
    SESSION:'451aeebdf6bb5176ba82f5287127b734807da9f0df5d331777d645a4fddce338',
    START:'b7eb12838aa305df2f4a74e2a1455b7599b063d588b150a550ebb8178f8593e5',
    CONNECT:'a53a3cb81a09f2426ac4d0c06d943b6eb9360501eff0bc1d1b8fff237398cf84',
}

def export_title(s):
    i,=[i for i,(tag,v) in enumerate(s.data) if tag==4]
    table=list(fields(s.data[i][1]))
    ext=[s.names[dict(fields(v))[1]] for k,v in table if k==1]
    types=[dict(fields(v)) for k,v in s.data if k==5]
    def t(name):
        index,=[i for i,r in enumerate(types) if r[1]==4 and ext[r[2]]==name]
        return index
    sig=field(1,11)+field(4,field(1,t(b'void'))+field(2,t(b'string')))
    ids=[i for i,v in enumerate([v for k,v in s.data if k==5]) if v==sig]
    slot=ids[0] if ids else s.append(5,sig)
    name=s.append(6,b'SetWndCaption')
    desc=pack([(1,name),(2,slot),(3,493),(4,1)])
    table.insert(sum(k<=2 for k,v in table),(2,desc))
    s.data[i]=(4,pack(table))

class Trace:
    def __init__(self,s,fn):
        self.s,self.fn=s,fn
        self.original=s.original[fn]
        self.extra=[]
        self.code=[]
        self.base=next(sum(k==4 for k,_ in fields(raw)) for tag,raw in s.data if tag==9 and
                       s.names[dict(fields(dict(fields(raw))[2]))[1]]==fn.encode())
    def string(self,msg):
        index=self.s.append(6,msg.encode())
        self.extra.append(field(1,4)+field(5,index))
        return op(5,self.base+len(self.extra)-1)
    def mark(self,msg):
        self.code.extend([op(8),self.string('RoadCraft C3 '+msg),op(7,1),op(3,1),op(16,493),op(1)])
    def finish(self):
        check(self.original[-1]&255==22,'expected void method')
        self.s.replace(self.fn,self.original[:-1]+self.code+self.original[-1:],self.extra)

def change(name,src):
    check(digest(src)==PIN[name],name+' unexpected resource')
    s=Script(src)
    export_title(s)
    if name==APP:
        t=Trace(s,'HandlerSaveSystem')
        t.mark('private save loaded')
        # Request the built-in Continue action only for a valid current save.
        code=t.original
        check(code[26]==op(28,33),'unexpected save branch')
        t.original=code[:26]+[op(28,34)]+code[27:33]+[op(22,1),op(22,1)]
        t.code.extend([op(6),*call(192),op(1)])
        t.finish()
        t=Trace(s,'HandlerLevelStarted')
        t.mark('scene loaded')
        t.finish()
    if name==START:
        t=Trace(s,'CreateOrWaitHost')
        t.mark('waiting for local host')
        t.finish()
    if name==CONNECT:
        t=Trace(s,'ToLoadLevelState')
        t.mark('loading campaign')
        t.finish()
    if name==SESSION:
        t=Trace(s,'Ready')
        helper=s.external('DebugActivateBuildRoadWindow')
        const=t.base
        t.extra.append(field(1,5)+field(6,helper))
        t.mark('session ready')
        t.code.extend([op(70,const),op(3,2),*call(73,1),op(2),op(60,8)])
        branch=len(t.code)
        t.code.append(None)
        t.mark('plan index 2 returned')
        t.code[branch]=op(28,len(t.original)-1+len(t.code))
        t.finish()
    return s.encode()

def modify(z):
    mods={}
    for name in PIN:
        path,=[n for n in z.namelist() if n.endswith('/'+name+'_release.sslbin')]
        mods[path]=change(name,z.read(path))
    return mods

if __name__=='__main__':
    from trial_diag import upgrade, LAB, exclusive
    with exclusive(LAB):upgrade('c3',modify)
