"""Room for the machines beside the road, and roads that end at an existing highway.

The road is 3.2 m wide, a dozer blade or a paver about twice that. Up to C36 rocks were only
counted, and only on the road itself. Here the finished curve is walked with a box as wide as
the machines, and a point next to a rock moves sideways when that leaves fewer boxes blocked.
Clicked points and both ends never move.
"""
import math
from trial_c9 import op,field

WIDE,TIGHT=6.4,4.8              # metres. The first is what we want, the second is worth twice as much
STEP,STEPS=1.5,4                # sideways, both sides: up to 6 m
PIECES,FINE=4,3                 # boxes per section, ground samples per box
ROUNDS=2                        # a rock between two points may need both to move, one after the other
BUDGET=4000                     # box questions per route
MOVED,COPY,NODE,TRY,SCORE,LEAST,HOME,SIDE,BEST,LEGNO=range(220,230)     # locals
TICK,LASTP,HERE,DIR,TA,TB,LEN,BOX,ASKED,WHO,TOP,LEAN,OLDTOP,OLDLEAN,PX,WIDTH=range(230,246)
SNAPR,SNAPA,SNAP,SNAPD,SNAPM,_,SNAPL=range(246,253)
CACHED=219
FIRST,LAST,SHORT,ORIGINAL,RADIUS,ROUND,DEPTH=range(246,253)  # reused after snapping
COUNT=253                       # minimum local count for clearance and snapping
SNAPS=(4.,8.,12.,16.,20.,24.,28.,32.,36.)
AROUND=16
BEHIND,LOOK=100.,8              # metres a spot counts as farther when the zone lies between it and the start; steps of 5 m looked at
LEVEL=.3                        # slope around the spot, 4 m to each side

def box(s,b,f,invoke,native,save):
    """Words that ask for a physical tree or rock in a box between two points on the ground."""
    from trial_c13 import named
    from hazard_c16 import LOW,HIGH
    idx=(b.constant(field(1,5)+field(6,named(s,'Obb')))>>8)-0x800000
    v=lambda i:[op(6,-i)]
    do=lambda x:b.emit(*x,op(1))
    def ask(p,q,width,perp,offset):
        save(DIR,invoke(v(q),15,v(p)))
        b.emit(*f(0),*v(DIR),op(73,5),op(1))
        save(LEN,invoke(v(DIR),29))
        save(DIR,invoke(v(DIR),19))
        save(PX,invoke(perp(v(DIR)),16,f(-1)))      # right, up, forward: a proper rotation
        save(BOX,[op(70,idx)])
        do(invoke(v(BOX),15,v(PX)))
        do(invoke(v(BOX),16,native(72,f(0),f(1),f(0))))
        do(invoke(v(BOX),17,v(DIR)))
        do(invoke(v(BOX),31,native(72,width,f(HIGH),v(LEN))))
        save(PX,offset(v(p),v(PX),width+f(-.5)+[op(47)]))
        b.emit(*v(p),op(10,5),*f(LOW),op(40),*v(PX),op(73,5),op(1))
        do(invoke(v(BOX),30,v(PX)))
        return native(418,v(BOX),f(.5),[op(4,1)])
    return ask

