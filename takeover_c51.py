"""C53. Only the session host runs the construction transaction.

The network mailbox has no authenticated sender import on build 27055285.
Never infer identity from a float in a RoadPlanSaveDesc.
"""
from i18n_c54 import DISPLAY_VERSION
from i18n_c54 import tr
from trial_c9 import (Script, Code, add_fields, call, check, constants, digest,
                      field, fields, intact, op, pack)
from trial_c13 import named
from sand_c36 import body, functions
import permissions_c46 as rights

ACT_TAKEOVER, ACT_HANDOVER, ACT_ABORT = (rights.RESCUE_TAKEOVER,
                                        rights.RESCUE_HANDOVER, rights.RESCUE_ABORT)
ACT_GATHER=rights.RESCUE_GATHER
IDLE, RELEASING, READY, DRIVING, RECLAIMING, RECOVERING = range(6)
LIFE='road_worker_ai_life_controller'
PROP='prop_route_following'
MOVE='move_by_points_with_tasks_route_behaviour'
UNIT='route_following_unit'
ROAD_UNIT='road_plan_unit'
PINS={
    LIFE:'55723ff820b8c3ad46d1ca1e52edea35c67a3a228f6b7a627e0d86ff780733d7',
    PROP:'02c02d7b0d891ab1d6231e67ca11f6edd836e2effc12bd68431b27a18e098b9c',
    MOVE:'c8a9bbf5adb08da845715ad2e780bf701c090239c7df30fe3221f3d8d9080484',
    UNIT:'de5a3936f2798ad3a36f010013e27aa4ec1804c271b2aedbdf86d64efcd4665a',
    ROAD_UNIT:'d7ddd420c4e87ce77d19b9c237534601fe0c21beefd5b0b0a3d956b675281bd2',
}
SKIP, DATA = 44,45

def manager_slots(network):
    from map_panel_c42 import COLOR
    first=rights.pending_slot()+3 if network else COLOR+1
    keys='state meta result truck timer node ctx save start net plan restore driver vehicle physics age'
    return {key:first+i for i,key in enumerate(keys.split())}

def claim_slots():
    first=max(manager_slots(True).values())+1
    return first,first+1,first+2

def road_of_meta(expr):
    # No upper flags in this wire revision. Timer carries the stability bit.
    return list(expr)

def sender_imports(raw):
    s=Script(raw)
    return [dict(fields(x))[3] for k,x in fields(dict(s.data)[4])
            if k==2 and s.names[dict(fields(x))[1]]==b'GetSenderPeerId']

def verify(raw,out):
    intact(raw,out)
    base,s=Script(raw),Script(out)
    # intact guarantees the same record order, even for overloaded functions.
    def pairs(tag):
        return zip((x for k,x in base.data if k==tag),(x for k,x in s.data if k==tag))
    for before,after in pairs(8):
        desc=dict(fields(before))
        if desc.get(15)==1:
            check(before==after,
                  f'{DISPLAY_VERSION} native members changed: {base.names[desc[1]]!r}')
    for before,x in pairs(9):
        changed=before!=x
        entries,c=body(x)
        if not c:continue
        limit=sum(k==4 for k,_ in entries)
        local=(c[0]>>8)-8388608 if c[0]&255==0 else 0
        for w in c:
            k,i=w&255,(w>>8)-8388608
            if changed and 28<=k<=32:check(0<=i<len(c),f'{DISPLAY_VERSION} jump')
            if k in (5,9,66,68,69,70):check(0<=i<limit,f'{DISPLAY_VERSION} constant')
            if k in (6,72):check(i>=-local,f'{DISPLAY_VERSION} local')
    return out

def n(i):return [op(3,i)]
def v(i):return [op(6,-i)]
def a(obj,*keys):return obj+[op(10,k) for k in keys]
def msg(obj,k,*args):return obj+sum(reversed(args),[])+call(k,len(args))
def at(arr,index):return msg(arr,4,index)
def size(arr):return msg(arr,13)
def eq(x,y):return x+y+[op(60,7)]
def lt(x,y):return x+y+[op(61,9)]
def plus(x,y):return x+y+[op(39)]
def sub(x,y):return x+y+[op(43)]
def valid(x):return x+[op(2),op(60,8)]
def put(obj,k,x):return x+obj+[op(73,k),op(1)]
def save(i,x):return x+[op(72,-i),op(1)]
def invoke(*args):return msg(*args)+[op(1)]
def typ(b,name):return [b.constant(field(1,5)+field(6,named(b.s,name)))]
def string(b,name):return [b.constant(field(1,4)+field(5,b.s.append(6,name.encode())))]
me=v(0)
null=[op(2)]

class Patch(Code):
    def __init__(self,s,fn,length=None):
        super().__init__(s,len(constants(s,fn)))
        self.version=DISPLAY_VERSION
        self.fn=fn
        self.words=s.original[fn].copy()
        if length:check(len(self.words)==length,fn+' layout')
    def hook(self,i):
        old=self.words[i]
        self.words[i]=op(32,len(self.words))
        return old
    def need(self,x,label):
        self.emit(*x)
        self.jump(label)
    def go(self,label):self.jump(label,False)
    def done(self):self.finish(self.fn)

def release_claim_reason(b,owner,missing):
    # A controller can outlive its network state during migration. The
    # master removal dereferences the table, the slave only sends an RPC.
    remove=missing+'Send'
    for condition in (valid(owner),lt(n(-1),a(owner,16))):
        b.emit(*condition)
        b.jump(missing)
    b.emit(*msg(owner,21))
    b.jump(remove)
    table=msg(a(owner,14,4),7)
    for obj in (a(owner,14),a(owner,14,4),table,a(table,4)):
        b.emit(*valid(obj))
        b.jump(missing)
    b.label(remove)
    b.emit(*invoke(owner,29,n(30)))

def adopt_claim(b,pc,entity,slots):
    # A stock manual start or reconnect may beat our next 500 ms tick.
    # After Life adds both reasons they are its responsibility, even if a
    # crew request is still waiting for the same truck.
    if slots!=manager_slots(True):return
    vehicle,physics,wait=claim_slots()
    m=a(me,31)
    check(b.words[pc-2:pc]==[op(14,28),op(1)],'Life ownership ABI')
    old=b.hook(pc)
    b.need(valid(m),'unrelated')
    b.need(lt(n(0),a(m,wait)),'unrelated')
    b.need(valid(entity),'unrelated')
    # Cleanup can already have released either half during migration.
    b.need(eq(entity,a(m,vehicle)),'physicsClaim')
    b.emit(*put(m,vehicle,null))
    b.label('physicsClaim')
    unit=msg(entity,4,typ(b,'TruckPhysUnitController'))
    b.need(valid(a(m,physics)),'claimDone')
    b.need(valid(unit),'claimDone')
    b.need(eq(msg(unit,14),a(m,physics)),'claimDone')
    b.emit(*put(m,physics,null))
    b.label('claimDone')
    b.need(eq(a(m,vehicle),null),'unrelated')
    b.need(eq(a(m,physics),null),'unrelated')
    b.emit(*put(m,wait,n(0)))
    b.label('unrelated')
    b.emit(old,op(32,pc+1))

