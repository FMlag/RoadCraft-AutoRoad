"""Co-op rights live on the session manager. No authority is loaded from saves."""
from i18n_c54 import DISPLAY_VERSION
ASK,SUBMIT,ACCEPT=11,12,13
RESCUE_TAKEOVER,RESCUE_HANDOVER,RESCUE_ABORT=15,16,17
RESCUE_GATHER=18
SENT,DENIED=56,57
def slots():
    from sync_c20 import slots as network
    _,last=network(True)
    return last+7,last+8,last+9

from trial_c9 import Script,Code,op,call,field,fields,add_fields,constants,check,digest,intact
from trial_c13 import named,MAX_POINTS
from settings_c32 import CARRY,MENU,TOGGLE,OFF,ON_

ROAD='road_plan'
PIN='5d60649b186cd15288eb712a0c0a0b6e8ca14a896ed49041f5c022dfd77a0386'
INBOX=range(94,98)
MAGIC=-460046.
# Member to master via RoadPlan.ApplySaveDesc. Every record has an empty state
# array. A negative sentinel distinguishes commands from normal asphalt loads.
# Header is sentinel, map signature, permission epoch, command, argument.
def mailbox(raw):
    check(digest(raw)==PIN,'road plan build')
    from trial_c9 import export_title
    s=Script(raw)
    export_title(s)
    desc=dict(fields(constants(s,'GetSaveDesc')[0]))[6]
    add_fields(s,b'RoadPlan',93,[(i,b'autoInbox%d'%i,desc) for i in INBOX])
    fn='ApplySaveDescUnitOnly'
    c=s.original[fn]
    check(c[:6]==[op(0,15),op(6,1),op(2),op(60,7),op(28,6),op(22,2)],'road save hook')
    b=Code(s,len(constants(s,fn)))
    b.version=DISPLAY_VERSION
    b.emit(*c)
    b.words[6]=op(32,len(c))
    data=[op(6,1),op(10,4)]
    def test(*words,fail='discard'):
        b.emit(*words);b.jump(fail)
    test(*data,op(2),op(60,8))
    test(*data,*call(13),op(3,0),op(61,10),fail='stock')
    first=data+[op(3,0),*call(4,1)]
    test(*first,op(2),op(60,8))
    test(*first,op(10,4),b.number(0.),op(62,9),fail='stock')
    for cmp in (11,12):test(*first,op(10,4),b.number(MAGIC),op(62,cmp))
    test(*data,*call(13),op(3,5),op(61,12))
    test(*data,*call(13),op(3,5+3*MAX_POINTS),op(61,11))
    def item(array,i):return [*array,op(3,i),*call(4,1)]
    def value(array,i):return [*item(array,i),op(10,4)]
    def same(a,x,fail):
        for cmp in (11,12):test(*a,*x,op(62,cmp),fail=fail)
    for i in (1,2,3,4):test(*item(data,i),op(2),op(60,8))
    # Coalesce absolute difficulty targets within one map and grant only.
    same(value(data,3),[b.number(ASK)],'road')
    test(*data,*call(13),op(3,5),op(60,7))
    for k in INBOX:
        old=[op(6),op(10,k),op(10,4)]
        test(op(6),op(10,k),op(2),op(60,8),fail=f'write{k}')
        for i in (3,1,2):same(value(old,i),value(data,i),f'next{k}')
        b.jump(f'write{k}',False)
        b.label(f'next{k}')
    b.jump('full',False)
    b.label('road')
    same(value(data,3),[b.number(SUBMIT)],'discard')
    test(*data,*call(13),op(3,11),op(61,12))
    for k in INBOX:
        test(op(6),op(10,k),op(2),op(60,8),fail=f'write{k}')
    # Prefer a submission to a difficulty request when all slots are busy.
    for k in INBOX:
        same(value([op(6),op(10,k),op(10,4)],3),[b.number(ASK)],f'keep{k}')
        # Keep older submissions in arrival order when evicting an ASK.
        for j in range(k,INBOX[-1]):
            b.emit(op(6),op(10,j+1),op(6),op(73,j),op(1))
        b.mark('net mailbox full replaced ASK')
        b.jump(f'write{INBOX[-1]}',False)
        b.label(f'keep{k}')
    b.label('full')
    b.mark('net mailbox full')
    b.jump('discard',False)
    for k in INBOX:
        b.label(f'write{k}')
        b.emit(op(6,1),op(6),op(73,k),op(1),op(22,2))
    b.label('discard')
    b.emit(op(22,2))
    b.label('stock')
    b.emit(c[6],op(32,7))
    b.finish(fn)
    out=s.encode()
    intact(raw,out)
    return out