def make(s,b,f,save,require,go,invoke,native,dist,offset,perp,height,water,follow,path,fail,inside):
    """After the search and its smoothing. path is the local with the points."""
    from corridor_c12 import ANCHORS,LIMIT,_array
    from smart_c11 import GRADE,CROSS,RISE
    from follow_c30 import MODE,KEPT
    v=lambda i:[op(6,-i)]
    n=lambda i:[op(3,i)]
    inc=lambda x,k=1:x+n(k)+[op(39)]
    lt=lambda x,y:x+y+[op(61,9)]
    eq=lambda x,y:x+y+[op(60,7)]
    ge=lambda x,y:x+y+[op(62,12)]
    plus=lambda x,y:x+y+[op(40)]
    sub=lambda x,y:x+y+[op(44)]
    mul=lambda x,y:x+y+[op(47)]
    div=lambda x,y:x+y+[op(50)]
    sq=lambda x:mul(x,x)
    real=op(66,(b.constant(field(1,5)+field(6,44))>>8)-0x800000)
    size=invoke(v(path),13)
    at=lambda i:invoke(v(path),4,i)
    y=lambda x:x+[op(10,5)]
    ground=lambda i:b.emit(*height(v(i)),*v(i),op(73,5),op(1))
    ask=box(s,b,f,invoke,native,save)
    def copy(a,c):
        for k in (4,5,6):b.emit(*a,op(10,k),*c,op(73,k),op(1))
    def call(name,who):
        save(WHO,n(who))
        go(name)
        b.label(f'{name}{who}')
    def back(name,count):
        for k in range(count-1):
            require(eq(v(WHO),n(k)),f'{name}Not{k}')
            go(f'{name}{k}')
            b.label(f'{name}Not{k}')
        go(f'{name}{count-1}')
    # Scan once. A clear route needs no copy, displacement search or second scan.
    save(MOVED,n(0))
    save(WHO,n(4))
    go('roomWarn')
    b.label('roomBoxes4')
    save(CACHED,v(SCORE))
    require(ge(v(SCORE),f(.5)),'roomDone')
    # A copy, in case the last check does not like the moved road.
    save(ORIGINAL,v(9))
    save(COPY,_array(b))
    save(NODE,n(0))
    b.label('roomCopy')
    b.emit(*invoke(v(COPY),6,invoke(at(v(NODE)),8)),op(1))
    save(NODE,inc(v(NODE)))
    require(eq(v(NODE),size),'roomCopy')
    save(ROUND,n(0))
    b.label('roomRound')
    save(NODE,n(1))
    b.label('roomNode')
    require(lt(inc(v(NODE)),size),'roomAgain')
    require(lt(v(ASKED),n(BUDGET-24*PIECES+1)),'roomDone')
    # Clicked points stay. On a painted road the search has fixed points of its own, those may move.
    save(PX,v(ANCHORS))
    if follow:
        require(v(MODE)+n(0)+[op(60,8)],'roomClicked')
        save(PX,v(KEPT))
        b.label('roomClicked')
    save(TICK,n(0))
    b.label('roomPin')
    require(lt(v(TICK),invoke(v(PX),13)),'roomFree')
    require(ge(dist(at(v(NODE)),invoke(v(PX),4,v(TICK))),f(.01)),'roomNext')
    save(TICK,inc(v(TICK)))
    go('roomPin')
    b.label('roomFree')
    # Check the adjacent sections first. A move also changes both outer tangents.
    save(FIRST,inc(v(NODE),-1))
    save(LAST,v(NODE))
    call('roomBoxes',0)
    require(ge(v(SCORE),f(.5)),'roomNext')
    require(lt(n(0),v(FIRST)),'roomLeft')
    save(FIRST,inc(v(FIRST),-1))
    b.label('roomLeft')
    require(lt(inc(v(LAST),2),size),'roomRight')
    save(LAST,inc(v(LAST)))
    b.label('roomRight')
    call('roomBoxes',2)
    # What the ground is like now. A painted road may be steeper than open ground.
    save(HOME,invoke(at(v(NODE)),8))
    save(BEST,invoke(v(HOME),8))
    save(TRY,n(2*STEPS))            # if the original ground is refused, skip this point
    save(OLDTOP,f(1e6))
    save(OLDLEAN,f(1e6))
    call('roomGround',0)
    save(OLDTOP,v(TOP))
    save(OLDLEAN,v(LEAN))
    for local,limit in ((OLDTOP,GRADE),(OLDLEAN,CROSS)):
        require(v(local)+f(limit**2)+[op(62,9)],f'roomLimit{local}')
        save(local,f(limit**2))
        b.label(f'roomLimit{local}')
    save(LEAST,v(SCORE))
    save(SIDE,invoke(at(inc(v(NODE))),15,at(inc(v(NODE),-1))))
    save(SIDE,invoke(invoke(perp(v(SIDE)),19),16,f(STEP)))
    save(TRY,n(0))
    save(RADIUS,f(1))
    b.label('roomTry')
    # Alternate sides at increasing distances.
    save(HERE,offset(v(HOME),v(SIDE),v(RADIUS)))
    require(lt(v(ASKED),n(BUDGET-16*PIECES+1)),'roomPick')
    inside(v(HERE),'roomBad')
    ground(HERE)
    copy(v(HERE),at(v(NODE)))
    p,c,q=at(inc(v(NODE),-1)),at(v(NODE)),at(inc(v(NODE)))
    def pair(mid):return plus(dist(p,mid),dist(mid,q))
    save(LEN,plus(sub(v(9),pair(v(HOME))),pair(c)))
    require(ge(f(LIMIT+.001),v(LEN)),'roomBad')
    for a,d in ((p,c),(c,q)):
        save(LEN,dist(a,d))
        require(ge(v(LEN),f(20)),'roomBad')
        require(ge(f(48),v(LEN)),'roomBad')
        require(ge(invoke(v(2),48),v(LEN)),'roomBad')
        require(ge(f(RISE**2),sq(sub(y(a),y(d)))),'roomBad')
    def bend(a,d,e):
        save(TA,dist(a,d))
        save(TB,dist(d,e))
        require(ge(sq(dist(a,e)),plus(plus(sq(v(TA)),sq(v(TB))),mul(v(TA),v(TB)))),'roomBad')
    bend(p,c,q)
    require(lt(n(1),v(NODE)),'roomFirst')
    bend(at(inc(v(NODE),-2)),p,c)
    b.label('roomFirst')
    require(lt(inc(v(NODE),2),size),'roomLast')
    bend(c,q,at(inc(v(NODE),2)))
    b.label('roomLast')
    call('roomBoxes',1)
    require(v(SCORE)+v(LEAST)+[op(62,9)],'roomBad')
    call('roomGround',1)
    save(LEAST,v(SCORE))
    save(BEST,invoke(at(v(NODE)),8))
    save(MOVED,n(1))
    require(ge(v(LEAST),f(.5)),'roomPick')
    b.label('roomBad')
    save(TRY,inc(v(TRY)))
    require(lt(v(TRY),n(2*STEPS)),'roomPick')
    save(RADIUS,mul(v(RADIUS),f(-1)))
    require(ge(v(RADIUS),f(0)),'roomTry')
    save(RADIUS,plus(v(RADIUS),f(1)))
    go('roomTry')
    b.label('roomPick')
    save(9,plus(sub(v(9),pair(v(HOME))),pair(v(BEST))))
    copy(v(BEST),at(v(NODE)))
    b.label('roomNext')
    save(NODE,inc(v(NODE)))
    go('roomNode')
    b.label('roomAgain')
    save(ROUND,inc(v(ROUND)))
    require(eq(v(MOVED),n(1)),'roomDone')
    require(eq(v(ROUND),n(ROUNDS)),'roomRound')
    go('roomDone')
    # The warning uses exactly the same spline and clearance boxes as avoidance.
    b.label('roomWarn')
    save(FIRST,n(0))
    save(LAST,inc(size,-2))
    save(ASKED,n(0))
    go('roomBoxes')
    def section(tag):
        """Ends in LASTP on the first point. DIR and the tangents are ready for sample()."""
        a,d=at(v(LEGNO)),at(inc(v(LEGNO)))
        save(DIR,invoke(d,15,a))
        save(LEN,invoke(v(DIR),29))
        for local in (TA,TB):save(local,v(DIR))
        first,last=lt(n(0),v(LEGNO)),lt(inc(v(LEGNO),2),size)
        for local,test,j,i in ((TA,first,inc(v(LEGNO)),inc(v(LEGNO),-1)),(TB,last,inc(v(LEGNO),2),v(LEGNO))):
            require(test,f'{tag}Edge{local}')
            save(local,invoke(invoke(invoke(at(j),15,at(i)),19),16,v(LEN)))
            b.label(f'{tag}Edge{local}')
        for local,other,test in ((TA,TB,first),(TB,TA,last)):
            require(test+[op(33)],f'{tag}Inner{local}')
            save(local,invoke(invoke(v(DIR),16,f(1.5)),15,invoke(v(other),16,f(.5))))
            b.label(f'{tag}Inner{local}')
        save(LASTP,invoke(a,8))
        ground(LASTP)
    def sample(parts):
        """HERE at TICK of parts, on the ground."""
        a=at(v(LEGNO))
        d=invoke(at(inc(v(LEGNO))),15,a)
        save(WIDTH,div(v(TICK)+[real],f(parts)))
        t,u=v(WIDTH),sub(f(1),v(WIDTH))
        # Hermite: chord by t, then what both tangents differ from it.
        save(HERE,offset(a,d,t))
        save(HERE,offset(v(HERE),invoke(v(TA),15,d),mul(mul(t,u),u)))
        save(HERE,offset(v(HERE),invoke(v(TB),15,d),mul(f(-1),mul(mul(t,t),u))))
        ground(HERE)
    def legs(tag,parts,body,done):
        save(LEGNO,v(FIRST))
        b.label(f'{tag}Leg')
        section(tag)
        save(TICK,n(1))
        b.label(f'{tag}Tick')
        sample(parts)
        body()
        save(LASTP,v(HERE))
        save(TICK,inc(v(TICK)))
        require(lt(n(parts),v(TICK)),f'{tag}Tick')
        save(LEGNO,inc(v(LEGNO)))
        require(lt(v(LAST),v(LEGNO)),f'{tag}Leg')
        back(tag,done)
    def boxes():
        # Reuse the box code. Deeper hits cost more than shoulder contact.
        save(DEPTH,n(0))
        save(WIDTH,f(WIDE))
        b.label('roomProbe')
        save(ASKED,inc(v(ASKED)))
        require(ask(LASTP,HERE,v(WIDTH),perp,offset),'roomClear')
        for k,(worth,narrower) in enumerate(((1,TIGHT),(2,3.2),(8,.6))):
            require(eq(v(DEPTH),n(k)),f'roomDepth{k}')
            save(SCORE,plus(v(SCORE),f(worth)))
            if k==0:require(lt(v(WHO),n(3)),'roomClear')
            save(DEPTH,n(k+1))
            save(WIDTH,f(narrower))
            go('roomProbe')
            b.label(f'roomDepth{k}')
        save(SCORE,plus(v(SCORE),f(48)))
        b.label('roomClear')
    def slopes():
        inside(v(HERE),'roomBad')
        save(PX,div(v(LEN),f(PIECES*FINE)))
        save(WIDTH,sq(div(sub(y(v(HERE)),y(v(LASTP))),v(PX))))
        require(ge(v(OLDTOP),v(WIDTH)),'roomBad')
        require(v(TOP)+v(WIDTH)+[op(62,9)],'roomTop')
        save(TOP,v(WIDTH))
        b.label('roomTop')
        save(PX,invoke(invoke(perp(invoke(v(HERE),15,v(LASTP))),19),16,f(2)))
        b.emit(*f(0),*v(PX),op(73,5),op(1))
        for k,method in enumerate((14,15)):
            save(WIDTH,sq(div(sub(height(invoke(v(HERE),method,v(PX))),y(v(HERE))),f(2))))
            require(ge(v(OLDLEAN),v(WIDTH)),'roomBad')
            require(v(LEAN)+v(WIDTH)+[op(62,9)],f'roomLean{k}')
            save(LEAN,v(WIDTH))
            b.label(f'roomLean{k}')
        water.check(v(HERE),height(v(HERE)),'roomBad')
    b.label('roomBoxes')
    save(SCORE,f(0))
    legs('roomBoxes',PIECES,boxes,5)
    b.label('roomGround')
    save(TOP,f(0))
    save(LEAN,f(0))
    legs('roomGround',PIECES*FINE,slopes,2)
    # The last check refused the moved road: put every point back and ask again.
    b.label('roomUndo')
    require(eq(v(MOVED),n(1)),'roomUnchanged')
    go('roomRestore')
    b.label('roomUnchanged')
    require(eq(v(SHORT),n(1)),fail)
    go('shortReady')
    b.label('roomRestore')
    save(MOVED,n(0))
    save(9,v(ORIGINAL))
    save(NODE,n(0))
    b.label('roomPut')
    copy(invoke(v(COPY),4,v(NODE)),at(v(NODE)))
    save(NODE,inc(v(NODE)))
    require(eq(v(NODE),size),'roomPut')
    b.label('roomDone')
    return 'roomUndo'

