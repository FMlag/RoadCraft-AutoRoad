"""Cancel an unfinished AutoRoad, or release a finished one when a new road is started. Stock teardown order, plus the scanner stock leaves behind."""
from trial_c9 import op,call,field,constants
from trial_c8 import literal

TIMES=92                        # window field: consecutive presses on the road
REACH=8.                        # metres from the centre line
PRESSES=3
FRAME=128                       # locals: frame actors of both work zones
DONE=119                        # local: 1 while releasing a finished road

def emit(s,b,f,save,put,get,require,go,invoke,clear,crew=False):
    from trial_c13 import named
    from smart_c11 import PENDING,STATUS,ERROR
    v=lambda i:[op(6,-i)]
    n=lambda i:[op(3,i)]
    def cls(name):return b.constant(field(1,5)+field(6,named(s,name)))
    root=b.constant(constants(s,'GetPlansManager')[0])
    uid=b.constant(literal(s))
    system,container=cls('InfrastructureRequestSystem'),cls('PropRoadPlanContainer')
    valid=lambda x:x+[op(2),op(60,8)]
    same=lambda x,y:x+y+[op(60,7)]
    manager=v(2)
    plans=manager+[op(10,28)]
    def do(x):b.emit(*x,op(1))
    def tell(k):
        put(ERROR,n(k))
        go('return')
    # 100 requests, 101 request, 102 plan, 103 hit, 104 section index, 105 sections, 106 controller, 107 container
    b.label('manage')
    require([op(6,1),*n(2),op(61,9)],'cancel')              # key presses only
    require(same(invoke(plans,13),n(3)),'cancel')
    put(PENDING,[op(2)])
    save(100,[op(9,(root>>8)-0x800000),system,*call(13,1)])
    require(valid(v(100)),'cancel')
    save(100,invoke(invoke(v(100),10),15))
    save(101,v(100)+[op(2),uid,*call(7,2)])
    require(valid(v(101)),'cancel')
    save(102,invoke(plans,4,n(2)))
    require(same(invoke(v(101),57),v(102)),'cancel')
    save(DONE,n(0))
    require(invoke(v(101),32)+[op(33)],'mDone')
    require(invoke(v(102),71)+[op(33)],'mDone')
    save(103,invoke(manager+[op(10,22)],32))
    require(valid(v(103)),'mAway')
    require(invoke(v(103),8),'mAway')
    save(103,invoke(v(103),6))
    save(105,invoke(v(102),54))
    save(104,n(0))
    if crew:
        from relay_c16 import ON,arm
        go('mSection')
        b.label('mToggle')
        require(same(get(TIMES),n(-1)),'mAsk')
        put(TIMES,n(0))
        require(same(manager+[op(10,ON)],n(1)),'mResume')
        b.emit(*n(0),*manager,op(73,ON),op(1))
        tell(22)
        b.label('mResume')
        b.emit(*arm(manager))
        tell(23)
        b.label('mAsk')
        put(TIMES,n(-1))
        tell(21)
    b.label('mSection')
    require(v(104)+invoke(v(105),13)+[op(61,9)],'mToggle' if crew else 'mAway')
    require(f(REACH)+invoke(invoke(v(105),4,v(104)),44,v(103))+[op(62,12)],'mNext')
    go('mOn')
    b.label('mNext')
    save(104,v(104)+n(1)+[op(39)])
    go('mSection')
    b.label('mOn')
    # An assignment refers to the plan by index. Never pull it from under a truck.
    save(106,invoke(v(1),193))
    require(valid(v(106)),'mBusy')
    require(invoke(v(106),40)+[op(33)],'mBusy')
    # Stock's own list of active trucks misses freshly started ones, the controllers do not.
    require(same(invoke(v(106)+[op(10,35)],13),n(0)),'mBusy')
    require(same(v(DONE),n(0)),'mTear')
    if crew:
        require(same(get(TIMES),n(-1)),'mCount')
        put(TIMES,n(0))
        b.label('mCount')
    put(TIMES,get(TIMES)+n(1)+[op(39)])
    for k in range(1,PRESSES):
        require(same(get(TIMES),n(k)),f'mPress{k}')
        tell(8+k)
        b.label(f'mPress{k}')
    b.label('mTear')
    save(107,v(101)+[op(10,51),container,*call(33,1)])
    require(valid(v(107)),'mBusy')
    # The new request must not find this one, and the container must not remove the plan twice.
    do(invoke(v(100),11,[uid]))
    b.emit(op(2),*v(107),op(73,72),op(1))
    do(invoke(manager,72))
    require(same(manager+[op(10,42)],v(102)),'mShown')
    b.emit(op(2),*manager,op(73,42),op(1))
    b.label('mShown')
    # The debug road spawns a frame for each work zone. Stock never removes those.
    for k in (0,1):
        save(FRAME+k,[op(2)])
        zones=v(102)+[op(10,34)]
        require(n(k)+invoke(zones,13)+[op(61,9)],f'mFrame{k}')
        save(106,invoke(zones,4,n(k)))
        require(valid(v(106)),f'mFrame{k}')
        require(same(v(106)+[op(10,54)],[op(2)]),f'mFrame{k}')
        require(valid(v(106)+[op(10,63)]),f'mFrame{k}')
        save(FRAME+k,v(106)+[op(10,63),op(10,18)])
        b.label(f'mFrame{k}')
    scanners=manager+[op(10,29)]
    do(invoke(manager,61,v(102)))
    do(invoke(scanners,21,invoke(scanners,4,n(2))))
    do(invoke(v(107)+[op(10,18)],31))
    for k in (0,1):
        require(valid(v(FRAME+k)),f'mGone{k}')
        do(invoke(v(FRAME+k),31))
        b.label(f'mGone{k}')
    put(TIMES,n(0))
    put(STATUS,n(0))
    if crew:
        from relay_c16 import ACTOR
        b.emit(*n(0),*manager,op(73,ON),op(1),op(2),*manager,op(73,ACTOR),op(1))
    clear()
    require(same(v(DONE),n(0)),'mReleased')
    b.mark('Road cancelled')
    tell(12)
    # The paving is in the terrain and stock already counted the road. Only the planner
    # record goes, as after a reload, and this press picks the start of the next road.
    b.label('mReleased')
    b.mark('Finished road released')
    go('fresh')
    b.label('mDone')
    require(invoke(v(101),32),'mWait')
    require(invoke(v(102),71),'mWait')
    save(DONE,n(1))
    go('mOn')
    for name,k in (('mWait',7),('mAway',8),('mBusy',11)):
        b.label(name)
        put(TIMES,n(0))
        tell(k)
