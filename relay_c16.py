"""Automatic road crew running inside the stock 500 ms plan update.

Normal needs a loaded sand truck and leaves refilling and positioning
to the player. Easy uses the stock teleport controller for available crew
vehicles and tops up sand trucks assigned to the active job. Older builds
without a settings menu retain their source and test edition policies.

Trucks follow each other. The next one leaves once the last one is GAP metres away, from the
same zone and for the same section, so the stock look-ahead brakes it behind the other truck.
Whether a truck works is read from the truck itself: stock takes a freshly started truck off
its list of active trucks, so counting that list always gives zero.
"""
from i18n_c54 import DISPLAY_VERSION
from i18n_c54 import Messages, tr
from trial_c9 import Code,Script,add_fields,check,digest,field,fields,constants,op,call,export_title
from trial_c8 import literal
import catalog_c20 as roads
import settings_c32 as settings
from relay_c10 import MANAGER,CTRL,PINS
from trial_c13 import named

ACTOR,TICKS,NOTE,BEST,TRIES,ON=87,88,89,90,91,92       # manager fields
GATHER,CARRIERS=93,94            # test edition: step counter, four teleport controllers
RUN,ORIGIN,FLOW=98,99,100        # last truck seen at work, zone it left from, may others follow
WATCH,ANCHOR=101,102
STATIONARY=120                  # 60 seconds below 2 m displacement
LINK=103                        # the draft link follows them
GAP,HEADWAY=40.,12              # metres and ticks before the next truck leaves
CELLS=3.                        # road cells one full load covers for certain
FULL,LOW=.9,.6                  # fill up before a start below this, test edition: while driving
APART,SETTLED=3,40              # ticks between two teleports, and until all have landed
START=-20                       # ticks to see a started truck at work
CALM,SETTLE=6,12                # idle ticks before acting, and before repeating a role
CLAIM_TICKS=20                  # 10 seconds for a peer to transfer both entities
STALLS=4                        # starts without any new surface
TEXTS={1:'缺运沙车 · 停进作业区后离开驾驶',2:'缺推土机 · 停进作业区后离开驾驶',
       3:'缺沥青铺路机 · 停进作业区后离开驾驶',4:'缺压路机 · 停进作业区后离开驾驶',
       5:'运沙车缺沙 · 装满后停回作业区',6:'道路已完工',7:'车辆没能开工 · 请手动派车',
       8:'多次施工没有进展 · 已停止自动派车',9:'沙源不足 · 补充库存后自动重试',10:'部分车辆未传送到位 · 作业区可能过陡或拥挤',12:'施工车已停留一分钟 · 检查堵车或障碍，排除后自动继续',13:'施工车已恢复行驶',11:'已结束车辆集结检查'}
MARKS={1:'Need sand truck',2:'Need dozer',3:'Need paver',4:'Need roller',5:'Need sand',6:'Road finished',
       7:'Start failed',8:'No progress',9:'Sand source refused',10:'Teleport incomplete: zone steep or blocked',11:'Trucks gathered',12:'Truck stationary',13:'Truck moving again'}

# NOTE doubles as a debounce key. Keep the original English alarm prefixes.
ABSENT,BUSY=20,30
for role,name in enumerate(('运沙车','推土机','沥青铺路机','压路机'),1):
    TEXTS[ABSENT+role]='缺少'+name+('（侦察推土车不支持自动施工）' if role==2 else ' · 请先部署施工车')
    TEXTS[BUSY+role]=name+' · 该工种车辆正被占用或在途'
    MARKS[ABSENT+role]=MARKS[role]+': none on map'+(' (scout unsupported)' if role==2 else '')
    MARKS[BUSY+role]=MARKS[role]+': busy'

_EN={
    1:'Park a sand truck in the work zone and get out.',
    2:'Park a dozer in the work zone and get out.',
    3:'Park a paver in the work zone and get out.',
    4:'Park a roller in the work zone and get out.',
    5:'Refill the sand truck and return it to the work zone.',
    6:'Road complete',
    7:'Truck failed to start. Try manual dispatch. If it persists, report it on GitHub.',
    8:'No progress after several passes. Auto dispatch paused.',
    9:'Out of sand. Dispatch will retry when you restock.',
    10:'Some trucks could not teleport. The work zone may be too steep or crowded.',
    11:'Truck check complete',
    12:'Truck stopped for a minute. Clear the path to resume.',
    13:'Truck moving again',
}
for role,name in enumerate(('sand truck','dozer','paver','roller'),1):
    _EN[ABSENT+role]=f'Deploy a {name}.'+(' Scout dozers cannot work automatically.' if role==2 else '')
    _EN[BUSY+role]=name.capitalize()+' occupied or already on a route.'
TEXTS=Messages(TEXTS,_EN)

def arm(get,gather=0):
    """Words that switch the crew on. get leaves the manager on the stack."""
    out=[]
    for slot,value in ((TICKS,0),(NOTE,0),(BEST,-100000),(TRIES,0),(GATHER,gather),(RUN,0),(ORIGIN,-1),(FLOW,0),(ON,1)):
        out+=[op(3,value),*get,op(73,slot),op(1)]
    return out

def first_open(b,catalog,manager,base,slots,empty,invalid):
    """Emit the same queue scan for the controller, settings and crew tick.
    A missing or mismatched request is unsafe to skip during map loading.
    """
    logical,physical,library,key,plan,request=slots
    v=lambda i:[op(6,-i)]
    def save(i,*words):b.emit(*words,op(72,-i),op(1))
    def need(*words,fail=invalid):b.emit(*words);b.jump(fail)
    def valid(i):need(*v(i),op(2),op(60,8))
    root=b.constant(roads.string(b.s,b'globalStorage'))
    system=b.constant(field(1,5)+field(6,named(b.s,'InfrastructureRequestSystem')))
    plans=[*manager,op(10,28)]
    save(library,op(9,(root>>8)-0x800000),system,*call(13,1))
    valid(library)
    save(library,*v(library),*call(10),*call(15))
    valid(library)
    save(logical,op(3,-1))
    b.label('nextRoad')
    save(logical,*v(logical),op(3,1),op(39))
    save(physical,*v(logical),*base,op(39))
    need(*v(physical),*plans,*call(13),op(61,9),fail=empty)
    roads.select(b,v(logical),catalog.keys,[op(72,-key)],'requestKey',invalid)
    save(plan,*plans,*v(physical),*call(4,1))
    valid(plan)
    need(*v(plan),*call(71),op(33),fail='nextRoad')
    save(request,*v(library),op(2),*v(key),*call(7,2))
    valid(request)
    need(*v(request),*call(32),op(33),fail='nextRoad')
    need(*v(request),*call(57),*v(plan),op(60,7))
    return v(physical)