def life(s,slots):
    add_fields(s,b'RoadWorkerAiLifeController',43,[
        (SKIP,b'rescueOnce',named(s,'int')),
        (DATA,b'rescueData',dict(fields(constants(s,'StartRouting')[0]))[6])])
    b=Patch(s,'Init',67)
    old=b.hook(1)
    b.emit(*put(me,SKIP,n(0)),*put(me,DATA,null),old,op(32,2))
    b.done()
    # Eagle builds two dictionaries on disconnect. Keep the one actually
    # passed to Prop.TryToContinueRoute, after all stock bindings succeeded.
    b=Patch(s,'TryToContinueRoute',155)
    check(b.words[41:43]==[op(6,3),op(6,2)] and b.words[154]==op(22,4),'continue ABI')
    old=b.hook(154)
    b.emit(*put(v(1),7,[op(6,3)]),*put(me,DATA,v(1)),old)
    adopt_claim(b,96,v(4),slots)
    b.done()
    b=Patch(s,'StopRouting',256)
    # Enter the native non-fake sand cleanup after notifications. The native
    # shouldWaitForTeleport local is still false, both reasons are removed.
    old=b.hook(88)
    b.need(eq(a(me,SKIP),n(1)),'stock')
    b.emit(*put(me,SKIP,n(0)),op(32,131))
    b.label('stock')
    b.emit(old,op(32,89))
    b.done()
    b=Patch(s,'StartRouting',206)
    p=v(4)
    old=b.hook(88)
    b.emit(*put(me,DATA,v(1)))
    m=a(me,31)
    b.need(valid(m),'stock')
    b.need(valid(p),'stock')
    b.need(eq(a(m,slots['ctx']),p),'stock')
    b.need(lt(n(0),a(m,slots['restore'])),'stock')
    b.emit(*invoke(p,98,n(1),a(m,slots['save']),a(v(1),8),a(v(1),7),a(p,81),[op(4)]),
           op(32,97))
    b.label('stock')
    b.emit(old,op(32,89))
    adopt_claim(b,146,v(5),slots)
    b.done()

def controller(raw,network):
    s=Script(raw)
    b=Patch(s,'AssignWorkToRoadUnitOnly',153)
    slots=manager_slots(network)
    m=a(me,32)
    p=a(m,slots['ctx'])
    old=b.hook(51)
    b.need(valid(m),'stock')
    b.need(eq(a(m,slots['state']),n(RECOVERING)),'stock')
    b.need(eq(a(m,slots['truck']),[op(6,1)]),'stock')
    b.need(valid(p),'stock')
    b.need(lt(n(0),a(m,slots['restore'])),'stock')
    # Preserve the native life constructor, subscriptions and registration.
    b.emit(*save(3,a(m,slots['start'])),op(32,134))
    b.label('stock')
    b.emit(old,op(32,52))
    b.done()
    return verify(raw,s.encode())

def restore_guard(b,slots,p,fallback):
    # Reuse one fresh local for session then manager. Both Prop hooks
    # resolve it independently, including after native callbacks.
    local=(b.s.original[b.fn][0]>>8)-8388608+1
    check(b.words[0] in (op(0,local-1),op(0,local)),'restore locals')
    b.words[0]=op(0,local)
    m=v(local)
    root=string(b,'globalStorage')[0]
    b.emit(*save(local,msg([op(9,(root>>8)-8388608)],13,typ(b,'GameSession'))))
    b.need(valid(m),fallback)
    b.emit(*save(local,msg(m,246)))
    b.need(valid(m),fallback)
    b.need(valid(p),fallback)
    b.need(eq(a(m,slots['ctx']),p),fallback)
    restore=a(m,slots['restore'])
    b.need(lt(n(0),restore),fallback)
    return restore

def prop(s,slots):
    b=Patch(s,'Restore',290)
    old=b.hook(144)
    restore=restore_guard(b,slots,me,'stock')
    b.emit(*put(v(1),6,sub(restore,n(1))),
           *put(me,84,msg(a(me,72),69)))
    b.label('stock')
    b.emit(old,op(32,145))
    # PrepareTruckForRouting hard-resets phantom and unregisters the actor.
    # Reassert the restored job after that reset, before returning to life.
    old=b.hook(283)
    restore_guard(b,slots,me,'finish')
    b.emit(*invoke(v(2),100,[op(4,1)]),
           *invoke(msg(me,144),20,a(me,18)))
    b.label('finish')
    b.emit(old,op(32,284))
    b.done()

def move(s,slots):
    # TryToContinueRoute uses Start, including after a disconnect. Supply
    # the real start node before SandDropTask.OnStart reads the load.
    b=Patch(s,'Start',110)
    old=b.hook(61)
    b.need(eq(v(5),n(1)),'start')
    b.need(lt(n(0),a(v(1),5)),'start')
    b.need(lt(plus(a(v(1),5),n(1)),size(a(v(1),4))),'start')
    b.emit(*put(v(6),50,a(v(1),5)))
    b.label('start')
    b.emit(old,op(32,62))
    b.done()
    b=Patch(s,'Restore',174)
    task=at(a(v(1),7),v(4))
    starts,stops=a(task,4),a(task,5)
    k=a(me,19)
    old=b.hook(40)
    b.label('clip')
    b.need(lt(n(0),size(starts)),'next')
    b.need(eq(size(starts),size(stops)),'next')
    b.need(lt(k,at(stops,n(0))),'remove')
    # The original loop now clamps only the first surviving interval.
    b.emit(old,op(32,41))
    b.label('remove')
    for arr in (starts,stops):b.emit(*invoke(arr,20,n(0),n(1)))
    b.go('clip')
    b.label('next')
    b.emit(op(32,150))
    old=b.hook(138)
    b.need(eq(v(5),n(4)),'start')
    b.emit(*invoke(v(7),9))  # roller disables manual statistics
    b.label('start')
    b.need(eq(v(5),n(1)),'all')
    b.emit(*put(v(7),50,k))
    b.label('all')
    b.emit(old,op(32,139))
    old=b.hook(173)
    restore_guard(b,slots,a(me,12),'normal')
    b.emit(*invoke(me,100,[op(4,1)]))
    b.label('normal')
    b.emit(old)
    b.done()

def unit(s,slots):
    # Native StartRoute obtains the winch lock, dispatches to Eagle, then
    # explicitly Set + MarkAsChanged on roadWorkPlanData. Publish k too.
    b=Patch(s,'StartRoute',77)
    old=b.hook(76)
    restore_guard(b,slots,a(me,14),'exit')
    b.need(valid(msg(a(me,13,8),7)),'exit')
    b.emit(*invoke(a(me,13,8),5))
    b.label('exit')
    b.emit(old)
    b.done()
    b=Patch(s,'HandleRoadWorkPlanDataChanged',31)
    old=b.hook(25)
    b.need(valid(a(me,14)),'refresh')
    b.need(msg(a(me,13,4),7),'refresh')
    b.need(valid(msg(a(me,13,8),7)),'refresh')
    behaviours=msg(a(me,13,8),7)
    b.need(valid(a(behaviours,5)),'refresh')
    b.need(lt(n(-1),a(behaviours,4)),'refresh')
    b.need(lt(a(behaviours,4),size(a(behaviours,5))),'refresh')
    b.need(eq(msg(a(me,14),114),n(3)),'refresh')
    b.emit(*invoke(a(v(1),28),20,a(me,14,18)))
    b.label('refresh')
    b.emit(old,op(32,26))
    b.done()

