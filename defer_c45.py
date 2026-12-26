"""Coalesce terrain cache rebuilds and budget one new surface refresh per frame.

CacheTerrainData is a native whole-set operation. Never replace the cache
with a partial collection. Plans are append-only for the manager lifetime.
"""
from i18n_c54 import DISPLAY_VERSION
from trial_c9 import Script,check,op,call,Code,constants,add_fields,intact,fields,field
from trial_c121 import CACHE_ALL,UPDATE_POLYS

CACHE_BUDGET=64

# One manager-owned array<int> instead of six fields. Each cursor retains
# a full int even on a stock plan with many sections or a long polygon list.
FIRST,WAIT,RUN,ROAD,SECTION,CELL=range(6)
SLOTS=2

def int_array(s):
    from trial_c13 import named
    integer=named(s,'int')
    imports=[s.names[dict(fields(x))[1]] for k,x in fields(dict(s.data)[4]) if k==1]
    types=[dict(fields(x)) for k,x in s.data if k==5]
    for i,t in enumerate(types):
        if t[1]!=12:continue
        ref=dict(fields(t[6]))
        base=types[ref[1]]
        if ref[3]==integer and base[1]==6 and imports[dict(fields(base[10]))[1]]==b'array':return i
    raise ValueError('missing stock array<int>')

def read(state,index):
    return [*state,op(3,index),*call(4,1)]

def write(state,index,*value):
    return [*state,*value,op(3,index),*call(5,2),op(1)]

def cache_slices(s,cursor,buffer):
    """Reuse the stock array type, accessors and final native call. Only
    calls issued by our frame hook take this path. A budget unit is one
    polygon or one iteration past the end of a section/plan.
    """
    fn='CacheTerrainParams'
    old=s.original[fn]
    check(old[:2]==[op(0,13),op(70,0)] and
          old[105:]==[op(6),op(10,21),op(6,-1),*call(6,1),op(1),op(22,1)],'cache layout')
    b=Code(s,len(constants(s,fn)))
    b.version=DISPLAY_VERSION
    b.emit(*old)
    b.words[1]=op(32,len(old))
    v=lambda k:[op(6,-k)]
    get=lambda k:[op(6),op(10,k)]
    def set_(k,*x):b.emit(*x,op(6),op(73,k),op(1))
    def save(k,*x):b.emit(*x,op(72,-k),op(1))
    def need(tag,*x):b.emit(*x);b.jump(tag)
    def go(tag):b.jump(tag,False)
    def more(k,items,tag):need(tag,*v(k),*items,*call(13),op(61,9))
    def spend():
        save(13,*v(13),op(3,1),op(43))
        need('yield',*v(13),op(3,0),op(61,10))
    state=get(cursor)
    need('stock',*state,op(2),op(60,8))
    need('stock',*read(state,RUN),op(3,1),op(60,7))
    b.emit(*write(state,RUN,op(3,0)))
    save(13,op(3,CACHE_BUDGET))
    save(1,*get(buffer))
    need('continue',*v(1),op(2),op(60,7))
    b.mark('terrain gather begin')
    save(1,old[1])
    for k in (4,8,12):save(k,op(3,0))
    go('plan')
    b.label('continue')
    for k,index in ((4,ROAD),(8,SECTION),(12,CELL)):save(k,*read(state,index))
    b.label('plan')
    more(4,get(28),'flush')
    save(6,*get(28),*v(4),*call(4,1),*call(54))
    b.label('section')
    more(8,v(6),'nextPlan')
    save(10,*v(6),*v(8),*call(4,1),*call(33))
    # Compute the stopping index once per section, not per polygon.
    save(11,*v(10),*call(13))
    need('wholeSection',*v(12),*v(13),op(39),*v(11),op(61,9))
    save(11,*v(12),*v(13),op(39))
    b.label('wholeSection')
    save(13,*v(13),*v(11),*v(12),op(43),op(43))
    b.label('cell')
    need('endCells',*v(12),*v(11),op(61,9))
    b.emit(*v(1),*v(10),*v(12),*call(4,1),op(10,4),*call(6,1),op(1))
    save(12,*v(12),op(3,1),op(39))
    go('cell')
    b.label('endCells')
    need('yield',*v(13),op(3,0),op(61,10))
    save(12,op(3,0))
    save(8,*v(8),op(3,1),op(39))
    spend()
    go('section')
    b.label('nextPlan')
    save(8,op(3,0))
    save(4,*v(4),op(3,1),op(39))
    spend()
    go('plan')
    b.label('yield')
    set_(buffer,*v(1))
    for k,index in ((4,ROAD),(8,SECTION),(12,CELL)):b.emit(*write(state,index,*v(k)))
    b.emit(*write(state,WAIT,op(3,1)))
    b.emit(op(22,1))
    b.label('flush')
    set_(buffer,op(2))
    b.mark('terrain cache begin')
    b.emit(*old[105:-1])
    b.mark('terrain cache end')
    b.emit(op(22,1))
    b.label('stock')
    b.emit(old[1],op(32,2))
    b.finish(fn)

