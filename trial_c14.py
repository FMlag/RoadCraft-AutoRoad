"""C16: live ribbon, waypoints, cancelling, hazards, estimates and the relay. Text mode only lacks the ribbon."""
from trial_c132 import assemble as baseline,BASE
from trial_c13 import named
from trial_c9 import (Script,WINDOW,UI,DRAFT,op,call,check,digest,add_fields,intact)
import catalog_c20 as roads
import relay_c16
from controls_c19 import LAYOUT,DIRTY,SLEEP
import supply_c19
from relay_c16 import MANAGER,CTRL,PINS,LINK
from trial_c8 import TITLE,literal
from trial_c9 import Code,constants,field
from corridor_c12 import WAYS
from manage_c15 import TIMES
from hazard_c16 import WARN
from preview_c14 import array_type,Live,VIEW,AIM,IDLE,TICK,DROP,HIDE

def prefix(s,fn,block):
    """Run block before a function body. Its jumps are relative to the block."""
    c=s.original[fn].copy()
    check(c[0]&255==0 and c[1]&255!=28,'prologue')
    at=len(c)
    saved,c[1]=c[1],op(32,at)
    c+=[op(28,at+len(block)) if w is None else w for w in block]+[saved,op(32,2)]
    s.replace(fn,c)

def manager(raw,stock,slot):
    check(digest(stock)==PINS[MANAGER],'manager build')
    s=Script(raw)
    c=s.original['CheckRoadPlanUnderCursor']
    check(c[1:5]==[op(6),op(10,40),op(2),op(60,7)] and s.original['HideAll'][1:3]==[op(6),op(10,42)],'cursor task')
    draft=[op(6),op(10,slot)]
    def ask(arg):return [*draft,op(2),op(60,8),None,*draft,op(3,arg),*call(73,1),op(1)]
    prefix(s,'CheckRoadPlanUnderCursor',ask(TICK))
    prefix(s,'HideAll',ask(HIDE))
    catalog=roads.CURRENT.get()
    if catalog and catalog.mouse:
        from mouse_c25 import hook
        hook(s,slot)
    typ=named(s,'DebugActivateBuildRoadWindow')
    add_fields(s,b'RoadPlansManager',slot-1,[(slot,b'autoRoadDraft',typ)])
    return s.encode()

def window(raw):
    s=Script(raw)
    view=named(s,'RoadPlanView')
    add_fields(s,b'DebugActivateBuildRoadWindow',VIEW-1,
               [(VIEW,b'autoView',view),(AIM,b'autoAim',52),(IDLE,b'autoIdle',43),
                (WAYS,b'autoWays',58),(TIMES,b'autoTimes',43),(WARN,b'autoWarn',43),*((k,name,t or array_type(s)) for k,name,t in LAYOUT),*supply_c19.LAYOUT,(DIRTY,b'autoDirty',43),(SLEEP,b'autoSleep',43)])
    if roads.CURRENT.get():
        t=named(s,'string')
        from ux_c24 import fields_for
        add_fields(s,b'DebugActivateBuildRoadWindow',105,[(roads.SLOT,b'autoSlot',43),
                   (roads.KEY,b'autoKey',t),(roads.NAME,b'autoName',t),*fields_for(s)])
    return s.encode()

def widget(raw):
    """Every place that forgets the draft must take its ribbon down first."""
    s=Script(raw)
    clear=[op(2),op(6),op(73,DRAFT),op(1)]
    draft=[op(6),op(10,DRAFT)]
    found=0
    for fn in ('Hide','UpdateLastFilteredRequests','SwitchRequestsFilterRequest'):
        c=s.original[fn].copy()
        for i in [i for i in range(len(c)) if c[i:i+4]==clear]:
            check(not any(w&255 in (28,30,31,32) and i<(w>>8)-0x800000<i+4 for w in c),'clear target')
            at=len(c)
            c[i]=op(32,at)
            c+=[*draft,op(2),op(60,8),op(28,at+12),*draft,op(3,DROP),*call(73,1),op(1)]
            check(len(c)==at+12,'drop block')
            c+=[op(2),op(32,i+1)]
            found+=1
        s.replace(fn,c)
    check(found==3,'draft exits')
    return s.encode()