def modules(src,network):
    out={}
    for name,pin in PINS.items():
        raw=src[name]
        check(digest(raw)==pin,name+' build')
        # C13 protects SetSaveDesc on this same controller. Compose both
        # edits against one pinned input before handing it to the pack writer.
        from trial_c13 import guard_assignment
        s=Script(guard_assignment(raw) if name==LIFE else raw)
        if name==ROAD_UNIT:
            check(sorted(len(body(s.data[i][1])[1]) for i in functions(s,'NetApplySaveDesc'))==[0,12],'RPC layout')
            check(not sender_imports(raw) and not sender_imports(src[rights.ROAD]),'sender ABI changed')
        else:{LIFE:life,PROP:prop,MOVE:move,UNIT:unit}[name](s,manager_slots(network))
        out[name]=verify(raw,s.encode())
    return out

def window(raw,network):
    """Only post commands here. Never wait for ownership inside GetRoadPlan."""
    from map_panel_c42 import SELECTED
    from catalog_c20 import LIMIT, CURRENT
    from relay_c16 import GATHER, CARRIERS, ON, arm
    from settings_c32 import CREW, recognise
    s=Script(raw)
    b=Patch(s,'GetRoadPlan')
    old=b.hook(1)
    mode=[op(6,1)]
    b.need(lt(n(14),mode),'normal')
    b.need(lt(mode,n(ACT_GATHER+1)),'normal')
    root=b.constant(constants(s,'GetPlansManager')[0])
    b.emit(*save(1,msg([op(9,(root>>8)-8388608)],13,typ(b,'GameSession'))))
    b.need(valid(v(1)),'exit')
    b.emit(*save(2,msg(v(1),246)))
    b.need(valid(v(2)),'exit')
    slots=manager_slots(network)
    def get(key):return a(v(2),slots[key])
    def set_(key,x):b.emit(*put(v(2),slots[key],x))
    selected=a(v(2),SELECTED)
    b.need(msg(v(1),234)+[op(33)],'exit')
    # Manual gathering belongs to the whole queue, not SELECTED. The tick
    # revalidates the infrastructure request before moving any vehicle.
    b.need(eq(mode,n(ACT_GATHER)),'rescueCommand')
    b.need(msg(v(1),233),'exit')
    b.need(eq(get('state'),n(IDLE)),'exit')
    b.need(eq(a(v(2),GATHER),n(0)),'exit')
    b.emit(*save(3,msg(v(1),204)))
    recognise(CURRENT.get(),lambda x:string(b,x.decode())[0],b.emit,b.jump,b.label,v(3),
              lambda i,m:b.emit(*save(4,n(m.base))),'exit','gatherMap')
    plans=a(v(2),28)
    b.need(valid(plans),'exit')
    b.emit(*save(5,size(plans)))
    b.need(lt(v(5),plus(v(4),n(LIMIT+1))),'exit')
    b.label('gatherScan')
    b.need(lt(v(4),v(5)),'exit')
    b.emit(*save(6,at(plans,v(4))),*save(4,plus(v(4),n(1))))
    b.need(valid(v(6)),'exit')
    b.need(msg(v(6),71)+[op(33)],'gatherScan')
    for i in range(4):
        slot=CARRIERS+i
        b.need(valid(a(v(2),slot)),f'emptyCarrier{i}')
        b.emit(*invoke(a(v(2),slot),21),*put(v(2),slot,null))
        b.label(f'emptyCarrier{i}')
    b.emit(*put(v(2),GATHER,n(1)))
    b.need(eq(a(v(2),ON),n(0)),'gatherPosted')
    b.need(lt(n(1),a(v(2),CREW)),'gatherPosted')
    # Restart with a fresh progress baseline, just like enabling the crew.
    b.emit(*arm(v(2),1))
    b.label('gatherPosted')
    b.mark('Trucks re-gather requested')
    b.go('exit')
    b.label('rescueCommand')
    b.need(msg(v(1),233),'guest')
    b.need(lt(n(-1),selected),'cmd401')
    b.need(lt(selected,n(LIMIT)),'cmd402')
    b.need(eq(mode,n(ACT_TAKEOVER)),'existing')
    b.need(eq(get('state'),n(IDLE)),'cmd403')
    set_('meta',selected)
    set_('state',n(RELEASING))
    set_('timer',n(0))
    set_('result',n(0))
    b.go('exit')
    b.label('existing')
    b.need(eq(selected,get('meta')),'cmd404')
    b.need(lt(n(0),get('state')),'cmd405')
    b.need(eq(mode,n(ACT_ABORT)),'hand')
    b.need(lt(get('state'),n(RECLAIMING)),'cmd406')
    set_('timer',n(-3))
    b.go('exit')
    b.label('hand')
    b.need(eq(get('state'),n(DRIVING)),'cmd407')
    set_('state',n(RECLAIMING))
    set_('result',n(0))
    set_('timer',n(-2))
    b.go('exit')
    b.label('guest')
    if network:
        b.need(eq(a(v(2),rights.rescue_slot()),n(1)),'cmd408')
        b.go('cmd409')
    else:b.go('cmd408')
    for code,result in enumerate((1,1,3,3,1,3,3,2,11),401):
        b.label('cmd'+str(code))
        set_('result',n(result))
        b.emit(*save(3,n(code)))
        b.go('commandRejected')
    b.label('commandRejected')
    cast=op(66,(typ(b,'string')[0]>>8)-8388608)
    b.emit(op(8),*string(b,'RoadCraft AutoRoad '+b.version+' | rescue rejected #'),
           *v(3),cast,op(41),*string(b,' road='),op(41),*plus(selected,n(1)),cast,op(41),
           *string(b,' action='),op(41),*mode,cast,op(41),op(7,1),op(3,1),op(16,493),op(1))
    b.label('exit')
    b.emit(op(2),op(21,2))
    b.label('normal')
    b.emit(old,op(32,2))
    b.done()
    return s.encode()