# Shared VM routine for a first click, a chosen direction, extension and dragging.
RAW_START,SHOWN_START=152,153   # window vectors, only for the mouse UI
CLICK,TOWARD,RETURN=220,221,222 # scratch before route planning

def snap(water,point,other,tag,fail):
    if not water.spatial.boxes:return
    v=lambda i:[op(6,-i)]
    b=water.b
    if not hasattr(water,'snap_calls'):water.snap_calls=[]
    water.spatial.query(v(point),tag+'Search')
    water.go(tag+'Done')
    b.label(tag+'Search')
    water.require(v(water.reason)+[op(3,3),op(60,7)],fail)
    water.save(CLICK,v(point))
    water.save(TOWARD,v(other) if other else [op(2)])
    water.save(RETURN,[op(3,len(water.snap_calls))])
    water.snap_calls.append(tag)
    water.go('snapRingSetup')
    b.label(tag+'Back')
    water.require(v(SNAPM)+water.f(1e7)+[op(62,9)],fail)
    water.save(water.reason,[op(3,0)])
    water.save(point,v(BEST))
    b.label(tag+'Done')

def emit_snap(water,dist,offset,height):
    if not getattr(water,'snap_calls',None):return
    from corridor_c12 import _array
    b,f,save,require,go,invoke,native=(water.b,water.f,water.save,water.require,water.go,water.invoke,water.native)
    point,other,tag=CLICK,TOWARD,'snapShared'
    v=lambda i:[op(6,-i)]
    n=lambda i:[op(3,i)]
    directed=v(other)+[op(2),op(60,8)]
    b.label('snapRingSetup')
    save(5,native(953))
    save(SNAPM,f(1e8))
    require(v(5)+[op(2),op(60,8)],tag+'Finish')
    save(HOME,_array(b))
    for k in range(AROUND):
        a=2*math.pi*k/AROUND
        b.emit(*invoke(v(HOME),6,native(72,f(math.cos(a)),f(0),f(math.sin(a)))),op(1))
    save(SNAPR,f(SNAPS[0]))
    b.label(tag+'Ring')
    save(SNAPA,n(0))
    b.label(tag+'Spot')
    save(SNAP,offset(v(point),invoke(v(HOME),4,v(SNAPA)),v(SNAPR)))
    save(SNAPD,v(SNAPR))
    require(directed,tag+'Rank')
    save(LEN,dist(v(SNAP),v(other)))
    require(v(LEN)+f(20)+[op(62,12)],tag+'Not')
    save(SNAPD,plus_(v(SNAPR)+f(1.5)+[op(47)],v(LEN)))
    b.label(tag+'Rank')
    require(v(SNAPD)+v(SNAPM)+[op(62,9)],tag+'Not')
    # Two metres to spare, or the shoulder of a road along the edge would touch it.
    save(HERE,offset(v(point),invoke(v(HOME),4,v(SNAPA)),plus_(v(SNAPR),f(-2))))
    water.spatial.query(v(HERE),tag+'Not')
    water.check(v(SNAP),height(v(SNAP)),tag+'Not')
    for k,(x,z) in enumerate(((4,0),(-4,0),(0,4),(0,-4))):
        save(SNAPL,height(native(72,v(SNAP)+[op(10,4)]+f(x)+[op(40)],f(0),v(SNAP)+[op(10,6)]+f(z)+[op(40)]))+v(SNAP)+[op(10,5),op(44)])
        require(v(SNAPL)+v(SNAPL)+[op(47)]+f((4*LEVEL)**2)+[op(62,11)],tag+'Not')
    require(directed,tag+'Near')
    save(DIR,invoke(invoke(v(other),15,v(SNAP)),19))
    save(TICK,n(1))
    b.label(tag+'Look')
    save(PX,v(TICK)+[op(66,(b.constant(field(1,5)+field(6,44))>>8)-0x800000)]+f(5)+[op(47)])
    require(v(PX)+v(LEN)+[op(62,9)],tag+'Near')
    save(HERE,offset(v(SNAP),v(DIR),v(PX)))
    water.spatial.query(v(HERE),tag+'Behind')
    save(TICK,v(TICK)+n(1)+[op(39)])
    require(v(TICK)+n(LOOK)+[op(61,10)],tag+'Look')
    go(tag+'Near')
    b.label(tag+'Behind')
    save(SNAPD,plus_(v(SNAPD),f(BEHIND)))
    require(v(SNAPD)+v(SNAPM)+[op(62,9)],tag+'Not')
    b.label(tag+'Near')
    save(SNAPM,v(SNAPD))
    save(BEST,v(SNAP))
    b.label(tag+'Not')
    save(SNAPA,v(SNAPA)+n(1)+[op(39)])
    require(v(SNAPA)+n(AROUND)+[op(60,7)],tag+'Spot')
    save(SNAPR,plus_(v(SNAPR),f(SNAPS[1]-SNAPS[0])))
    require(v(SNAPR)+f(SNAPS[-1]+1)+[op(62,10)],tag+'Ring')
    b.label(tag+'Finish')
    save(water.reason,n(3))
    for k,name in enumerate(water.snap_calls[:-1]):
        require(v(RETURN)+n(k)+[op(60,7)],name+'Next')
        go(name+'Back')
        b.label(name+'Next')
    go(water.snap_calls[-1]+'Back')

def plus_(x,y):return x+y+[op(40)]
