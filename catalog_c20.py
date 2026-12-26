"""One map profile per installation. Schema keys never depend on display names."""
from contextvars import ContextVar
from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path
from autoroad import check
from trial_c9 import op,call,field,Script,constants,fields
from trial_c8 import UID,TITLE

LIMIT=15
SLOT,KEY,NAME=106,107,108
HEAD=103                       # manager, physical road index plus one; zero means idle
CURRENT=ContextVar('road_catalog',default=None)

@dataclass(frozen=True)
class Catalog:
    level:str
    base:int
    titles:tuple
    network:bool=False
    mouse:bool=False            # C25 planning mode, needs the preview build
    roads:tuple=()              # follow_c30.flat, the roads this map already has
    center:tuple=(0.,0.)        # middle of the terrain in world metres
    boxes:tuple=()              # only for the entries of maps
    maps:tuple=()               # one Catalog per map this build works on
    defaults:tuple=None         # settings_c32.ITEMS as installed, None without the menu

    def uid(self,i):
        return UID if i==0 else f'AutoRoad_R2_{i:03d}'.encode()

    def prefix(self,i):
        return f'AutoRoadR1_{i}_'.encode()

    @property
    def keys(self):
        return [self.uid(i) for i in range(LIMIT)]

    @property
    def end(self):return self.base+LIMIT

    @property
    def title_bytes(self):return [title.encode() for title in self.titles]

def road_names(path=None):
    rows=Path(path).read_text(encoding='utf-8-sig').splitlines() if path and Path(path).exists() else []
    check(len(rows)<=LIMIT,'Too many road labels')
    result=[]
    for i in range(LIMIT):
        label=rows[i].strip() if i<len(rows) else ''
        check(len(label)<=24 and all(c.isprintable() and c not in '<>{}%' for c in label),
              f'Invalid road name on line {i+1}')
        result.append(f'AutoRoad {i+1:02d}'+(' · '+label if label else ''))
    return tuple(result)

@contextmanager
def configuration(catalog):
    token=CURRENT.set(catalog)
    try:yield
    finally:CURRENT.reset(token)

def opened(catalog):
    """Field of the stock list: the road whose details were asked for. See key_c26.stock_roads."""
    from trial_c9 import DRAFT
    return DRAFT+1+bool(catalog.network)

def string(s,data):return field(1,4)+field(5,s.append(6,data))

def select_fields(b,key,columns,label,fail='return'):
    """Dispatch once per slot, even when it supplies several literals."""
    for i,values in enumerate(zip(*(items for items,_ in columns),strict=True)):
        b.emit(*key,op(3,i),op(60,7))
        b.jump(f'{label}next{i}')
        # Leave one value per column. All successful arms have the same
        # stack height and share the stores below, including their pops.
        for data in reversed(values):b.emit(b.constant(string(b.s,data)))
        b.jump(label,False)
        b.label(f'{label}next{i}')
    b.jump(fail,False)
    b.label(label)
    for _,dest in columns:b.emit(*dest,op(1))

def select(b,key,items,dest,label,fail='return'):
    select_fields(b,key,[(items,dest)],label,fail)

def bind_window(b,catalog):
    select_fields(b,[op(6),op(10,SLOT)],[
        (catalog.keys,[op(6),op(73,KEY)]),
        (catalog.title_bytes,[op(6),op(73,NAME)])],'bindRoad')

def replace_literal(s,fn,ids):
    """Expand a constant into a field load without changing existing branch targets."""
    c=s.original[fn].copy()
    for i,w in enumerate(c.copy()):
        if w in ids:
            c[i]=op(32,len(c))
            c.extend([op(6),op(10,ids[w]),op(32,i+1)])
    s.replace(fn,c)

def allow_list(s,fn,where,key,accepted,miss,items):
    """Jump to accepted only on an exact UID/name match."""
    c=s.original[fn].copy()
    c[where]=op(32,len(c))
    base=len(constants(s,fn))
    for j in range(len(items)):
        c.extend([*key,op(5,base+j),op(60,8),op(28,accepted)])
    c.append(op(32,miss))
    s.replace(fn,c,[string(s,k) for k in items])

