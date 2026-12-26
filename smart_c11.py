"""Generate Storm terrain routing in the game VM. No external process or map edits."""
from i18n_c54 import Messages, tr
from trial_c9 import (Script,add_fields,op,call,Code,check,digest,constants,fields,field,pack,
                      registration,window,export_title,interface,DRAFT,EXPECTED,WINDOW,UI)
from trial_c10 import assemble as baseline

PENDING,STATUS,ERROR=83,84,85
# Along the chord and across it, as fractions of A->B. Earlier candidates win ties.
OPTIONS=(None,(.5,0.),(.5,.125),(.5,-.125),(.5,.25),(.5,-.25),
         (.4,.2),(.4,-.2),(.6,.2),(.6,-.2))
SAMPLES=12
# Raw terrain limits. Stock roads on all maps reach 27.8% per 10 m and 8.9 m of rise per
# section. Costs still prefer gentle ground, these only decide what is refused.
GRADE,CROSS,RISE=.30,.35,9.

def extra_fields(s,extended=False):
    layout=[(PENDING,b'autoPending',52),(STATUS,b'autoChoice',43),(ERROR,b'autoWarning',43)]
    if extended:layout.append((86,b'autoLength',43))
    add_fields(s,b'DebugActivateBuildRoadWindow',82,layout)

