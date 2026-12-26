"""Private draft actions, polled on the stock map update while a draft is visible."""
from trial_c9 import op
from smart_c11 import STATUS,ERROR,PENDING
from corridor_c12 import WAYS,NEAR

HELD,UNDO,DRAG,HIST,INTENT,NUM,DIST,SEQ=range(94,102)
DIRTY,SLEEP=104,105
VIEWER,CLOCK,PRE,NWAYS=range(109,113)
LAYOUT=[(HELD,b'autoHeld',43),(UNDO,b'autoUndo',43),(DRAG,b'autoDrag',43),
        (HIST,b'autoHistory',None),(INTENT,b'autoIntent',43),(NUM,b'autoNumber',43),
        (DIST,b'autoDistance',43),(SEQ,b'autoSequence',43)]
MOUSE_DEPTH=20                  # room for all 12 anchors plus several adjustments
DEPTH=5                         # undo steps, three arrays each: points, waypoints, numbers
EDGE=5.                         # metres around both ends where a released key never edits
CANCELLED=2                     # HELD after Backspace, until the key is let go
AT_END,AT_START,DROPPED=25,26,35
# Scratch 132..135 are live only from a confirmed edit to its successful render.
def snapshot(ui):
    b,v,n,save=ui.b,ui.v,ui.n,ui.save
    tag=str(len(b.words)) if ui.mouse else ''
    save(132,[ui.vectors])
    save(133,n(0))
    b.label('rememberPoint'+tag)
    ui.require(v(133)+ui.count+[op(61,9)],'remembered'+tag)
    b.emit(*ui.invoke(v(132),6,ui.invoke(ui.pts,4,v(133))),op(1))
    save(133,v(133)+n(1)+[op(39)])
    ui.go('rememberPoint'+tag)
    b.label('remembered'+tag)
    save(134,ui.get(STATUS))
    save(135,ui.get(86))

def commit(ui):
    """Share the mouse history writer across all five successful edit paths."""
    if not ui.mouse:return _commit(ui)
    if not hasattr(ui,'commit_paths'):ui.commit_paths=[]
    key=len(ui.commit_paths)
    ui.commit_paths.append('historyDone%d'%key)
    ui.save(145,ui.n(key))
    ui.go('historyPush')
    ui.b.label(ui.commit_paths[-1])

def history_writer(ui):
    if not getattr(ui,'commit_paths',None):return
    from mouse_c25 import LAST,DELETED
    from room_c37 import RAW_START,SHOWN_START
    ui.b.label('historyPush')
    # A targeted deletion starts a new branch. No subsequent right click
    # should bring back the removed pin or a snapshot containing it.
    ui.require(ui.get(LAST)+ui.n(-DELETED)+[op(60,7)],'historyKeep')
    for slot in (HIST,RAW_START,SHOWN_START):ui.put(slot,[op(2)])
    ui.go('historyDispatch')
    ui.b.label('historyKeep')
    _commit(ui)
    ui.b.label('historyDispatch')
    for k,path in enumerate(ui.commit_paths[:-1]):
        ui.require(ui.v(145)+ui.n(k)+[op(60,8)],path)
    ui.go(ui.commit_paths[-1])

def _commit(ui):
    b,v,n,save,get,require,go,invoke=ui.b,ui.v,ui.n,ui.save,ui.get,ui.require,ui.go,ui.invoke
    tag=str(len(b.words))
    real=lambda x:x+[ui.real]
    def push(x):b.emit(*invoke(v(141),6,x),op(1))
    save(141,[ui.lanes])
    save(142,n(0))
    require(get(HIST)+[op(2),op(60,8)],'histNew'+tag)
    require(invoke(get(HIST),13)+n(3*(MOUSE_DEPTH if ui.mouse else DEPTH))+[op(61,12)],'histCopy'+tag)
    save(142,n(3))
    b.label('histCopy'+tag)
    require(v(142)+invoke(get(HIST),13)+[op(61,9)],'histNew'+tag)
    push(invoke(get(HIST),4,v(142)))
    save(142,v(142)+n(1)+[op(39)])
    go('histCopy'+tag)
    b.label('histNew'+tag)
    push(v(132))
    save(143,[ui.vectors])
    require(get(WAYS)+[op(2),op(60,8)],'histWays'+tag)
    save(143,get(WAYS))
    b.label('histWays'+tag)
    push(v(143))
    save(144,[ui.vectors])
    for row in ((v(134),v(135),get(93)),(get(102),get(103),n(0))):
        b.emit(*invoke(v(144),6,ui.native(72,*(real(x) for x in row))),op(1))
    push(v(144))
    ui.put(HIST,v(141))

def pop(ui,empty):
    b,v,n,save,get,put,require,go,invoke=ui.b,ui.v,ui.n,ui.save,ui.get,ui.put,ui.require,ui.go,ui.invoke
    require(get(HIST)+[op(2),op(60,8)],empty)
    save(142,invoke(get(HIST),13)+n(3)+[op(43)])
    require(v(142)+n(0)+[op(61,12)],empty)
    part=lambda k:invoke(get(HIST),4,v(142)+n(k)+[op(39)])
    ui.clear()
    save(143,part(0))
    save(133,n(0))
    b.label('undoCopy')
    require(v(133)+invoke(v(143),13)+[op(61,9)],'undoDone')
    ui.add(invoke(v(143),4,v(133)))
    save(133,v(133)+n(1)+[op(39)])
    go('undoCopy')
    b.label('undoDone')
    put(WAYS,part(1))
    save(144,part(2))
    for slot,row,axis in ((STATUS,0,4),(86,0,5),(93,0,6),(102,1,4),(103,1,5)):
        put(slot,invoke(v(144),4,n(row))+[op(10,axis),ui.integer])
    save(141,[ui.lanes])
    save(133,n(0))
    b.label('undoTrim')
    require(v(133)+v(142)+[op(61,9)],'undoTrimmed')
    b.emit(*invoke(v(141),6,invoke(get(HIST),4,v(133))),op(1))
    save(133,v(133)+n(1)+[op(39)])
    go('undoTrim')
    b.label('undoTrimmed')
    put(HIST,v(141))
    require(v(142)+n(0)+[op(60,7)],'undoKept')
    put(HIST,[op(2)])
    b.label('undoKept')