def controller(raw):
    check(digest(raw)==PINS[CTRL],'controller build')
    s=Script(raw)
    manager=[op(6),op(10,32)]
    for name,i in [('TryStartWork',43),('TryCancelRoadWork',27)]:
        c=s.original[name].copy()
        check(c[i:i+2]==([op(6),op(6,-2)] if i==43 else [op(6,-2),op(7)]),'manual action')
        saved=c[i]
        c[i]=op(32,len(c))
        b=Code(s,len(constants(s,name)))
        b.words=c
        if i==43:
            plans=[*manager,op(10,28)]
            catalog=roads.CURRENT.get()
            def need(*words):b.emit(*words);b.jump('native')
            if catalog:
                if settings.active(catalog):
                    need(*manager,op(10,settings.BASE),op(3,0),op(61,10))
                    need(*settings.on(catalog,manager,settings.CREW))
                # Keep the native truck and section in locals 1 and 2.
                check(c[0]==op(0,2),'manual locals')
                c[0]=op(0,9)
                b.emit(*manager,*manager,op(6,-2),*call(62,1),*call(65,1),op(72,-3),op(1))
                where=[*manager,op(10,settings.BASE),op(3,1),op(43)]
                first=settings.base(catalog,where)
                need(op(6,-3),*first,op(61,12))
                need(op(6,-3),*settings.base(catalog,where,roads.LIMIT),op(61,9))
                head=[*manager,op(10,roads.HEAD)]
                b.emit(*head,op(3,0),op(60,7))
                b.jump('knownHead')
                physical=first_open(b,catalog,manager,first,range(4,10),'native','native')
                need(op(6,-3),*physical,op(60,7))
                b.jump('adopt',False)
                b.label('knownHead')
                need(op(6,-3),*head,op(3,1),op(43),op(60,7))
                b.label('adopt')
            else:
                need(*plans,*call(13),op(3,3),op(60,7))
                need(*plans,op(3,2),*call(4,1),*manager,op(6,-2),*call(62,1),op(60,7))
            b.emit(*arm(manager),op(6,-1),*manager,op(73,ACTOR),op(1),op(3,START),*manager,op(73,TICKS),op(1))
        else:
            # Any cancelled assignment switches the crew off until the next manual start.
            b.emit(op(3,0),*manager,op(73,ON),op(1),op(2),*manager,op(73,ACTOR),op(1))
        b.label('native')
        b.emit(saved,op(32,i+1))
        b.finish(name)
    return s.encode()

