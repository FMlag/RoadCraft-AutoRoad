"""C12.1 plus rebuilding one unfinished route from the campaign save.

The stock infrastructure save is a dict keyed by request name. Stock ReadSaveObject only
looks up names it knows, so extra entries are skipped when the mod is not installed. The
save manager restores requests before road assignments and surface states, hence a plan
rebuilt here already exists, at its old index, when those are applied.
"""
from i18n_c54 import DISPLAY_VERSION
from trial_c121 import assemble as baseline
from trial_c9 import Script,Code,LIB,WINDOW,CONTAINER,op,call,check,constants,field,fields,add_fields,intact
from trial_c8 import literal
import catalog_c20 as roads

PREFIX='AutoRoadR1_0_'          # format 1, road 0. Integers only, coordinates in millimetres.
STATES=87                       # window field carrying the save dictionary
RESTORE,STORE=2,3               # GetRoadPlan argument. 0 and 1 are the two F phases.
MAX_POINTS=33
DESC='InfrastructureRequestSaveDesc'

def carrier(s):
    typ=named(s,'InfrastructureRequestSaveStates')
    add_fields(s,b'DebugActivateBuildRoadWindow',STATES-1,[(STATES,b'autoStates',typ)])

def named(s,name):
    """Reuse an imported type, otherwise import it."""
    names=[v for t,v in s.data if t==6]      # s.names predates records added here
    imports=[names[dict(fields(x))[1]] for t,x in fields(dict(s.data)[4]) if t==1]
    for i,x in enumerate([v for t,v in s.data if t==5]):
        d=dict(fields(x))
        ref=dict(fields(d[10])) if d[1]==6 else None
        if (d[1]==4 and imports[d[2]]==name.encode() or
            ref is not None and set(ref)=={1} and imports[ref[1]]==name.encode()):return i
    return s.external(name)