def plan(raw,debug,preview=True,*,corridor=None,live=None,crew=False,boxes=None):
    check(digest(raw)==EXPECTED[WINDOW] and digest(debug)==EXPECTED[WINDOW+'_debug'],'drawing build')
    s=Script(registration(window(raw,debug,[])))
    export_title(s)
    extra_fields(s,corridor is not None)
    fn='GetRoadPlan'
    orig=s.original[fn]
    b=Code(s,len(constants(s,fn)))
    b.version='C12' if corridor else 'C11'
    nums={}
    def f(x):
        if x not in nums:nums[x]=b.number(x)
        return [nums[x]]
    def v(i):return [op(6,-i)]
    def val(i):return [op(3,i)]
    def get(slot):return [op(6),op(10,slot)]
    def put(slot,x):b.emit(*x,op(6),op(73,slot),op(1))
    def save(i,x):b.emit(*x,op(72,-i),op(1))
    def go(name):b.jump(name,False)
    def require(x,name='reject'):b.emit(*x);b.jump(name)
    def invoke(receiver,slot,*args):
        return receiver+sum(reversed(args),[])+call(slot,len(args))
    def native(slot,*args):
        return [op(8)]+sum(reversed(args),[])+[op(7,len(args)),op(3,len(args)),op(16,slot)]
    def binary(x,k,y,arg=0):return x+y+[op(k,arg)]
    def eq(x,y):return binary(x,60,y,7)
    def valid(x):return binary(x,60,[op(2)],8)
    def ge(x,y):return binary(x,62,y,12)
    def plus(x,y):return binary(x,40,y)
    def mul(x,y):return binary(x,47,y)
    def sq(x):return mul(x,x)
    def sub(x,y):return plus(x,mul(y,f(-1)))
    def div(x,y):return binary(x,50,y)
    def dist(x,y):return native(182,native(1002,x),native(1002,y))
    def y(x):return x+[op(10,5)]
    def perp(delta):return native(72,mul(delta+[op(10,6)],f(-1)),f(0),delta+[op(10,4)])
    def height(p):return invoke(v(5),20,p)
    def offset(origin,vector,t):return invoke(origin,14,invoke(vector,16,t))
    pts=get(52)
    count=invoke(pts,13)
    def add(p):b.emit(*invoke(pts,6,p),op(1))
    def clear():b.emit(*invoke(pts,22),op(1))
    A,B,M=v(6),v(7),v(8)
    # Keep the C8 solo guards. Do not query terrain or create drafts for another campaign.
    from catalog_c20 import CURRENT
    network=CURRENT.get().roads if corridor and CURRENT.get() else ()
    import settings_c32 as settings
    atlas=corridor and settings.active(CURRENT.get())
    if atlas:network=CURRENT.get().maps
    if corridor:import follow_c30
    b.emit(op(0,follow_c30.COUNT if corridor else 32))
    follow=None
    if corridor:
        from hazard_c16 import Water,WET_COST,WET,BLOCKED,KEPT,SHARP,WARN,scan,imports
        from zones_c19 import Spatial
        # Legacy planners omit scene input. A loaded scene with no static
        # boxes still needs the terrain, ray and vehicle checks.
        imports(s,boxes is not None)
        water=Water(b,f,save,require,go,invoke,native)
        water.spatial=Spatial(boxes or (),b,f,save,require,go,tuple((m.boxes,m.center) for m in CURRENT.get().maps) if atlas else (),(get,put,invoke,native))
        water.spatial.start()
    if live:
        live.bind(s,b,save=save,put=put,get=get,go=go,require=require,invoke=invoke,native=native,
                  dist=dist,offset=offset,height=height,f=f,pts=pts,count=count,add=add,clear=clear)
        if live.mouse:
            from mouse_c25 import Mouse
            live.mouse=Mouse(live,None,water)
            live.mouse.head()
        live.head()
    import catalog_c20 as roads
    catalog=roads.CURRENT.get() if corridor else None
    ux=None
    if catalog:
        from ux_c24 import UX
        ux=UX(s,b,live,f=f,save=save,put=put,get=get,require=require,go=go,invoke=invoke,native=native,
              dist=dist,pts=pts,count=count,add=add,clear=clear)
        if live:live.ux=ux
        ux.mouse=live and live.mouse
        if ux.mouse:ux.mouse.ux=ux
        ux.entry()
    end=orig.index(op(3,2))
    check(orig[end-1]==op(14,13) and orig[end+1]==op(60,7),'plan guard')
    if catalog:
        orig=orig.copy()
        where=v(follow_c30.BASED)
        first=lambda k=0:settings.base(catalog,where,k)
        if ux:ux.first=first
        if atlas:orig[end]=where[0]
        else:
            orig[end]=op(3,catalog.base)
            orig[orig.index(op(5,2))]=b.constant(roads.string(s,catalog.level.encode()))
        if catalog.network:
            start=orig.index(op(14,208))-3
            last=orig.index(op(14,42),start)+2
            orig[start:last]=[op(4,1)]
            end-=last-start-1
    sharing=atlas and catalog.network
    if sharing:
        import permissions_c46 as rights
        from map_panel_c42 import EDIT
        plan_right=rights.slots()[0]
        host=invoke(v(1),233)
        mode=[op(6,1)]
        host_guard=orig.index(op(14,233))+1
        check(orig[host_guard]&255==28,'host guard')
    named_at=orig.index(op(5,2)) if atlas else None
    plans_at=max(i for i in range(end) if orig[i]==op(6,-2)) if atlas else None
    for i,w in enumerate(orig[1:end+2],1):
        if atlas and i==named_at:
            # The name of the level is on the stack. Store it, then look the map up.
            save(follow_c30.MAP,[])
            def found(k,m):
                save(follow_c30.MAP,val(k))
                save(follow_c30.BASED,val(m.base))
                save(follow_c30.CX,f(m.center[0]))
                save(follow_c30.CZ,f(m.center[1]))
            settings.recognise(catalog,lambda x:b.constant(roads.string(s,x)),b.emit,b.jump,b.label,
                               v(follow_c30.MAP),found,'cancel','map')
            continue
        if atlas and named_at<i<=named_at+2:continue
        if sharing and i==host_guard:
            # Defer the host check until the manager and map are known.
            b.emit(op(1))
            continue
        if sharing and i==plans_at:
            require(host,'guestDraft')
            require(eq(mode,val(rights.ACCEPT)),'ownerMenu')
            require(eq(v(2)+[op(10,plan_right)],val(1)),'return')
            go('fresh')
            b.label('guestDraft')
            require(eq(v(2)+[op(10,plan_right)],val(1)),'return')
            require(eq(v(2)+[op(10,EDIT)],[op(6)]),'return')
            # A hidden and reopened tab still needs the preview tick to
            # reconstruct its ribbon. Only input events can edit the path.
            require(mode+val(4)+[op(60,8)],'fresh')
            require(v(2)+[op(10,rights.pending_slot()),op(6),op(60,8)],'return')
            require(mode+val(9)+[op(61,9)],'return')
            go('fresh')
            b.label('ownerMenu')
        if i==plans_at and ux:
            if ux.mouse:
                from map_panel_c42 import MANAGE
                require(eq([op(6,1)],val(MANAGE)),'normalMenu')
                go('panelManage')
                b.label('normalMenu')
            settings.menu(ux,catalog,v(2))
        if w&255==28:b.jump('cancel')
        else:b.emit(w)
    # Three plans mean an AutoRoad already exists. It can only be cancelled.
    b.jump('manage' if corridor else 'cancel')
    b.label('fresh')
    if catalog:
        ux.awake()
        current=invoke(v(2)+[op(10,28)],13)
        slot=current+first()+[op(43)]
        require(slot+val(0)+[op(61,12)],'cancel')
        require(eq([op(6,1)],val(2)),'bindSlot')
        require(eq(get(roads.SLOT),slot),'return')
        b.label('bindSlot')
        put(roads.SLOT,slot)
        roads.bind_window(b,catalog)
        if live:ux.wake()
    if corridor:
        water.note=bool(live and live.mouse)
        water.setup()
        water.gate=None
        if network:
            water.follow=follow=follow_c30.Follow(b,f,save,put,get,require,go,invoke,native,dist,offset,height,water)
            follow.start()
            if atlas:follow.wanted=settings.on(catalog,v(2),settings.ROADS)
        if catalog and boxes is not None:
            from zones_c19 import clearance
            def gate(path,size,fail):
                clearance(b,water,f,save,require,go,invoke,native,dist,offset,perp,height,path,size,fail,'route')
            water.gate=gate
        save(119,val(0))
        save(99,val(0))
    if live:
        import controls_c19 as controls
        if sharing:
            require(eq(mode,val(rights.ACCEPT)),'localDraft')
            save(5,native(953))
            require(valid(v(5)),'return')
            rights.validate(b,pts,count,v,save,f,require,invoke,dist,height,first())
            go('checkMember')
            b.label('localDraft')
        if live.mouse:live.when(8,'mouse')
        live.when(4,'preview')
        if live.mouse:
            # Loading a save also comes through here and goes on to its own hook below.
            require([op(6,1)]+val(2)+[op(61,9)],'keepLoading')
            live.mouse.enter()
            live.mouse.body()
            b.label('keepLoading')
    # Phase comes from the pending point, not from the tab the F key toggles. A press more
    # than 3 m away moves the pending point, so an odd press can never shift the order.
    save(3,invoke([op(6)],19))
    require(valid(v(3)),'cursor')
    require(eq(invoke(v(3),15),[op(2)]),'cursor')
    require(invoke(v(3),27),'cursor')
    save(4,invoke(v(3)+[op(10,4)],8))
    go('hit')
    b.label('cursor')
    # RoadPlansManager.cameraCdt.GetLatestCdt: the stock cursor ray. It can stop on trees
    # or props, so only its horizontal position is used.
    save(3,invoke(v(2)+[op(10,22)],32))
    require(valid(v(3)),'noHit')
    require(invoke(v(3),8),'noHit')
    save(4,invoke(invoke(v(3),6),8))
    save(5,native(953))
    require(valid(v(5)),'noTerrain')
    b.emit(*height(v(4)),*v(4),op(73,5),op(1))
    b.label('hit')
    require(valid(get(PENDING)),'take')
    require(ge(f(3),dist(v(4),get(PENDING))),'take')
    go('confirm')
    b.label('take')
    if live:
        live.link()
        controls.enable(live,True)
        put(90,val(0))
    put(PENDING,v(4))
    put(ERROR,val(0))
    if ux:ux.intent()
    go('return')
    b.label('confirm')
    if live:
        controls.snapshot(live)
        put(90,val(0))
    save(4,get(PENDING))
    put(PENDING,[op(2)])
    require(eq(count,val(0)),'existing')
    if corridor:
        if ux:
            import room_c37
            if ux.mouse:save(223,v(4))
            room_c37.snap(water,4,None,'snapStart','noRoute')
            if ux.mouse:
                put(room_c37.RAW_START,v(223))
                put(room_c37.SHOWN_START,v(4))
        water.spatial.query(v(4),'noRoute')
    if live:controls.commit(live)
    add(v(4))
    put(STATUS,val(1))
    go('return')
    b.label('existing')
    save(6,invoke(invoke(pts,4,val(0)),8))
    save(5,native(953))
    require(valid(v(5)),'noTerrain')
    require(eq(count,val(1)),'adjust')
    save(7,v(4))
    save(9,dist(A,B))
    # Confirming the start again drops it without closing the map.
    require(ge(v(9),f(3)),'restart')
    if ux and ux.mouse and water.spatial.boxes:
        # Re-evaluate only an automatically displaced start, once the direction is known.
        raw,shown=get(room_c37.RAW_START),get(room_c37.SHOWN_START)
        require(valid(raw),'startReady')
        require(valid(shown),'startReady')
        require(ge(f(.01),dist(A,shown)),'startReady')
        require(ge(dist(A,raw),f(1)),'startReady')
        save(224,raw)
        room_c37.snap(water,224,7,'snapDirected','startReady')
        save(6,v(224))
        b.label('startReady')
        save(WET,val(0))
    if ux:ux.endpoint(water,height)
    require(ge(v(9),f(20)),'range')
    require(ge(f(corridor.LIMIT if corridor else 96),v(9)),'range')
    add(B)
    go('auto')
    b.label('adjust')
    save(7,invoke(pts,11))
    require(ge(f(5 if corridor else 3),dist(B,v(4))),'notEnd')
    require(binary(get(STATUS),61,val(2),12),'noRoute')
    b.label('checkMember')
    if boxes is not None:
        from zones_c19 import clearance
        clearance(b,water,f,save,require,go,invoke,native,dist,offset,perp,height,pts,count,'uxGate' if ux else 'noRoute')
    if corridor and ux:
        from ux_c24 import PRE,ZONE_CONFIRM,ZONE_ACK
        if sharing:require(mode+val(rights.ACCEPT)+[op(60,8)],'zonePass')
        require(get(PRE)+val(ZONE_ACK)+[op(60,8)],'zoneAcked')
        save(220,val(1))
        go('zoneCheck')
        b.label('zoneRet1')
        require(binary(v(221),61,val(0),10),'zonePass')
        put(PRE,val(ZONE_ACK))
        put(ERROR,val(ZONE_CONFIRM))
        if ux.mouse:put(92,val(99))
        go('return')
        b.label('zoneAcked')
        put(PRE,val(0))
        b.label('zonePass')
    if sharing:
        require(host,'sendMember')
        go('localBuild')
        b.label('sendMember')
        b.emit(*invoke([op(6)],73,val(rights.SUBMIT)),op(1))
        go('return')
        b.label('localBuild')
    if ux and ux.mouse:ux.mouse.before_build()
    put(56,[op(4,1)])
    b.emit(*invoke([op(6)],80),op(1))
    put(56,[op(4,0)])
    if ux and ux.mouse:ux.begin('built')
    require(eq(invoke(v(2)+[op(10,28)],13),get(roads.SLOT)+first(1)+[op(39)] if catalog else val(3)),'cancel')
    if live:
        controls.enable(live,False)
        put(controls.HIST,[op(2)])
        put(corridor.WAYS,[op(2)])
    put(STATUS,val(20))
    if crew:
        from relay_c16 import arm,GATHER,ON
        if atlas:
            # The menu owns the policy. Preserve an already running job,
            # including any teleport controllers still settling.
            require(settings.on(catalog,v(2),settings.CREW),'return')
            require(v(2)+[op(10,ON)]+val(1)+[op(60,8)],'return')
        elif catalog:
            require(eq(v(2)+[op(10,roads.HEAD)],val(0)),'return')
            require(v(2)+[op(10,ON)]+val(-1)+[op(60,8)],'return')
        b.emit(*arm(v(2),int(crew=='test')))
        if atlas:
            require(settings.on(catalog,v(2),settings.CARRY),'return')
            b.emit(op(3,1),*v(2),op(73,GATHER),op(1))
    go('return')
    b.label('notEnd')
    require(ge(f(5 if corridor else 3),dist(A,v(4))),'manual')
    if ux:ux.restart()
    b.label('auto')
    if corridor:corridor.direct(b,save,invoke)
    if follow:follow.enter(1)
    save(10,invoke(B,15,A))
    save(11,perp(v(10)))
    save(12,val(0))
    go('init')
    b.label('manual')
    if corridor:corridor.choose(b,f,save,require,go,invoke,dist,get,'uxFull' if ux else 'badManual')
    save(12,val(len(OPTIONS)))
    b.label('init')
    save(9,dist(A,B))
    if corridor:
        require(ge(f(96),v(9)),'long')
    save(13,f(1e8))   # incumbent cost
    save(14,[op(2)])  # incumbent control point
    save(15,val(0))   # incumbent UI selection
    b.label('candidate')
    if follow:save(follow_c30.WET_METRES,f(0))
    save(16,f(0))
    for j,item in enumerate(OPTIONS):
        require(eq(v(12),val(j)),f'option{j+1}')
        if item is None:
            save(8,[op(2)])
            go('direct')
        else:
            t,k=item
            save(8,offset(offset(A,v(10),f(t)),v(11),f(k)))
            save(16,f(.25))
            go('bend')
        b.label(f'option{j+1}')
    save(8,v(4))
    b.label('bend')
    save(17,dist(A,M))
    save(18,dist(M,B))
    # cos(turn) >= 0.5. Reject hairpins before sampling.
    require(ge(sq(v(9)),plus(plus(sq(v(17)),sq(v(18))),mul(v(17),v(18)))))
    for length in (v(17),v(18)):
        require(ge(length,f(20)))
        require(ge(f(48),length))
    b.emit(*height(M),*M,op(73,5),op(1))
    save(19,A)
    save(20,M)
    save(21,val(1))
    go('leg')
    b.label('direct')
    save(19,A)
    save(20,B)
    save(21,val(0))
    b.label('leg')
    start,finish=v(19),v(20)
    save(22,dist(start,finish))
    require(ge(f(48),v(22)))
    require(ge(invoke(v(2),48),v(22)))
    require(ge(f(RISE**2),sq(sub(y(start),y(finish)))))
    save(23,invoke(finish,15,start))
    save(24,invoke(perp(v(23)),16,div(f(2),v(22))))
    save(25,div(v(22),f(SAMPLES)))
    save(26,height(start))
    save(27,f(0))
    save(28,val(0))
    save(16,plus(v(16),v(22)))
    # Evaluate center and both shoulders every <=4 m. Score = metres + slope penalties.
    b.label('sample')
    save(29,offset(start,v(23),div(v(27),f(SAMPLES))))
    save(30,height(v(29)))
    save(31,sq(div(sub(v(30),v(26)),v(25))))
    require(ge(f(GRADE**2),v(31)))
    save(26,v(30))
    if corridor:
        def wet_cost():
            if follow:
                # Discount only the straight road. A long pool pays for all wet samples.
                require(eq(v(follow_c30.TRACK_HINT),val(1)),'wetNormal')
                require(eq(v(12),val(0)),'wetNormal')
                save(follow_c30.WET_METRES,plus(v(follow_c30.WET_METRES),v(25)))
                go('wetDone')
                b.label('wetNormal')
            save(16,plus(v(16),mul(f(WET_COST),v(25))))
            if follow:b.label('wetDone')
        water.check(v(29),v(30),'reject',wet_cost)
    save(16,plus(v(16),mul(mul(f(24),v(25)),v(31))))
    for method in (14,15):
        save(32,sq(div(sub(height(invoke(v(29),method,v(24))),v(30)),f(2))))
        require(ge(f(CROSS**2),v(32)))
        save(16,plus(v(16),mul(mul(f(6),v(25)),v(32))))
    save(27,plus(v(27),f(1)))
    save(28,binary(v(28),39,val(1)))
    require(binary(v(28),61,val(SAMPLES+1),9),'legEnd')
    go('sample')
    b.label('legEnd')
    require(eq(v(21),val(1)),'score')
    save(19,M)
    save(20,B)
    save(21,val(0))
    go('leg')
    b.label('score')
    if follow:
        require(ge(f(follow_c30.PUDDLE),v(follow_c30.WET_METRES)),'wetLong')
        go('wetScored')
        b.label('wetLong')
        save(16,plus(v(16),mul(f(WET_COST),v(follow_c30.WET_METRES))))
        b.label('wetScored')
    require(binary(v(16),62,v(13),9))
    save(13,v(16))
    save(14,M)
    save(15,binary(v(12),39,val(2)))
    b.label('reject')
    save(12,binary(v(12),39,val(1)))
    require(binary(v(12),61,val(len(OPTIONS)),9),'finish')
    go('candidate')
    b.label('finish')
    require(eq(v(15),val(0)),'accept')
    # A bad manual adjustment must never erase the last usable route.
    require(binary(v(12),61,val(len(OPTIONS)),11),'manualLong' if corridor else 'badManual')
    if boxes:
        # A protected rectangle can require two turns even for an 80 m link.
        require(binary(v(WET),61,val(3),12),'shortBlocked')
        require(ge(v(9),f(60)),'shortBlocked')
        save(12,val(0))
        go('long')
        b.label('shortBlocked')
    # Keep only the start. A kept endpoint would turn every later pick into a waypoint.
    save(6,invoke(pts,4,val(0)))
    clear()
    add(A)
    put(STATUS,val(1))
    go('noRoute')
    b.label('restart')
    clear()
    put(STATUS,val(0))
    go('restarted')
    if corridor:
        # One waypoint too far aside for a single bend still works as a sectioned road.
        b.label('manualLong')
        if follow:follow.enter(2)
        save(12,val(len(OPTIONS)))
        go('long')
    b.label('accept')
    if corridor and water.gate:
        save(room_c37.CACHED,f(0))
        save(room_c37.MOVED,val(1))  # plain short routes still need a warning scan
        # Keep the fast search for short roads. Only an automatic midpoint can move.
        require(valid(v(14)),'shortPlain')
        require(binary(v(15),61,val(len(OPTIONS)+2),9),'shortPlain')
        save(8,corridor._array(b))
        for point in (A,v(14),B):b.emit(*invoke(v(8),6,point),op(1))
        save(9,plus(dist(A,v(14)),dist(v(14),B)))
        save(room_c37.SHORT,val(1))
        go('roomBegin')
        b.label('shortReady')
        save(14,invoke(v(8),4,val(1)))
        b.label('shortPlain')
    clear()
    add(A)
    require(valid(v(14)),'endpoint')
    add(v(14))
    b.label('endpoint')
    add(B)
    put(STATUS,v(15))
    if corridor:
        # Length for the estimate. Two or three control points here.
        whole=op(66,(b.constant(field(1,5)+field(6,43))>>8)-0x800000)
        save(9,dist(invoke(pts,11),invoke(pts,4,val(1))))
        put(86,plus(plus(v(9),dist(A,invoke(pts,4,val(1)))),f(.5))+[whole])
    b.label('render')
    if live:
        live.divert('pCurve')
        controls.commit(live)
    if corridor:
        if follow:follow.original()
        corridor.keep(b,save,put,require,go,invoke)
        if water.gate:
            save(room_c37.SCORE,v(room_c37.CACHED))
            require(eq(v(room_c37.MOVED),val(1)),'roomBoxes3')
            save(8,pts)
            save(room_c37.WHO,val(3))
            go('roomWarn')
            b.label('roomBoxes3')
            put(WARN,v(room_c37.SCORE)+[whole])
        else:scan(s,b,f,save,put,require,go,invoke,native,dist,offset,perp,height,pts,count)
        if ux:
            from ux_c24 import PRE,ZONE_START,ZONE_BASE,ZONE_SNAPPED
            save(220,val(0))
            go('zoneCheck')
            b.label('zoneRet0')
            put(PRE,val(0))
            require(binary(v(221),61,val(0),10),'zoneRenderOk')
            go('zoneSnap')
            b.label('zoneSnapBack')
            save(220,val(2))
            go('zoneCheck')
            b.label('zoneRet2')
            require(binary(v(221),61,val(0),10),'zoneAllGood')
            put(PRE,binary(v(221),39,val(ZONE_BASE)))
            if atlas:
                put(ERROR,binary(v(221),39,val(ZONE_START-1)))
                go('zoneRenderOk')
            b.label('zoneAllGood')
            if atlas:put(ERROR,val(ZONE_SNAPPED))
            b.label('zoneRenderOk')
        if boxes is not None:
            from supply_c19 import forecast
            forecast(s,b,f,save,put,get,require,go,invoke)
    if preview:
        # Draw only the winning route, after persisting the choice. The retail renderer
        # can suppress debug geometry, so the widget never depends on these calls.
        imports=[dict(fields(x)) for t,x in fields(dict(s.data)[4]) if t==2]
        check(any(a[3]==356 and s.names[a[1]]==b'DbgLine' for a in imports),'line API')
        save(21,val(1))
        b.label('previewLeg')
        save(19,invoke(pts,4,binary(v(21),43,val(1))))
        save(20,invoke(pts,4,v(21)))
        save(23,invoke(finish,15,start))
        save(27,f(0))
        save(28,val(0))
        b.label('previewSample')
        save(29,offset(start,v(23),div(v(27),f(SAMPLES))))
        b.emit(*plus(height(v(29)),f(1.25)),*v(29),op(73,5),op(1))
        require(binary(v(28),61,val(1),12),'previewNext')
        save(30,native(356,[op(4,1)]))
        require(valid(v(30)),'return')
        line=invoke(invoke(v(30),12,v(26)),9,v(29))
        b.emit(*invoke(invoke(line,6,val(-256)),5,f(5500)),op(1))
        b.label('previewNext')
        save(26,v(29))
        save(27,plus(v(27),f(1)))
        save(28,binary(v(28),39,val(1)))
        require(binary(v(28),61,val(SAMPLES+1),9),'previewEnd')
        go('previewSample')
        b.label('previewEnd')
        save(21,binary(v(21),39,val(1)))
        require(binary(v(21),61,count,9),'return')
        go('previewLeg')
    go('return')
    if corridor:
        corridor.emit(b,f,save,put,require,go,invoke,native,dist,offset,perp,height,clear,add,water)
        if follow:follow.emit(() if atlas else network,len(OPTIONS),catalog.mouse,network if atlas else (),catalog.center)
    for j,name in enumerate(('noHit','range','noRoute','badManual','noTerrain','restarted'),1):
        b.label(name)
        if live:live.divert('pFail')
        put(PENDING,[op(2)])
        if ux and j in (3,4):
            ux.fail(j)
            continue
        put(ERROR,val(j))
        if corridor and j in (3,4):
            for reason in (3,4):
                require(eq(v(WET),val(reason)),f'zoneFail{j}.{reason}')
                put(ERROR,val(16+reason-3+2*(j-3)))
                go('return')
                b.label(f'zoneFail{j}.{reason}')
            require(eq(v(WET),val(1)),f'dryFail{j}')
            put(ERROR,val(BLOCKED if j==3 else KEPT))
            go('return')
            b.label(f'dryFail{j}')
            require(eq(v(WET),val(2)),'return')
            put(ERROR,val(SHARP))
        go('return')
    if ux:ux.exits()
    if catalog:
        roads.management(s,b,catalog,f,save,put,get,require,go,invoke,clear,crew,ux,v(follow_c30.BASED))
    elif corridor:
        import manage_c15
        manage_c15.emit(s,b,f,save,put,get,require,go,invoke,clear,crew)
    if live:live.body()
    b.label('cancel')
    if live:
        controls.enable(live,False)
        live.kill('cancelled')
    put(PENDING,[op(2)])
    clear()
    b.label('return')
    if ux:ux.leave()
    b.emit(op(2),op(21,2))
    if live:controls.history_writer(live)
    if ux:room_c37.emit_snap(water,dist,offset,height)
    if corridor and ux:
        # Shared two-end work-zone terrain & deep-water check + auto-leveling endpoint snap.
        # Locals 220..251 (<= 252) are scratch after clearance/roomWarn. 220=ret, 221=mask (bit0 start, bit1 end).
        from hazard_c16 import SAMPLER,DEPTH
        real=op(66,(b.constant(field(1,5)+field(6,44))>>8)-0x800000)
        (Z_RET,Z_MASK,Z_SIDE,Z_END,Z_NBR,Z_FWD,Z_RIGHT,Z_CTR,Z_U,Z_W,Z_PT,
         Z_MIN,Z_MAX,Z_H,Z_ROW,Z_OK,Z_ORET)=range(220,237)
        (Z_BASE,Z_BFWD,Z_BRGT,Z_LEN0,Z_LAT,Z_IN,Z_CAND,Z_LEN,Z_K,Z_PREV,
         Z_STEP,Z_SNAPPED,Z_ARR,Z_DELTA,Z_TOT)=range(237,252)
        b.label('zoneOne')
        save(Z_OK,val(1))
        save(Z_FWD,invoke(v(Z_END),15,v(Z_NBR)))
        b.emit(*f(0),*v(Z_FWD),op(73,5),op(1))
        require(ge(invoke(v(Z_FWD),29),f(.1)),'zoneOneDone')
        save(Z_FWD,invoke(v(Z_FWD),19))
        save(Z_RIGHT,perp(v(Z_FWD)))
        save(Z_CTR,offset(v(Z_END),v(Z_FWD),f(16.)))
        save(Z_H,sub(height(v(Z_CTR)),height(v(Z_END))))
        require(binary(sq(v(Z_H)),62,f(20.25),10),'zoneGrid')
        go('zoneOneBad')
        b.label('zoneGrid')
        save(Z_MIN,f(1e8))
        save(Z_MAX,f(-1e8))
        save(Z_U,f(-9.))
        b.label('zoneU')
        save(Z_ROW,offset(v(Z_CTR),v(Z_FWD),v(Z_U)))
        save(Z_W,f(-4.))
        b.label('zoneW')
        save(Z_PT,offset(v(Z_ROW),v(Z_RIGHT),v(Z_W)))
        save(Z_H,height(v(Z_PT)))
        require(binary(v(Z_H),62,v(Z_MIN),9),'zoneMinOk')
        save(Z_MIN,v(Z_H))
        b.label('zoneMinOk')
        require(binary(v(Z_H),62,v(Z_MAX),10),'zoneMaxOk')
        save(Z_MAX,v(Z_H))
        b.label('zoneMaxOk')
        require(valid(v(SAMPLER)),'zoneDry')
        b.emit(*v(Z_H),*v(Z_PT),op(73,5),op(1))
        require(invoke(v(SAMPLER),8,v(Z_PT))+f(DEPTH)+[op(62,10)],'zoneDry')
        go('zoneOneBad')
        b.label('zoneDry')
        save(Z_W,plus(v(Z_W),f(4.)))
        require(binary(v(Z_W),62,f(4.5),9),'zoneWEnd')
        go('zoneW')
        b.label('zoneWEnd')
        save(Z_U,plus(v(Z_U),f(9.)))
        require(binary(v(Z_U),62,f(9.5),9),'zoneUEnd')
        go('zoneU')
        b.label('zoneUEnd')
        require(binary(sub(v(Z_MAX),v(Z_MIN)),62,f(4.5),10),'zoneOneDone')
        b.label('zoneOneBad')
        save(Z_OK,val(0))
        b.label('zoneOneDone')
        require(eq(v(Z_ORET),val(0)),'zoneSnapOneRet')
        go('zoneCheckOneRet')
        b.label('zoneCheck')
        save(Z_MASK,val(0))
        save(Z_SIDE,val(0))
        b.label('zoneSide')
        require(eq(v(Z_SIDE),val(0)),'zoneEndSide')
        save(Z_END,invoke(pts,4,val(0)))
        save(Z_NBR,invoke(pts,4,val(1)))
        go('zoneCallOne')
        b.label('zoneEndSide')
        save(Z_END,invoke(pts,11))
        save(Z_NBR,invoke(pts,4,binary(count,43,val(2))))
        b.label('zoneCallOne')
        save(Z_ORET,val(0))
        go('zoneOne')
        b.label('zoneCheckOneRet')
        require(eq(v(Z_OK),val(0)),'zoneSideNext')
        save(Z_MASK,binary(v(Z_MASK),39,binary(v(Z_SIDE),39,val(1))))
        b.label('zoneSideNext')
        save(Z_SIDE,binary(v(Z_SIDE),39,val(1)))
        require(binary(v(Z_SIDE),61,val(2),9),'zoneDone')
        go('zoneSide')
        b.label('zoneDone')
        require(eq(v(Z_RET),val(0)),'zoneNot0')
        go('zoneRet0')
        b.label('zoneNot0')
        require(eq(v(Z_RET),val(1)),'zoneRet2')
        go('zoneRet1')
        # Auto-leveling endpoint snap: pull unsafe end(s) inward/sideways onto flat dry ground.
        b.label('zoneSnap')
        save(Z_SNAPPED,val(0))
        save(Z_SIDE,val(0))
        b.label('zSnapSide')
        require(eq(v(Z_SIDE),val(0)),'zSnapCheck1')
        require(binary(v(Z_MASK),60,val(2),8),'zSnapNextSide')
        save(Z_BASE,invoke(pts,4,val(0)))
        save(Z_NBR,invoke(pts,4,val(1)))
        go('zSnapSetup')
        b.label('zSnapCheck1')
        require(binary(v(Z_MASK),61,val(1),10),'zSnapNextSide')
        save(Z_BASE,invoke(pts,11))
        save(Z_NBR,invoke(pts,4,binary(count,43,val(2))))
        b.label('zSnapSetup')
        save(Z_BFWD,invoke(v(Z_NBR),15,v(Z_BASE)))   # inward dir (Q - P)
        b.emit(*f(0),*v(Z_BFWD),op(73,5),op(1))
        save(Z_LEN0,invoke(v(Z_BFWD),29))
        require(ge(v(Z_LEN0),f(.1)),'zSnapNextSide')
        save(Z_BFWD,invoke(v(Z_BFWD),19))
        save(Z_BRGT,perp(v(Z_BFWD)))
        save(Z_LAT,f(0.))
        b.label('zSnapLat')
        save(Z_IN,f(0.))
        b.label('zSnapIn')
        require(eq(v(Z_LAT),f(0.)),'zSnapTry')
        require(eq(v(Z_IN),f(0.)),'zSnapTry')
        go('zSnapCandNext')
        b.label('zSnapTry')
        require(ge(f(19.5**2),plus(sq(v(Z_IN)),sq(v(Z_LAT)))),'zSnapCandNext')
        save(Z_CAND,offset(offset(v(Z_BASE),v(Z_BFWD),v(Z_IN)),v(Z_BRGT),v(Z_LAT)))
        save(Z_DELTA,invoke(v(Z_CAND),15,v(Z_NBR)))
        b.emit(*f(0),*v(Z_DELTA),op(73,5),op(1))
        save(Z_LEN,invoke(v(Z_DELTA),29))
        require(ge(v(Z_LEN),f(20.)),'zSnapCandNext')
        require(ge(f(48.),v(Z_LEN)),'zSnapCandNext')
        save(Z_TOT,plus(get(86)+[real],sub(v(Z_LEN),v(Z_LEN0))))
        require(ge(f(float(corridor.LIMIT)),v(Z_TOT)),'zSnapCandNext')
        require(eq(v(Z_LAT),f(0.)),'zSnapTurnNeed')
        go('zSnapTurnOk')
        b.label('zSnapTurnNeed')
        require(binary(count,61,val(2),10),'zSnapTurnOk')
        save(Z_PREV,invoke(pts,4,val(2)))
        require(eq(v(Z_SIDE),val(0)),'zSnapR1')
        go('zSnapTurnCheck')
        b.label('zSnapR1')
        save(Z_PREV,invoke(pts,4,binary(count,43,val(3))))
        b.label('zSnapTurnCheck')
        save(Z_STEP,invoke(v(Z_NBR),15,v(Z_PREV)))
        b.emit(*f(0),*v(Z_STEP),op(73,5),op(1))
        save(Z_STEP,invoke(v(Z_STEP),19))
        require(ge(plus(mul(v(Z_DELTA)+[op(10,4)],v(Z_STEP)+[op(10,4)]),mul(v(Z_DELTA)+[op(10,6)],v(Z_STEP)+[op(10,6)])),mul(f(.5),v(Z_LEN))),'zSnapCandNext')
        b.label('zSnapTurnOk')
        save(Z_STEP,mul(f(GRADE*.125),v(Z_LEN)))
        save(Z_STEP,sq(v(Z_STEP)))
        save(Z_PREV,y(v(Z_NBR)))
        save(Z_K,val(1))
        b.label('zSnapStep')
        save(Z_PT,offset(v(Z_NBR),v(Z_DELTA),mul(v(Z_K)+[real],f(.125))))
        save(Z_H,height(v(Z_PT)))
        save(Z_END,sub(v(Z_H),v(Z_PREV)))
        require(ge(v(Z_STEP),sq(v(Z_END))),'zSnapCandNext')
        save(Z_PREV,v(Z_H))
        water.spatial.query(v(Z_PT),'zSnapCandNext')
        require(valid(v(SAMPLER)),'zSnapStepDry')
        b.emit(*v(Z_H),*v(Z_PT),op(73,5),op(1))
        require(invoke(v(SAMPLER),8,v(Z_PT))+f(DEPTH)+[op(62,10)],'zSnapStepDry')
        go('zSnapCandNext')
        b.label('zSnapStepDry')
        save(Z_K,binary(v(Z_K),39,val(1)))
        require(binary(v(Z_K),61,val(9),9),'zSnapStepDone')
        go('zSnapStep')
        b.label('zSnapStepDone')
        b.emit(*v(Z_PREV),*v(Z_CAND),op(73,5),op(1))
        save(Z_H,sub(v(Z_PREV),y(v(Z_NBR))))
        require(ge(f(RISE**2),sq(v(Z_H))),'zSnapCandNext')
        save(Z_END,v(Z_CAND))
        save(Z_ORET,val(1))
        go('zoneOne')
        b.label('zoneSnapOneRet')
        require(eq(v(Z_OK),val(1)),'zSnapCandNext')
        save(Z_K,val(0))
        require(eq(v(Z_SIDE),val(1)),'zSnapStore')
        save(Z_K,binary(count,43,val(1)))
        b.label('zSnapStore')
        b.emit(*invoke(pts,5,v(Z_K),v(Z_CAND)),op(1))
        put(86,plus(v(Z_TOT),f(.5))+[whole])
        save(Z_SNAPPED,val(1))
        go('zSnapNextSide')
        b.label('zSnapCandNext')
        save(Z_IN,plus(v(Z_IN),f(5.)))
        require(binary(v(Z_IN),62,f(20.5),9),'zSnapInEnd')
        go('zSnapIn')
        b.label('zSnapInEnd')
        require(eq(v(Z_LAT),f(0.)),'zSnapLatNonZero')
        save(Z_LAT,f(6.))
        go('zSnapLat')
        b.label('zSnapLatNonZero')
        save(Z_LAT,mul(v(Z_LAT),f(-1.)))
        require(ge(v(Z_LAT),f(0.)),'zSnapLat')
        save(Z_LAT,plus(v(Z_LAT),f(6.)))
        require(binary(v(Z_LAT),62,f(18.5),9),'zSnapNextSide')
        go('zSnapLat')
        b.label('zSnapNextSide')
        save(Z_SIDE,binary(v(Z_SIDE),39,val(1)))
        require(binary(v(Z_SIDE),61,val(2),9),'zSnapDone')
        go('zSnapSide')
        b.label('zSnapDone')
        require(eq(v(Z_SNAPPED),val(1)),'zoneRet2')
        go('zoneSnapBack')
    if corridor:water.spatial.emit(WET)
    if follow:follow.data()
    b.finish(fn)
    return s.encode()