def purge(raw):
    """Drop list rows whose AutoRoad request was cancelled, before stock code looks at them."""
    s=Script(raw)
    fn='UpdateLastFilteredRequests'
    old=s.original[fn]
    check(old[1:3]==[op(6),op(10,61)] and old[0]==op(0,6),'filter head')
    b=Code(s,len(constants(s,fn)))
    b.emit(op(0,16),op(32,len(old)),*old[2:])
    root,system=(b.constant(x) for x in constants(s,'InitContent')[2:4])
    uid=b.constant(literal(s))
    title=b.constant(field(1,4)+field(5,s.append(6,TITLE)))
    v=lambda i:[op(6,-i)]
    rows=[op(6),op(10,69)]
    def save(i,*x):b.emit(*x,op(72,-i),op(1))
    def need(fail,*x):b.emit(*x);b.jump(fail)
    # 10 index, 11 row, 12 its request, 13 the request currently registered
    save(10,op(3,0))
    b.label('loop')
    need('end',*v(10),*rows,*call(13),op(61,9))
    save(11,*rows,*v(10),*call(4,1))
    save(10,*v(10),op(3,1),op(39))
    need('loop',*v(11),op(2),op(60,8))
    save(12,*v(11),*call(32))
    need('loop',*v(12),op(2),op(60,8))
    need('loop',*v(12),op(10,15),title,op(60,7))
    save(13,op(9,(root>>8)-0x800000),system,*call(7,1),*call(10),*call(15),op(2),uid,*call(7,2))
    need('loop',*v(12),*v(13),op(60,8))
    b.emit(op(6),op(2),*call(95,1),op(1))
    for slot in (67,68):b.emit(op(2),op(6),op(73,slot),op(1))
    b.emit(op(6),*v(11),*call(94,1),op(1))
    b.emit(*rows,*v(11),*call(21,1),op(1))
    b.emit(*v(11),*call(25),op(1))
    save(10,op(3,0))
    b.jump('loop',False)
    b.label('end')
    b.emit(old[1],op(32,2))
    b.finish(fn)
    return s.encode()

def assemble(src,relay,preview=True):
    """relay is False, True or 'test'."""
    catalog=roads.CURRENT.get()
    if catalog and catalog.network:check(preview and (relay is True if catalog.maps else not relay),'Co-op layout')
    slot=LINK+bool(catalog) if relay else 87
    out=baseline(src,relay,False,Live(slot) if preview else None)
    if relay:
        out[MANAGER],out[CTRL]=relay_c16.manager(src[MANAGER],relay=='test'),relay_c16.controller(src[CTRL])
        for k in (MANAGER,CTRL):intact(src[k],out[k])
    out[WINDOW]=window(out[WINDOW])
    if preview:
        out[MANAGER]=manager(out.get(MANAGER,src[MANAGER]),src[MANAGER],slot)
        intact(src[MANAGER],out[MANAGER])
        out[UI]=widget(out[UI])
        if catalog:
            from ux_c24 import link_viewer
            if not catalog.mouse:out[UI]=link_viewer(out[UI])
    intact(src[WINDOW],out[WINDOW])
    if catalog:
        from trial_c9 import BOX,LIB
        out[WINDOW]=roads.registration(out[WINDOW])
        if catalog.network:
            import sync_c20
            if catalog.maps:
                import permissions_c46 as rights
                out[rights.ROAD]=rights.mailbox(src[rights.ROAD])
            if not catalog.maps:out[MANAGER]=sync_c20.manager(out[MANAGER])
            out[WINDOW]=sync_c20.window(out[WINDOW],catalog)
            intact(src[MANAGER],out[MANAGER])
        out[LIB]=roads.library(out[LIB],catalog)
        out[BOX]=roads.reward(out[BOX],catalog)
        out[UI]=roads.interface_rows(out[UI],catalog)
        if catalog.mouse and preview:
            import key_c26
            pad=90 if catalog.network and not catalog.maps else slot+1      # the co-op timer follows the draft link
            from settings_c32 import active,BASE as LAST
            menu=LAST+1 if active(catalog) else 0
            out[UI]=key_c26.widget(out[UI],src[UI],pad,menu)
            out[MANAGER]=key_c26.manager(out[MANAGER],slot,pad,menu)
            if catalog.network and catalog.maps:out[MANAGER]=sync_c20.manager(out[MANAGER],True)
            if menu:
                from trial_c9 import CONTAINER
                from defer_c45 import install
                import takeover_c51 as rescue
                out[MANAGER]=rescue.manager(out[MANAGER],catalog)
                out[CTRL]=rescue.controller(out[CTRL],catalog.network)
                out[WINDOW]=rescue.window(out[WINDOW],catalog.network)
                out.update(rescue.modules(src,catalog.network))
                import tab_c45
                out[tab_c45.SCREEN]=tab_c45.screen(src[tab_c45.SCREEN],catalog)
                intact(src[tab_c45.SCREEN],out[tab_c45.SCREEN])
                out[MANAGER],out[CONTAINER]=install(out[MANAGER],out[CONTAINER])
            intact(src[MANAGER],out[MANAGER])
        for k in (WINDOW,BOX,LIB):intact(src[k],out[k])
    else:out[UI]=purge(out[UI])
    intact(src[UI],out[UI])
    return out
