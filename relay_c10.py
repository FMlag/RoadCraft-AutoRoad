"""Optional local-session relay. No timers outside the game's own manager."""
from trial_c9 import Code,Script,add_fields,check,digest,field,fields,pack,constants,op,call,export_title
from trial_c8 import literal

MANAGER='road_plans_manager'
CTRL='eagle_mode_road_planning_controller'
PINS={MANAGER:'aad8414c92c17e436afd217055bd1308f35d8a1fc393de6c4622c834a173c0b2',
      CTRL:'9c1d80d859d03718ca003fb94fd75f56848a4f3ee65b62dd8a9e92ef72027fe3'}
ACTOR,TICKS=87,88

def controller(raw):
    check(digest(raw)==PINS[CTRL],'controller build')
    s=Script(raw)
    for name,i in [('TryStartWork',43),('TryCancelRoadWork',27)]:
        c=s.original[name].copy()
        check(c[i:i+2]==([op(6),op(6,-2)] if i==43 else [op(6,-2),op(7)]),'manual action')
        # Arm only on a real manual start. A cancel always clears the queue.
        saved=c[i]
        c[i]=op(32,len(c))
        skips=[]
        if i==43:
            plans=[op(6),op(10,32),op(10,28)]
            for test in [[*plans,*call(13),op(3,3),op(60,7)],
                         [*plans,op(3,2),*call(4,1),op(6),op(10,32),op(6,-2),*call(62,1),op(60,7)]]:
                c+=test
                skips.append(len(c))
                c.append(None)
        c+=[op(6,-1) if i==43 else op(2),op(6),op(10,32),op(73,ACTOR),op(1),
            op(3,-20),op(6),op(10,32),op(73,TICKS),op(1),saved,op(32,i+1)]
        for j in skips:c[j]=op(28,len(c)-2)
        s.replace(name,c)
    return s.encode()

