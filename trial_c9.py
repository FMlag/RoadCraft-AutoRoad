"""Steam Storm single-session drawing. Build from the installed stock archives only."""
import struct
from trial_ssl import Script,fields,field,pack,op,call,check,digest,window,WINDOW,CONTAINER,EXPECTED
from trial_c8 import registration,library,reward_view,constants,UI,BOX,LIB,PINS
from trial_c82 import init_arrays
from trial_c83 import trace
from trial_campaign import export_title

MIN_LENGTH,MAX_LENGTH,MAX_RISE,TOLERANCE=20.,80.,4.,3.
DRAFT=100

class Code:
    def __init__(self,s,base=0):
        self.s,self.base=s,base
        self.version='C9'
        self.words,self.extra,self.labels,self.jumps=[],[],{},[]
    def emit(self,*words):
        self.words.extend(words)
    def label(self,key):
        check(key not in self.labels,'duplicate label')
        self.labels[key]=len(self.words)
    def jump(self,key,conditional=True):
        self.jumps.append((len(self.words),key,28 if conditional else 32))
        self.emit(None)
    def constant(self,raw):
        self.extra.append(raw)
        return op(5,self.base+len(self.extra)-1)
    def number(self,value):
        return self.constant(field(1,3)+b'\x25'+struct.pack('<f',value))
    def mark(self,text):
        index=self.s.append(6,('RoadCraft AutoRoad '+self.version+' | '+text).encode())
        self.emit(op(8),self.constant(field(1,4)+field(5,index)),op(7,1),op(3,1),op(16,493),op(1))
    def finish(self,fn):
        for i,k,t in self.jumps:self.words[i]=op(t,self.labels[k])
        self.s.replace(fn,self.words,self.extra)

def add_fields(s,cls,last,items):
    """Append private members (slot, name, type) to a class after its last stock slot."""
    # Appending names shifts every later record, so locate the class only afterwards.
    members=[(slot,pack([(1,s.append(6,name)),(2,slot),(3,6),(4,0),(9,pack([(1,typ),(2,0)])),(10,b'')]))
             for slot,name,typ in items]
    i,=[j for j,(t,x) in enumerate(s.data) if t==8 and
        dict(fields(x))[1]<len(s.names) and s.names[dict(fields(x))[1]]==cls]
    desc=list(fields(s.data[i][1]))
    old=[(j,dict(fields(x))[2]) for j,(t,x) in enumerate(desc) if t==4]
    check(max(v for _,v in old)==last and [m[0] for m in members]==list(range(last+1,last+1+len(members))),
          'class layout')
    at=old[-1][0]+1
    desc[at:at]=[(4,m) for _,m in members]
    s.data[i]=(8,pack(desc))

def intact(base,new):
    """Every stock record must survive in order. Only functions, classes and imports may change."""
    a,b=Script(base).data,Script(new).data
    for tag in {t for t,_ in a}|{t for t,_ in b}:
        x,y=[v for t,v in a if t==tag],[v for t,v in b if t==tag]
        if tag in (8,9):
            check(len(x)==len(y) and all(dict(fields(p))[1 if tag==8 else 2]==dict(fields(q))[1 if tag==8 else 2]
                                         for p,q in zip(x,y)),'module structure damaged')
        elif tag==4:check(len(x)==len(y),'module imports damaged')
        else:check(y[:len(x)]==x,'module records damaged')
    # The engine binds global functions through the import table. A bare id is not enough.
    s=Script(new)
    known={dict(fields(x))[3] for t,x in fields(dict(b)[4]) if t==2}
    used={(w>>8)-0x800000 for c in s.original.values() for w in c if w&255==16}
    check(used<=known,f'functions not imported: {sorted(used-known)}')