def projection(b,route,scene,frontier,site):
    """Closest point on the directed polyline, rejecting non-adjacent ties.
    Locals 30..42 are private to this block. Return k in 34. Never advance
    over a work interval that was still open at cancellation.
    """
    def assign(i,x):b.emit(*save(i,x))
    def f(x):return [b.number(x)]
    nodes=a(route,4)
    assign(30,msg(scene,79))
    assign(31,msg(scene,80))
    assign(32,n(0))
    assign(33,f(1e12))
    assign(34,n(-1))
    assign(40,f(1e12))
    b.label('segment')
    b.need(lt(plus(v(32),n(1)),size(nodes)),'nearest')
    assign(35,a(at(nodes,v(32)),4))
    assign(36,msg(a(at(nodes,plus(v(32),n(1))),4),15,v(35)))
    assign(37,msg(v(36),30))
    b.need(v(37)+f(.0001)+[op(62,10)],'advance')
    assign(38,msg(v(30),15,v(35)))
    assign(39,msg(v(38),31,v(36))+v(37)+[op(50)])
    for value,cmp in [(0,9),(1,10)]:
        label='limit'+str(value)
        b.need(v(39)+f(value)+[op(62,cmp)],label)
        assign(39,f(value))
        b.label(label)
    assign(37,msg(msg(v(38),15,msg(v(36),16,v(39))),30))
    b.need(v(37)+v(33)+[op(62,9)],'runner')
    b.need(lt(plus(v(34),n(1)),v(32)),'nearby')
    assign(40,v(33))
    b.label('nearby')
    assign(33,v(37))
    assign(34,v(32))
    assign(41,msg(msg(v(36),19),31,v(31)))
    b.go('advance')
    b.label('runner')
    b.need(lt(plus(v(34),n(1)),v(32)),'advance')
    b.need(v(37)+v(40)+[op(62,9)],'advance')
    assign(40,v(37))
    b.label('advance')
    assign(32,plus(v(32),n(1)))
    b.go('segment')
    b.label('nearest')
    b.need(v(33)+f(225)+[op(62,11)],site(255,'direction'))
    b.need(v(41)+f(.3)+[op(62,10)],site(256,'direction'))
    b.need(v(40)+v(33)+f(.25)+[op(40),op(62,10)],site(257,'gap'))
    task=at(a(route,7),n(0))
    starts,stops=a(task,4),a(task,5)
    assign(42,n(0))
    b.label('interval')
    b.need(lt(v(42),size(starts)),site(254,'gap'))
    b.need(lt(frontier,at(stops,v(42))),'past')
    b.need(lt(at(starts,v(42)),v(34)),'safe')
    b.need(lt(frontier,v(34))+[op(33)],site(258,'gap'))
    b.go('safe')
    b.label('past')
    assign(42,plus(v(42),n(1)))
    b.go('interval')
    b.label('safe')

def save_type(s):
    # Match GetBehaviourSaveDescs: dict<T> instantiated with RouteBehaviourSaveDesc.
    names=[x for k,x in s.data if k==6]
    imports=[names[dict(fields(x))[1]] for k,x in fields(dict(s.data)[4]) if k==1]
    if b'dict' in imports:
        index=imports.index(b'dict')
    else:
        index=len(imports)
        i,=[i for i,(k,_) in enumerate(s.data) if k==4]
        table=list(fields(s.data[i][1]))
        table.insert(index,(1,field(1,s.append(6,b'dict'))))
        s.data[i]=(4,pack(table))
    def intern(record):
        types=[x for k,x in s.data if k==5]
        return types.index(record) if record in types else s.append(5,record)
    param=intern(field(1,8)+field(3,names.index(b'T')))
    base=intern(field(1,6)+field(10,field(1,index)+field(2,param)))
    desc=named(s,'RouteBehaviourSaveDesc')
    return intern(field(1,12)+field(6,field(1,base)+field(2,0xffffffff)+field(3,desc)))