LABELS={0:'未找到路线 · 请指定转点',1:'起点已定 · 选终点',2:'直线',3:'直线 · 中点分段',
        4:'中段左绕 12.5%',5:'中段右绕 12.5%',6:'中段左绕 25%',7:'中段右绕 25%',
        8:'前段左绕 20%',9:'前段右绕 20%',10:'后段左绕 20%',11:'后段右绕 20%',
        12:'手动转点',20:'已提交 · 重开道路列表'}
ERRORS={5:'此处读不到地形高度',6:'起点已取消 · 重选起点',1:'光标处没有地面 · 换个角度',2:'终点须距起点 20–96 米',3:'无合适路线 · 重选终点',
        4:'转点无效 · 原方案保留'}

LABELS=Messages(LABELS,{
    0:'No route. Add a waypoint',1:'Start set. Choose an end',2:'Straight',3:'Straight · Midpoint',
    4:'Middle left 12.5%',5:'Middle right 12.5%',6:'Middle left 25%',7:'Middle right 25%',
    8:'Early left 20%',9:'Early right 20%',10:'Late left 20%',11:'Late right 20%',
    12:'Manual waypoint',20:'Submitted. Reopen the road list'})
ERRORS=Messages(ERRORS,{
    1:'No ground. Rotate the camera',2:'Choose an end 20–96m away',
    3:'No route. Try another end',4:'Invalid waypoint. Route kept',
    5:'Terrain height unavailable',6:'Start cleared. Pick a new start'})