def window(raw,crew=False):
    s=Script(raw)
    carrier(s)
    catalog=roads.CURRENT.get()
    fn='GetRoadPlan'
    old=s.original[fn].copy()
    b=Code(s,len(constants(s,fn)))
    b.version=DISPLAY_VERSION
    b.emit(*old)
    begin=[op(6),*call(19),op(72,-3),op(1)]
    ready,=[i for i in range(len(old)) if old[i:i+len(begin)]==begin]
    from follow_c30 import COUNT,BASED
    from settings_c32 import base,active,options,SAVED
    check(old[0]==op(0,COUNT),'locals')
    def cls(t):return b.constant(field(1,5)+field(6,t))
    def index(t):return (cls(t)>>8)-0x800000
    integer,real,string=(index(named(s,x)) for x in ('int','float','string'))
    desc=index(named(s,DESC))
    system=cls(named(s,'InfrastructureRequestSystem'))
    root=b.constant(constants(s,'GetPlansManager')[0])
    uid=b.constant(literal(s))
    prefix=b.constant(field(1,4)+field(5,s.append(6,PREFIX.encode())))
    names={k:b.constant(field(1,4)+field(5,s.append(6,(PREFIX+k).encode()))) for k in ('n','sum')}
    thousand=b.number(1000.)
    v=lambda i:[op(6,-i)]
    val=lambda i:[op(3,i)]
    pts=[op(6),op(10,52)]
    states=[op(6),op(10,STATES),op(10,4)]
    def save(i,*x):b.emit(*x,op(72,-i),op(1))
    def need(*x,fail):b.emit(*x);b.jump(fail)
    def go(x):b.jump(x,False)
    def inc(i,n=1):save(i,*v(i),op(3,n),op(39))
    def label(k):
        if catalog:return [*v(18),b.constant(roads.string(s,k.encode())),op(41)]
        return [names[k]]
    def key(i):return [*(v(18) if catalog else [prefix]),*v(i),op(66,string),op(41)]
    def valid(i,fail):need(*v(i),op(2),op(60,8),fail=fail)

    # Dispatch. Saving needs no map guard because it only follows an existing AutoRoad
    # request. Restoring runs after the original solo, map and plan-count guards.
    b.words[1]=op(32,len(b.words))
    if catalog:
        need(op(6,1),*val(RESTORE),op(61,12),fail='stock')
        need(op(6,1),*val(STORE),op(61,11),fail='stock')
        slot=[op(6),op(10,roads.SLOT)]
        roads.select_fields(b,slot,[
            ([catalog.prefix(i) for i in range(roads.LIMIT)],[op(72,-18)]),
            (catalog.keys,[op(72,-19)])],'saveUid','done')
    need(op(6,1),*val(STORE),op(60,7),fail='stock')
    go('store')
    b.label('stock')
    b.emit(old[1],op(32,2))
    b.words[ready]=op(32,len(b.words))
    need(op(6,1),*val(RESTORE),op(60,7),fail='pick')
    go('restore')
    b.label('pick')
    b.emit(old[ready],op(32,ready+1))

    # 3 request, 4 plan, 5 sections, 6 section index, 7 value index, 8 checksum, 9 point, 10 entry
    b.label('store')
    def setting(name):return [b.constant(field(1,4)+field(5,s.append(6,(SAVED+('coop_' if catalog.network else '')+name).encode())))]
    if active(catalog):
        # The settings of a map are kept even when no road is left on it.
        need(*slot,*val(0),op(60,7),fail='settled')
        save(17,op(9,(root>>8)-0x800000),cls(named(s,'GameSession')),*call(13,1))
        valid(17,'settled')
        save(17,*v(17),*call(246))
        valid(17,'settled')
        for at,name,_ in options():
            need(*v(17),op(10,at),*val(0),op(60,8),fail='kept'+name)
            save(10,op(70,desc))
            b.emit(*v(17),op(10,at),*v(10),op(73,5),op(1))
            b.emit(*states,*v(10),*setting(name),*call(6,2),op(1))
            b.label('kept'+name)
        b.label('settled')
    save(3,op(9,(root>>8)-0x800000),system,*call(13,1))
    valid(3,'done')
    if catalog:
        # Keep the entire index range while any road can still have workers.
        # If every road has closed, the next map load starts a fresh batch.
        for j,k in enumerate(catalog.keys):
            save(20,*v(3),*call(10),*call(15),op(2),b.constant(roads.string(s,k)),*call(7,2))
            valid(20,'done')
            need(*v(20),*call(32),fail='keepBatch')
        go('done')
        b.label('keepBatch')
    save(3,*v(3),*call(10),*call(15),op(2),*(v(19) if catalog else [uid]),*call(7,2))
    valid(3,'done')
    if not catalog:need(*v(3),*call(32),op(33),fail='done')      # finished roads release the slot
    save(4,*v(3),*call(57))
    valid(4,'done')
    save(5,*v(4),*call(54))
    save(6,*val(0))
    save(7,*val(0))
    save(8,*val(0))
    def put(name,value):
        save(10,op(70,desc))
        b.emit(*value,*v(10),op(73,5),op(1))
        b.emit(*states,*v(10),*name,*call(6,2),op(1))
    if catalog:
        need(*v(3),*call(32),fail='openRoad')
        put(label('closed'),val(1))
        b.label('openRoad')
    if crew:
        from relay_c16 import ON,arm
        # The window used to save is transient. Read the actual manager, not draft fields.
        session=cls(named(s,'GameSession'))
        resume=b.constant(field(1,4)+field(5,s.append(6,(PREFIX+'crew').encode())))
        names['crew']=resume
        save(17,op(9,(root>>8)-0x800000),session,*call(13,1))
        valid(17,'geometry')
        save(17,*v(17),*call(246))
        valid(17,'geometry')
        need(*v(17),op(10,ON),*val(1),op(60,7),fail='geometry')
        put(label('crew'),val(1))
        b.label('geometry')
    def point():
        for axis in (4,5,6):
            save(11,*v(9),op(10,axis),thousand,op(47),op(66,integer))
            put(key(7),v(11))
            save(8,*v(8),*v(11),op(39))
            inc(7)
    need(*v(5),*call(13),*val(0),op(61,10),fail='done')
    b.label('section')
    save(9,*v(5),*v(6),*call(4,1),*call(29),*val(0),*call(4,1))
    point()
    inc(6)
    need(*v(6),*v(5),*call(13),op(61,9),fail='last')
    go('section')
    b.label('last')
    save(9,*v(5),*call(11),*call(29),*call(11))
    point()
    put(label('sum'),v(8))
    # Written last: a route without its count is ignored.
    put(label('n'),[*v(6),*val(1),op(39)])
    go('done')

    # 12 count, 13 point index, 14..16 coordinates
    b.label('restore')
    def entry(name,fail='bad'):
        save(10,*states,op(2),*name,*call(7,2))
        valid(10,fail)
    if active(catalog):
        need(*slot,*val(0),op(60,7),fail='setRead')
        for at,name,_ in options():
            entry(setting(name),'got'+name)
            need(*v(10),op(10,5),*val(1),op(61,12),fail='got'+name)
            need(*v(10),op(10,5),*val(2),op(61,11),fail='got'+name)
            b.emit(*v(10),op(10,5),*v(2),op(73,at),op(1))
            b.label('got'+name)
        b.label('setRead')
    entry(label('n'),'done')
    save(12,*v(10),op(10,5))
    need(*v(12),*val(2),op(61,12),fail='bad')
    need(*v(12),*val(MAX_POINTS+1),op(61,9),fail='bad')
    b.emit(*pts,*call(22),op(1))
    save(13,*val(0))
    save(7,*val(0))
    save(8,*val(0))
    b.label('point')
    for i in (14,15,16):
        entry(key(7))
        save(8,*v(8),*v(10),op(10,5),op(39))
        save(i,*v(10),op(10,5),op(66,real),thousand,op(50))
        inc(7)
    b.emit(*pts,op(8),*v(16),*v(15),*v(14),op(7,3),op(3,3),op(16,72),*call(6,1),op(1))
    inc(13)
    need(*v(13),*v(12),op(61,9),fail='verify')
    go('point')
    b.label('verify')
    entry(label('sum'))
    need(*v(10),op(10,5),*v(8),op(60,7),fail='bad')
    b.emit(op(4,1),op(6),op(73,56),op(1),op(6),*call(80),op(1),op(4,0),op(6),op(73,56),op(1))
    expected=[*slot,*base(catalog,v(BASED),1),op(39)] if catalog else val(3)
    if catalog:
        need(*v(2),op(10,28),*call(13),*expected,op(60,7),fail='bad')
        entry(label('closed'),'openLoad')
        save(3,op(9,(root>>8)-0x800000),system,*call(13,1),*call(10),*call(15),op(2),*v(19),*call(7,2))
        valid(3,'bad')
        save(4,*v(3),*call(57))
        valid(4,'bad')
        roads.close(b,v(3),v(4),v(2),'load')
        b.label('openLoad')
    if crew:
        # Only legacy builds encode a pause in ON. A menu save without a
        # running crew is idle until the next submission or explicit toggle.
        if active(catalog):
            from relay_c16 import GATHER
            from settings_c32 import CREW,on
            for field_id in (ON,GATHER):b.emit(op(3,0),*v(2),op(73,field_id),op(1))
            need(*on(catalog,v(2),CREW),fail='rebuilt')
        elif catalog:
            b.emit(op(3,-1),*v(2),op(73,ON),op(1))
        entry(label('crew'),'rebuilt')
        need(*v(10),op(10,5),*val(1),op(60,7),fail='rebuilt')
        need(*v(2),op(10,28),*call(13),*expected,op(60,7),fail='rebuilt')
        b.emit(*arm(v(2)))
        b.label('rebuilt')
    need(*v(2),op(10,28),*call(13),*expected,op(60,7),fail='bad')
    b.mark('Route restored')
    go('done')
    b.label('bad')
    b.mark('Saved route rejected')
    b.emit(*pts,*call(22),op(1))
    b.label('done')
    b.emit(op(2),op(21,2))
    b.finish(fn)
    return s.encode()