def manager(raw):
    check(digest(raw)==PINS[MANAGER],'manager build')
    s=Script(raw)
    export_title(s)
    types=[dict(fields(x)) for k,x in s.data if k==5]
    check(types[60][10]==field(1,14) and types[75][10]==field(1,24),'actor types')
    add_fields(s,b'RoadPlansManager',86,[(ACTOR,b'autoRoadTruck',60),(TICKS,b'autoRoadTicks',47)])
    fn='UpdateRoadPlansState'
    old=s.original[fn]
    check(not constants(s,fn) and old[-1]==op(22,1) and len(old)==64,'tick layout')
    b=Code(s)
    b.version='C10'
    b.emit(op(0,15),*old[1:-1])
    def text(data):return b.constant(field(1,4)+field(5,s.append(6,data)))
    def cls(name):return b.constant(field(1,5)+field(6,s.external(name)))
    text(b'globalStorage')
    session=cls('GameSession')
    system=cls('InfrastructureRequestSystem')
    key=b.constant(literal(s))
    worker=b.constant(constants(s,'Init')[0])
    following=cls('PropRouteFollowing')
    truck=b.constant(field(1,5)+field(6,75))
    level=text(b'rb_map_02_storm_aftermath')
    actor=[op(6),op(10,ACTOR)]
    ticks=[op(6),op(10,TICKS)]
    def local(i,*expr):b.emit(*expr,op(72,-i),op(1))
    def put(slot,*expr):b.emit(*expr,op(6),op(73,slot),op(1))
    def guard(*expr,fail='stop'):
        b.emit(*expr)
        b.jump(fail)
    def valid(i,fail='stop'):guard(op(6,-i),op(2),op(60,8),fail=fail)
    def go(name):b.jump(name,False)
    guard(*actor,op(2),op(60,8),fail='end')
    guard(op(6),op(10,28),*call(13),op(3,3),op(60,7))
    local(5,op(9,0),session,*call(13,1))
    valid(5)
    guard(op(6,-5),*call(233))
    guard(op(6,-5),*call(234),op(33))
    guard(op(6,-5),*call(204),level,op(60,7))
    guard(op(6,-5),*call(208),*call(42),op(33))
    local(6,op(6,-5),*call(193))
    valid(6)
    local(7,op(6),op(10,28),op(3,2),*call(4,1))
    valid(7)
    guard(op(6,-7),*call(67),op(33))
    guard(op(6,-7),*call(71),op(33))
    local(8,op(9,0),system,*call(13,1))
    valid(8)
    local(8,op(6,-8),*call(10),*call(15),op(2),key,*call(7,2))
    valid(8)
    guard(op(6,-8),*call(57),op(6,-7),op(60,7))
    guard(op(6,-8),*call(41))
    guard(op(6,-8),*call(32),op(33))
    local(9,op(6,-6),op(6,-7),*call(53,1))
    guard(op(6,-9),*call(13),op(3,0),op(60,7),fail='active')
    # Never infer a successful assignment until the same truck has actually been observed.
    guard(*ticks,op(3,0),op(61,9),fail='idle')
    put(TICKS,*ticks,op(3,1),op(39))
    guard(*ticks,op(3,0),op(60,8))
    go('end')
    b.label('active')
    guard(op(6,-9),*call(13),op(3,1),op(60,7))
    guard(op(6,-9),op(3,0),*call(4,1),*actor,op(60,7))
    put(TICKS,op(3,0))
    go('end')
    b.label('idle')
    put(TICKS,*ticks,op(3,1),op(39))
    guard(*ticks,op(3,6),op(61,12),fail='end')
    guard(*ticks,op(3,40),op(61,9))
    guard(op(6,-6),op(10,35),*call(14),fail='end')
    guard(op(6,-6),*call(41),op(2),op(60,7))
    local(10,op(6),op(10,27))
    guard(op(6,-10),*actor,*call(18,1))
    local(11,*actor,worker,*call(34,1))
    valid(11)
    local(11,op(6,-11),*call(58))
    # Sand and grading both need sand coverage. Never infer grading from the reward state.
    for role,needed in [(1,1),(2,1),(3,2)]:
        guard(op(6,-11),op(3,role),op(60,7),fail='role'+str(role))
        guard(op(6,-8),*call(55),op(3,needed),op(60,7),fail='settle')
        go('search')
        b.label('role'+str(role))
    go('stop')
    b.label('search')
    local(12,op(3,0))
    local(13,op(2))
    b.label('loop')
    guard(op(6,-12),op(6,-10),*call(13),op(61,9),fail='dispatch')
    local(14,op(6,-10),op(6,-12),*call(4,1))
    local(12,op(6,-12),op(3,1),op(39))
    valid(14,'loop')
    local(15,op(6,-14),worker,*call(34,1))
    valid(15,'loop')
    guard(op(6,-15),*call(58),op(6,-11),op(3,1),op(39),op(60,7),fail='loop')
    guard(op(6,-7),op(6,-14),*call(68,1),fail='loop')
    local(15,op(6,-14),following,*call(34,1))
    valid(15,'loop')
    guard(op(6,-15),*call(101),op(33),fail='loop')
    local(15,op(6,-14),truck,*call(34,1))
    valid(15,'loop')
    guard(op(6,-5),*call(208),op(6,-15),*call(36,1),op(3,-1),op(60,7),fail='loop')
    guard(op(6,-13),op(2),op(60,7),fail='ambiguous')
    local(13,op(6,-14))
    go('loop')
    b.label('dispatch')
    valid(13,'missing')
    local(15,op(6,-7),op(6,-13),*call(58,1))
    guard(op(6,-15),*call(14),op(33))
    guard(op(6,-13),worker,*call(34,1),*call(60))
    put(ACTOR,op(6,-13))
    put(TICKS,op(3,-20))
    b.emit(op(6,-6),op(6,-15),op(3,0),*call(4,1),op(6,-13),*call(58,2),op(1))
    b.mark('Handoff requested')
    go('end')
    b.label('settle')
    # Permit the final terrain update to reach the request before deciding to stop.
    guard(*ticks,op(3,12),op(61,9),fail='incomplete')
    go('end')
    for name,msg in [('incomplete','Check surface or supply more sand'),('missing','Next worker missing'),
                     ('ambiguous','Multiple workers: select manually')]:
        b.label(name)
        b.mark(msg)
        go('stop')
    b.label('stop')
    put(ACTOR,op(2))
    b.label('end')
    b.emit(op(22,1))
    b.finish(fn)
    return s.encode()