LOAD=20                         # metres of road per full load, from one measured Tayga trip

def estimate(b,s,draft,string,literal,dynamic=False):
    """Finish the caption on the stack: sand loads, then the obstacle count when there is one."""
    from hazard_c16 import WARN
    from trial_c13 import named
    whole,real=((b.constant(field(1,5)+field(6,named(s,k)))>>8)-0x800000 for k in ('int','float'))
    if dynamic:
        from supply_c19 import TONNES,TRIPS
        b.emit(*draft,op(10,TONNES),op(66,string),op(41),literal(tr('吨 / ','t / ')),op(41),
               *draft,op(10,TRIPS),op(66,string),op(41),literal(tr('趟',' trips')),op(41))
    else:
        # ceil(length/LOAD)
        b.emit(*draft,op(10,86),op(3,LOAD-1),op(39),op(66,real),b.number(float(LOAD)),op(50),
               op(66,whole),op(66,string),op(41),literal(tr('车',' loads')),op(41))
    b.emit(*draft,op(10,WARN),op(3,0),op(61,10))
    name=f'plain{len(b.words)}'
    b.jump(name)
    b.emit(literal(tr(' · 障碍',' · Obstacles ')),op(41),*draft,op(10,WARN),op(66,string),op(41),literal(tr('处','')),op(41))
    b.label(name)
    b.emit(literal(tr(' · 终点提交',' · Submit at end')),op(41))