def install(manager,container):
    s=Script(manager)
    desc,=[x for t,x in s.data if t==8 and s.names[dict(fields(x))[1]]==b'RoadPlansManager']
    members={s.names[dict(fields(x))[1]]:dict(fields(x))[2] for t,x in fields(desc) if t==4}
    last=max(members.values())
    packet=members.get(b'autoNetPending')
    cursor,buffer=last+1,last+2
    array=dict(fields(constants(s,'CacheTerrainParams')[0]))[6]
    add_fields(s,b'RoadPlansManager',last,[(cursor,b'autoCacheCursor',int_array(s)),
        (buffer,b'autoCachePolys',array)])
    cache_slices(s,cursor,buffer)
    # Keep the original frame and input trampoline intact. At instruction
    # one the original receiver is already on the stack, below our work.
    fn='UpdateZonesState'
    c=s.original[fn]
    check(c[1]==op(10,36) and c[0]&255==32 and c.count(op(32,1))==1,'unknown frame layout')
    b=Code(s,len(constants(s,fn)))
    b.version=DISPLAY_VERSION
    b.emit(*c)
    b.words[1]=op(32,len(c))
    def get(slot):return [op(6),op(10,slot)]
    def put(slot,*x):b.emit(*x,op(6),op(73,slot),op(1))
    def need(target,*x):b.emit(*x);b.jump(target)
    def resume():b.jump('resume',False)
    state=get(cursor)
    def store(index,*x):b.emit(*write(state,index,*x))
    need('resume',*state,op(2),op(60,8))
    need('resume',*read(state,FIRST),op(3,0),op(61,10))
    need('clear',*read(state,FIRST),*get(28),*call(13),op(61,11))
    need('surface',*read(state,WAIT),op(3,0),op(61,10))
    if packet:
        # Keep the cache dirty during a burst of late-join registrations.
        # The next registration restarts the delay. Cap the wait even if
        # transport stops or the master disconnects before the last road.
        need('countdown',*read(state,WAIT),op(3,2),op(61,12))
        need('flushSoon',*get(packet),op(2),op(60,8))
        need('flushSoon',*read(state,WAIT),op(3,120),op(61,9))
        store(WAIT,*read(state,WAIT),op(3,1),op(39))
        resume()
        b.label('flushSoon')
        store(WAIT,op(3,2))
        b.label('countdown')
    store(WAIT,*read(state,WAIT),op(3,1),op(43))
    need('resume',*read(state,WAIT),op(3,0),op(60,7))
    store(RUN,op(3,1))
    b.emit(op(6),*call(CACHE_ALL),op(1))
    resume()
    b.label('surface')
    b.mark('surface refresh begin')
    b.emit(*get(28),*read(state,FIRST),op(3,1),op(43),*call(4,1),*call(UPDATE_POLYS),op(1))
    b.mark('surface refresh end')
    need('clear',*read(state,FIRST),*get(28),*call(13),op(61,9))
    store(FIRST,*read(state,FIRST),op(3,1),op(39))
    resume()
    b.label('clear')
    put(buffer,op(2))
    put(cursor,op(2))
    b.label('resume')
    b.emit(c[1],op(32,2))
    b.finish(fn)
    out=s.encode()
    intact(manager,out)

    s=Script(container)
    fn='DbgInit'
    c=s.original[fn].copy()
    old=[op(6,-2),*call(CACHE_ALL),op(1),op(6),op(10,72),*call(UPDATE_POLYS),op(1)]
    i,=[k for k in range(len(c)) if c[k:k+len(old)]==old]
    # Replace the detour without relocating existing curve/segment jumps.
    # first is the 1-based index of the earliest unrefreshed road.
    c[i]=op(32,len(c))
    mgr=op(6,-2)
    state=[mgr,op(10,cursor)]
    # Allocate only on the first registration in a burst. Publish the
    # earliest pending plan once. Later appends restart only the delay.
    c.extend([*state,op(2),op(60,7),op(28,0)])
    skip=len(c)-1
    typ=len(constants(s,fn))
    c.extend([op(70,typ),mgr,op(73,cursor),op(1)])
    for index in range(CELL+1):
        value=[mgr,op(10,28),*call(13)] if index==FIRST else [op(3,0)]
        c.extend([*state,*value,*call(6,1),op(1)])
    c[skip]=op(28,len(c))
    c.extend([*write(state,WAIT,op(3,2)),op(32,i+len(old))])
    s.replace(fn,c,[field(1,5)+field(6,int_array(s))])
    staged=s.encode()
    intact(container,staged)
    return out,staged
