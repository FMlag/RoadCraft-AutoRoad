"""Co-op replication for legacy manual and multi-map crews. Existing replicated section array carries
a complete, ordered extension after the native sections of stock road zero.
The native handler iterates its own sections, never the length of the payload.
"""
from i18n_c54 import DISPLAY_VERSION
import zlib
from trial_c9 import op,field,call,Code,Script,constants,add_fields,check
from trial_c13 import named,MAX_POINTS
from catalog_c20 import LIMIT,KEY,SLOT,bind_window,string,close

import permissions_c46 as rights
ACT_TAKEOVER,ACT_HANDOVER,ACT_ABORT=rights.RESCUE_TAKEOVER,rights.RESCUE_HANDOVER,rights.RESCUE_ABORT
SYNC=7
TIMER,LAST=88,89 # manual manager after preview link

def slots(enhanced):
    if enhanced:
        from map_panel_c42 import COLOR
        return COLOR+1,COLOR+2
    return TIMER,LAST

def manager(raw,enhanced=False):
    timer,last=slots(enhanced)
    s=Script(raw)
    integer=named(s,'int')
    extra=[(timer,b'autoTimer',integer),
        (last,b'autoSnapshot',named(s,'RoadPlanPolyInfoNet'))]
    if enhanced:
        extra.extend([(last+1,b'autoNetRevision',integer),(last+2,b'autoNetKnown',integer),
                      (last+3,b'autoNetPending',named(s,'RoadPlanPolyInfoNet')),
                      (last+4,b'autoNetSession',named(s,'GameSession')),(last+5,b'autoNetOffset',integer),
                      (last+6,b'autoNetAnchor',named(s,'RoadPlan'))])
        extra.extend((i,name,integer) for i,name in zip(rights.slots(),(b'autoMemberPlan',b'autoMemberLevel',b'autoMemberEpoch')))
        extra.append((rights.rescue_slot(),b'autoMemberRescue',integer))
        pending=rights.pending_slot()
        extra.extend([(pending,b'autoAwaitingRoad',named(s,'DebugActivateBuildRoadWindow')),
                      (pending+1,b'autoAwaitTicks',integer),(pending+2,b'autoAwaitFrom',integer)])
    add_fields(s,b'RoadPlansManager',timer-1,extra)
    fn='UpdateRoadPlansState'
    c=s.original[fn].copy()
    check(c[-1]==op(22,1) and (len(c)>64 if enhanced else len(c)==64),'Unexpected plan tick')
    typ=named(s,'DebugActivateBuildRoadWindow')
    # Every two seconds. Run even if the native scan queue is still busy.
    original,c[1]=c[1],op(32,len(c))
    c.extend([op(6),op(10,timer),op(3,1),op(39),op(6),op(73,timer),op(1),
              op(6),op(10,timer),op(3,4),op(61,12),op(28,0)])
    skip=len(c)-1
    c.extend([op(3,0),op(6),op(73,timer),op(1),op(70,len(constants(s,fn))),op(3,SYNC),*call(73,1),op(1)])
    c[skip]=op(28,len(c))
    s.replace(fn,c+[original,op(32,2)],[field(1,5)+field(6,typ)])
    return s.encode()

def signature(catalog,level=None):
    prefix='AutoRoad/53/' if catalog.maps else 'AutoRoad/20/'
    return zlib.crc32((prefix+(level or catalog.level)+'\n'+'\n'.join(catalog.titles)).encode()) & 0x7fffff