def drawing(raw,debug,*,bend=False):
    check(digest(raw)==EXPECTED[WINDOW] and digest(debug)==EXPECTED[WINDOW+'_debug'],'window build')
    # Take the C8 request registration and the stock host/map guards, no preset points.
    s=Script(registration(window(raw,debug,[])))
    export_title(s)
    fn='GetRoadPlan'
    orig=s.original[fn]
    count=[op(6,-2),op(10,28),*call(13)]
    end=orig.index(op(3,2))
    check(orig[end-len(count):end]==count and orig[end+1]==op(60,7),'plan count guard')
    b=Code(s,len(constants(s,fn)))
    if bend:b.version='C10'
    b.emit(op(0,7 if bend else 5))
    for w in orig[1:end+2]:
        if w&255==28:b.jump('cancel')
        else:b.emit(w)
    b.jump('cancel')
    # Use the release terrain ray. Do not query the debug window or add its +2 m offset.
    pick=s.original['AddPoint']
    check(pick[15]==op(14,19) and pick[34]==op(14,27),'terrain ray')
    b.emit(op(6),*call(19),op(72,-3),op(1))
    for test in ([op(6,-3),op(2),op(60,8)],[op(6,-3),*call(15),op(2),op(60,7)],
                 [op(6,-3),*call(27)]):
        b.emit(*test)
        b.jump('miss')
    b.emit(op(6,-3),op(10,4),*call(8),op(72,-4),op(1))
    pts=[op(6),op(10,52)]
    def add():
        b.emit(*pts,op(6,-4),*call(6,1),op(1))
    def distance(first=None,last=None,dest=-5):
        # V2Dist(V3toV2XZ(points.Back()), V3toV2XZ(cursor))
        b.emit(op(8),op(8),*(first or [op(6,-4)]),op(7,1),op(3,1),op(16,1002),
               op(8),*(last or [*pts,*call(back)]),op(7,1),op(3,1),op(16,1002),
               op(7,2),op(3,2),op(16,182),op(72,dest),op(1))
    edit=s.original['EndEdit']
    k=edit.index(op(16,160),edit.index(op(16,160))+1)
    back,=[(v>>8)-0x800000 for i,v in enumerate(edit[:k]) if i>=k-20 and
           v&255==14 and edit[i-3:i]==[op(10,52),op(7),op(3)]]
    b.emit(op(6,1),op(3,1),op(60,7))
    b.jump('confirm')
    b.emit(*pts,*call(13),op(3,0),op(60,7))
    b.jump('second')
    add()
    b.mark('A: press F again here')
    b.jump('return',False)
    b.label('second')
    b.emit(op(6),op(10,56))
    b.jump('miss')
    if bend:
        distance()
        # A second pair at an already confirmed endpoint commits the draft.
        b.emit(*pts,*call(13),op(3,1),op(60,8))
        b.jump('segment')
        b.emit(b.number(TOLERANCE),op(6,-5),op(62,12))
        b.jump('turn')
        b.emit(op(4,1),op(6),op(73,53),op(1))
        b.mark('Confirm here to build')
        b.jump('return',False)
        b.label('turn')
        b.emit(*pts,*call(13),op(3,2),op(60,7))
        b.jump('miss')
        start=[*pts,op(3,0),*call(4,1)]
        distance(start,None,-6)
        distance(None,start,-7)
        # Limit the change of heading to 60 degrees using the law of cosines.
        for u,v in [(-7,-7),(-6,-6),(-5,-5),(-6,-5)]:
            b.emit(op(6,u),op(6,v),op(47))
            if u!=-7 and (u,v)!=(-6,-6):b.emit(op(40))
        b.emit(op(62,12))
        b.jump('angle')
        b.label('segment')
    else:
        b.emit(*pts,*call(13),op(3,1),op(60,7))
        b.jump('miss')
        distance()
    b.emit(op(6,-5),b.number(MIN_LENGTH),op(62,12))
    b.jump('length')
    if bend:
        b.emit(op(6,-2),*call(48),op(6,-5),op(62,12))
        b.jump('length')
    b.emit(b.number(48. if bend else MAX_LENGTH),op(6,-5),op(62,12))
    b.jump('length')
    a=[*pts,*call(back),op(10,5)]
    y=[op(6,-4),op(10,5)]
    for left,right in [(a,y),(y,a)]:
        b.emit(*left,b.number(MAX_RISE),op(40),*right,op(62,12))
        b.jump('rise')
    add()
    b.mark('Confirm vertex here' if bend else 'B: press F again here to build')
    b.jump('return',False)
    b.label('confirm')
    b.emit(*pts,*call(13),op(3,0),op(60,8))
    b.jump('return')
    distance()
    b.emit(b.number(TOLERANCE),op(6,-5),op(62,12))
    b.jump('miss')
    b.emit(*pts,*call(13),op(3,1),op(60,7))
    b.jump('build')
    b.emit(op(4,1),op(6),op(73,56),op(1))
    b.mark('A set: move to B, press F twice')
    b.jump('return',False)
    b.label('build')
    if bend:
        b.emit(op(6),op(10,53))
        b.jump('vertex')
    else:
        b.emit(*pts,*call(13),op(3,2),op(60,7))
        b.jump('miss')
    b.emit(op(6),op(10,56))
    b.jump('miss')
    b.emit(op(6),*call(80),op(1),*count,op(3,3),op(60,7))
    b.jump('miss')
    b.mark('Plan added: reopen Roads')
    if bend:
        b.emit(op(4,1),op(6),op(73,53),op(1),op(4,0),op(6),op(73,56),op(1))
        b.jump('return',False)
    else:
        b.jump('cancel',False)
    if bend:
        b.label('vertex')
        b.mark('Vertex set: F twice here to build, or add one bend')
        b.jump('return',False)
        b.label('angle')
        b.mark('Reset: turn exceeds 60 degrees')
        b.jump('cancel',False)
    for name,msg in [('length','Reset: use 20-48 m' if bend else 'Reset: use 20-80 m'),('rise','Reset: height difference over 4 m'),
                     ('miss','Reset: confirm on same terrain point')]:
        b.label(name)
        b.mark(msg)
        b.jump('cancel',False)
    b.label('cancel')
    b.emit(op(6),*call(82),op(1),op(4,0),op(6),op(73,56),op(1))
    b.label('return')
    b.emit(op(2),op(21,2))
    b.finish(fn)
    return s.encode()