def interface_rows(raw,catalog):
    """Repeat the verified C8.3 row factory, keeping the native Show epilogue unique."""
    s=Script(raw)
    fn='Show'
    c=s.original[fn]
    first=7
    # The null/duplicate branches point to the first native instruction after the factory.
    stops=[(w>>8)-8388608 for w in c[first:] if w&255==28]
    end=max(stops)
    check(stops.count(end)==2 and not any(w&255 in (28,29,30,31,32) for w in c[end:]),'Row factory layout')
    const=constants(s,fn)
    idx,=[i for i,x in enumerate(const) if dict(fields(x)).get(1)==4 and
          s.names[dict(fields(x))[5]]==UID]
    out=c[:first]
    for j in range(LIMIT):
        delta=len(out)-first
        for w in c[first:end]:
            if w&255 in (28,29,30,31,32):
                check(first<=(w>>8)-8388608<=end,'Cross-row jump')
                w+=delta<<8
            elif w==op(5,idx):w=op(5,len(const)+j)
            out.append(w)
    s.replace(fn,out+c[end:],[string(s,k) for k in catalog.keys])
    s=Script(s.encode())
    if catalog.network and catalog.maps:
        # A guest may already be watching the list when the host commits.
        # Run the same identity-checked factory once before re-filtering.
        # Use the original Show constants, including the eight different UIDs.
        fn='UpdateLastFilteredRequests'
        old=s.original[fn].copy()
        from key_c26 import REFRESH
        check(old[1]==op(6),'unexpected filter entry')
        old[0]=op(0,max(10,(old[0]>>8)-8388608))
        old[1]=op(32,len(old))
        start=len(old)
        old.extend([op(6),op(10,REFRESH),op(3,1),op(60,7),op(28,0),op(3,0),op(6),op(73,REFRESH),op(1)])
        delta=len(old)-first
        offset=len(constants(s,fn))
        for w in out[first:]:
            if w&255 in (28,29,30,31,32):w+=delta<<8
            elif w&255 in (5,9,70):w+=offset<<8
            old.append(w)
        old[start+4]=op(28,len(old))
        s.replace(fn,old+[op(6),op(32,2)],constants(s,'Show'))
        s=Script(s.encode())
    fn='ShouldShowRequest'
    c=s.original[fn]
    factory=(c[97]>>8)-8388608
    check(c[97]&255==32 and c[factory+18]&255==28,'Road filter layout')
    accepted=len(c)
    from settings_c32 import active
    if active(catalog):
        # They have a list of their own on the planning page. Here only one whose details are open.
        c.extend([op(6,-1),*call(32),op(28,accepted+7),op(4,0),op(21,2),
                  op(6),op(10,opened(catalog)),op(6,-1),op(60,7),op(28,accepted+5),op(32,factory+19)])
    else:c.extend([op(6,-1),*call(32),op(28,factory+19),op(4,0),op(21,2)])
    allow_list(s,fn,97,[op(6,-1),*call(39)],accepted,(c[factory+18]>>8)-8388608,catalog.keys)
    return s.encode()

def registration(raw):
    s=Script(raw)
    replace_literal(s,'EndEdit',{op(5,10):KEY,op(5,11):NAME})
    return s.encode()

def library(raw,catalog):
    s=Script(raw)
    c=s.original['Add']
    i,=[i for i in range(len(c)) if c[i:i+3]==[op(6,1),op(5,3),op(60,7)]]
    allow_list(s,'Add',i,[op(6,1)],i+4,len(c)-1,catalog.keys)
    return s.encode()

def reward(raw,catalog):
    s=Script(raw)
    fn='CreateDefaultRequestInfo'
    c=s.original[fn]
    start=(c[14]>>8)-8388608
    check(c[start+5]==op(28,193),'Reward branch')
    c[14]=op(28,len(c))
    c.append(op(32,0))
    allow_list(s,fn,len(c)-1,c[start:start+3],start+6,193,catalog.title_bytes)
    return s.encode()