def manager(raw,catalog):
    from relay_c16 import CARRIERS,GATHER,ACTOR,TICKS,TRIES,NOTE,WATCH,RUN,ANCHOR,FLOW
    from settings_c32 import recognise
    s=Script(raw)
    network=catalog.network
    slots=manager_slots(network)
    integer=named(s,'int')
    types={'truck':named(s,'Iactor'),'ctx':named(s,'PropRouteFollowing'),
           'save':save_type(s),'start':named(s,'RoadWorkerAiLifeControllerStartData'),
           'net':named(s,'RouteFollowingStartRoadPlanDataNet'),'plan':named(s,'RoadPlan'),
           'vehicle':named(s,'ReplicatedEntity'),'physics':named(s,'ReplicatedEntity')}
    add_fields(s,b'RoadPlansManager',slots['state']-1,[
        (k,('autoRescue_'+name).encode(),types.get(name,integer)) for name,k in slots.items()])
    if network:
        vehicle,physics,wait=claim_slots()
        add_fields(s,b'RoadPlansManager',vehicle-1,[
            (vehicle,b'autoClaimVehicle',types['vehicle']),
            (physics,b'autoClaimPhysics',types['physics']),
            (wait,b'autoClaimWait',integer)])
        b=Patch(s,'Terminate')
        first=b.hook(0)
        b.need(lt(n(0),a(me,wait)),'stock')
        for k in (vehicle,physics):
            end='removed'+str(k)
            entity=a(me,k)
            owner=msg(entity,4,typ(b,'UserOwnershipController'))
            b.need(valid(entity),end)
            release_claim_reason(b,owner,end)
            b.label(end)
        b.label('stock')
        b.emit(first,op(32,1))
        b.done()
    b=Patch(s,'Init')
    old=b.hook(1)
    if network:b.emit(*put(me,vehicle,null),*put(me,physics,null),*put(me,wait,n(0)))
    for name,k in slots.items():
        b.emit(*put(me,k,null if name in types else n({'meta':15,'driver':-1}.get(name,0))))
    if network:b.emit(*put(me,rights.rescue_slot(),n(0)))
    b.emit(old,op(32,2))
    b.done()
    b=Patch(s,'UpdateRoadPlansState')
    check(b.words[0]==op(0,54),'relay locals')
    old=b.hook(1)
    def get(key):return a(me,slots[key])
    def set_(key,x):b.emit(*put(me,slots[key],x))
    def assign(i,x):b.emit(*save(i,x))
    def stage(i):return eq(get('state'),n(i))
    def mark(event):b.mark('rescue '+event)
    # 27/28 are candidate actor and prop, 29 is StartData. 30..42 hold
    # the winner only during release (projection reuses them on handover).
    # 43..50: count, arrivals, inherited, retry, last detail, code, scan, plan.
    # A site owns a single branch, including each unrolled entity and flag.
    sites={}
    def site(code,target='reject'):
        check(code not in sites,'duplicate rescue diagnostic '+str(code))
        sites[code]=target
        return 'diag'+str(code)
    def guard(x,code,target='reject'):b.need(x,site(code,target))
    def live(x,code,target='reject'):guard(valid(x),code,target)
    def new(name):return [op(70,(typ(b,name)[0]>>8)-8388608)]
    def report(event):
        cast=op(66,(typ(b,'string')[0]>>8)-8388608)
        prefix='RoadCraft AutoRoad '+b.version+' | rescue '+event+' #'
        b.emit(op(8),*string(b,prefix),*v(48),cast,op(41))
        for key,x in [('road',plus(get('meta'),n(1))),('lives',v(43)),('plan',v(50)),
                      ('phase',get('state')),('tick',timer),('cause',v(47)),('retry',v(46)),('rank',v(49))]:
            b.emit(*string(b,' '+key+'='),op(41),*x,cast,op(41))
        if event=='rejected':
            skipBits='noBits'+str(len(b.words))
            b.need(lt(n(264),v(48)),skipBits)
            b.need(lt(v(48),n(268)),skipBits)
            for label,i in ((' master=',51),('/',52)):
                b.emit(*string(b,label),op(41),*v(i),cast,op(41))
            b.label(skipBits)
        if event in ('failed','rejected','abort'):
            done='teleportDetail'+str(len(b.words))
            b.need(eq(v(48),n(182)),done)
            b.emit(*string(b,tr(' · 传送收尾未完成，请稍后重试',
                                ' · Teleport still pending. Retry or report on GitHub.')),op(41))
            b.label(done)
        b.emit(op(7,1),op(3,1),op(16,493),op(1))
    def prop_of(name):return msg(car,34,typ(b,name))
    def command(obj,k,*args):b.emit(*invoke(obj,k,*args))
    car,p=v(27),v(28)
    timer=get('timer')
    session,eagle,plans=v(1),v(2),a(me,28)
    players=msg(session,208)
    root=string(b,'globalStorage')[0]
    assign(1,msg([op(9,(root>>8)-8388608)],13,typ(b,'GameSession')))
    assign(27,get('truck'))
    assign(28,get('ctx'))
    for i in (43,44,45,46,47,48,49):assign(i,n(0))
    # Keep the stock road scan, but do not let an IDLE transition restart
    # relay in the same tick as a rejected preflight or preserved follow.
    assign(54,stage(RELEASING))
    assign(50,n(-1))
    b.need(valid(session)+[op(33)],'sessionReady')
    b.need(stage(IDLE),site(100,'abort'))
    b.go('stock')
    b.label('sessionReady')
    if network:
        b.need(msg(session,233),'slave')
        b.need(eq(timer,n(-1)),'host')
        b.emit(*put(me,rights.rescue_slot(),n(0)))
        b.go('clear')
        b.label('slave')
        # A replicated stage on a guest is display only. Negative timer is
        # local and allows detecting promotion before accepting new commands.
        b.need(eq(timer,n(-1)),'demote')
        b.go('stock')
        b.label('demote')
        b.need(valid(p),'passive')
        b.need(stage(RECLAIMING),'passive')
        b.go(site(108,'abort'))
        b.label('passive')
        set_('timer',n(-1))
        b.go('stock')
        b.label('host')
    b.need(stage(IDLE),'active')
    set_('meta',n(15))
    b.go('stock')
    b.label('active')
    guard(eq(timer,n(-3))+[op(33)],110,'abort')
    guard(msg(session,233),101,'invalid')
    guard(msg(session,234)+[op(33)],102,'invalid')
    assign(2,msg(session,193))
    live(eagle,103,'invalid')
    assign(3,msg(session,204))
    recognise(catalog,lambda x:string(b,x.decode())[0],b.emit,b.jump,b.label,v(3),
              lambda i,m:assign(4,n(m.base)),site(104,'abort'),'rescueMap')
    assign(4,plus(v(4),get('meta')))
    assign(50,v(4))
    guard(lt(v(4),size(plans)),105,'missing')
    assign(5,at(plans,v(4)))
    live(v(5),106,'invalid')
    for k in (67,71):guard(msg(v(5),k)+[op(33)],107 if k==67 else 111,'invalid')
    b.need(stage(RELEASING),'bound')
    lives=a(eagle,35)
    live(lives,112,'missing')
    assign(6,n(0))
    assign(31,n(0))
    b.label('find')
    b.need(lt(v(6),size(lives)),'found')
    assign(7,at(lives,v(6)))
    assign(6,plus(v(6),n(1)))
    b.need(valid(v(7)),'find')
    b.need(eq(a(v(7),24),v(4)),'find')
    assign(27,a(v(7),26))
    b.need(valid(car),'find')
    assign(43,plus(v(43),n(1)))
    # An actor with multiple callbacks cannot safely be cancelled even
    # when only one of its Life records points at this plan.
    assign(49,n(0))
    b.label('unique')
    b.need(lt(v(49),size(lives)),'candidate')
    assign(8,at(lives,v(49)))
    assign(49,plus(v(49),n(1)))
    b.need(eq(v(49),v(6))+[op(33)],'unique')
    b.need(valid(v(8)),'unique')
    b.need(eq(a(v(8),26),car),'unique')
    assign(43,plus(v(43),n(1)))
    assign(49,n(0))
    b.go(site(109,'invalid'))
    b.label('candidate')
    assign(49,n(0))
    assign(45,n(0))
    assign(29,a(v(7),DATA))
    b.need(valid(v(29)),'legacy')
    b.go('resolve')
    b.label('legacy')
    assign(45,n(1))
    b.label('resolve')
    guard(msg(a(me,27),18,car),113)
    assign(28,prop_of('PropRouteFollowing'))
    live(p,114)
    guard(msg(p,101),150)
    live(a(p,75),151,'detached')
    live(a(p,75,8),152,'detached')
    assign(8,msg(a(p,75,8),7))
    live(v(8),153,'detached')
    order=a(v(8),5)
    live(order,154)
    guard(eq(size(order),n(2)),156)
    b.need(eq(a(v(8),4),n(0)),'workIndex')
    guard(lt(n(3),at(order,n(0))),157)
    guard(lt(at(order,n(0)),n(6)),158)
    assign(44,plus(v(44),n(1)))
    b.go('find')
    b.label('workIndex')
    guard(eq(a(v(8),4),n(1)),160)
    guard(eq(at(order,n(1)),n(3)),161)
    guard(eq(msg(p,113),n(1)),162)
    guard(eq(msg(p,114),n(3)),163)
    chain=a(p,79)
    live(chain,164)
    guard(eq(size(chain),n(2)),165)
    live(at(chain,n(0)),309)
    guard(eq(a(p,85),n(1)),166)
    moveType=(typ(b,'MoveByPointsWithTasksRouteBehaviour')[0]>>8)-8388608
    live(at(chain,a(p,85)),308)
    assign(42,at(chain,a(p,85))+[op(68,moveType)])  # stock nullable 'as'
    move=v(42)
    live(move,167)
    guard(eq(a(move,12),p),168)
    guard(eq(a(move,11),car),169)
    live(a(move,55),170)
    live(a(move,95),171)
    assign(30,n(1))
    b.need(msg(a(move,95),14),'head')
    b.go('scoreStuck')
    b.label('head')
    assign(30,n(3))
    b.label('scoreStuck')
    b.need(msg(a(move,55),29),'scored')
    assign(30,plus(v(30),n(1)))
    b.label('scored')
    assign(49,v(30))
    # A lower-ranked candidate cannot displace an already safe winner.
    b.need(lt(v(31),v(30)),'tie')
    b.go('checkGather')
    b.label('tie')
    b.need(eq(v(31),v(30)),'find')
    b.need(lt(v(32),a(move,19)),'find')
    b.label('checkGather')
    b.need(eq(a(me,GATHER),n(0)),'queued')
    b.go('readNet')
    b.label('queued')
    guard(eq(a(me,GATHER),n(1)),172)
    for j in range(4):guard(eq(a(me,CARRIERS+j),null),270+j)
    b.label('readNet')
    live(a(p,75,9),173,'detached')
    assign(24,msg(a(p,75,9),7))
    b.need(valid(v(24)),'noNet')
    guard(eq(msg(p,122),v(4)),174)
    b.go('entity')
    b.label('noNet')
    assign(45,n(1))
    b.go('entity')
    b.label('bound')
    live(car,115)
    guard(msg(a(me,27),18,car),116)
    live(p,117)
    guard(eq(p,prop_of('PropRouteFollowing')),118)
    guard(eq(get('plan'),v(5)),119)
    live(get('net'),125)
    guard(eq(a(get('net'),4),v(4)),126)
    set_('age',plus(get('age'),n(1)))
    guard(lt(get('age'),n(1200)),260,'timeout')
    b.label('entity')
    def attached(x,code):live(x,code,'detached')
    attached(a(p,74),120)
    assign(9,msg(a(p,74),57))
    attached(v(9),121)
    assign(10,msg(v(9),4,typ(b,'TruckPhysUnitController')))
    attached(v(10),122)
    assign(10,msg(v(10),14))
    attached(v(10),123)
    b.need(stage(RELEASING)+[op(33)],'attached')
    guard(eq(get('vehicle'),v(9)),127)
    guard(eq(get('physics'),v(10)),128)
    b.label('attached')
    assign(11,msg(v(9),5,typ(b,'ActiveTruckState')))
    attached(v(11),124)
    assign(12,msg(v(9),5,typ(b,'WinchableState')))
    assign(13,prop_of('SceneActor'))
    live(v(13),129)
    # Scan both complete reason tables. HasOwner alone misses 10 under 30.
    assign(14,n(-1))
    assign(15,n(0))
    assign(16,n(0))
    for j in range(2):
        entity,owner=v(9+j),v(17+j)
        assign(17+j,msg(entity,4,typ(b,'UserOwnershipController')))
        code=130+10*j
        attached(owner,code)
        attached(a(owner,14),code+1)
        attached(a(owner,14,4),code+2)
        assign(19,msg(a(owner,14,4),7))
        attached(v(19),code+3)
        assign(19,a(v(19),4))
        attached(v(19),code+4)
        assign(52+j,n(0))
        assign(20,n(0))
        tag='reason'+str(j)
        b.label(tag)
        b.need(lt(v(20),size(v(19))),tag+'End')
        assign(21,at(v(19),v(20)))
        attached(v(21),code+5)
        assign(20,plus(v(20),n(1)))
        b.need(lt(a(v(21),5),n(10))+[op(33)],tag)
        b.need(eq(a(v(21),5),n(10)),tag+'other')
        b.need(eq(v(14),n(-1)),tag+'driver')
        assign(14,a(v(21),4))
        b.label(tag+'driver')
        guard(eq(v(14),a(v(21),4)),code+6)
        b.go(tag)
        b.label(tag+'other')
        b.need(eq(a(v(21),5),n(30)),tag+'block')
        b.need(eq(a(v(21),4),a(owner,16)),tag+'block')
        assign(15,plus(v(15),n(1)))
        assign(52+j,plus(v(52+j),n(1)))
        b.go(tag)
        b.label(tag+'block')
        assign(16,n(1))
        b.go(tag)
        b.label(tag+'End')
    b.need(stage(RELEASING),'monitor')
    b.go('park')
    b.label('monitor')
    b.need(stage(RECOVERING),'stopped')
    guard(msg(p,101),240)
    guard(eq(msg(p,122),v(4)),241)
    guard(eq(msg(p,114),n(3)),242)
    live(msg(eagle,55,car),243)
    tracked=a(me,ACTOR)
    b.need(valid(tracked),'adopt')
    b.need(eq(tracked,car)+[op(33)],'adopt')
    b.need(msg(a(me,27),18,tracked),'adopt')
    assign(8,msg(tracked,34,typ(b,'PropRouteFollowing')))
    b.need(valid(v(8)),'adopt')
    b.need(msg(v(8),101),'adopt')
    b.need(eq(msg(v(8),122),v(4)),'adopt')
    assign(54,[op(4,1)])
    b.go('restored')
    b.label('adopt')
    b.emit(*put(me,ACTOR,car),*put(me,ANCHOR,msg(v(13),79)))
    for k in (TICKS,TRIES,NOTE,WATCH,FLOW,RUN):b.emit(*put(me,k,n(0)))
    b.label('restored')
    mark('restored')
    set_('result',n(9))
    b.go('clear')
    b.label('stopped')
    guard(msg(p,101)+[op(33)],244)
    b.need(eq(get('driver'),n(-1)),'connected')
    b.go('drive')
    b.label('connected')
    guard(msg(msg(players,33),18,get('driver')),245)
    b.label('drive')
    b.need(stage(RECLAIMING),'driving')
    b.go('park')
    b.label('driving')

    b.need(lt(n(-1),v(14)),'stock')
    b.need(stage(READY),'same')
    set_('driver',v(14))
    set_('state',n(DRIVING))
    mark('driving')
    b.label('same')
    guard(eq(get('driver'),v(14)),246)
    b.go('stock')
    b.label('park')
    guard(eq(v(14),n(-1)),175,'occupied')
    guard(eq(v(16),n(0)),176,'occupied')
    for k in (4,7):
        attached(a(v(11),k),280+k)
        guard(msg(a(v(11),k),7)+[op(33)],178 if k==4 else 179,'occupied')
    b.need(stage(RECLAIMING),'winch')
    attached(a(v(11),6),286)
    guard(msg(a(v(11),6),7)+[op(33)],177,'occupied')
    b.label('winch')
    b.need(valid(v(12)),'tow')
    attached(a(v(12),6),288)
    guard(msg(a(v(12),6),7)+[op(33)],180,'occupied')
    b.label('tow')
    assign(22,prop_of('PropTowing'))
    b.need(valid(v(22)),'teleport')
    guard(msg(v(22),97)+[op(33)],181,'occupied')
    b.label('teleport')
    assign(22,prop_of('PropTruckTeleporter'))
    b.need(valid(v(22)),'stationary')
    attached(a(v(22),80),289)
    guard(eq(size(a(v(22),80)),n(0)),182,'teleportBusy')
    b.label('stationary')
    b.need(stage(RECLAIMING),'health')
    guard(msg(p,104)+[op(33)],183,'occupied')
    b.label('health')
    guard(msg(p,103)+[op(33)],184)
    b.need(stage(RELEASING),'claim')
    b.go('masters')
    b.label('claim')
    b.need(eq(timer,n(-2)),'waiting')
    guard(eq(v(15),n(0)),247)
    for i in (17,18):command(v(i),28,n(30))
    set_('timer',n(0))
    mark('handover')
    b.go('stock')
    b.label('waiting')
    set_('timer',plus(timer,n(1)))
    b.need(lt(timer,n(256)),'stableTime')
    guard(lt(timer,n(20)),261,'expired')
    b.go('masters')
    b.label('stableTime')
    guard(lt(timer,n(276)),262,'expired')
    b.label('masters')
    guard(eq(a(v(17),16),a(v(18),16)),190,'unstable')
    for j in range(2):
        entity,owner=v(9+j),v(17+j)
        code=191+5*j
        guard(eq(v(52+j),n(1)),code,'unstable')
        guard(msg(entity,18),code+1,'unstable')
        guard(msg(entity,23)+[op(33)],code+2,'unstable')
        guard(msg(owner,21),code+3,'unstable')
        guard(eq(a(owner,14,6),n(30)),code+4,'unstable')
    assign(22,prop_of('PropLoadVolume'))
    b.need(valid(v(22)),'authority')
    live(a(v(22),65),201,'unstable')
    guard(a(v(22),65,9),202,'unstable')
    b.label('authority')
    b.need(stage(RELEASING),'second')
    # Never infer a missing plan from proximity. Life, the exact actor,
    # its active plan and the two independent owners must all agree.
    section=a(v(7),25)
    guard(lt(n(-1),section),213)
    guard(lt(section,size(msg(v(5),54))),214)
    b.need(eq(v(45),n(1)),'netReady')
    guard(eq(a(v(7),30),v(5)),203)
    guard(eq(msg(eagle,55,car),v(7)),204)
    live(a(v(7),27),205)
    live(a(v(7),28),206)
    b.need(eq(v(24),null),'netReady')
    assign(24,new('RouteFollowingStartRoadPlanDataNet'))
    b.emit(*put(v(24),4,v(4)),*put(v(24),5,section))
    b.label('netReady')
    guard(eq(a(v(24),4),v(4)),211)
    guard(eq(a(v(24),5),section),212)
    b.need(eq(v(29),null),'startReady')
    live(a(p,80),207)
    guard(eq(size(a(p,80)),n(2)),208)
    for i in range(2):live(at(a(p,80),n(i)),310+i)
    assign(29,new('RoadWorkerAiLifeControllerStartData'))
    for key,x in enumerate((car,a(v(7),27),a(v(7),28),msg(p,112),msg(p,111),v(4),section),4):
        b.emit(*put(v(29),key,x))
    b.label('startReady')
    start=v(29)
    startOrder=a(start,8)
    startDict=a(start,7)
    live(startOrder,290)
    guard(eq(size(startOrder),n(2)),291)
    guard(eq(at(startOrder,n(1)),n(3)),292)
    guard(eq(at(startOrder,n(0)),at(order,n(0))),293)
    live(startDict,294)
    guard(eq(a(start,4),car),295)
    guard(eq(a(start,9),v(4)),296)
    guard(eq(a(start,10),section),297)
    key=string(b,'MOVE_WITH_TASKS')
    b.need(eq(at(startOrder,n(0)),n(4)),'crawler')
    wheel=string(b,'MOVE_TO_START_POINT')
    guard(msg(startDict,10,wheel),312)
    live(at(startDict,wheel),315)
    b.go('checkWork')
    b.label('crawler')
    guard(eq(at(startOrder,n(0)),n(5)),313)
    tracks=string(b,'MOVE_TO_START_POINT_CATERPILLARS')
    guard(msg(startDict,10,tracks),314)
    live(at(startDict,tracks),316)
    b.label('checkWork')
    guard(msg(startDict,10,key),298)
    assign(51,at(startDict,key))
    live(v(51),299)
    live(a(v(51),4),300)
    assign(23,msg(p,110))
    live(v(23),209)
    guard(msg(v(23),10,key),210)
    assign(25,at(v(23),key))
    live(v(25),215)
    for k in (4,6,7):live(a(v(25),k),300+k)
    guard(eq(size(a(v(25),7)),n(1)),216)
    guard(eq(size(a(v(25),6)),n(1)),217)
    role=at(a(v(25),6),n(0))
    guard(lt(n(0),role),218)
    guard(lt(role,n(5)),219)
    b.need(eq(role,n(1)),'work')
    live(v(22),220)
    b.label('work')
    task=at(a(v(25),7),n(0))
    live(task,301)
    live(a(task,4),302)
    live(a(task,5),303)
    guard(eq(size(a(task,4)),size(a(task,5))),221)
    guard(lt(n(0),size(a(task,4))),222)
    guard(lt(n(-1),a(v(25),5)),223)
    guard(lt(plus(a(v(25),5),n(1)),size(a(v(25),4))),224)
    guard(eq(size(a(v(51),4)),size(a(v(25),4))),225)
    # GetSaveDesc must refer to the current segment of this exact Move.
    guard(eq(a(move,19),a(v(25),5)),226)
    # Retain only references. Neither the live task arrays nor manager
    # state may be changed while scanning other candidates.
    assign(31,v(30))
    assign(32,a(move,19))
    winner=(7,27,28,9,10,23,24,25,29)
    for dest,src in enumerate(winner,33):assign(dest,v(src))
    b.go('find')
    b.label('found')
    b.need(lt(n(0),v(31)),'noneSafe')
    for src,dest in enumerate(winner,33):assign(dest,v(src))
    assign(49,v(31))
    original=at(startDict,key)
    b.emit(*put(v(25),4,a(original,4)))
    for k in (4,5):b.emit(*put(task,k,msg(a(task,k),23)))
    set_('node',a(v(25),5))
    for key,x in [('truck',car),('ctx',p),('save',v(23)),('start',start),('net',v(24)),('plan',v(5)),
                  ('driver',n(-1)),('vehicle',v(9)),('physics',v(10)),('age',n(0))]:
        set_(key,x)
    mark('release')
    b.emit(*put(v(7),SKIP,n(1)))
    command(p,99)
    assign(54,[op(4,0)])
    b.need(msg(p,101),'cancelled')
    b.emit(*put(v(7),SKIP,n(0)))
    b.label('cancelled')
    guard(msg(p,101)+[op(33)],230,'invalid')
    guard(eq(msg(eagle,55,car),null),231,'invalid')
    set_('state',n(READY))
    set_('result',n(8))
    set_('timer',n(0))
    mark('ready')
    b.go('stock')
    b.label('second')
    b.need(lt(timer,n(256)),'restore')
    set_('timer',plus(timer,n(256)))
    b.go('stock')
    b.label('detached')
    b.need(stage(RELEASING)+[op(33)],'retryRelease')
    # Controllers can be absent while the old master is detaching. Wait
    # within the same deadline, never count this as an authoritative tick.
    b.need(stage(RECLAIMING),'invalid')
    b.need(lt(n(-1),timer),'invalid')
    set_('timer',plus(timer,n(1)))
    b.need(lt(timer,n(256)),'detachedStable')
    guard(lt(timer,n(20)),263,'expired')
    b.go('stock')
    b.label('detachedStable')
    guard(lt(timer,n(276)),264,'expired')
    b.label('unstable')
    b.need(stage(RELEASING)+[op(33)],'retryRelease')
    b.need(stage(RECLAIMING),'invalid')
    b.need(lt(timer,n(256))+[op(33)],'stock')
    set_('timer',sub(timer,n(256)))
    b.go('stock')
    b.label('restore')
    guard(eq(msg(eagle,55,car),null),250)
    b.need(eq(at(a(at(get('save'),string(b,'MOVE_WITH_TASKS')),6),n(0)),n(1)),'loadOk')
    live(v(22),251)
    b.label('loadOk')
    assign(25,at(get('save'),string(b,'MOVE_WITH_TASKS')))
    projection(b,v(25),v(13),get('node'),site)
    assign(26,msg(v(9),4,typ(b,'RouteFollowingUnitController')))
    live(v(26),252)
    guard(eq(a(v(26),14),p),253)
    # A resumed job bypasses relay dispatch. Use the same threshold
    # after projection, before Start reads the real volume as its baseline.
    from settings_c32 import on,SAND
    from relay_c16 import FULL
    b.need(eq(at(a(v(25),6),n(0)),n(1)),'startRoute')
    b.need(on(catalog,me,SAND),'startRoute')
    b.need(msg(v(22),74)+msg(v(22),73)+[op(50),b.number(FULL),op(62,9)],'startRoute')
    command(v(22),75,msg(v(22),73),[op(4,1)])
    b.label('startRoute')
    set_('node',v(34))
    set_('state',n(RECOVERING))
    b.emit(*put(v(25),5,v(34)))
    set_('restore',plus(v(34),n(1)))
    command(v(26),15,get('net'))
    set_('restore',n(0))
    b.go('stock')
    b.label('teleportBusy')
    b.need(stage(RELEASING)+[op(33)],'retryRelease')
    b.label('occupied')
    b.need(stage(RELEASING)+[op(33)],'reject')
    b.need(stage(RECLAIMING),'invalid')
    b.need(eq(timer,n(-2)),'abort')
    set_('state',n(DRIVING))
    set_('timer',n(0))
    set_('result',n(5))
    report('rejected')
    b.go('stock')

    # Retry only once per manager tick, even with multiple detached actors.
    # Preserve the leaf code for the last unsafe candidate across arrivals.
    b.label('retryRelease')
    assign(46,v(48))
    b.label('reject')
    b.need(stage(RELEASING),'invalid')
    assign(47,v(48))
    b.go('find')
    b.label('noneSafe')
    # 265 is genuinely absent, 266 already means multiple unsafe Lives.
    # A replicated worker is evidence of a route, never authority to cancel it.
    assign(51,n(0))
    assign(52,n(0))
    if network:
        b.need(eq(v(43),n(0)),'localLives')
        trucks=a(me,27)
        missing=site(265,'missing')
        b.need(valid(trucks),missing)
        assign(32,n(0))
        b.label('replica')
        b.need(lt(v(32),size(trucks)),missing)
        assign(33,at(trucks,v(32)))
        assign(32,plus(v(32),n(1)))
        b.need(valid(v(33)),'replica')
        b.need(valid(msg(v(33),34,typ(b,'PropRoadPlanWorker'))),'replica')
        assign(34,msg(v(33),34,typ(b,'PropRouteFollowing')))
        b.need(valid(v(34)),'replica')
        b.need(msg(v(34),101),'replica')
        b.need(eq(msg(v(34),122),v(4)),'replica')
        b.go('masterBits')
        b.label('localLives')
    else:guard(lt(n(0),v(43)),265,'missing')
    assign(34,p)
    b.label('masterBits')
    b.need(valid(v(34)),'bitsDone')
    b.need(valid(a(v(34),74)),'bitsDone')
    assign(35,msg(a(v(34),74),57))
    b.need(valid(v(35)),'bitsDone')
    b.need(msg(v(35),18),'physBit')
    assign(51,n(1))
    b.label('physBit')
    assign(35,msg(v(35),4,typ(b,'TruckPhysUnitController')))
    b.need(valid(v(35)),'bitsDone')
    assign(35,msg(v(35),14))
    b.need(valid(v(35)),'bitsDone')
    b.need(msg(v(35),18),'bitsDone')
    assign(52,n(1))
    b.label('bitsDone')
    if network:guard(lt(n(0),v(43)),267,'remote')
    guard(eq(v(43),v(44))+[op(33)],155,'approach')
    b.need(lt(n(0),v(46)),'notTransient')
    set_('timer',plus(timer,n(1)))
    b.need(lt(timer,n(10)),'notTransient')
    b.go('stock')
    b.label('notTransient')
    guard(eq(v(43),n(1)),266,'multiple')
    guard(eq(v(45),n(0)),159,'inherited')
    b.go('invalid')

    # The branch table keeps diagnostic generation off the success path.
    for code,target in sites.items():
        b.label('diag'+str(code))
        assign(48,n(code))
        b.go(target)
    for tag,result,event in [('direction',6,'rejected'),('gap',12,'rejected'),
                             ('expired',7,'reclaim failed'),('missing',1,'rejected'),
                             ('invalid',4,'failed'),('timeout',10,'timeout'),('abort',10,'abort'),
                             ('approach',13,'rejected'),('inherited',14,'failed'),('multiple',15,'rejected'),
                             ('remote',16,'rejected')]:
        b.label(tag)
        set_('result',n(result))
        b.go('report'+event)
    for event in ('rejected','reclaim failed','failed','timeout','abort'):
        b.label('report'+event)
        report(event)
        b.go('cleanup')
    b.label('cleanup')
    b.need(stage(RECOVERING),'maybeClaimed')
    # A failed restore which did not activate a route still owns both 30s.
    b.go('revoke')
    b.label('maybeClaimed')
    b.need(stage(RECLAIMING),'clear')
    b.need(lt(n(-1),timer),'clear')
    b.label('revoke')
    # Resolve controllers afresh after migration. Never remove another peer's
    # reasons or the AI reasons of a subsequently started job.
    b.need(valid(p),'clear')
    b.need(msg(p,101)+[op(33)],'clear')
    for j in range(2):
        assign(9+j,get(('vehicle','physics')[j]))
        b.need(valid(v(9+j)),'removed'+str(j))
        assign(17,msg(v(9+j),4,typ(b,'UserOwnershipController')))
        b.need(valid(v(17)),'removed'+str(j))
        command(v(17),29,n(30))
        b.label('removed'+str(j))
    for result in (6,12):
        b.need(eq(get('result'),n(result)),'retry'+str(result))
        set_('state',n(DRIVING))
        set_('timer',n(0))
        b.go('stock')
        b.label('retry'+str(result))
    b.label('clear')
    for key in ('save','start','net','plan','vehicle','physics'):set_(key,null)
    set_('restore',n(0))
    set_('age',n(0))
    set_('driver',n(-1))
    # Candidate locals may refer to a rejected truck. Only committed
    # transactions own a manager truck reference.
    b.need(v(54)+[op(33)],'reset')
    b.need(valid(get('truck')),'reset')
    b.need(eq(a(me,ACTOR),get('truck')),'reset')
    b.need(eq(get('result'),n(9))+[op(33)],'reset')
    b.emit(*put(me,ACTOR,null))
    for k in (TICKS,TRIES,NOTE,WATCH,FLOW,RUN):b.emit(*put(me,k,n(0)))
    b.label('reset')
    for key in ('truck','ctx','state','timer','meta'):
        set_(key,null if key in ('truck','ctx') else n(15 if key=='meta' else 0))
    b.label('stock')
    b.emit(old,op(32,2))
    # The relay consumes local 54 after maintaining AI sand, before dispatch.
    gate=(b.words[62]>>8)-8388608
    check(b.words[62]&255==32 and b.words[gate]==op(1),'relay entry')
    pause=b.words.index(op(6,-54),gate)
    check(b.words[pause+1]==op(33) and b.words[pause+2]&255==28 and
          b.words[pause+3:pause+7]==stage(IDLE) and b.words[pause+7]==b.words[pause+2]
          and b.words[pause+8]==op(32,63),'relay rescue gate')
    b.done()
    return s.encode()