def header(raw,*,labels=LABELS,errors=ERRORS,dynamic=False):
    s=Script(interface(raw))
    fn='GetViewData'
    old=s.original[fn]
    check(old[48:51]==[op(6),op(10,65),op(28,53)] and old[55]==op(73,5),'widget header')
    b=Code(s,len(constants(s,fn)))
    b.emit(*old)
    b.words[48]=op(32,len(old))
    def caption(msg):
        b.emit(b.constant(field(1,4)+field(5,s.append(6,msg.encode()))),op(32,54))
    draft=[op(6),op(10,DRAFT)]
    b.emit(*draft,op(2),op(60,8))
    b.jump('native')
    b.emit(*draft,op(10,PENDING),op(2),op(60,8))
    b.jump('feedback')
    b.emit(*draft,op(10,STATUS),op(3,2),op(61,12))
    b.jump('pick')
    # A click near the endpoint is a commit, not a waypoint edit.
    b.emit(*draft,op(10,STATUS),op(3,20),op(60,8))
    b.jump('feedback')
    caption(tr('再按确认 · 终点处会提交','Confirm again to submit at the end'))
    b.label('pick')
    caption(tr('再按一次 F 确认选点','Press F again to confirm point'))
    b.label('feedback')
    for slot,items in ((ERROR,errors),(STATUS,labels)):
        for key,text in items.items():
            b.emit(*draft,op(10,slot),op(3,key),op(60,7))
            label=f'{slot}.{key}'
            b.jump(label)
            if slot==STATUS and key==0:
                b.emit(*draft,op(10,52),*call(13),op(3,0),op(60,8))
                b.jump('native')
            if slot==STATUS and (key in (13,14) or 13 in labels and 2<=key<20):
                string_type=(b.constant(field(1,5)+field(6,49))>>8)-8388608
                def literal(txt):return b.constant(field(1,4)+field(5,s.append(6,txt.encode())))
                name={13:tr('智能 ','Auto '),14:tr('途经点 ','Via ')}.get(key,text.split(' · ')[0]+' ')
                from catalog_c20 import CURRENT
                if CURRENT.get() and key in (13,14):
                    name=tr('按住 R 加点或拖点 · 退格撤销 · ','Hold R to edit · Backspace to undo · ')
                b.emit(literal(name),*draft,op(10,86),
                       op(66,string_type),op(41),literal(tr('米 / ','m / ')),op(41),*draft,op(10,52),
                       *call(13),op(3,1),op(43),op(66,string_type),op(41),literal(tr('段 · 沙约',' sections · Sand ~')),op(41))
                estimate(b,s,draft,string_type,literal,dynamic)
                b.emit(op(32,54))
            else:
                caption(text+(tr(' · 终点提交',' · Submit at end') if slot==STATUS and 2<=key<20 else ''))
            b.label(label)
    b.label('native')
    b.emit(old[48],op(32,49))
    b.finish(fn)
    return s.encode()

def assemble(src,relay,preview=True):
    out=baseline(src,relay)
    out[WINDOW]=plan(src[WINDOW],src[WINDOW+'_debug'],preview)
    out[UI]=header(src[UI])
    return out