def management(s,b,catalog,f,save,put,get,require,go,invoke,clear,crew,ux=None,where=()):
    from settings_c32 import base,active
    first=lambda k=0:base(catalog,where,k)
    """Cancel only the selected road. Its slot stays allocated so indices never slide."""
    from trial_c13 import named
    from manage_c15 import TIMES
    from smart_c11 import ERROR,STATUS,PENDING
    v=lambda i:[op(6,-i)]
    n=lambda i:[op(3,i)]
    same=lambda x,y:x+y+[op(60,7)]
    valid=lambda x:x+[op(2),op(60,8)]
    lt=lambda x,y:x+y+[op(61,9)]
    plus=lambda x,y:x+y+[op(39)]
    def do(x):b.emit(*x,op(1))
    def tell(k):
        put(ERROR,n(k))
        put(PENDING,[op(2)])
        go('return')
    root=b.constant(constants(s,'GetPlansManager')[0])
    system=b.constant(field(1,5)+field(6,named(s,'InfrastructureRequestSystem')))
    manager=v(2)
    plans=manager+[op(10,28)]
    count=invoke(plans,13)
    b.label('manage')
    # A new draft and a load hook both need the regular map entry path.
    require(lt([op(6,1)],n(2)),'fresh')
    mouse=ux and ux.mouse
    if mouse and active(catalog):
        # The map entry always starts a draft, even above an existing road.
        # Only the list's management key may start a cancellation.
        from map_panel_c42 import EDIT
        require(manager+[op(10,EDIT),op(6),op(60,8)],'fresh')
    if mouse:mouse.leaving()
    if ux and ux.live:
        # A stored draft comes back before this press can pick or pause a road.
        ux.stashed('mNoDraft')
        go('fresh')
        b.label('mNoDraft')
        ux.live.link()                  # map ticks time out the presses below
    require(same(invoke(get(52),13),n(0)),'fresh')
    require(get(PENDING)+[op(2),op(60,7)],'fresh')
    panel=mouse and active(catalog)
    if panel:
        from map_panel_c42 import MANAGE,SELECTED
        direct=same([op(6,1)],n(MANAGE))
        b.label('panelManage')
    save(100,[op(9,(root>>8)-0x800000),system,*call(13,1)])
    require(valid(v(100)),'cancel')
    save(100,invoke(invoke(v(100),10),15))
    if panel:
        require(direct,'pointerManage')
        put(ERROR,n(0))
        require(invoke(v(1),233),'invalidSelection')
        require(same(invoke(get(52),13),n(0)),'invalidSelection')
        save(110,manager+[op(10,SELECTED)])
        require(lt(n(-1),v(110)),'invalidSelection')
        require(lt(v(110),n(LIMIT)),'invalidSelection')
        require(lt(plus(v(110),first()),count),'invalidSelection')
        go('findPlan')
        b.label('invalidSelection')
        put(TIMES,n(0))
        go('return')
        b.label('pointerManage')
    # With the pointer on the panel or off the ground, F means planning, not this road.
    miss='fresh' if mouse else 'return'
    if mouse:require(invoke(manager+[op(10,22)],35)+[op(33)],miss)
    save(103,invoke(manager+[op(10,22)],32))
    require(valid(v(103)),miss)
    require(invoke(v(103),8),miss)
    save(103,invoke(v(103),6))
    save(110,n(0))
    save(111,f(8))
    save(112,n(-1))
    b.label('findPlan')
    require(lt(plus(v(110),first()),count),'selectedPlan')
    select(b,v(110),catalog.keys,[op(72,-113)],'lookupRequest')
    save(101,v(100)+[op(2),*v(113),*call(7,2)])
    bad='invalidSelection' if panel else 'return'
    require(valid(v(101)),bad)
    require(invoke(v(101),32)+[op(33)],'nextPlan')
    save(102,invoke(plans,4,plus(v(110),first())))
    require(same(invoke(v(101),57),v(102)),bad)
    if panel:
        require(direct,'pointerSections')
        save(112,v(110))
        save(115,v(101))
        save(116,v(102))
        go('onPlan')
        b.label('pointerSections')
    save(105,invoke(v(102),54))
    save(104,n(0))
    b.label('findSection')
    require(lt(v(104),invoke(v(105),13)),'nextPlan')
    save(114,invoke(invoke(v(105),4,v(104)),44,v(103)))
    require(v(111)+v(114)+[op(62,12)],'nextSection')
    save(111,v(114))
    save(112,v(110))
    save(115,v(101))
    save(116,v(102))
    b.label('nextSection')
    save(104,plus(v(104),n(1)))
    go('findSection')
    b.label('nextPlan')
    if panel:
        require(direct,'pointerNext')
        go('invalidSelection')
        b.label('pointerNext')
    save(110,plus(v(110),n(1)))
    go('findPlan')
    b.label('selectedPlan')
    require(same(v(112),n(-1)),'onPlan')
    if crew:
        from relay_c16 import ON,arm
        # First press on the road, second off it toggles the queue without
        # colliding with either a fresh start or the three-press cancel.
        require(get(TIMES)+n(0)+[op(60,8)],'newStart')
        put(TIMES,n(0))
        require(same(manager+[op(10,ON)],n(1)),'resumeQueue')
        b.emit(op(3,-1),*manager,op(73,ON),op(1))
        tell(22)
        b.label('resumeQueue')
        b.emit(*arm(manager))
        if active(catalog):
            from settings_c32 import CREW,ON_
            b.emit(op(3,ON_),*manager,op(73,CREW),op(1))
        tell(23)
        b.label('newStart')
    put(TIMES,n(0))
    require(lt(count,first(LIMIT)),'queueFull')
    go('fresh')
    b.label('queueFull')
    tell(24)
    b.label('onPlan')
    if ux:
        from controls_c19 import NUM
        put(NUM,plus(v(112),n(1)))
    save(106,invoke(v(1),193))
    require(valid(v(106)),'busyPlan')
    require(invoke(v(106),40)+[op(33)],'busyPlan')
    # Busy controllers on other plans must not prevent this cancellation.
    save(117,n(0))
    workers=v(106)+[op(10,35)]
    b.label('workers')
    require(lt(v(117),invoke(workers,13)),'unassigned')
    save(118,invoke(workers,4,v(117)))
    save(117,plus(v(117),n(1)))
    require(valid(v(118)),'workers')
    require(invoke(v(118),14),'workers')
    require(v(118)+[op(10,24)]+plus(v(112),first())+[op(60,8)],'busyPlan')
    go('workers')
    b.label('busyPlan')
    # Negative values mean a pause is possible but never count towards deletion.
    put(TIMES,n(-1))
    tell(11)
    b.label('unassigned')
    save(117,plus(plus(v(112),v(112)),n(1)))
    require(same(get(TIMES),plus(v(117),n(1))),'firstOrSecond')
    put(TIMES,n(0))
    close(b,v(115),v(116),manager,'remove')
    put(STATUS,n(0))
    clear()
    tell(12)
    b.label('firstOrSecond')
    require(same(get(TIMES),v(117)),'firstPress')
    put(TIMES,plus(v(117),n(1)))
    tell(10)
    b.label('firstPress')
    put(TIMES,v(117))
    tell(9)

