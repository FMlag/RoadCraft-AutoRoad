"""Adaptive forward dynamic programming for one continuous RoadPlan."""
from trial_c9 import op,field,check,fields
from smart_c11 import OPTIONS,STATUS,GRADE,CROSS,RISE

# First retain the two fast searches. Larger bands also change the
# longitudinal spacing to find passes missed by the original sampling grid.
BASE_BANDS=((2,.25,40),(2,.50,40),(8,.38,36),(10,.50,32),(12,.42,38))
# Only after all C21 routes failed. Coarse lateral sweep, then finer
# alternatives with a different pitch to sample narrow exits.
BANDS=BASE_BANDS+((16,.56,32),(22,.405,34),(14,.36,26),(19,.43,37))
# Extra grids reserve short approaches at both ends. The central portion
# takes up the remaining length, still subject to the same edge limits.
APPROACH=((24,.27,32,21),(28,.192,32,27))
EXTRA_SAMPLES=72000
WIDE_SAMPLES=12000
LIMIT=1200
STEP=40
MAX_SECTIONS=32
SAMPLES=12
INF=1000000.
PASSES=6
BEND=.3         # metres of terrain cost worth trading for one square metre of kink

WAYS=91                         # window field: confirmed waypoints, in travel order
ANCHORS,LEG=90,91               # locals: start, waypoints, end of the route being planned
MAX_WAYS=10
TURN=4.                         # metres of cost per metre a bend cuts off
NEAR=8.                         # metres. Waypoints this close are the same one: remove it

def _v(i):return [op(6,-i)]
def _n(i):return [op(3,i)]
def _plus(x,k=1):return x+_n(k)+[op(39)]
def _array(b):
    c=b.constant(field(1,5)+field(6,58))
    return [op(70,(c>>8)-8388608)]

def direct(b,save,invoke):
    save(ANCHORS,_array(b))
    for i in (6,7):b.emit(*invoke(_v(ANCHORS),6,_v(i)),op(1))

def keep(b,save,put,require,go,invoke):
    # Only a route that was accepted replaces the stored waypoints.
    save(95,_array(b))
    save(93,_n(1))
    b.label('Kloop')
    require(_plus(_v(93))+invoke(_v(ANCHORS),13)+[op(61,9)],'Kend')
    b.emit(*invoke(_v(95),6,invoke(_v(ANCHORS),4,_v(93))),op(1))
    save(93,_plus(_v(93)))
    go('Kloop')
    b.label('Kend')
    put(WAYS,_v(95))

def choose(b,f,save,require,go,invoke,dist,get,full='badManual'):
    """Local 4 is the click. Drop the waypoint under it, or insert it where it adds least length."""
    old=get(WAYS)
    lt=lambda x,y:x+y+[op(61,9)]
    ge=lambda x,y:x+y+[op(62,12)]
    at=lambda a,i:invoke(a,4,i)
    add=lambda x:b.emit(*invoke(_v(ANCHORS),6,x),op(1))
    save(97,_array(b))
    for x in (_v(6),None,_v(7)):
        if x:b.emit(*invoke(_v(97),6,x),op(1))
        else:
            save(93,_n(0))
            b.label('Ccopy')
            require(lt(_v(93),invoke(old,13)),'Ccopied')
            b.emit(*invoke(_v(97),6,at(old,_v(93))),op(1))
            save(93,_plus(_v(93)))
            go('Ccopy')
            b.label('Ccopied')
    all_=_v(97)
    # 93 index, 94 waypoint to drop, 95 insertion slot, 96 smallest detour
    save(94,_n(-1))
    save(95,_n(1))
    save(96,f(1e8))
    save(139,f(NEAR))
    save(93,_n(1))
    b.label('Cscan')
    require(lt(_v(93),invoke(all_,13)),'Cscanned')
    p,q=at(all_,_plus(_v(93),-1)),at(all_,_v(93))
    save(98,dist(p,_v(4))+dist(_v(4),q)+[op(40)]+dist(p,q)+[op(44)])
    require(_v(98)+_v(96)+[op(62,9)],'Cnear')
    save(96,_v(98))
    save(95,_v(93))
    b.label('Cnear')
    require(lt(_plus(_v(93)),invoke(all_,13)),'Cnext')
    # Of several waypoints in reach the closest one goes, the same one the caption names.
    require(ge(_v(139),dist(q,_v(4))),'Cnext')
    save(139,dist(q,_v(4)))
    save(94,_v(93))
    b.label('Cnext')
    save(93,_plus(_v(93)))
    go('Cscan')
    b.label('Cscanned')
    save(ANCHORS,_array(b))
    save(93,_n(0))
    b.label('Cbuild')
    require(lt(_v(93),invoke(all_,13)),'Cbuilt')
    # A held edit replaces the grabbed anchor at its original index.
    require(_v(119)+_n(0)+[op(61,10)],'Cnormal')
    require(_v(93)+_v(119)+[op(60,7)],'Cold')
    add(_v(4))
    go('Cdrop')
    b.label('Cnormal')
    require(lt(_v(94),_n(0)),'Cskip')
    require(_v(93)+_v(95)+[op(60,7)],'Cold')
    add(_v(4))
    go('Cold')
    b.label('Cskip')
    require(_v(93)+_v(94)+[op(60,8)],'Cdrop')
    b.label('Cold')
    add(at(all_,_v(93)))
    b.label('Cdrop')
    save(93,_plus(_v(93)))
    go('Cbuild')
    b.label('Cbuilt')
    size=invoke(_v(ANCHORS),13)
    require(lt(_n(2),size),'auto')
    require(lt(size,_n(MAX_WAYS+3)),full)
    require(size+_n(3)+[op(60,7)],'manualLong')
    save(4,at(_v(ANCHORS),_n(1)))