def library(raw):
    s=Script(raw)
    typ=named(s,'DebugActivateBuildRoadWindow')
    def hook(states,mode,base,local):
        k=op(70,base)
        if roads.CURRENT.get():
            return [w for i in range(roads.LIMIT) for w in
                    [k,op(72,-local),op(1),*states,op(6,-local),op(73,STATES),op(1),
                     op(3,i),op(6,-local),op(73,roads.SLOT),op(1),
                     op(6,-local),op(3,mode),*call(73,1),op(1)]]
        return [k,op(72,-local),op(1),*states,op(6,-local),op(73,STATES),op(1),
                op(6,-local),op(3,mode),*call(73,1),op(1)]
    fn='GetSaveObject'
    c=s.original[fn].copy()
    check(c[0]==op(0,5) and c[59:]==[op(6,-1),op(21,2)],'save shape')
    # Host saves only. A guest never owns the route.
    body=[op(6,1),op(33),op(28,0),*hook([op(6,-1)],STORE,len(constants(s,fn)),6)]
    body[2]=op(28,59+len(body))
    s.replace(fn,[op(0,6),*c[1:59],*body,*c[59:]],[field(1,5)+field(6,typ)])
    fn='ReadSaveObject'
    c=s.original[fn].copy()
    check(c[0]==op(0,3) and c[1]==op(6) and c[-1]==op(22,2),'load shape')
    n=len(c)
    c[0],c[1]=op(0,4),op(32,n)
    c+=[op(6,1),op(2),op(60,8),op(28,0),*hook([op(6,1)],RESTORE,len(constants(s,fn)),4)]
    c[n+3]=op(28,len(c))
    c+=[op(6),op(32,2)]
    s.replace(fn,c,[field(1,5)+field(6,typ)])
    return s.encode()