def enable(ui,on):
    if ui.mouse and on:
        from mouse_c25 import buttons
        buttons(ui)
    for slot in (31,32):
        label=f'hold{slot}_{len(ui.b.words)}'
        ui.require(ui.get(slot)+[op(2),op(60,8)],label)
        ui.b.emit(*ui.invoke(ui.get(slot),10,[op(4,int(on))]),op(1))
        ui.b.label(label)
    if not on:
        for slot in (HELD,UNDO,DRAG):ui.put(slot,ui.n(0))
    if ui.mouse:
        from mouse_c25 import MODE,lock
        from marks_c33 import RESUME
        ui.put(MODE,ui.n(int(on)))
        ui.put(RESUME,ui.n(0))
        from glow_c35 import GOAL
        ui.put(GOAL,[op(2)])
        if not on:lock(ui,False)

def nearest(ui,point,out,tag):
    """Local out: one-based number of the closest waypoint within NEAR, or 0."""
    b,v,n,save,require,go,invoke=ui.b,ui.v,ui.n,ui.save,ui.require,ui.go,ui.invoke
    save(out,n(0))
    save(145,ui.f(NEAR))
    save(146,n(0))
    ways=ui.get(WAYS)
    require(ways+[op(2),op(60,8)],tag+'Known')
    b.label(tag+'Scan')
    require(v(146)+invoke(ways,13)+[op(61,9)],tag+'Known')
    save(147,ui.dist(point,invoke(ways,4,v(146))))
    save(146,v(146)+n(1)+[op(39)])
    require(v(145)+v(147)+[op(62,12)],tag+'Scan')
    save(145,v(147))
    save(out,v(146))
    go(tag+'Scan')
    b.label(tag+'Known')

def poll(ui):
    b,n,v,save,get,put,require,go,invoke=ui.b,ui.n,ui.v,ui.save,ui.get,ui.put,ui.require,ui.go,ui.invoke
    valid=lambda x:x+[op(2),op(60,8)]
    eq=lambda x,y:x+y+[op(60,7)]
    require(valid(get(31)),'ordinaryPreview')
    require(valid(get(32)),'ordinaryPreview')
    require(invoke(get(32),7),'undoUp')
    require(eq(get(UNDO),n(0)),'return')
    put(UNDO,n(1))
    put(DIRTY,n(1))
    put(DRAG,n(0))
    put(90,n(0))
    put(89,[op(2)])
    ui.kill('undoClean')
    # While a key is held, Backspace only drops that edit. The history stays.
    require(eq(get(HELD),n(1)),'undoPending')
    put(HELD,n(CANCELLED))
    put(PENDING,[op(2)])
    put(ERROR,n(DROPPED))
    go('return')
    b.label('undoPending')
    require(valid(get(PENDING)),'undoHistory')
    put(PENDING,[op(2)])
    put(ERROR,n(0))
    go('return')
    b.label('undoHistory')
    pop(ui,'return')
    put(ERROR,n(0))
    go('return')
    b.label('undoUp')
    put(UNDO,n(0))
    require(invoke(get(31),7),'editUp')
    require(eq(get(HELD),n(0)),'ordinaryPreview')
    put(DRAG,n(0))
    def cursor():
        cam=v(2)+[op(10,22)]
        require(invoke(cam,35)+[op(33)],'return')
        save(71,invoke(cam,31))
        require(valid(v(71)),'return')
        require(invoke(v(71),8),'return')
        save(4,invoke(invoke(v(71),6),8))
    cursor()
    put(HELD,n(1))
    put(DIRTY,n(1))
    put(ERROR,n(0))
    put(PENDING,[op(2)])
    put(90,n(0))
    nearest(ui,v(4),133,'drag')
    put(DRAG,v(133))
    go('ordinaryPreview')
    b.label('editUp')
    require(eq(get(HELD),n(1)),'editIdle')
    put(HELD,n(0))
    put(DIRTY,n(1))
    save(119,get(DRAG))
    put(DRAG,n(0))
    put(89,[op(2)])
    put(90,n(0))
    cursor()
    save(5,ui.native(953))
    require(valid(v(5)),'noTerrain')
    b.emit(*ui.height(v(4)),*v(4),op(73,5),op(1))
    # Letting go only edits. Both ends are closed to it, submitting takes two presses of F.
    for index,end,label in ((0,n(0),'edgeStart'),(1,None,'edgeEnd')):
        require(n(index)+ui.count+[op(61,9)],'edgeFree')
        point=invoke(ui.pts,4,end) if end else invoke(ui.pts,11)
        require(ui.dist(point,v(4))+ui.f(EDGE)+[op(62,10)],label)
    b.label('edgeFree')
    put(PENDING,v(4))
    go('confirm')
    for label,code in (('edgeStart',AT_START),('edgeEnd',AT_END)):
        b.label(label)
        put(PENDING,[op(2)])
        put(ERROR,n(code))
        go('return')
    b.label('editIdle')
    put(HELD,n(0))
    b.label('ordinaryPreview')