def emit(b,f,save,put,require,go,invoke,native,dist,offset,perp,height,clear,add,water):
    from hazard_c16 import WET_COST
    # Local 2 = road manager, 4 = click, 5 = terrain, 6/7 = fixed endpoints.
    # 8 = temporary result, 9 = total length, 10/11 = current leg endpoints,
    # 12 = auto/manual, 14/15 = positions and links.
    def v(i):return [op(6,-i)]
    def ii(i):return [op(3,i)]
    def type_index(t):return (b.constant(field(1,5)+field(6,t))>>8)-8388608
    integer,real=type_index(43),type_index(44)
    def fl(x):return x+[op(66,real)]
    def inc(x,n=1):return x+ii(n)+[op(39)]
    def inc_expr(x,y):return inc(x+y+[op(39)])
    def eq(x,y):return x+y+[op(60,7)]
    def lt(x,y):return x+y+[op(61,9)]
    def ge(x,y):return x+y+[op(62,12)]
    def lt_f(x,y):return x+y+[op(62,9)]
    def plus(x,y):return x+y+[op(40)]
    def sub(x,y):return x+y+[op(44)]
    def mul(x,y):return x+y+[op(47)]
    def div(x,y):return x+y+[op(50)]
    def sq(x):return mul(x,x)
    def count(x):return invoke(x,13)
    def at(x,j):return invoke(x,4,j)
    def append(a,x):b.emit(*invoke(a,6,x),op(1))
    def coord(a,index):return a+[op(10,index)]
    def inside(p,fail):
        # The terrain of one map is not centred on the origin.
        for j,middle,local in ((4,center[0],follow_c30.CX),(6,center[1],follow_c30.CZ)):
            if moving:
                require(ge(f(990**2),sq(sub(coord(p,j),v(local)))),fail)
                continue
            require(ge(f(990**2),sq(sub(coord(p,j),f(middle)) if middle else coord(p,j))),fail)
    def grade(p):b.emit(*height(p),*p,op(73,5),op(1))
    def turn(p,q,r,fail):
        # Limit the deflection of adjacent horizontal segments to 60 degrees.
        save(46,dist(p,q))
        save(47,dist(q,r))
        require(ge(sq(dist(p,r)),plus(plus(sq(v(46)),sq(v(47))),mul(v(46),v(47)))),fail)
    types=[dict(fields(x)) for t,x in b.s.data if t==5]
    check(types[58][1]==12 and dict(fields(types[58][6]))[3]==52,'vector array layout')
    c=b.constant(field(1,5)+field(6,58))
    array=[op(70,(c>>8)-8388608)]
    def corner(p,q,r):return sub(plus(dist(p,q),dist(q,r)),dist(p,r))
    def relax():
        # The five columns are coarse, so neighbours zigzag. Move each interior point half way
        # towards the middle of its neighbours when both new legs stay valid and the terrain
        # cost added is worth the straightening. A manual waypoint and both ends never move.
        require(lt(count(v(ANCHORS)),count(v(8))),'Rdone')
        save(50,ii(0))
        b.label('Rpass')
        save(45,ii(0))
        save(51,ii(1))
        b.label('Rnode')
        require(lt(inc(v(51)),count(v(8))),'RpassEnd')
        save(52,at(v(8),inc(v(51),-1)))
        save(53,at(v(8),v(51)))
        save(54,at(v(8),inc(v(51))))
        save(92,ii(1))
        b.label('Ranchor')
        require(lt(inc(v(92)),count(v(ANCHORS))),'Rfree')
        require(ge(dist(v(53),at(v(ANCHORS),v(92))),f(.01)),'Rnext')
        save(92,inc(v(92)))
        go('Ranchor')
        b.label('Rfree')
        save(55,offset(v(52),invoke(v(54),15,v(52)),f(.5)))
        save(58,dist(v(53),v(55)))
        require(ge(v(58),f(.25)),'Rnext')
        save(55,offset(v(53),invoke(v(55),15,v(53)),f(.5)))
        grade(v(55))
        # Straightening one point must not sharpen the bends beside it.
        save(125,sub(corner(v(52),v(53),v(54)),corner(v(52),v(55),v(54))))
        turn(v(52),v(55),v(54),'Rnext')
        require(lt(ii(1),v(51)),'RnoBefore')
        save(126,at(v(8),inc(v(51),-2)))
        turn(v(126),v(52),v(55),'Rnext')
        save(125,plus(v(125),sub(corner(v(126),v(52),v(53)),corner(v(126),v(52),v(55)))))
        b.label('RnoBefore')
        require(lt(inc(v(51),2),count(v(8))),'RnoAfter')
        save(126,at(v(8),inc(v(51),2)))
        turn(v(55),v(54),v(126),'Rnext')
        save(125,plus(v(125),sub(corner(v(53),v(54),v(126)),corner(v(55),v(54),v(126)))))
        b.label('RnoAfter')
        require(ge(v(125),f(0)),'Rnext')
        save(57,f(0))
        save(56,ii(0))
        b.label('Rleg')
        for j,(p,q) in enumerate(((52,53),(53,54),(52,55),(55,54))):
            require(eq(v(56),ii(j)),f'Rpick{j}')
            if j==2:save(57,mul(v(57),f(-1)))
            save(59,v(p))
            save(60,v(q))
            go('Rmeasure')
            b.label(f'Rpick{j}')
        # Accept only a clear gain.
        require(ge(mul(f(BEND),sq(v(58))),v(57)),'Rnext')
        save(45,ii(1))
        for axis in (4,5,6):b.emit(*coord(v(55),axis),*v(53),op(73,axis),op(1))
        go('Rnext')
        b.label('Rmeasure')
        save(61,dist(v(59),v(60)))
        require(ge(v(61),f(20)),'Rnext')
        require(ge(f(48),v(61)),'Rnext')
        require(ge(invoke(v(2),48),v(61)),'Rnext')
        require(ge(f(RISE**2),sq(sub(coord(v(59),5),coord(v(60),5)))),'Rnext')
        save(62,invoke(v(60),15,v(59)))
        save(63,invoke(perp(v(62)),16,div(f(2),v(61))))
        save(64,div(v(61),f(SAMPLES)))
        save(65,coord(v(59),5))
        save(66,ii(0))
        save(57,plus(v(57),v(61)))
        b.label('Rsample')
        save(67,offset(v(59),v(62),div(fl(v(66)),f(SAMPLES))))
        save(68,height(v(67)))
        save(69,sq(div(sub(v(68),v(65)),v(64))))
        require(ge(f(GRADE**2),v(69)),'Rnext')
        save(65,v(68))
        water.check(v(67),v(68),'Rnext',lambda:save(57,plus(v(57),mul(f(WET_COST),v(64)))))
        save(57,plus(v(57),mul(mul(f(24),v(64)),v(69))))
        for method in (14,15):
            save(69,sq(div(sub(height(invoke(v(67),method,v(63))),v(68)),f(2))))
            require(ge(f(CROSS**2),v(69)),'Rnext')
            save(57,plus(v(57),mul(mul(f(6),v(64)),v(69))))
        save(66,inc(v(66)))
        require(lt(v(66),ii(SAMPLES+1)),'RlegEnd')
        go('Rsample')
        b.label('RlegEnd')
        save(56,inc(v(56)))
        go('Rleg')
        b.label('Rnext')
        save(51,inc(v(51)))
        go('Rnode')
        b.label('RpassEnd')
        require(eq(v(45),ii(1)),'Rtotal')
        save(50,inc(v(50)))
        require(eq(v(50),ii(PASSES)),'Rpass')
        b.label('Rtotal')
        save(9,f(0))
        save(51,ii(1))
        b.label('Rsum')
        save(9,plus(v(9),dist(at(v(8),inc(v(51),-1)),at(v(8),v(51)))))
        save(51,inc(v(51)))
        require(eq(v(51),count(v(8))),'Rsum')
        b.label('Rdone')
    follow=getattr(water,'follow',None)
    import follow_c30
    from catalog_c20 import CURRENT
    adaptive=CURRENT.get() is not None
    center=CURRENT.get().center if adaptive else (0.,0.)
    from settings_c32 import active
    moving=active(CURRENT.get())
    parts=v(follow_c30.PARTS) if follow else f(SAMPLES)
    cols,mid=(v(71),v(72)) if adaptive else (ii(5),ii(2))
    b.label('long')
    if adaptive:
        inside(v(7),'exhausted')
        save(75,invoke(v(7),8))
        water.check(v(75),height(v(75)),'exhausted')
        # Bound terrain work in wide fallback grids. The two five-column
        # searches, smoothing and final clearance checks retain their full budget.
        # Long crossings can need a full-width sweep around a barrier.
        # Start shorter routes with only the smaller allowance remaining.
        save(99,ii(max(0,EXTRA_SAMPLES-WIDE_SAMPLES)))
        require(ge(dist(v(6),v(7)),f(LIMIT/2)),'budgetReady')
        save(99,ii(0))
        b.label('budgetReady')
        save(49,ii(0))
        b.label('band')
        for k,(radius,spacing,step,approach) in enumerate(tuple((*r,0) for r in BANDS)+APPROACH):
            if k==len(BANDS):
                # Spend extra work only on long links.
                require(ge(dist(v(6),v(7)),f(300)),'exhausted')
            require(eq(v(49),ii(k)),f'bandNext{k}')
            save(71,ii(2*radius+1))
            save(72,ii(radius))
            save(73,f(step))
            save(48,f(spacing))
            save(86,f(approach))
            lateral=3 if k>=len(BASE_BANDS) and spacing<=.43 else 2
            if approach:lateral=6 if spacing<.2 else 4
            save(74,ii(lateral))
            go('Lattempt')
            b.label(f'bandNext{k}')
        go('exhausted')
    else:save(48,f(.25))
    b.label('Lattempt')
    manual=eq(v(12),ii(len(OPTIONS)))
    save(8,array)
    append(v(8),v(6))
    save(9,f(0))
    save(10,v(6))
    inside(v(6),'Lfail')
    inside(v(7),'Lfail')
    save(LEG,ii(1))
    b.label('Lanchor')
    require(lt(inc(v(LEG)),count(v(ANCHORS))),'Lanchored')
    here=at(v(ANCHORS),v(LEG))
    inside(here,'Lfail')
    if adaptive:
        # Every band must pass through each fixed waypoint. A blocked one
        # cannot be rescued by a wider search. Grade a copy, never the draft.
        require(eq(v(49),ii(0)),'anchorChecked')
        save(75,invoke(here,8))
        water.check(v(75),height(v(75)),'exhausted')
        b.label('anchorChecked')
    # Up to 150 degrees between waypoints. The road spreads that over several points.
    save(46,dist(at(v(ANCHORS),inc(v(LEG),-1)),here))
    save(47,dist(here,at(v(ANCHORS),inc(v(LEG)))))
    require(ge(plus(sq(dist(at(v(ANCHORS),inc(v(LEG),-1)),at(v(ANCHORS),inc(v(LEG))))),mul(mul(v(46),v(47)),f(3**.5))),
               plus(sq(v(46)),sq(v(47)))),'Lsharp')
    # Past 90 degrees the corner is the likely reason if no route is found. Water overrides it.
    require(lt_f(sq(dist(at(v(ANCHORS),inc(v(LEG),-1)),at(v(ANCHORS),inc(v(LEG))))),plus(sq(v(46)),sq(v(47)))),'Lcorner')
    save(water.reason,ii(2))
    b.label('Lcorner')
    save(LEG,inc(v(LEG)))
    go('Lanchor')
    b.label('Lanchored')
    save(LEG,ii(1))
    b.label('Lleg')
    save(10,at(v(ANCHORS),inc(v(LEG),-1)))
    save(11,at(v(ANCHORS),v(LEG)))
    save(14,array)
    save(15,array)
    save(16,dist(v(10),v(11)))
    require(ge(v(16),v(follow_c30.FIT_MIN) if follow else f(20)),'Lfail')
    # Tangents at both ends, as long as the leg: halfway between the legs that meet there.
    save(18,invoke(v(11),15,v(10)))
    save(120,v(18))
    save(121,v(18))
    def unit(p,q):return invoke(invoke(q,15,p),19)
    def meet(p,q,r):return invoke(invoke(invoke(unit(p,q),14,unit(q,r)),19),16,v(16))
    first=lt(ii(1),v(LEG))
    more=lt(inc(v(LEG)),count(v(ANCHORS)))
    require(first,'LnoIn')
    save(120,meet(at(v(ANCHORS),inc(v(LEG),-2)),v(10),v(11)))
    b.label('LnoIn')
    require(more,'LnoOut')
    save(121,meet(v(10),v(11),at(v(ANCHORS),inc(v(LEG)))))
    b.label('LnoOut')
    for k,(mine,other,test) in enumerate(((120,121,first),(121,120,more))):
        require(test+[op(33)],f'Lnatural{k}')
        save(mine,invoke(invoke(v(18),16,f(1.5)),15,invoke(v(other),16,f(.5))))
        b.label(f'Lnatural{k}')
    if follow:
        # The global fit has already chosen the section boundaries.
        # Keep the engine's length, rise, turn and terrain checks below.
        require(eq(v(follow_c30.MODE),ii(follow_c30.WHOLE)),'Lregular')
        save(17,ii(1))
        go('Lwide')
        b.label('Lregular')
    # Bent short legs get shorter pieces, so a corner has points to share the turn.
    save(127,v(73) if adaptive else f(STEP))
    if adaptive:
        # On retries use all remaining resolution on a single long leg.
        require(lt(v(49),ii(len(BASE_BANDS))),'retryPitch')
        go('normalPitch')
        b.label('retryPitch')
        require(ge(mul(v(127),f(MAX_SECTIONS)),v(16)),'fullPitch')
        go('stepReady')
        b.label('fullPitch')
        save(127,plus(div(v(16),f(MAX_SECTIONS)),f(.0001)))
        go('stepReady')
        b.label('normalPitch')
        # Keep the 32-section save/network envelope on long detours.
        require(ge(mul(v(127),f(MAX_SECTIONS)),v(16)),'budgetStep')
        go('stepReady')
        b.label('budgetStep')
        save(127,f(STEP))
        b.label('stepReady')
    require(ge(f(260),v(16)),'LstepSet')
    require(ge(plus(invoke(invoke(v(120),15,v(18)),29),invoke(invoke(v(121),15,v(18)),29)),mul(f(.35),v(16))),'LstepSet')
    save(127,f(26))
    b.label('LstepSet')
    save(17,ii(1))
    b.label('Ldivide')
    require(ge(v(127),div(v(16),fl(v(17)))),'Lmore')
    go('Lsetup')
    b.label('Lmore')
    save(17,inc(v(17)))
    require(lt(v(17),ii(MAX_SECTIONS+1)),'Lfail')
    go('Ldivide')
    b.label('Lsetup')
    require(ge(f(20.5),div(v(16),fl(v(17)))),'Lwide')
    require(lt(ii(1),v(17)),'Lwide')
    save(17,inc(v(17),-1))
    b.label('Lwide')
    if follow:follow.slopes(v(17),GRADE,CROSS)
    if adaptive:
        # A single fixed edge has one possible predecessor. Share all the
        # normal turn, grade, width and water checks, without a lateral grid.
        require(eq(v(17),ii(1)),'Lgrid')
        save(20,ii(1))
        save(92,ii(0))
        save(32,v(10))
        save(27,v(11))
        grade(v(27))
        save(25,f(INF))
        save(31,f(0))
        go('edgeLength')
        b.label('Lgrid')
    # A row contains one node per lateral offset. The initial row
    # has only one reachable origin, regardless of search width.
    save(19,invoke(perp(v(18)),16,div(v(48),fl(v(17)))))
    save(22,ii(0))
    b.label('Lseed')
    append(v(14),v(10))
    save(25,f(INF))
    require(eq(v(22),mid),'LseedSide')
    save(25,f(0))
    b.label('LseedSide')
    append(v(15),native(72,v(25),f(-1),f(0)))
    save(22,inc(v(22)))
    require(eq(v(22),cols),'Lseed')
    if adaptive:
        # 82/83 hold reachable predecessor bounds, 84/85 collect the next row.
        save(82,mid)
        save(83,mid)
    save(20,ii(1))
    if adaptive:
        # Probe the final link before flooding the corridor. Reuse the exact
        # penultimate nodes and forward samples. No history or route writes.
        save(92,ii(0))
        require(lt(ii(6),v(17)),'Lstation')
        save(92,ii(1))
        save(20,inc(v(17),-1))
    b.label('Lstation')
    save(122,div(fl(v(20)),fl(v(17))))
    if adaptive:
        save(84,cols)
        save(85,ii(-1))
        require(ge(v(86),f(1)),'rowReady')
        require(ge(v(16),f(150)),'rowReady')
        require(lt(v(20),v(17)),'rowReady')
        tail=div(v(86),v(16))
        span=div(sub(f(1),mul(f(2),tail)),fl(inc(v(17),-2)))
        save(122,plus(tail,mul(fl(inc(v(20),-1)),span)))
        b.label('rowReady')
    save(123,sub(f(1),v(122)))
    save(21,offset(v(10),v(18),v(122)))
    save(21,offset(v(21),invoke(v(120),15,v(18)),mul(v(122),sq(v(123)))))
    save(21,invoke(v(21),15,invoke(invoke(v(121),15,v(18)),16,mul(sq(v(122)),v(123)))))
    save(22,ii(0))
    save(23,count(v(14))+cols+[op(43)])
    save(24,ii(0))
    b.label('Lnode')
    # Minimize cumulative grade, crossfall and distance over reachable predecessors.
    save(25,f(INF))
    save(26,ii(-1))
    save(27,offset(v(21),v(19),fl(v(22)+mid+[op(43)])))
    require(eq(v(20),v(17)),'Linterior')
    require(eq(v(22),mid),'Lrecord')
    save(27,v(11))
    b.label('Linterior')
    if adaptive:
        require(lt(v(22),inc_expr(v(83),v(74))),'Lrecord')
        require(lt(v(82),inc_expr(v(22),v(74))),'Lrecord')
        # Bound the remaining lateral displacement by the steps to the goal.
        remaining=v(17)+v(20)+[op(43)]
        save(75,remaining+remaining+[op(39)])
        require(lt(ii(2),v(74)),'reachReady')
        save(75,v(75)+remaining+[op(39)])
        require(lt(ii(3),v(74)),'reachReady')
        save(75,v(75)+remaining+[op(39)])
        require(eq(v(74),ii(6)),'reachReady')
        save(75,v(75)+remaining+[op(39)]+remaining+[op(39)])
        b.label('reachReady')
        require(lt(v(22),inc_expr(mid,v(75))),'Lrecord')
        require(lt(mid,inc_expr(v(22),v(75))),'Lrecord')
    inside(v(27),'Lrecord')
    grade(v(27))
    if adaptive:
        require(lt(ii(len(BASE_BANDS)-1),v(49)),'fixedNode')
        require(lt(v(20),v(17)),'fixedNode')
        require(lt_f(v(86),f(1)),'approachNode')
        # Move toward the rougher half so the link on that side is shorter.
        # Probe both sides before changing the point. Keep anchors exact.
        save(75,div(f(1),fl(v(17))))
        for side,slot in ((-1,76),(1,77)):
            save(78,coord(v(27),5))
            save(slot,f(0))
            for fraction in (.23,.46):
                save(79,offset(v(27),v(18),mul(f(side*fraction),v(75))))
                inside(v(79),'Lrecord')
                save(80,height(v(79)))
                save(slot,plus(v(slot),sq(sub(v(80),v(78)))))
                save(78,v(80))
        # Two adjacent shifts must leave at least 20 m of nominal pitch.
        save(81,mul(f(.13),v(75)))
        require(ge(mul(v(16),v(75)),f(27.1)),'shortPitch')
        go('shiftNode')
        b.label('shortPitch')
        save(81,mul(f(.49),sub(v(75),div(f(20),v(16)))))
        b.label('shiftNode')
        imbalance=div(sub(v(77),v(76)),plus(f(1),plus(v(76),v(77))))
        save(27,offset(v(27),v(18),mul(v(81),imbalance)))
        inside(v(27),'Lrecord')
        b.label('approachNode')
        require(ge(f(LIMIT+.001),plus(plus(v(9),dist(v(10),v(27))),dist(v(27),v(7)))),'Lrecord')
        water.check(v(27),height(v(27)),'Lrecord')
        b.label('fixedNode')
        require(eq(v(92),ii(1)),'normalEdge')
        save(32,v(27))
        save(27,invoke(v(11),8))
        grade(v(27))
        save(31,f(0))
        go('edgeLength')
        b.label('normalEdge')
    radius=v(74) if adaptive else ii(2)
    if adaptive:
        # Dense fallback: try the straight-ahead predecessor first, then
        # alternate left/right. A strong incumbent prunes expensive slopes.
        require(lt(ii(len(BANDS)-1),v(49)),'forwardOrder')
        save(100,ii(0))
        save(28,v(22))
        go('denseEdge')
        b.label('forwardOrder')
    save(28,v(22)+radius+[op(43)])
    if adaptive:
        require(lt(v(28),v(82)),'Ledge')
        save(28,v(82))
    b.label('Ledge')
    if adaptive:require(lt(v(28),inc(v(83))),'Lrecord')
    require(lt(v(28),inc_expr(v(22),radius)),'Lrecord')
    require(lt(v(28),cols),'Lrecord')
    require(v(28)+ii(0)+[op(61,12)],'Lnext')
    if adaptive:
        go('edgeReady')
        b.label('denseEdge')
        require(lt(v(28),inc(v(83))),'Lnext')
        require(lt(v(28),v(82))+[op(33)],'Lnext')
        b.label('edgeReady')
    save(29,v(23)+v(28)+[op(39)])
    save(30,at(v(15),v(29)))
    save(31,coord(v(30),4))
    require(ge(f(INF-1),v(31)),'Lnext')
    save(32,at(v(14),v(29)))
    if adaptive:b.label('edgeLength')
    save(33,dist(v(32),v(27)))
    # Only a single fixed link between two automatic anchors can be shorter.
    if follow:
        require(lt(ii(1),v(17)),'fixedMinimum')
        require(ge(v(33),f(19.999)),'Lnext')
        b.label('fixedMinimum')
    else:require(ge(v(33),f(19.999)),'Lnext')
    require(ge(invoke(v(2),48),v(33)),'Lnext')
    require(ge(f(RISE**2),sq(sub(coord(v(27),5),coord(v(32),5)))),'Lnext')
    require(ge(v(25),plus(v(31),v(33))),'Lnext')
    if adaptive:require(eq(v(92),ii(0)),'LsampleInit')
    # Every bend is limited and costs what it cuts off, also across a waypoint.
    require(eq(v(20),ii(1)),'Linside')
    require(lt(ii(1),count(v(8))),'Lturned')
    save(124,at(v(8),inc(count(v(8)),-2)))
    go('Lbend')
    b.label('Linside')
    save(124,at(v(14),coord(v(30),5)+[op(66,integer)]))
    b.label('Lbend')
    turn(v(124),v(32),v(27),'Lnext')
    save(31,plus(v(31),mul(f(TURN),corner(v(124),v(32),v(27)))))
    b.label('Lturned')
    if adaptive:
        # Even a perfectly uniform climb pays 24 * rise^2 / length.
        # Reject only when the lower bound already exceeds the incumbent.
        rise=sub(coord(v(27),5),coord(v(32),5))
        floor=plus(plus(v(31),v(33)),div(mul(f(24),sq(rise)),v(33)))
        require(ge(plus(v(25),f(.01)),floor),'Lnext')
    require(eq(v(20),v(17)),'LsampleInit')
    require(more,'LsampleInit')
    # Arrive facing the next leg.
    save(31,plus(v(31),mul(f(TURN),corner(v(32),v(11),offset(v(11),v(121),div(v(33),v(16)))))))
    b.label('LsampleInit')
    save(34,invoke(v(27),15,v(32)))
    save(35,invoke(perp(v(34)),16,div(f(2),v(33))))
    save(36,div(v(33),parts))
    save(37,coord(v(32),5))
    save(38,ii(0))
    save(31,plus(v(31),v(33)))
    b.label('Lsample')
    if adaptive:
        # All remaining terms are non-negative.
        require(lt_f(v(31),v(25)),'Lnext')
        require(lt(ii(min(2,len(BANDS))-1),v(49)),'sampleReady')
        save(99,inc(v(99)))
        require(lt(v(99),ii(EXTRA_SAMPLES+1)),'exhausted')
        b.label('sampleReady')
    save(39,offset(v(32),v(34),div(fl(v(38)),parts)))
    save(40,height(v(39)))
    save(41,sq(div(sub(v(40),v(37)),v(36))))
    require(ge(v(follow_c30.STEEP) if follow else f(GRADE**2),v(41)),'Lnext')
    save(37,v(40))
    water.check(v(39),v(40),'Lnext',lambda:save(31,plus(v(31),mul(f(WET_COST),v(36)))))
    save(31,plus(v(31),mul(mul(f(24),v(36)),v(41))))
    for method in (14,15):
        save(41,sq(div(sub(height(invoke(v(39),method,v(35))),v(40)),f(2))))
        require(ge(v(follow_c30.TILT) if follow else f(CROSS**2),v(41)),'Lnext')
        save(31,plus(v(31),mul(mul(f(6),v(36)),v(41))))
    save(38,inc(v(38)))
    require(lt(v(38),v(follow_c30.STOP) if follow else ii(SAMPLES+1)),'Lcompare')
    go('Lsample')
    b.label('Lcompare')
    if adaptive:
        require(eq(v(92),ii(1)),'normalCompare')
        save(92,ii(0))
        save(20,ii(1))
        go('Lstation')
        b.label('normalCompare')
        require(eq(v(17),ii(1)),'Lmulti')
        save(45,v(27))
        save(44,ii(0))
        go('Ladd')
        b.label('Lmulti')
    require(v(31)+v(25)+[op(62,9)],'Lnext')
    save(25,v(31))
    save(26,v(29))
    save(24,ii(1))
    b.label('Lnext')
    if adaptive:
        require(lt(ii(1),v(17)),'Lfail')
        require(eq(v(92),ii(0)),'Lrecord')
    if adaptive:
        require(lt(ii(len(BANDS)-1),v(49)),'forwardNext')
        require(lt(v(28),v(22))+[op(33)],'denseLeft')
        require(lt(v(100),radius),'Lrecord')
        save(100,inc(v(100)))
        save(28,v(22)+v(100)+[op(43)])
        go('denseEdge')
        b.label('denseLeft')
        save(28,v(22)+v(100)+[op(39)])
        go('denseEdge')
        b.label('forwardNext')
    save(28,inc(v(28)))
    go('Ledge')
    b.label('Lrecord')
    if adaptive:
        require(eq(v(92),ii(0)),'probeNext')
        require(lt(ii(-1),v(26)),'rowSkip')
        require(eq(v(84),cols),'rowAdd')
        save(84,v(22))
        b.label('rowAdd')
        save(85,v(22))
        b.label('rowSkip')
    append(v(14),v(27))
    append(v(15),native(72,v(25),fl(v(26)),f(0)))
    if adaptive:b.label('probeNext')
    save(22,inc(v(22)))
    require(eq(v(22),cols),'Lnode')
    require(eq(v(24),ii(1)),'Lfail')
    if adaptive:
        save(82,v(84))
        save(83,v(85))
    save(20,inc(v(20)))
    require(lt(v(17),v(20)),'Lstation')
    # Walk back exactly n links. Commit only when both legs are complete.
    save(42,array)
    save(43,inc(count(v(14)),-1)+mid+[op(43)])
    b.label('Lback')
    require(lt(v(43),cols)+[op(33)],'Lroot')
    require(lt(count(v(42)),v(17)),'Lfail')
    append(v(42),at(v(14),v(43)))
    save(43,coord(at(v(15),v(43)),5)+[op(66,integer)])
    go('Lback')
    b.label('Lroot')
    require(eq(v(43),mid),'Lfail')
    require(eq(count(v(42)),v(17)),'Lfail')
    save(44,count(v(42)))
    b.label('Lforward')
    save(44,inc(v(44),-1))
    save(45,at(v(42),v(44)))
    if adaptive:b.label('Ladd')
    save(9,plus(v(9),dist(invoke(v(8),11),v(45))))
    require(ge(f(LIMIT+.001),v(9)),'Lfail')
    require(lt(count(v(8)),ii(MAX_SECTIONS+1)),'Lfail')
    append(v(8),v(45))
    require(eq(v(44),ii(0)),'Lforward')
    save(LEG,inc(v(LEG)))
    require(lt(v(LEG),count(v(ANCHORS))),'Lcommit')
    go('Lleg')
    b.label('Lcommit')
    relax()
    if adaptive and water.gate:
        # Recheck the rendered curve before accepting a band. The straight
        # links can be legal while their spline clips a corner or a roof.
        import room_c37
        save(room_c37.SHORT,ii(0))
        b.label('roomBegin')
        undo=room_c37.make(b.s,b,f,save,require,go,invoke,native,dist,offset,perp,height,water,follow,8,
                           'Tcurve' if follow else 'Lfail',inside)
        water.gate(v(8),count(v(8)),undo)
        require(eq(v(room_c37.SHORT),ii(0)),'shortReady')
    put(86,plus(v(9),f(.5))+[op(66,integer)])
    clear()
    save(44,ii(0))
    b.label('Lcopy')
    add(at(v(8),v(44)))
    save(44,inc(v(44)))
    require(eq(v(44),count(v(8))),'Lcopy')
    require(manual,'Lsmart')
    put(STATUS,ii(14))
    go('render')
    b.label('Lsmart')
    put(STATUS,ii(13))
    go('render')
    b.label('Lsharp')
    save(water.reason,ii(2))
    if adaptive:go('exhausted')
    if follow:follow.refused()
    b.label('Lfail')
    if adaptive:
        save(49,inc(v(49)))
        if follow:follow.limited(v(49),v(17))
        go('band')
        b.label('exhausted')
        if follow:follow.give_up()
    else:require(ge(v(48),f(.5)),'Lretry')
    require(manual,'Lnone')
    go('badManual')
    b.label('Lnone')
    if adaptive:save(6,at([op(6),op(10,52)],ii(0)))
    clear()
    add(v(6))
    put(STATUS,ii(1))
    go('noRoute')
    if adaptive:return
    b.label('Lretry')
    save(48,f(.5))
    go('Lattempt')