def remove_frames(b,plan,save,require,invoke,prefix):
    zones=plan+[op(10,34)]
    for i in range(2):
        label=f'{prefix}Frame{i}'
        require([op(3,i)]+invoke(zones,13)+[op(61,9)],label)
        save(120,invoke(zones,4,[op(3,i)]))
        zone=[op(6,-120)]
        require(zone+[op(2),op(60,8)],label)
        require(zone+[op(10,54),op(2),op(60,7)],label)
        require(zone+[op(10,63),op(2),op(60,8)],label)
        b.emit(*invoke(zone+[op(10,63),op(10,18)],31),op(1))
        b.emit(op(2),*zone,op(73,63),op(1))
        b.label(label)

def close(b,request,plan,manager,prefix):
    def invoke(receiver,method,*args):
        return receiver+sum(reversed(args),[])+call(method,len(args))
    def save(i,expr):b.emit(*expr,op(72,-i),op(1))
    def require(expr,label):b.emit(*expr);b.jump(label)
    b.emit(op(4,1),*request,op(73,24),op(1))
    # Detach the status handlers before the next surface scan can unblock
    # a cancelled plan. Deactivate(true) skips rewards and follows load cleanup.
    b.emit(*request,op(4,1),*call(48,1),op(1))
    for method in (65,63,61):b.emit(*invoke(plan,method),op(1))
    b.emit(*invoke(manager,72),op(1))
    remove_frames(b,plan,save,require,invoke,prefix)