def commands(b,stamp,base,anchor):
    """In GetRoadPlan on the first original road, before snapshot comparison.
    Only the local session chooses the sender or receiver branch. No packet
    supplies a slot, save key, crew instruction, or permission assignment.
    """
    from catalog_c20 import LIMIT
    from smart_c11 import ERROR
    from ux_c24 import DIRTY
    plan,diff,epoch=slots()
    n=lambda i:[op(3,i)]
    v=lambda i:[op(6,-i)]
    eq=lambda a,c:a+c+[op(60,7)]
    plus=lambda a,c:a+c+[op(39)]
    def msg(a,k,*args):return [*a,*sum(reversed(args),[]),*call(k,len(args))]
    def count(a):return msg(a,13)
    def at(a,i):return msg(a,4,i)
    def put(a,k,x):b.emit(*x,*a,op(73,k),op(1))
    def save(i,x):b.emit(*x,op(72,-i),op(1))
    def need(x,fail=None):b.emit(*x);b.jump(fail or failure)
    def go(tag):b.jump(tag,False)
    def typ(name):return (b.constant(field(1,5)+field(6,named(b.s,name)))>>8)-8388608
    real=op(66,typ('float'))
    desc,section=typ('RoadPlanSaveDesc'),typ('RoadPlanSectionSaveDesc')
    self_=[op(6)]
    mode=[op(6,1)]
    manager=v(2)
    get=lambda slot:manager+[op(10,slot)]
    plans=get(28)
    pts=self_+[op(10,52)]
    data=v(43)+[op(10,4)]
    def push(x):
        save(44,[op(70,section)])
        put(v(44),4,x)
        b.emit(*msg(data,6,v(44)),op(1))
    # Guest request. Reject by default, even on early exits during map load.
    failure='return'
    need(eq(mode,n(7)),'outgoing')
    need(msg(v(1),233),'metadata')
    need(msg(msg(v(1),208),42))
    save(43,anchor+[op(10,INBOX[0])])
    need(v(43)+[op(2),op(60,8)],'metadata')
    for k in INBOX:
        put(anchor,k,anchor+[op(10,k+1)] if k<INBOX[-1] else [op(2)])
    # One request per sync tick. Reject stale or malformed packets before
    # constructing anything or touching the host's UI.
    failure='refuse'
    def read(i):return v(48+i)+[op(10,4)]
    def same(a,c):
        for cmp in (11,12):need(a+c+[op(62,cmp)])
    # Cache the five non-null header entries once for both float bounds.
    # These locals are dead before sync starts its snapshot decoder.
    for i in range(5):
        save(48+i,at(data,n(i)))
        need(v(48+i)+[op(2),op(60,8)])
    same(read(1),stamp+[real])
    same(read(2),get(epoch)+[real])
    need(read(3)+[b.number(ASK),op(62,11)],'memberRoad')
    same(read(3),[b.number(ASK)])
    need(eq(get(diff),n(1)))
    need(eq(count(data),n(5)))
    # Absolute target makes duplicate concurrent requests idempotent.
    need(eq(get(CARRY),n(ON_)),'wantEasy')
    same(read(4),[b.number(OFF)])
    go('changeLevel')
    b.label('wantEasy')
    same(read(4),[b.number(ON_)])
    b.label('changeLevel')
    put(self_,MENU,n(2))
    b.emit(*msg(self_,73,n(TOGGLE)),op(1))
    go('metadata')
    b.label('memberRoad')
    same(read(3),[b.number(SUBMIT)])
    need(eq(get(plan),n(1)))
    need(count(plans)+plus(base,n(LIMIT))+[op(61,9)])
    need(count(data)+n(11)+[op(61,12)])
    same(read(4),count(data)+[real])
    save(44,n(5))
    b.label('readPoint')
    need(plus(v(44),n(2))+count(data)+[op(61,9)])
    for axis in (45,46,47):
        save(axis,at(data,v(44)))
        need(v(axis)+[op(2),op(60,8)])
        save(axis,v(axis)+[op(10,4)])
        for bound,cmp in [(-2000,12),(2000,11)]:need(v(axis)+[b.number(bound),op(62,cmp)])
        save(44,plus(v(44),n(1)))
    b.emit(*msg(pts,6,[op(8),*v(47),*v(46),*v(45),op(7,3),op(3,3),op(16,72)]),op(1))
    need(eq(v(44),count(data)),'readPoint')
    b.emit(*msg(self_,73,n(ACCEPT)),op(1))
    go('metadata')
    b.label('refuse')
    b.mark('member request rejected')
    go('metadata')
    failure='return'
    b.label('outgoing')
    need(msg(v(1),233)+[op(33)])
    need(msg(msg(v(1),208),42))
    save(43,[op(70,desc)])
    push([b.number(MAGIC)])
    for value in (stamp,get(epoch),mode):push(value+[real])
    need(eq(mode,n(ASK)),'sendRoad')
    need(eq(get(diff),n(1)))
    need(eq(get(CARRY),n(ON_)),'sendEasy')
    save(45,n(OFF));go('sendLevel')
    b.label('sendEasy')
    save(45,n(ON_))
    b.label('sendLevel')
    push(v(45)+[real])
    go('send')
    b.label('sendRoad')
    need(eq(get(plan),n(1)))
    need(eq(get(pending_slot()),[op(2)]))
    save(47,count(pts))
    need(v(47)+n(2)+[op(61,12)])
    need(v(47)+n(MAX_POINTS)+[op(61,11)])
    push(plus(n(5),plus(v(47),plus(v(47),v(47))))+[real])
    save(45,n(0))
    b.label('writePoint')
    save(46,at(pts,v(45)))
    for axis in (4,5,6):push(v(46)+[op(10,axis)])
    save(45,plus(v(45),n(1)))
    need(eq(v(45),v(47)),'writePoint')
    b.label('send')
    b.emit(*msg(anchor,75,v(43)),op(1))
    need(eq(mode,n(SUBMIT)))
    put(manager,pending_slot(),self_)
    put(manager,pending_slot()+1,n(0))
    put(manager,pending_slot()+2,count(plans))
    b.mark('member road sent')
    put(self_,ERROR,n(SENT))
    put(self_,DIRTY,n(1))
    go('return')
    b.label('metadata')