def interface(raw):
    s=Script(trace(raw))
    typ=s.external('DebugActivateBuildRoadWindow')
    name=s.append(6,b'autoRoadDraft')
    idx,=[i for i,(tag,v) in enumerate(s.data) if tag==8 and
          s.names[dict(fields(v))[1]]==b'UiEagleModeInfrastructureWidgetController']
    desc=list(fields(s.data[idx][1]))
    members=[(i,dict(fields(v))) for i,(tag,v) in enumerate(desc) if tag==4]
    check(max(m[2] for i,m in members)==DRAFT-1,'widget layout')
    # Append a private reference after existing members. No stock slots are renumbered.
    member=pack([(1,name),(2,DRAFT),(3,6),(4,0),(9,pack([(1,typ),(2,0)])),(10,b'')])
    desc.insert(members[-1][0]+1,(4,member))
    s.data[idx]=(8,pack(desc))
    clear=[op(2),op(6),op(73,DRAFT),op(1)]
    hide=s.original['Hide']
    s.replace('Hide',hide[:-1]+clear+hide[-1:])
    # A subtab change can happen without Hide. Discard both points on leaving Roads.
    update='UpdateLastFilteredRequests'
    code=s.original[update].copy()
    check(code[168]==op(22,1) and code[20]==op(73,62),'filter exit')
    code[168]=op(32,len(code))
    code.extend([op(6),op(10,62),op(3,10),op(60,8),op(28,len(code)+9),*clear,op(22,1)])
    s.replace(update,code)
    fn='SwitchRequestsFilterRequest'
    old=s.original[fn]
    check(not constants(s,fn) and old[:2]==[op(6),op(10,65)],'filter layout')
    b=Code(s)
    b.constant(field(1,5)+field(6,typ))
    b.emit(op(6),op(10,59),*call(52),op(3,10),op(60,7))
    b.jump('reset')
    b.emit(op(6),op(10,DRAFT),op(2),op(60,7))
    b.jump('use')
    b.emit(op(6),op(10,65))
    b.jump('native')
    b.emit(op(70,0),op(6),op(73,DRAFT),op(1))
    b.label('use')
    b.emit(op(6),op(10,65))
    b.jump('completed')
    for phase in (1,0):
        if not phase:b.label('completed')
        b.emit(op(6),op(10,DRAFT),op(3,phase),*call(73,1),op(1))
        b.jump('native',False)
    b.label('reset')
    b.emit(*clear)
    b.label('native')
    b.emit(*old)
    b.finish(fn)
    return s.encode()

def modules(src):
    for k,h in {**PINS,**EXPECTED}.items():
        check(digest(src[k])==h,'unexpected game module: '+k)
    return {WINDOW:drawing(src[WINDOW],src[WINDOW+'_debug']),UI:interface(src[UI]),
            CONTAINER:init_arrays(src[CONTAINER+'_debug']),LIB:library(src[LIB]),BOX:reward_view(src[BOX])}