def window(raw,catalog):
    s=Script(raw)
    fn='GetRoadPlan'
    c=s.original[fn]
    b=Code(s,len(constants(s,fn)))
    b.version=DISPLAY_VERSION
    b.emit(*c)
    b.words[1]=op(32,len(c))
    def n(i):return [op(3,i)]
    def v(i):return [op(6,-i)]
    def attr(o,k):return [*o,op(10,k)]
    def msg(o,k,*args):return [*o,*sum(reversed(args),[]),*call(k,len(args))]
    def count(o):return msg(o,13)
    def at(o,i):return msg(o,4,i)
    def add(o,i):b.emit(*msg(o,6,i),op(1))
    def plus(x,y):return x+y+[op(39)]
    def eq(x,y):return x+y+[op(60,7)]
    def lt(x,y):return x+y+[op(61,9)]
    def save(i,x):b.emit(*x,op(72,-i),op(1))
    def inc(i):save(i,plus(v(i),n(1)))
    failure='exit'
    def need(x,fail=None):b.emit(*x);b.jump(fail or failure)
    def valid(o):need(o+[op(2),op(60,8)])
    def go(k):b.jump(k,False)
    def bounded(x,lo,hi):
        need(x+n(lo)+[op(61,12)])
        need(x+n(hi)+[op(61,11)])
    def typ(name):return (b.constant(field(1,5)+field(6,named(s,name)))>>8)-0x800000
    def new(name):return [op(70,typ(name))]
    def slot():
        b.emit(*v(10),op(6),op(73,SLOT),op(1))
    def trace(message,number):
        text=b.constant(string(s,(f'RoadCraft AutoRoad {DISPLAY_VERSION} | net '+message+' ').encode()))
        b.emit(op(8),text,*number,op(66,typ('string')),op(41),op(7,1),op(3,1),op(16,493),op(1))
    def remember(k,x):b.emit(*x,*v(2),op(73,k),op(1))
    def lookup():
        save(12,msg(v(3),7,attr([op(6)],KEY),[op(2)]))
        valid(v(12))
        save(13,at(plans,physical))
        valid(v(13))
        need(eq(msg(v(12),57),v(13)))
        save(14,msg(v(13),54))
    # Local 1 session, 2 manager, 3 requests, 4 reactive, 5 native data,
    # 6 stock section count, 7 snapshot, 8 payload offset, 10 logical index.
    if catalog.maps:
        from smart_c11 import ERROR
        from settings_c32 import CARRY,ON_,OFF
        from takeover_c51 import manager_slots
        tk=manager_slots(True)
        plan,diff,epoch=rights.slots()
        extension=(rights.rescue_slot(),tk['state'],tk['meta'],tk['result'])
        # Locals 50..59 survive both passes through the guest decoder.
        # Commit exactly the scalars that passed validation, even if a
        # native callback has since refreshed the replicated object.
        def apply_meta():
            for i,k in enumerate((plan,diff,epoch,CARRY,None,*extension)):
                if k is not None:remember(k,v(50+i))
        need(eq([op(6,1)],n(rights.SUBMIT)),'notSubmit')
        b.emit(op(3,rights.DENIED),op(6),op(73,ERROR),op(1))
        go('startSync')
        b.label('notSubmit')
        need(eq([op(6,1)],n(rights.ASK)),'notAsk')
        go('startSync')
        b.label('notAsk')
    need(eq([op(6,1)],n(SYNC)),'normal')
    b.label('startSync')
    root=b.constant(constants(s,'GetPlansManager')[0])
    def glob(name):return msg([op(9,(root>>8)-0x800000)],13,[op(5,typ(name))])
    save(1,glob('GameSession'))
    valid(v(1))
    need(msg(v(1),234)+[op(33)])
    timer,last=slots(bool(catalog.maps))
    if catalog.maps:
        from settings_c32 import recognise
        save(32,msg(v(1),204))
        def found(k,m):
            check(m.base>0,'Missing replicated road')
            save(33,n(m.base))
            save(34,n(signature(catalog,m.level)))
        recognise(catalog,lambda x:b.constant(string(s,x)),b.emit,b.jump,b.label,v(32),found,'exit','syncMap')
        base,stamp=v(33),v(34)
    else:
        need(eq(msg(v(1),204),[b.constant(string(s,catalog.level.encode()))]))
        base,stamp=n(catalog.base),n(signature(catalog))
    save(2,msg(v(1),246))
    valid(v(2))
    failure='return'
    if catalog.maps:
        from controls_c19 import SEQ
        pending=rights.pending_slot()
        draft=attr(v(2),pending)
        points=attr(draft,52)
        def feedback(error):
            b.emit(*n(error),*draft,op(73,ERROR),op(1))
            b.emit(*plus(attr(draft,SEQ),n(1)),*draft,op(73,SEQ),op(1))
            remember(pending,[op(2)])
    revision=attr(v(2),last+1)
    known=attr(v(2),last+2)
    plans=attr(v(2),28)
    physical=plus(v(10),base)
    if catalog.maps:
        # Keep the identity of the room, not that of the mutable snapshot.
        # Clear an old guest before a missing anchor or bad packet can exit.
        from map_panel_c42 import EDIT,STAMP,SELECTED
        from preview_c14 import DROP
        from relay_c16 import LINK
        previous=attr(v(2),last+4)
        priorRoad=attr(v(2),last+6)
        need(msg(v(1),233)+[op(33)],'roomReady')
        # A nonzero offset marks a bound guest (-1 when no continuation
        # has been scheduled). Validate submissions too, before commands().
        need(eq([op(6,1)],n(SYNC))+[op(33)],'roomProbe')
        need(attr(v(2),last+5)+n(0)+[op(60,8)],'roomReady')
        b.label('roomProbe')
        save(46,[op(2)])
        need(lt(n(0),count(plans)),'roomCheck')
        need(at(plans,n(0))+[op(2),op(60,8)],'roomCheck')
        need(attr(at(plans,n(0)),24)+[op(2),op(60,8)],'roomCheck')
        save(46,at(plans,n(0)))
        b.label('roomCheck')
        need(previous+[op(2),op(60,8)],'roomBind')
        need(eq(previous,v(1)),'roomReset')
        need(eq(priorRoad,v(46)),'roomReset')
        go('roomReady')
        b.label('roomReset')
        edit=attr(v(2),EDIT)
        need(edit+[op(2),op(60,8)],'noEdit')
        b.emit(*msg(edit,73,n(DROP)),op(1))
        b.label('noEdit')
        # Quarantine the old packet by identity. A reused anchor may
        # still expose the previous room's grant for several sync cycles.
        need(attr(v(2),last+3)+[op(2),op(60,8)],'oldPacket')
        remember(last,attr(v(2),last+3))
        b.label('oldPacket')
        remember(last+1,n(-1))
        for k in (pending,EDIT,LINK+1,last+3):remember(k,[op(2)])
        for k in (pending+1,pending+2,plan,diff,epoch,CARRY,*extension,last+2):
            remember(k,n(15 if k==tk['meta'] else 0))
        for k in (STAMP,SELECTED):remember(k,n(-1))
        b.label('roomBind')
        remember(last+5,n(-1))
        remember(last+4,v(1))
        remember(last+6,v(46))
        b.label('roomReady')
    need(count(plans)+base+[op(61,12)])
    need(count(plans)+plus(base,n(LIMIT))+[op(61,11)])
    anchor=at(plans,n(0))
    if catalog.maps:
        # Keep the anchor through mailbox processing. Local 53 becomes
        # the difficulty column only after both native reads below.
        save(53,anchor)
        anchor=v(53)
    valid(anchor)
    valid(attr(anchor,24))
    if catalog.maps:rights.commands(b,stamp,base,anchor)
    save(3,glob('InfrastructureRequestSystem'))
    valid(v(3))
    save(3,msg(msg(v(3),10),15))
    save(4,attr(attr(anchor,24),5))
    valid(v(4))
    save(5,msg(v(4),7))
    valid(v(5))
    save(6,count(msg(anchor,54)))
    old=attr(v(5),4)
    data=attr(v(7),4)
    need(count(old)+v(6)+[op(61,12)])
    save(10,n(0))
    start=plus(v(6),n(1)) if catalog.maps else v(6)
    save(8,start)
    save(9,msg(v(1),233))
    need(v(9),'receive')
    need(msg(msg(v(1),208),42))
    if not catalog.maps:need(lt(base,count(plans)))
    if catalog.maps:
        save(37,plus(revision,n(1)))
        need(lt(v(37),n(8000000)),'wrap')
        go('revisionReady')
        b.label('wrap')
        save(37,n(1))
        b.label('revisionReady')
    save(7,new('RoadPlanPolyInfoNet'))
    save(11,n(0))
    b.label('copyStock')
    need(lt(v(11),v(6)),'authority' if catalog.maps else 'road')
    add(data,at(old,v(11)))
    inc(11)
    go('copyStock')
    if catalog.maps:
        # Keep rights in a separate record so a room with no custom roads
        # can advertise its first grant. Never change stock section indices.
        b.label('authority')
        save(16,new('RoadPlanCompactPolyData'))
        add(data,v(16))
        meta=attr(v(16),4)
        for value in (stamp,attr(v(2),plan),attr(v(2),diff),attr(v(2),epoch),attr(v(2),CARRY)):
            add(meta,value)
        add(meta,count(plans)+base+[op(43)])
        for k in extension:add(meta,attr(v(2),k))
        # C53 sends an integer host marker in the final column. Only the
        # host can start a lease. No guest reads the marker after validation.
        save(43,n(0))
        need(eq(attr(v(2),tk['state']),n(0))+[op(33)],'peerReady')
        save(43,n(1))
        b.label('peerReady')
        add(meta,v(43))
        go('road')
    b.label('receive')
    if catalog.maps:
        need(eq(revision,n(-1)),'fresh')
        need(v(5)+attr(v(2),last)+[op(60,8)])
        remember(last,[op(2)])
        remember(last+1,n(0))
        b.label('fresh')
    need(lt(v(6),count(old)))
    if not catalog.maps:need(v(5)+attr(v(2),last)+[op(60,8)])
    save(7,v(5))
    # Validate the entire extension before creating the first request. Reuse
    # the decoder, but skip registration and progress updates on pass one.
    if catalog.maps:
        need(count(old)+plus(start,n(LIMIT*MAX_POINTS))+[op(61,11)])
        save(42,at(old,v(6)))
        valid(v(42))
        metadata=attr(v(42),4)
        valid(metadata)
        need(eq(count(metadata),n(7+len(extension))))
        need(eq(at(metadata,n(0)),stamp))
        for i,high in enumerate((1,1,7999999,2,LIMIT,1,5,15,15,1)):
            target=36 if i==4 else 50+i
            save(target,at(metadata,n(i+1)))
            bounded(v(target),0,high)
        need(eq(count(old),start),'hasRoads')
        need(eq(v(36),n(0)))
        need(eq(count(plans),base))
        remember(last,v(5))
        remember(last+3,[op(2)])
        remember(last+2,n(0))
        go('commitMeta')
        b.label('hasRoads')
        save(35,n(1))
    b.label('road')
    need(lt(v(10),n(LIMIT)),'finish')
    if catalog.maps:
        need(v(9),'checkPass')
        need(lt(physical,count(plans)),'finish')
        go('bindSlot')
        b.label('checkPass')
        need(lt(v(8),count(data)),'finish')
        need(eq(v(35),n(1))+[op(33)],'read')
        b.label('bindSlot')
    slot()
    bind_window(b,catalog)
    need(v(9),'read')
    if not catalog.maps:need(lt(physical,count(plans)),'finish')
    if catalog.maps:
        # Keep a previously verified physical slot even if completion has
        # detached the request. Never adopt an unknown road by index.
        save(13,at(plans,physical))
        valid(v(13))
        save(12,msg(v(3),7,attr([op(6)],KEY),[op(2)]))
        save(17,n(1))
        need(v(12)+[op(2),op(60,8)],'retired')
        need(msg(v(12),32)+[op(33)],'hostGeometry')
        need(eq(msg(v(12),57),v(13)))
        save(17,n(0))
        go('hostGeometry')
        b.label('retired')
        need(lt(v(10),known))
        b.label('hostGeometry')
        save(14,msg(v(13),54))
        valid(v(14))
    else:lookup()
    save(15,count(v(14)))
    bounded(v(15),1,MAX_POINTS-1)
    save(16,new('RoadPlanCompactPolyData'))
    header=attr(v(16),4)
    if catalog.maps:
        save(48,header)
        header=v(48)
    add(data,v(16))
    for value in (stamp,v(10),v(15)):add(header,value)
    if not catalog.maps:
        save(17,n(0))
        need(msg(v(12),32),'isOpen')
        save(17,n(1))
        b.label('isOpen')
    add(header,v(17))
    if catalog.maps:
        add(header,count(plans)+base+[op(43)])
        add(header,v(37))
    save(18,n(0))
    save(19,v(17))
    integer,real=typ('int'),typ('float')
    thousand=b.number(1000.)
    b.label('encode')
    need(lt(v(18),v(15)),'endPoint')
    save(20,at(v(14),v(18)))
    save(21,at(msg(v(20),29),n(0)))
    if catalog.maps:need(eq(v(17),n(0)),'xyz')
    add(data,msg(v(20),37))
    go('xyz')
    b.label('endPoint')
    save(21,msg(msg(msg(v(14),11),29),11))
    b.label('xyz')
    for axis in (4,5,6):
        save(22,attr(v(21),axis)+[thousand,op(47),op(66,integer)])
        add(header,v(22))
        save(19,plus(v(19),v(22)))
    inc(18)
    need(lt(v(15),v(18)),'encode')
    add(header,v(19))
    go('next')
    if catalog.maps:failure='reject'
    b.label('read')
    need(lt(v(8),count(data)),'finish')
    if catalog.maps:
        # Locate the next missing append-only slot during preflight. Pass two
        # can jump straight there without replaying all previous surfaces.
        need(eq(physical,count(plans)),'offsetKnown')
        save(41,v(8))
        b.label('offsetKnown')
    save(16,at(data,v(8)))
    valid(v(16))
    if catalog.maps:save(48,attr(v(16),4))
    valid(header)
    inc(8)
    offset=6 if catalog.maps else 4
    bounded(count(header),offset+7,offset+1+3*MAX_POINTS)
    need(eq(at(header,n(0)),stamp))
    need(eq(at(header,n(1)),v(10)))
    save(15,at(header,n(2)))
    bounded(v(15),1,MAX_POINTS-1)
    need(eq(count(header),plus(n(offset+4),plus(v(15),plus(v(15),v(15))))))
    save(17,at(header,n(3)))
    bounded(v(17),0,1)
    save(19,v(17))
    if catalog.maps:
        # A truncated packet can otherwise end on a perfectly valid road boundary.
        need(eq(v(10),n(0)),'countKnown')
        need(eq(v(36),at(header,n(4))))
        save(37,at(header,n(5)))
        bounded(v(37),1,7999999)
        # Native replication can update an existing object in place.
        need(eq(v(35),n(1)),'revisionChecked')
        need(eq(v(37),revision),'revisionChecked')
        need(eq(v(5),attr(v(2),last)),'revisionChecked')
        need(eq(plus(base,v(36)),count(plans)),'revisionChecked')
        go('return')
        b.label('revisionChecked')
        bounded(v(36),1,LIMIT)
        # Reuse the preflight only for a continuation of the very same
        # packet. Validate this road's header and coordinates again. A new
        # revision, resized packet or fresh object falls back to preflight.
        need(eq(v(35),n(1)),'countKnown')
        need(eq(v(5),attr(v(2),last+3)),'countKnown')
        need(eq(v(37),revision),'countKnown')
        need(eq(n(0)+count(data)+[op(43)],known),'countKnown')
        need(lt(count(plans),plus(base,v(36))),'countKnown')
        save(10,count(plans)+base+[op(43)])
        save(8,attr(v(2),last+5))
        need(lt(v(6),v(8)))
        need(lt(v(8),count(data)))
        save(35,n(2))
        go('road')
        b.label('countKnown')
        need(eq(at(header,n(4)),v(36)))
        need(eq(at(header,n(5)),v(37)))
        need(eq(v(17),n(0)),'payloadReady')
    need(plus(v(8),v(15))+count(data)+[op(61,11)])
    b.label('payloadReady')
    save(18,n(offset))
    pts=attr([op(6)],52)
    b.emit(*msg(pts,22),op(1))
    if catalog.maps:
        # Validate once; materialise vectors only for newly joined slots.
        need(eq(v(35),n(1)),'buildCheck')
        b.label('checksum')
        save(22,at(header,v(18)))
        bounded(v(22),-2000000,2000000)
        save(19,plus(v(19),v(22)))
        inc(18)
        need(eq(plus(v(18),n(1)),count(header)),'checksum')
        need(eq(at(header,v(18)),v(19)))
        need(eq(v(17),n(0)),'next')
        go('validateSections')
        b.label('buildCheck')
        need(eq(physical,count(plans)),'existing')
    b.label('decode')
    for axis in (23,24,25):
        save(22,at(header,v(18)))
        bounded(v(22),-2000000,2000000)
        save(19,plus(v(19),v(22)))
        save(axis,v(22)+[op(66,real),thousand,op(50)])
        inc(18)
    point=[op(8),*v(25),*v(24),*v(23),op(7,3),op(3,3),op(16,72)]
    add(pts,point)
    need(eq(plus(v(18),n(1)),count(header)),'decode')
    need(eq(at(header,v(18)),v(19)))
    if catalog.maps:trace('create slot',v(10))
    need(eq(physical,count(plans)),'existing')
    b.emit(op(4,1),op(6),op(73,56),op(1),op(6),*call(80),op(1),op(4,0),op(6),op(73,56),op(1))
    need(eq(plus(physical,n(1)),count(plans)))
    if catalog.maps:
        # One native EndEdit per manager tick. Leave the snapshot uncommitted
        # until every slot exists and progress has been applied. Ask for the
        # next tick in 500 ms, then resume the usual two-second cadence.
        remember(timer,n(3))
        remember(last+3,[op(2)])
        need(lt(plus(v(10),n(1)),v(36)),'exit')
        remember(last+3,v(5))
        # Pending and committed snapshots are mutually exclusive. Keep
        # their revision in one slot. Negative known means pending size,
        # never a valid count of roads or a trusted host-side index.
        remember(last,[op(2)])
        remember(last+1,v(37))
        remember(last+2,n(0)+count(data)+[op(43)])
        need(eq(v(17),n(0)),'closedOffset')
        remember(last+5,plus(v(8),v(15)))
        go('exit')
        b.label('closedOffset')
        remember(last+5,v(8))
        go('exit')
    b.label('existing')
    if catalog.maps:
        # A receipt is the authoritative geometry itself. Compare every
        # horizontal knot in a newly replicated slot, after preflight.
        need(draft+[op(2),op(60,8)],'unrelated')
        need(physical+attr(v(2),pending+2)+[op(61,12)],'unrelated')
        need(eq(count(points),plus(v(15),n(1))),'unrelated')
        save(43,n(0));save(44,n(offset))
        b.label('matchPoint')
        for axis in (4,6):
            save(45,attr(at(points,v(43)),axis)+[thousand,op(47),op(66,integer)])
            save(46,at(header,v(44))+v(45)+[op(43)])
            need(v(46)+n(-100)+[op(61,12)],'unrelated')
            need(v(46)+n(100)+[op(61,11)],'unrelated')
            save(44,plus(v(44),n(2 if axis==4 else 1)))
        inc(43)
        need(eq(v(43),count(points)),'matchPoint')
        b.emit(*msg(points,22),op(1))
        feedback(rights.CONFIRMED)
        b.mark('member road confirmed')
        b.label('unrelated')
        need(eq(v(17),n(1)),'liveRequest')
        save(12,msg(v(3),7,attr([op(6)],KEY),[op(2)]))
        need(v(12)+[op(2),op(60,8)],'next')
        need(msg(v(12),32)+[op(33)],'next')
        save(13,at(plans,physical))
        valid(v(13))
        need(eq(msg(v(12),57),v(13)))
        go('deactivate')
        b.label('liveRequest')
        save(38,plus(v(8),v(15)))
        save(12,msg(v(3),7,attr([op(6)],KEY),[op(2)]))
        need(v(12)+[op(2),op(60,8)],'skipProgress')
        need(msg(v(12),32)+[op(33)],'skipProgress')
        save(13,at(plans,physical))
        valid(v(13))
        need(eq(msg(v(12),57),v(13)),'skipProgress')
        save(14,msg(v(13),54))
        need(eq(count(v(14)),v(15)),'skipProgress')
    else:
        lookup()
        need(eq(count(v(14)),v(15)))
    b.label('validateSections')
    if catalog.maps:
        need(eq(v(35),n(0)),'scanRuns')
        save(39,n(0))
    save(26,new('RoadPlanPolyInfoNet'))
    b.label('scanRuns')
    save(18,n(0))
    b.label('sections')
    need(lt(v(18),v(15)),'apply')
    save(27,at(data,v(8)))
    indices,states=attr(v(27),4),attr(v(27),5)
    if catalog.maps:need(eq(v(35),n(1)),'checkedRuns')
    valid(v(27))
    valid(indices)
    valid(states)
    need(eq(count(indices),count(states)))
    bounded(count(indices),1,4096)
    save(28,n(-1))
    save(29,n(0))
    b.label('runs')
    need(lt(v(28),at(indices,v(29))))
    save(28,at(indices,v(29)))
    bounded(at(states,v(29))+[op(66,integer)],-1,2)
    inc(29)
    need(eq(v(29),count(indices)),'runs')
    if catalog.maps:need(eq(v(35),n(0)),'validated')
    if catalog.maps:
        b.label('checkedRuns')
        save(28,msg(indices,11))
    need(eq(plus(v(28),n(1)),count(msg(at(v(14),v(18)),33))),'skipProgress' if catalog.maps else 'return')
    if catalog.maps:
        # A freshly constructed road often already has the exact uniform
        # surface. Avoid the native per-cell change handler in that case.
        need(eq(v(39),n(0)),'includeSection')
        need(eq(count(indices),n(1)),'surfaceChanged')
        save(40,msg(at(v(14),v(18)),37))
        need(eq(count(attr(v(40),5)),n(1)),'surfaceChanged')
        need(eq(at(attr(v(40),5),n(0)),at(states,n(0))),'surfaceChanged')
        go('includeSection')
        b.label('surfaceChanged')
        save(39,n(1))
        b.label('includeSection')
    add(attr(v(26),4),v(27))
    b.label('validated')
    inc(18)
    inc(8)
    go('sections')
    b.label('apply')
    if catalog.maps:need(eq(v(35),n(0)),'next')
    if catalog.maps:need(eq(v(39),n(1)),'next')
    need(msg(v(12),32)+[op(33)],'next')
    b.emit(*msg(v(13),87,v(26)),op(1))
    need(eq(v(17),n(1)),'next')
    b.label('deactivate')
    close(b,v(12),v(13),v(2),'remote')
    if catalog.maps:
        go('next')
        b.label('skipProgress')
        trace('skipped progress slot',v(10))
        save(8,v(38))
    failure='return'
    b.label('next')
    inc(10)
    go('road')
    b.label('finish')
    need(v(9),'received')
    # Compare only the extension. Stock owns the prefix and may have
    # replaced the complete object between ticks. Republish after that.
    need(eq(count(data),count(old)),'publish')
    save(30,v(6))
    b.label('compareSections')
    need(lt(v(30),count(data)))
    save(45,at(old,v(30)))
    save(46,at(data,v(30)))
    for k in (4,5):
        # Compare each pair of arrays once fetched, not once per element.
        save(43,attr(v(45),k))
        save(44,attr(v(46),k))
        old_values,new_values=v(43),v(44)
        need(eq(count(old_values),count(new_values)),'publish')
        save(31,n(0))
        b.label(f'compare{k}')
        need(lt(v(31),count(new_values)),f'equal{k}')
        if catalog.maps and k==4:
            # Only headers have empty states. Ignore the proposed revision
            # while deciding whether the snapshot actually changed.
            need(eq(v(30),v(6))+[op(33)],'compareValue')
            need(eq(v(31),n(5)),'compareValue')
            need(eq(count(attr(v(46),5)),n(0)),'compareValue')
            go('equalValue')
            b.label('compareValue')
        need(eq(at(old_values,v(31)),at(new_values,v(31))),'publish')
        if catalog.maps and k==4:b.label('equalValue')
        inc(31)
        go(f'compare{k}')
        b.label(f'equal{k}')
    inc(30)
    go('compareSections')
    b.label('publish')
    b.emit(*msg(v(4),4,v(7)),op(1))
    if catalog.maps:
        remember(last+1,v(37))
        need(eq(known,v(10))+[op(33)],'return')
        remember(last+2,v(10))
        trace('published roads',v(10))
    go('return')
    if catalog.maps:
        b.label('reject')
        remember(last+3,[op(2)])
        trace('rejected slot',v(10))
        go('return')
        failure='reject'
    b.label('received')
    need(eq(v(8),count(data)))
    if catalog.maps:
        need(eq(v(10),v(36)))
        b.label('commitMeta')
        apply_meta()
        need(lt(n(0),v(36)),'return')
        need(eq(v(35),n(1)),'applied')
        need(physical+count(plans)+[op(61,12)])
        save(35,n(0))
        need(lt(count(plans),physical),'allCreated')
        save(8,v(41))
        save(10,count(plans)+base+[op(43)])
        go('road')
        b.label('allCreated')
        save(8,start)
        save(10,n(0))
        go('road')
        b.label('applied')
    need(eq(physical,count(plans)))
    b.emit(*v(5),*v(2),op(73,last),op(1))
    if catalog.maps:
        remember(last+1,v(37))
        remember(last+3,[op(2)])
        need(eq(known,v(10))+[op(33)],'return')
        remember(last+2,v(10))
        from key_c26 import LIST,REFILTER,REFRESH
        from relay_c16 import LINK
        view=attr(v(2),LINK+2+LIST)
        need(view+[op(2),op(60,8)],'notViewing')
        need(msg(view,21),'notViewing')
        b.emit(op(3,1),*view,op(73,REFRESH),op(1))
        b.emit(*msg(view,REFILTER),op(1))
        trace('refreshed roads',v(10))
        go('return')
        b.label('notViewing')
        trace('received roads',v(10))
    b.label('return')
    if catalog.maps:
        # Charge once after geometry matching, including unchanged snapshots.
        # EndEdit exits directly: its 500 ms continuation completes this cycle.
        need(eq([op(6,1)],n(SYNC)),'exit')
        need(draft+[op(2),op(60,8)],'exit')
        need(msg(v(1),233)+[op(33)],'expired')
        remember(pending+1,plus(attr(v(2),pending+1),n(1)))
        need(lt(attr(v(2),pending+1),n(12))+[op(33)],'exit')
        b.label('expired')
        feedback(rights.TIMEOUT)
        b.mark('member road unconfirmed')
    b.label('exit')
    b.emit(op(2),op(21,2))
    b.label('normal')
    b.emit(c[1],op(32,2))
    b.finish(fn)
    return s.encode()