def validate(b,pts,count,v,save,f,need,invoke,dist,height,base):
    """Reject degenerate, oversized and replayed requests on the host. Use
    local heights, then run the same final curve/edge checks as local edits.
    """
    n=lambda x:[op(3,x)]
    at=lambda a,i:invoke(a,4,i)
    inc=lambda i:save(i,v(i)+n(1)+[op(39)])
    def guard(test):need(test,'return')
    guard(count+n(2)+[op(61,12)])
    guard(count+n(MAX_POINTS)+[op(61,11)])
    save(44,n(0))
    save(45,f(0))
    b.label('checkPoints')
    save(46,at(pts,v(44)))
    b.emit(*height(v(46)),*v(46),op(73,5),op(1))
    need(v(44)+n(0)+[op(61,10)],'firstPoint')
    save(48,dist(v(46),v(47)))
    guard(v(48)+f(1)+[op(62,12)])
    guard(v(48)+f(160)+[op(62,11)])
    save(45,v(45)+v(48)+[op(40)])
    b.label('firstPoint')
    save(47,v(46))
    inc(44)
    need(v(44)+count+[op(60,7)],'checkPoints')
    guard(v(45)+f(20)+[op(62,12)])
    guard(v(45)+f(2400)+[op(62,11)])
    plans=v(2)+[op(10,28)]
    save(44,base)
    b.label('seenRoad')
    need(v(44)+invoke(plans,13)+[op(61,9)],'newRoad')
    save(45,invoke(at(plans,v(44)),54))
    inc(44)
    need(invoke(v(45),13)+n(1)+[op(39)]+count+[op(60,7)],'seenRoad')
    save(46,n(0))
    b.label('seenPoint')
    save(47,at(invoke(at(v(45),v(46)),29),n(0)))
    need(dist(v(47),at(pts,v(46)))+f(.1)+[op(62,9)],'seenRoad')
    inc(46)
    need(v(46)+invoke(v(45),13)+[op(60,7)],'seenPoint')
    guard(dist(invoke(invoke(invoke(v(45),11),29),11),invoke(pts,11))+f(.1)+[op(62,12)])
    b.jump('seenRoad',False)
    b.label('newRoad')

CONFIRMED,TIMEOUT=58,59
def rescue_slot():return slots()[-1]+1
def pending_slot():return rescue_slot()+1