def manager(raw,test=False):
    check(digest(raw)==PINS[MANAGER],'manager build')
    s=Script(raw)
    export_title(s)
    catalog=roads.CURRENT.get()
    types=[dict(fields(x)) for k,x in s.data if k==5]
    check(types[60][10]==field(1,14) and types[75][10]==field(1,24),'actor types')
    add_fields(s,b'RoadPlansManager',86,[(ACTOR,b'autoRoadTruck',60),(TICKS,b'autoRoadTicks',47),
        (NOTE,b'autoRoadNote',47),(BEST,b'autoRoadBest',47),(TRIES,b'autoRoadTries',47),(ON,b'autoRoadOn',47),(GATHER,b'autoRoadGather',47),
        *((CARRIERS+i,b'autoRoadCarrier%d'%i,named(s,'RoadPlanningTeleportController')) for i in range(4)),
        (RUN,b'autoRoadRun',47),(ORIGIN,b'autoRoadOrigin',47),(FLOW,b'autoRoadFlow',47),
        (WATCH,b'autoRoadStationary',47),(ANCHOR,b'autoRoadAnchor',named(s,'Vector3d'))]+([(roads.HEAD,b'autoQueueHead',47)] if catalog else []))
    fn='UpdateRoadPlansState'
    old=s.original[fn]
    check(not constants(s,fn) and old[-1]==op(22,1) and len(old)==64,'tick layout')
    b=Code(s)
    b.version=DISPLAY_VERSION
    menu=settings.active(catalog)
    where=[op(6),op(10,settings.BASE),op(3,1),op(43)]
    first=lambda k=0:settings.base(catalog,where,k)
    # What the test edition does always, the menu switches.
    aided=test or menu
    wants=lambda slot:settings.on(catalog,[op(6)],slot)
    b.emit(op(0,54 if catalog else 48),*old[1:-1])
    if menu:
        # Native scan and AI sand maintenance stay live throughout takeover.
        from takeover_c51 import manager_slots
        b.words[62]=op(32,0)  # bound after the crew tick is assembled

    def text(data):return b.constant(field(1,4)+field(5,s.append(6,data)))
    def cls(name):return b.constant(field(1,5)+field(6,named(s,name)))
    root=text(b'globalStorage')
    session,system=cls('GameSession'),cls('InfrastructureRequestSystem')
    key=b.constant(literal(s))
    worker=b.constant(constants(s,'Init')[0])
    following,volume=cls('PropRouteFollowing'),cls('PropLoadVolume')
    truck=b.constant(field(1,5)+field(6,75))
    place=cls('SceneActor')
    level,empty=text(catalog.level.encode() if catalog else b'rb_map_02_storm_aftermath'),text(b'')
    hundred=b.number(100.)
    glob=op(9,(root>>8)-0x800000)
    v=lambda i:[op(6,-i)]
    n=lambda i:[op(3,i)]
    mine=lambda slot:[op(6),op(10,slot)]
    def local(i,*expr):b.emit(*expr,op(72,-i),op(1))
    def put(slot,*expr):b.emit(*expr,op(6),op(73,slot),op(1))
    def need(*expr,fail='end'):
        b.emit(*expr)
        b.jump(fail)
    def valid(i,fail='end'):need(*v(i),op(2),op(60,8),fail=fail)
    # Without a head every road is finished. Otherwise name the one being worked on.
    def message(k):
        if not catalog:return [text(TEXTS[k].encode())]
        if k==6:return [text(tr('队列里的道路都已完工','All queued roads are complete.').encode())]
        string=op(66,(cls('string')>>8)-0x800000)
        # A manual pass while paused can precede the first HEAD update.
        head=[*v(49),*n(1),op(39)] if menu and (k in (10,11) or k>ABSENT) else mine(roads.HEAD)
        return [text(tr('道路 ','Road ').encode()),*head,*first(),op(43),string,op(41),
                text((' · '+TEXTS[k]).encode()),op(41)]
    def mark(event,role=False,bits=False):
        if not catalog and not role:
            b.mark(event)
            return
        prefix=text(('RoadCraft AutoRoad '+b.version+' | '+event+' road=').encode())
        cast=op(66,(cls('string')>>8)-0x800000)
        road=[*mine(roads.HEAD),*first(),op(43)] if catalog else n(1)
        b.emit(op(8),prefix,*road,cast,op(41))
        if role:
            b.emit(text(b' role='),op(41),*v(13),cast,op(41))
            if bits:
                for label,i in ((b' master=',30),(b'/',31)):
                    b.emit(text(label),op(41),*v(i),cast,op(41))
            else:b.emit(text(b' master=1/1'),op(41))
        b.emit(op(7,1),op(3,1),op(16,493),op(1))
    def notify(k):
        b.emit(*v(5),*call(222),empty,*n(1),*n(0),op(4,1),op(4,0),*message(k),*call(12,6),op(1))
        (mark if k in (7,8,9,12) else b.mark)(MARKS[k])
    def go(name):b.jump(name,False)
    def inc(i):local(i,*v(i),*n(1),op(39))
    lt,ge,eq=op(61,9),op(61,12),op(60,7)
    claims=menu and catalog.network
    if claims:
        from takeover_c51 import claim_slots,release_claim_reason
        vehicle,physics,wait=claim_slots()
        ownerType,unitType=cls('UserOwnershipController'),cls('TruckPhysUnitController')
    def clear_claim():
        put(vehicle,op(2))
        put(physics,op(2))
        put(wait,*n(0))

    def qualify(skip):
        # Both call sites have already checked route, driver, role and zone.
        # 24/25 entities, 26/27 controllers, 30/31 title bits, 32 refill flag.
        if not claims:return
        def tag(label):return skip+label
        need(*v(6),*v(16),*call(55,1),op(2),eq,fail=skip)
        local(24,*v(16),following,*call(34,1))
        valid(24,skip)
        local(24,*v(24),op(10,74))
        valid(24,skip)
        local(24,*v(24),*call(57))
        valid(24,skip)
        local(25,*v(24),unitType,*call(4,1))
        valid(25,skip)
        local(25,*v(25),*call(14))
        valid(25,skip)
        need(*mine(wait),*n(0),lt,fail=tag('pending'))
        need(*mine(vehicle),*v(24),op(60,8),fail=skip)
        b.label(tag('pending'))
        need(*mine(wait),*n(0),op(61,10),fail=tag('check'))
        for j,k in enumerate((vehicle,physics)):need(*mine(k),*v(24+j),eq,fail=skip)
        b.label(tag('check'))
        for j in range(2):
            entity,owner=v(24+j),v(26+j)
            local(26+j,*entity,ownerType,*call(4,1))
            valid(26+j,skip)
            need(*owner,op(10,16),*n(0),ge,fail=skip)
            local(30+j,*n(0))
            done=tag('bit'+str(j))
            need(*entity,*call(18),fail=done)
            local(30+j,*n(1))
            b.label(done)
            # Priority 30 is not reference counted. Never borrow an existing
            # AI reason, or compete with a driver hidden under another reason.
            local(33,*owner,op(10,14))
            valid(33,skip)
            local(33,*v(33),op(10,4))
            valid(33,skip)
            local(33,*v(33),*call(7))
            valid(33,skip)
            local(33,*v(33),op(10,4))
            valid(33,skip)
            local(34,*n(0))
            scan=tag('table'+str(j))
            b.label(scan)
            need(*v(34),*v(33),*call(13),lt,fail=scan+'Done')
            local(35,*v(33),*v(34),*call(4,1))
            inc(34)
            valid(35,skip)
            need(*v(35),op(10,5),*n(10),ge,fail=scan)
            need(*mine(wait),*n(0),op(61,10),fail=skip)
            need(*v(35),op(10,5),*n(30),eq,fail=skip)
            need(*v(35),op(10,4),*owner,op(10,16),eq,fail=skip)
            go(scan)
            b.label(scan+'Done')
        need(*v(26),op(10,16),*v(27),op(10,16),eq,fail=skip)
        local(32,*n(0))
        if skip=='loop':
            need(*v(13),*n(1),eq,fail=tag('authority'))
            need(*wants(settings.SAND),fail=tag('authority'))
            local(28,*v(16),volume,*call(34,1))
            valid(28,skip)
            need(*ratio(28),b.number(FULL),op(62,9),fail=tag('authority'))
            local(32,*n(1))
            need(*v(28),op(10,65),op(2),op(60,8),fail=tag('request'))
            need(*v(28),op(10,65),op(10,9),fail=tag('request'))
        b.label(tag('authority'))
        for j in range(2):
            need(*v(30+j),*n(1),eq,fail=tag('request'))
            need(*v(24+j),*call(23),op(33),fail=tag('request'))
            # An idle master has owner -1. Only a pending request needs IsMy().
            need(*mine(wait),*n(0),op(61,10),fail=tag('free'+str(j)))
            need(*v(26+j),*call(21),fail=tag('request'))
            b.label(tag('free'+str(j)))
        # A busy stock scan can service an outstanding claim, but must
        # never start work against a partially refreshed surface.
        need(*v(45),op(33),fail=tag('busy'))
        go(tag('qualified'))
        b.label(tag('busy'))
        need(*mine(wait),*n(CLAIM_TICKS),lt,fail='claimBackoff')
        b.label(tag('request'))
        need(*mine(wait),*n(0),op(61,10),fail=tag('new'))
        need(*mine(wait),*n(CLAIM_TICKS),lt,fail='claimTimeout')
        put(wait,*mine(wait),*n(1),op(39))
        go('claimWait')
        b.label(tag('new'))
        # On the first tick of backoff give every local spare priority
        # before starting another potentially slow transfer.
        need(*mine(wait),*n(1-CLAIM_TICKS),op(60,8),fail=skip)
        if skip=='loop':
            need(*v(32),*n(1),eq,fail=tag('add'))
            mark('Refill skipped',True,True)
            b.label(tag('add'))
        put(vehicle,*v(24))
        put(physics,*v(25))
        put(wait,*n(1))
        for j in range(2):b.emit(*v(26+j),*n(30),*call(28,1),op(1))
        go('claimWait')
        b.label(tag('qualified'))

    def prepare(skip):
        need(*v(17),*call(60),fail=skip+'Failed')
        go(skip+'Ready')
        b.label(skip+'Failed')
        if claims:need(*mine(wait),*n(0),op(61,11),fail='claimBackoff')
        if skip=='loop':local(14,*n(9))
        go(skip)
        b.label(skip+'Ready')
        if claims:
            # TryPrepareForStart can invoke stock callbacks. Fail closed if
            # authority changed since the initial candidate check.
            for j in range(2):
                need(*v(24+j),*call(18),fail=skip+'Failed')
                need(*v(24+j),*call(23),op(33),fail=skip+'Failed')
                need(*mine(wait),*n(0),op(61,10),fail=skip+'Free'+str(j))
                need(*v(26+j),*call(21),fail=skip+'Failed')
                b.label(skip+'Free'+str(j))

    def started(event):
        if claims:
            # Successful Eagle.58 installs Life synchronously on the master.
            # Stock StopRouting now owns removal of the idempotent reason.
            need(*v(6),*v(16),*call(55,1),op(2),op(60,8),fail='say7')
            need(*mine(wait),*n(0),op(61,10),fail=event)
            clear_claim()
            b.label(event)
        mark(event,role=True,bits=claims)

    def seen(role,tag):
        # Only promote absent -> busy. A later occupied duplicate must
        # never hide a free truck, a failed teleport or a sand shortage.
        need(*v(14),*n(ABSENT),*role,op(39),eq,fail=tag)
        local(14,*n(BUSY),*role,op(39))
        b.label(tag)
    def gather():
        """GATHER 1.. : one truck every APART ticks, then wait until physics and dump beds are done."""
        carrier=(cls('RoadPlanningTeleportController')>>8)-0x800000
        data=(cls('RoadWorkerAiLifeControllerZoneData')>>8)-0x800000
        teleporter,geom,rb=map(cls,('PropTruckTeleporter','Geom','PropTruckRb'))
        # 24 step, 25 index, 26 truck, 27 property, 28 zone number, 29 zone, 30 zone data
        need(*mine(GATHER),*n(0),op(61,10),fail='gathered')
        local(24,*mine(GATHER))
        put(GATHER,*v(24),*n(1),op(39))
        for role in range(1,5):
            step=f'step{role}'
            need(*v(24),*n(1+(role-1)*APART),eq,fail=step)
            # Pass zero looks for an already positioned worker anywhere
            # in the list. Only pass one may issue a teleport.
            if menu:local(14,*n(ABSENT+role))
            local(31,*n(0))
            b.label(f'scan{role}')
            local(25,*n(0))
            b.label(f'find{role}')
            need(*v(25),*v(10),*call(13),lt,fail=f'exhausted{role}')
            local(26,*v(10),*v(25),*call(4,1))
            inc(25)
            valid(26,f'find{role}')
            local(27,*v(26),worker,*call(34,1))
            valid(27,f'find{role}')
            need(*v(27),*call(58),*n(role),eq,fail=f'find{role}')
            if menu:seen(n(role),f'seen{role}')
            local(27,*v(26),following,*call(34,1))
            valid(27,f'find{role}')
            need(*v(27),*call(101),op(33),fail=f'find{role}')
            local(27,*v(26),truck,*call(34,1))
            valid(27,f'find{role}')
            need(*v(5),*call(208),*v(27),*call(36,1),*n(-1),eq,fail=f'find{role}')
            need(*v(7),*v(26),*call(68,1),op(33),fail='end')      # already there
            local(27,*v(26),following,*call(34,1))
            valid(27,f'find{role}')
            # TeleportTo asserts on a detached replicated entity. The stock
            # controller also dereferences Geom and PropTruckRb directly.
            local(27,*v(27),op(10,74))
            valid(27,f'find{role}')
            local(27,*v(27),*call(57))
            valid(27,f'find{role}')
            for prop in (geom,rb,teleporter):
                local(27,*v(26),prop,*call(34,1))
                valid(27,f'find{role}')
            local(27,*v(27),op(10,80))
            valid(27,f'clear{role}')
            need(*v(27),*call(13),*n(0),eq,fail=f'find{role}')
            b.label(f'clear{role}')
            if menu:local(14,*n(10))
            need(*v(31),*n(1),eq,fail=f'find{role}')
            local(28,*n(0))
            b.label(f'zone{role}')
            need(*v(28),*v(7),op(10,34),*call(13),lt,fail=f'find{role}')
            local(29,*v(7),op(10,34),*v(28),*call(4,1))
            inc(28)
            valid(29,f'zone{role}')
            local(30,op(70,data))
            for slot,source in ((4,call(76)),(5,call(71)),(6,call(72)),(7,call(73)),(8,call(82))):
                b.emit(*v(29),*source,*v(30),op(73,slot),op(1))
            # A refused sand teleport schedules DelayEnableSand (4s).
            # Never share that scheduler with a successful EndTeleport (5s).
            put(CARRIERS+role-1,op(70,carrier))
            b.emit(*mine(CARRIERS+role-1),*call(20),op(1))
            need(*mine(CARRIERS+role-1),*v(26),*v(30),*call(22,2),op(33),fail='end')
            b.emit(*mine(CARRIERS+role-1),*call(21),op(1))
            put(CARRIERS+role-1,op(2))
            go(f'zone{role}')
            b.label(f'exhausted{role}')
            need(*v(31),*n(0),eq,fail=f'lost{role}')
            local(31,*n(1))
            go(f'scan{role}')
            b.label(f'lost{role}')
            if menu:
                need(*v(14),*n(10),eq,fail='announceReason')
            go('teleportFailed')
            b.label(step)
        need(*v(24),*n(SETTLED),ge)
        if menu:local(32,*n(0))
        for i in range(4):
            need(*mine(CARRIERS+i),op(2),op(60,8),fail=f'freed{i}')
            b.emit(*mine(CARRIERS+i),*call(21),op(1))
            put(CARRIERS+i,op(2))
            if menu:
                # A successful controller request is asynchronous. Confirm
                # that its role actually arrived once physics has settled.
                local(25,*n(0))
                b.label(f'landing{i}')
                need(*v(25),*v(10),*call(13),lt,fail=f'missed{i}')
                local(26,*v(10),*v(25),*call(4,1))
                inc(25)
                valid(26,f'landing{i}')
                local(27,*v(26),worker,*call(34,1))
                valid(27,f'landing{i}')
                need(*v(27),*call(58),*n(i+1),eq,fail=f'landing{i}')
                need(*v(7),*v(26),*call(68,1),fail=f'landing{i}')
                go(f'freed{i}')
                b.label(f'missed{i}')
                local(32,*n(1))
            b.label(f'freed{i}')
        put(GATHER,*n(0))
        if menu:need(*v(32),*n(0),eq,fail='teleportFailed')
        notify(11)
        go('end')
        b.label('teleportFailed')
        notify(10)
        go('end')
        b.label('gathered')
    if menu:
        # Cheap, and always right after a change of map.
        local(5,glob,session,*call(13,1))
        valid(5)
        put(settings.BASE,*n(0))
        if catalog.network:
            # Positive BASE also gates mod input and manual-start hooks.
            need(*v(5),*call(233),fail='stop')
            need(*v(5),*call(234),op(33),fail='stop')
        local(4,*v(5),*call(204))
        def found(k,m):put(settings.BASE,*n(m.base+1))
        settings.recognise(catalog,text,b.emit,b.jump,b.label,v(4),found,'end','map')
        need(*mine(ON),*n(1),eq,fail='manualOnly')
        go('checkQueue')
        b.label('manualOnly')
        need(*mine(GATHER),*n(0),op(61,10))
        b.label('checkQueue')
    else:need(*mine(ON),*n(1),eq)
    if catalog:
        count=[op(6),op(10,28),*call(13)]
        need(*count,*first(1),ge,fail='stop')
        need(*count,*first(roads.LIMIT),op(61,11),fail='stop')
    else:need(op(6),op(10,28),*call(13),*n(3),eq,fail='stop')
    local(5,glob,session,*call(13,1))
    valid(5)
    need(*v(5),*call(233),fail='stop')
    need(*v(5),*call(234),op(33),fail='stop')
    if not menu:need(*v(5),*call(204),level,eq,fail='stop')
    if not catalog or not catalog.network:need(*v(5),*call(208),*call(42),op(33),fail='stop')
    local(6,*v(5),*call(193))
    valid(6)
    if catalog:
        first_open(b,catalog,[op(6)],first(),(48,49,50,51,7,8),'emptyQueue','end')
        need(*v(7),*call(67),op(33))
        need(*v(8),*call(41))
        if menu:
            # When the crew is off, run only the requested gathering pass.
            # Do not arm the crew or modify its progress/monitoring state.
            need(*mine(ON),*n(1),eq,fail='gatherOnly')
        need(*mine(roads.HEAD),*v(49),*n(1),op(39),op(60,8),fail='sameHead')
        if claims:need(*mine(wait),*n(0),op(61,11))
        need(*mine(roads.HEAD),*n(0),op(60,8),fail='firstHead')
        if menu:local(24,*mine(GATHER))
        b.emit(*arm([op(6)],int(test)))
        if menu:
            # Preserve a request posted between head changes, including
            # controllers already in flight, without starting a second pass.
            need(*v(24),*n(0),eq,fail='keepGather')
            need(*wants(settings.CARRY),fail='noCarry')
            put(GATHER,*n(1))
            go('noCarry')
            b.label('keepGather')
            put(GATHER,*v(24))
            b.label('noCarry')
        put(ACTOR,op(2))
        put(WATCH,*n(0))
        b.label('firstHead')
        put(roads.HEAD,*v(49),*n(1),op(39))
        go('sameHead')
        b.label('emptyQueue')
        put(roads.HEAD,*n(0))
        go('say6')
        b.label('sameHead')
    else:
        local(7,op(6),op(10,28),*n(2),*call(4,1))
        valid(7)
        local(8,glob,system,*call(13,1))
        valid(8)
        local(8,*v(8),*call(10),*call(15),op(2),key,*call(7,2))
        valid(8)
        need(*v(8),*call(57),*v(7),eq)
        need(*v(8),*call(32),op(33),fail='say6')
        need(*v(8),*call(41))
        need(*v(7),*call(67),op(33))
        need(*v(7),*call(71),op(33))
    local(10,op(6),op(10,27))
    ratio=lambda load:[*v(load),*call(74),*v(load),*call(73),op(50)]
    def working(i,car,fail,elsewhere=None):
        """Local i becomes the route of a truck at work on this road, else jump."""
        local(i,*car,following,*call(34,1))
        valid(i,fail)
        need(*v(i),*call(101),fail=fail)
        need(*v(i),*call(122),*(v(49) if catalog else n(2)),eq,fail=elsewhere or fail)
    def topup():
        if menu:
            # This block runs before the pause gate. Never trust a cached
            # BASE from a different map or write a guest's volume.
            need(*wants(settings.SAND),fail='topped')
            local(5,glob,session,*call(13,1))
            valid(5,'topped')
            need(*v(5),*call(233),fail='topped')
            need(*v(5),*call(234),op(33),fail='topped')
            local(37,*v(5),*call(208))
            valid(37,'topped')
            local(4,*v(5),*call(204))
            settings.recognise(catalog,text,b.emit,b.jump,b.label,v(4),
                               lambda i,m:local(35,*n(m.base)),'topped','sandMap')
            local(10,*mine(27))
            valid(10,'topped')
        # Every sand truck at work here, not only the one being followed: the dozer takes that
        # place half a minute in, and up to C29 the sand truck then ran dry after one load.
        local(31,*n(0))
        b.label('top')
        need(*v(31),*v(10),*call(13),lt,fail='topped')
        local(32,*v(10),*v(31),*call(4,1))
        inc(31)
        valid(32,'top')
        local(33,*v(32),worker,*call(34,1))
        valid(33,'top')
        need(*v(33),*call(58),*n(1),eq,fail='top')
        if menu:
            local(34,*v(32),following,*call(34,1))
            valid(34,'top')
            need(*v(34),*call(101),fail='top')
            local(36,*v(34),*call(122))
            need(*v(36),*v(35),ge,fail='top')
            need(*v(36),*v(35),*n(roads.LIMIT),op(39),lt,fail='top')
            local(33,*v(32),truck,*call(34,1))
            valid(33,'top')
            need(*v(37),*v(33),*call(36,1),*n(-1),eq,fail='top')
        else:working(34,v(32),'top')
        local(33,*v(32),volume,*call(34,1))
        valid(33,'top')
        if menu:
            need(*v(33),op(10,65),op(2),op(60,8),fail='top')
            need(*v(33),op(10,65),op(10,9),fail='top')
        need(*ratio(33),b.number(LOW),op(62,9),fail='top')
        # The job sets the load itself every frame. A plain number survives until it looks (sand_c36).
        b.emit(*v(33),op(4,1),*v(33),*call(73),*call(75,2),op(1))
        go('top')
        b.label('topped')
    if aided and not menu:topup()
    # 9 route of the last started truck, 11 its role
    local(11,*n(0))
    need(*mine(ACTOR),op(2),op(60,8),fail='roleKnown')
    need(*v(10),*mine(ACTOR),*call(18,1),fail='roleKnown')
    local(14,*mine(ACTOR),worker,*call(34,1))
    valid(14,'roleKnown')
    local(11,*v(14),*call(58))
    working(9,mine(ACTOR),'roleKnown','otherRoad' if catalog else None)
    need(*mine(RUN),*n(0),eq,fail='running')
    # First sight of it at work: where did it leave from, and is there sand for the whole way?
    put(WATCH,*n(0))
    put(ANCHOR,*mine(ACTOR),place,*call(33,1),*call(79))
    put(RUN,*n(1))
    put(TICKS,*n(0))
    put(NOTE,*n(0))
    put(ORIGIN,*n(-1))
    local(36,*n(0))
    b.label('fromZone')
    need(*v(36),*v(7),op(10,34),*call(13),lt,fail='fromKnown')
    need(*v(7),op(10,34),*v(36),*call(4,1),*mine(ACTOR),*call(70,1),fail='fromNext')
    put(ORIGIN,*v(36))
    go('fromKnown')
    b.label('fromNext')
    inc(36)
    go('fromZone')
    b.label('fromKnown')
    need(*mine(FLOW),*n(0),eq)              # already part of a column
    if aided:
        if menu:need(*wants(settings.SAND),fail='countEmpty')
        need(*v(11),*n(1),eq,fail='countEmpty')
        put(FLOW,*n(1))
        go('end')
        b.label('countEmpty')
    local(37,b.number(0.))
    local(38,*v(7),*call(54))
    local(39,*n(0))
    b.label('emptySection')
    need(*v(39),*v(38),*call(13),lt,fail='emptyKnown')
    local(40,*v(38),*v(39),*call(4,1),*call(33))
    inc(39)
    local(41,*n(0))
    b.label('emptyCell')
    need(*v(41),*v(40),*call(13),lt,fail='emptySection')
    local(42,*v(40),*v(41),*call(4,1),op(10,5))
    inc(41)
    need(*v(42),*n(0),lt,fail='emptyCell')
    local(37,*v(37),b.number(1.),op(40))
    go('emptyCell')
    b.label('emptyKnown')
    local(43,b.number(0.))
    need(*v(11),*n(1),eq,fail='enough')
    local(18,*mine(ACTOR),volume,*call(34,1))
    valid(18)
    local(43,*ratio(18),b.number(CELLS),op(47))
    b.label('enough')
    need(*v(37),*v(43),op(62,11))
    put(FLOW,*n(1))
    go('end')
    b.label('running')
    # A traffic queue may clear itself. Never cancel a native assignment on timeout.
    local(47,*mine(ACTOR),place,*call(33,1),*call(79))
    need(*v(47),*mine(ANCHOR),*call(15,1),*call(29),b.number(2.),op(62,9),fail='moving')
    need(*mine(WATCH),*n(STATIONARY),lt,fail='watched')
    put(WATCH,*mine(WATCH),*n(1),op(39))
    need(*mine(WATCH),*n(STATIONARY),eq,fail='watched')
    notify(12)
    go('watched')
    b.label('moving')
    put(ANCHOR,*v(47))
    need(*mine(WATCH),*n(STATIONARY),eq,fail='watchReset')
    notify(13)
    b.label('watchReset')
    put(WATCH,*n(0))
    b.label('watched')
    need(*mine(TICKS),*n(40),lt,fail='counted')
    put(TICKS,*mine(TICKS),*n(1),op(39))
    b.label('counted')
    need(*mine(WATCH),*n(STATIONARY),lt)
    # The next truck follows.
    need(*mine(FLOW),*n(1),eq)
    need(*mine(ORIGIN),*n(0),ge)
    need(*v(11),*n(4),lt)
    need(*mine(TICKS),*n(HEADWAY),ge)
    need(*v(6),*call(41),op(2),eq)          # the player is choosing a truck
    local(13,*v(11),*n(1),op(39))
    # IsOnRoute includes the approach. Resolve only the active typed work
    # behaviour, once per tick, never once per candidate.
    need(*v(13),*n(2),ge)
    local(36,*v(9),op(10,85))
    need(*v(36),*n(1),ge)
    need(*v(36),*v(9),*call(113),eq)  # replicated and local indices agree
    local(37,*v(9),op(10,79))
    valid(37)
    need(*v(36),*v(37),*call(13),lt)
    local(37,*v(37),*v(36),*call(4,1))
    valid(37)
    move=(cls('MoveByPointsWithTasksRouteBehaviour')>>8)-0x800000
    local(37,*v(37),op(68,move))
    valid(37)
    need(*v(37),op(10,12),*v(9),eq)
    need(*v(37),op(10,11),*mine(ACTOR),eq)
    for slot,query in ((55,29),(95,14)):
        local(36,*v(37),op(10,slot))
        valid(36)
        need(*v(36),*call(query),op(33))
    local(38,*v(7),*call(54))
    valid(38)
    need(*v(9),*call(123),*n(0),ge)
    need(*v(9),*call(123),*v(38),*call(13),lt)
    local(44,*v(38),*v(9),*call(123),*call(4,1))
    valid(44)
    need(*v(13),*n(2),op(60,8),fail='surfaceReady')
    # DbgInit keeps sections and cells in point order. Zone 1 departs
    # from the back, so reverse both indices, including across joints.
    need(*mine(ORIGIN),*n(2),lt)
    def directed(seq,index,name):
        local(42,*v(index))
        need(*mine(ORIGIN),*n(1),eq,fail=name)
        local(42,*v(seq),*call(13),*n(1),op(43),*v(index),op(43))
        b.label(name)
    local(39,*n(0))
    local(43,*n(0))
    b.label('followSection')
    need(*v(39),*v(38),*call(13),lt,fail='shortPrefix')
    directed(38,39,'sectionIndex')
    local(40,*v(38),*v(42),*call(4,1))
    valid(40)
    local(40,*v(40),*call(33))
    valid(40)
    inc(39)
    local(41,*n(0))
    b.label('followCell')
    need(*v(41),*v(40),*call(13),lt,fail='followSection')
    directed(40,41,'cellIndex')
    local(42,*v(40),*v(42),*call(4,1))
    valid(42)
    inc(41)
    need(*v(13),*n(3),eq,fail='checkAsphalt')
    # A third cell means node 2 is reachable. The third cell itself
    # need not be covered yet; the dozer can keep working in parallel.
    need(*v(43),*n(2),lt,fail='checkProgress')
    need(*v(42),op(10,5),*n(0),ge)
    inc(43)
    go('followCell')
    b.label('shortPrefix')
    need(*v(43),*n(0),op(61,10))
    # Stock finishes before advancing to the last node. On a two-cell
    # route use node 1; a single cell has no safe overlap before Finish.
    local(43,*n(1))
    b.label('checkProgress')
    need(*v(37),op(10,19),*v(43),ge)
    go('surfaceReady')
    b.label('checkAsphalt')
    need(*v(42),op(10,5),*n(1),ge,fail='followCell')
    b.label('surfaceReady')
    local(15,*n(0))
    b.label('next')
    need(*v(15),*v(10),*call(13),lt)
    local(16,*v(10),*v(15),*call(4,1))
    inc(15)
    valid(16,'next')
    local(17,*v(16),worker,*call(34,1))
    valid(17,'next')
    need(*v(17),*call(58),*v(13),eq,fail='next')
    need(*v(7),op(10,34),*mine(ORIGIN),*call(4,1),*v(16),*call(70,1),fail='next')
    local(18,*v(16),following,*call(34,1))
    valid(18,'next')
    need(*v(18),*call(101),op(33),fail='next')
    local(18,*v(16),truck,*call(34,1))
    valid(18,'next')
    need(*v(5),*call(208),*v(18),*call(36,1),*n(-1),eq,fail='next')
    need(*mine(ACTOR),place,*call(33,1),*call(79),*v(16),place,*call(33,1),*call(79),*call(15,1),*call(29),
         b.number(GAP),op(62,12),fail='next')
    qualify('next')
    prepare('next')
    # Same section as the truck ahead, or stock would not brake behind it.
    put(ACTOR,*v(16))
    put(TICKS,*n(START))
    put(RUN,*n(0))
    b.emit(*v(6),*v(44),*v(16),*call(58,2),op(1))
    started('Next truck follows')
    go('end')
    if catalog:
        b.label('otherRoad')
        # Native work moved elsewhere. Release only the tracked vehicle.
        put(ACTOR,op(2))
        for slot in (TICKS,RUN,FLOW,WATCH):put(slot,*n(0))
        mark('Truck on another road')
        go('end')
    b.label('roleKnown')
    need(*mine(RUN),*n(1),eq,fail='stopped')
    put(RUN,*n(0))
    put(TICKS,*n(0))
    b.label('stopped')
    # A start counts only once that truck has been seen at work.
    need(*mine(TICKS),*n(0),lt,fail='others')
    put(TICKS,*mine(TICKS),*n(1),op(39))
    need(*mine(TICKS),*n(0),eq)
    go('say7')
    b.label('others')
    # Never act beside another working truck. Take it over, also one the player sent.
    local(15,*n(0))
    b.label('other')
    need(*v(15),*v(10),*call(13),lt,fail='rest')
    local(16,*v(10),*v(15),*call(4,1))
    inc(15)
    valid(16,'other')
    working(17,v(16),'other')
    put(ACTOR,*v(16))
    put(FLOW,*n(0))
    # After loading, all stock assignments already exist. Observe them without
    # inferring that another truck of the next role should be launched.
    put(RUN,*n(1))
    put(WATCH,*n(0))
    put(ANCHOR,*v(16),place,*call(33,1),*call(79))
    put(TICKS,*n(0))
    go('end')
    b.label('rest')
    need(*mine(TICKS),*n(40),lt,fail='calm')
    put(TICKS,*mine(TICKS),*n(1),op(39))
    b.label('calm')
    need(*mine(TICKS),*n(CALM),ge)
    if catalog:
        local(52,*n(0))
        workers=[*v(6),op(10,35)]
        b.label('waitingWorkers')
        need(*v(52),*workers,*call(13),lt,fail='workersIdle')
        local(53,*workers,*v(52),*call(4,1))
        inc(52)
        valid(53,'waitingWorkers')
        need(*v(53),*call(14),op(33))
        go('waitingWorkers')
        b.label('workersIdle')
    else:need(*v(6),op(10,35),*call(14))
    need(*v(6),*call(41),op(2),eq)          # the player is choosing a truck
    if menu:
        go('gatherStep')
        b.label('gatherOnly')
        local(10,op(6),op(10,27))
        need(*v(6),*call(41),op(2),eq)
        b.label('gatherStep')
    if aided:gather()
    # 12 surface state, 13 role wanted
    local(12,*v(8),*call(55))
    local(13,*n(1))
    need(*v(12),*n(0),op(61,10),fail='wanted')
    local(13,*n(4))
    need(*v(12),*n(1),eq,fail='wanted')
    # Grading leaves no mark of its own. Grade after sand, pave after grading.
    local(13,*n(3))
    need(*v(11),*n(2),lt,fail='wanted')
    local(13,*n(2))
    b.label('wanted')
    # Let the last terrain update arrive before repeating the same role.
    need(*v(13),*v(11),eq,fail='search')
    need(*mine(TICKS),*n(SETTLE),ge)
    b.label('search')
    # 14 reason, 15 index, 16 truck, 17 property, 18 sections
    if menu:local(14,*n(ABSENT),*v(13),op(39))
    else:local(14,*v(13))
    local(15,*n(0))
    b.label('loop')
    need(*v(15),*v(10),*call(13),lt,fail='wait')
    local(16,*v(10),*v(15),*call(4,1))
    inc(15)
    valid(16,'loop')
    local(17,*v(16),worker,*call(34,1))
    valid(17,'loop')
    need(*v(17),*call(58),*v(13),eq,fail='loop')
    if menu:seen(v(13),'seenWorker')
    else:need(*v(7),*v(16),*call(68,1),fail='loop')
    local(18,*v(16),following,*call(34,1))
    valid(18,'loop')
    need(*v(18),*call(101),op(33),fail='loop')
    local(18,*v(16),truck,*call(34,1))
    valid(18,'loop')
    need(*v(5),*call(208),*v(18),*call(36,1),*n(-1),eq,fail='loop')
    if menu:
        for k in (5,9):need(*v(14),*n(k),op(60,8),fail='checkZone')
        local(14,*v(13))
        b.label('checkZone')
        need(*v(7),*v(16),*call(68,1),fail='loop')
    need(*v(13),*n(1),eq,fail='sections')
    # Only the legacy build counts a nearby source as available sand.
    local(18,*v(16),volume,*call(34,1))
    valid(18,'loop')
    need(*v(18),*call(74),*v(18),*call(73),op(50),*v(17),op(10,51),op(10,4),hundred,op(50),op(62,9),fail='sections')
    if not menu:need(*v(17),op(10,55),op(4,0),*v(16),*call(8,2),op(2),eq,fail='sections')
    if not test:
        if menu:
            need(*wants(settings.SAND),fail='noAid')
            go('sections')
            b.label('noAid')
        local(14,*n(5))
        go('loop')
    b.label('sections')
    local(18,*v(7),*v(16),*call(58,1))
    need(*v(18),*call(14),op(33),fail='loop')
    qualify('loop')
    # Sum of all surface states. It has to grow, or the crew stops.
    local(19,*n(0))
    local(20,*v(7),*call(54))
    local(21,*n(0))
    b.label('sumSection')
    need(*v(21),*v(20),*call(13),lt,fail='summed')
    local(22,*v(20),*v(21),*call(4,1),*call(33))
    inc(21)
    local(23,*n(0))
    b.label('sumCell')
    need(*v(23),*v(22),*call(13),lt,fail='sumSection')
    local(19,*v(19),*v(22),*v(23),*call(4,1),op(10,5),op(39))
    inc(23)
    go('sumCell')
    b.label('summed')
    # Evaluate the previous pass before any refill or preparation. Commit
    # a new baseline only after an actual start, never while awaiting a peer.
    need(*v(19),*mine(BEST),op(61,11),fail='dispatch')
    need(*mine(TRIES),*n(STALLS-1),ge,fail='dispatch')
    put(TRIES,*n(STALLS))
    go('say8')
    b.label('dispatch')
    need(*v(13),*n(1),eq,fail='prepare')
    local(18,*v(16),volume,*call(34,1))
    valid(18,'prepare')
    need(*ratio(18),b.number(FULL),op(62,9),fail='prepare')
    if aided:
        if menu:
            need(*wants(settings.SAND),fail='fromSource')
            need(*v(18),op(10,65),op(2),op(60,8),fail='loop')
            need(*v(18),op(10,65),op(10,9),fail='loop')
        b.emit(*v(18),*call(77),op(1),*v(18),b.number(1.),*call(71,1),op(1))
        if not menu:b.mark('Test refill')
        if menu:
            go('prepare')
            b.label('fromSource')
    if not test and not menu:
        # Stock only fills a nearly empty truck. Raise its limit for this one call, so a half
        # empty one leaves full too and the source is charged by the stock rule.
        need(*v(17),op(10,55),op(4,0),*v(16),*call(8,2),op(2),op(60,8),fail='prepare')
        local(45,*v(17),op(10,51),op(10,4))
        limit=lambda *x:b.emit(*x,*v(17),op(10,51),op(73,4),op(1))
        limit(b.number(100*FULL))
        local(46,*v(17),*call(60))
        limit(*v(45))
        need(*v(46),fail='prepare')
        go('ready')
    b.label('prepare')
    prepare('loop')
    b.label('ready')
    local(18,*v(7),*v(16),*call(58,1))
    put(ACTOR,*v(16))
    put(TICKS,*n(START))
    put(RUN,*n(0))
    put(FLOW,*n(0))
    put(NOTE,*n(0))
    b.emit(*v(6),*v(18),*n(0),*call(4,1),*v(16),*call(58,2),op(1))
    started('Truck started')
    need(*v(19),*mine(BEST),op(61,10),fail='stalled')
    put(BEST,*v(19))
    put(TRIES,*n(0))
    go('end')
    b.label('stalled')
    put(TRIES,*mine(TRIES),*n(1),op(39))
    go('end')
    b.label('wait')
    need(*v(14),*n(9),op(60,8),fail='say9')
    # Say once what is missing, then keep looking.
    need(*v(14),*mine(NOTE),op(60,8))
    put(NOTE,*v(14))
    b.label('announceReason')
    reasons=list(range(1,6))
    if menu:reasons.extend(base+i for base in (ABSENT,BUSY) for i in range(1,5))
    for k in reasons:
        need(*v(14),*n(k),eq,fail=f'not{k}')
        notify(k)
        go('end')
        b.label(f'not{k}')
    go('end')
    # A rejected refill is transient. Back off and recheck stock without
    # charging the no-progress counter for a truck which never left.
    b.label('say9')
    put(TICKS,*n(0))
    need(*mine(NOTE),*n(9),op(60,8))
    put(NOTE,*n(9))
    notify(9)
    go('end')
    for k in range(6,9):
        b.label(f'say{k}')
        notify(k)
        go('stop')
    b.label('stop')
    if menu:
        # A finished queue or a lost host must not leave the UI latched.
        need(*mine(GATHER),*n(0),op(61,10),fail='crewStopped')
        put(GATHER,*n(0))
        for i in range(4):
            need(*mine(CARRIERS+i),op(2),op(60,8),fail=f'stopped{i}')
            b.emit(*mine(CARRIERS+i),*call(21),op(1))
            put(CARRIERS+i,op(2))
            b.label(f'stopped{i}')
        b.label('crewStopped')
    put(ON,*n(0))
    put(ACTOR,op(2))
    if claims:
        go('end')
        b.label('claimTimeout')
        mark('Ownership claim timeout',True,True)
        b.label('claimBackoff')
        put(wait,*n(CLAIM_TICKS+2))
    b.label('end')
    if claims:
        # All non-dispatch exits converge here, including rescue interlocks.
        # Missing controllers during migration leave a release debt. Retry
        # only outstanding removals before any further crew work.
        need(*mine(wait),*n(0),op(61,10),fail='claimWait')
        need(*mine(wait),*n(CLAIM_TICKS),op(61,11),fail='release')
        put(wait,*n(CLAIM_TICKS+1))
        b.label('release')
        for j,k in ((1,physics),(0,vehicle)):
            done='released'+str(j)
            need(*mine(k),op(2),op(60,8),fail=done)
            local(26,*mine(k),ownerType,*call(4,1))
            release_claim_reason(b,v(26),done)
            if not j:
                need(*mine(wait),*n(CLAIM_TICKS+2),eq,fail='forget')
                need(*mine(physics),op(2),eq,fail='forget')
                put(wait,*n(-CLAIM_TICKS))
                go(done)
                b.label('forget')
            put(k,op(2))
            b.label(done)
        need(*mine(physics),op(2),eq,fail='claimWait')
        need(*mine(vehicle),op(2),eq,fail='claimWait')
        put(wait,*n(0))
        b.label('claimWait')
    b.emit(op(22,1))
    if menu:
        if claims:
            # Stock PC 8 returns early while roadPlansUpdateQueue is busy.
            # Do not let that return strand reasons or suspend the timeout.
            check(b.words[8]==op(22,1),'busy queue return')
            b.words[8]=op(32,len(b.words))
            need(*mine(wait),*n(0),op(61,10),fail='claimWait')
            local(45,op(4,1))
            go('claimGate')
        b.words[62]=op(32,len(b.words))
        b.emit(op(1))
        topup()
        if claims:
            local(45,op(4,0))
            b.label('claimGate')
            need(*mine(wait),*n(CLAIM_TICKS),op(61,11))
            need(*mine(wait),*n(0),op(61,10),fail='noPending')
            need(*mine(ON),*n(1),eq)
            need(*mine(GATHER),*n(0),eq)
            b.label('noPending')
            need(*mine(wait),*n(0),lt,fail='noCooldown')
            put(wait,*mine(wait),*n(1),op(39))
            need(*mine(wait),*n(0),eq,fail='noCooldown')
            put(vehicle,op(2))
            b.label('noCooldown')
        # Local 54 is the one-tick interlock owned by takeover.manager.
        need(*v(54),op(33))
        b.emit(*mine(manager_slots(catalog.network)['state']),op(3),op(60,7))
        b.jump('end')
        b.emit(op(32,63),op(22,1))
    b.finish(fn)
    return s.encode()