def assemble(src,relay,preview=True,live=None):
    out=baseline(src,relay,preview,live)
    out[WINDOW]=window(out[WINDOW],relay)
    out[LIB]=library(out[LIB])
    for k,v in out.items():intact(src[k+'_debug' if k==CONTAINER else k],v)
    return out

WORKER='road_worker_ai_life_controller'
WORKER_HASH='55723ff820b8c3ad46d1ca1e52edea35c67a3a228f6b7a627e0d86ff780733d7'

def guard_assignment(raw):
    """Reject dangling plan/section indices before stock binds truck callbacks."""
    from trial_c9 import digest
    check(digest(raw)==WORKER_HASH,'Unexpected worker controller')
    s=Script(raw)
    fn='SetSaveDesc'
    old=s.original[fn]
    check(old[33:35]==[op(6),op(10,21)] and old[32]==op(22,2),'worker load layout')
    b=Code(s,len(constants(s,fn)))
    b.emit(*old)
    b.words[33]=op(32,len(old))
    plans=[op(6),op(10,31),op(10,28)]
    index=[op(6,-1),op(10,5)]
    section=[op(6,-1),op(10,6)]
    plan=[*plans,*index,*call(4,1)]
    for condition in ([*index,op(3,0),op(61,12)],[*index,*plans,*call(13),op(61,9)],
                      [*plan,op(2),op(60,8)],[*section,op(3,0),op(61,12)],
                      [*section,*plan,*call(54),*call(13),op(61,9)]):
        b.emit(*condition,op(28,32))
    # Stock delays lane construction for 100 ms. Both builders cancel
    # their own delayed task. A second worker reuses the first result.
    b.emit(*plan,op(10,38),*call(14))
    b.jump('lanesReady')
    b.emit(*plan,op(10,36))
    b.jump('zones')
    b.emit(*plan,*call(89),op(1))
    b.jump('lanesReady',False)
    b.label('zones')
    b.emit(*plan,*call(90),op(1))
    b.label('lanesReady')
    b.emit(old[33],op(32,34))
    b.finish(fn)
    data=s.encode()
    intact(raw,data)
    return data
