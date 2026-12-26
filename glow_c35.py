"""C35: rings that follow the mouse while the first two points of a road are chosen.

One RoadPlanView with three lines is made when planning starts: start ring, end ring and a straight
line between them. After that no geometry is made. Every frame the points of its visible trails are
put where they belong with SetPointPos, the call the stock convoy tool moves its route points with.
The first point of a trail hangs on the geom, so the geom goes along. That also keeps it from being
culled at the place where it was made. If the view does not look as expected inside, the marks of
C33 and the line of C14 take over.
"""
from trial_c9 import op,call,constants,field
import math
from marks_c33 import SIZE,WIDTH,outline

GLOW,BAD,GOAL,HERE,THERE,SIZE_A,SIZE_B,PHASE,RATE,FRAMES,WAITED,BASE,OPEN,LOOSE=range(135,149)      # window fields
SETTLED=4                       # local EVENT: the end ring has closed, now plan
WAIT=.3                         # seconds between the click on the end and the search
PULSE,LOW,HIGH=1.3,1.1,1.35     # seconds per breath, and how wide the ring opens
FOLLOW=18.                      # part of the way per second. The ray under the cursor is new every other frame
BORN=.3                         # size a ring starts with
LINE=14
# The marks of C33 with fewer points: the stock view makes three of each corner and all move every frame.
START=outline(10.,10)
END=[(13*math.sqrt(k%2 or 2)/math.sqrt(2)*math.cos(math.pi/4*(k+1)),13*math.sqrt(k%2 or 2)/math.sqrt(2)*math.sin(math.pi/4*(k+1))) for k in range(9)]
A,B,TIE=0,1,2                   # lines of the view
HIT,DT,PART,Z,WIDE,TO,WANT,NEW,GROWN,MOVED,I,N,TRAIL,AT,POINTS,PLACE,STARTED,LIFT=range(200,218)
LOCALS=218

def fields():
    from room_c37 import RAW_START,SHOWN_START
    return [(GLOW,b'autoGlow','view'),(BAD,b'autoGlowBad',43),(GOAL,b'autoGoal',52),(HERE,b'autoGlowStart',52),(THERE,b'autoGlowEnd',52),
            (SIZE_A,b'autoGlowStartSize',44),(SIZE_B,b'autoGlowEndSize',44),(PHASE,b'autoGlowPhase',44),(RATE,b'autoGlowRate',43),
            (FRAMES,b'autoGlowFrames',43),(WAITED,b'autoGlowWaited',44),(BASE,b'autoGlowBase',52),(OPEN,b'autoGlowOpen',43),(LOOSE,b'autoGlowLoose',43),*((k,b'autoWet%d'%k,44) for k in (149,150,151)),
            (RAW_START,b'autoRawStart',52),(SHOWN_START,b'autoShownStart',52)]

class Glow:
    GLOW=GLOW
    def __init__(self,mouse):
        self.m,self.ui=mouse,mouse.ui
        self.__dict__.update({k:getattr(self.ui,k) for k in ('b','v','n','save','get','put','require','go','invoke','f','dist','offset','pts','count')})
        self.serial=0
    def valid(self,x):return x+[op(2),op(60,8)]
    def lit(self,x):return [self.b.constant(field(1,4)+field(5,self.ui.s.append(6,x)))]
    def do(self,x):self.b.emit(*x,op(1))
    def tag(self):
        self.serial+=1
        return f'glow{self.serial}_'
    def kill(self,name):
        self.require(self.valid(self.get(GLOW)),name)
        # Let go first. When taking it down fails, stock code calling this must not fail again each time.
        self.save(NEW,self.get(GLOW))
        self.put(GLOW,[op(2)])
        self.do(self.invoke(self.v(NEW),9))
        self.b.label(name)
    def done(self,kind,*parts):
        """A line that closes the one before it. With > the recorder took finished rings for work
        that never ended, until the game was closed."""
        from ux_c24 import VERSION,SEQ
        ux=self.ui.ux
        ux.step()
        ux.caption(ux.join([f'RoadCraft AutoRoad {VERSION} | #',ux.get(SEQ),f' < {kind} a=',[op(6,1)],*parts]))
    def clock(self):
        """On map ticks, every 100 ms: how many frames there were."""
        self.put(RATE,self.get(FRAMES))
        self.put(FRAMES,self.n(0))
    # ---- inside the stock view
    def lane(self,k):return self.invoke(self.invoke(self.get(GLOW)+[op(10,7)],4,self.n(k)),4,self.empty)
    def ground(self,p,lift=None):
        self.b.emit(*self.ui.height(p),*(lift+[op(40)] if lift else []),*p,op(73,5),op(1))
    def write(self,k,place,prepare):
        """Put every point of a line where place(index) says, at once and without new geometry."""
        v,n,save,invoke=self.v,self.n,self.save,self.invoke
        tag=self.tag()
        save(AT,self.lane(k))
        save(TRAIL,invoke(v(AT)+[op(10,10)],4,self.normal))
        save(POINTS,v(AT)+[op(10,11)])
        save(N,invoke(v(TRAIL),32))
        save(LIFT,v(AT)+[op(10,7),op(10,5)])
        prepare()
        # Backwards, so that the first point is left in PLACE for the geom.
        save(I,v(N))
        self.b.label(tag)
        save(I,self.m.inc(v(I),-1))
        save(PLACE,place())
        self.ground(v(PLACE),v(LIFT))
        self.do(invoke(v(TRAIL),39,v(I),v(PLACE)))
        self.require(self.m.lt(v(I),n(1)),tag)
        self.do(invoke(invoke(v(AT)+[op(10,9)],4,n(0)),84,v(PLACE)))
    def ring(self,k,centre,size):
        # centre + (point - base) * size, with the parts that stay the same worked out before
        def prepare():
            self.save(GROWN,self.get(size))
            self.save(NEW,self.offset(self.get(centre),self.get(BASE),self.f(-1)+self.v(GROWN)+[op(47)]))
        self.write(k,lambda:self.offset(self.v(NEW),self.invoke(self.v(POINTS),4,self.v(I)),self.v(GROWN)),prepare)
    def tie(self):
        real=[self.ui.real]
        def prepare():
            self.save(GROWN,self.get(HERE))
            self.save(NEW,self.invoke(self.invoke(self.get(THERE),15,self.v(GROWN)),16,self.f(1)+self.m.inc(self.v(N),-1)+real+[op(50)]))
        self.write(TIE,lambda:self.offset(self.v(GROWN),self.v(NEW),self.v(I)+real),prepare)
    # ---- once per planning session
    def make(self):
        b,v,n,f,save,put,get,require,go,invoke=self.b,self.v,self.n,self.f,self.save,self.put,self.get,self.require,self.go,self.invoke
        plus=lambda x,y:x+y+[op(40)]
        push=lambda a,x:self.do(invoke(a,6,x))
        LANES,ROW=TRAIL,POINTS                  # free until the first write
        self.ui.ux.begin('rings')
        put(BAD,n(1))                           # until all three lines have passed
        save(LANES,[self.ui.lanes])
        # Only the start ring is seen before it is written again. The other two are hidden until every
        # point has been put on the ground, so they are made level with the cursor.
        level=v(TO)+[op(10,5)]
        for shape in (START,END):
            save(ROW,[self.ui.vectors])
            for x,z in shape:
                save(PLACE,self.ui.native(72,plus(v(TO)+[op(10,4)],f(round(x,3))),level,plus(v(TO)+[op(10,6)],f(round(z,3)))))
                if shape is START:self.ground(v(PLACE))
                push(v(ROW),v(PLACE))
            push(v(LANES),v(ROW))
        # The line only needs its number of points here.
        save(ROW,[self.ui.vectors])
        save(I,n(0))
        b.label('glowRow')
        save(PLACE,self.ui.native(72,plus(v(TO)+[op(10,4)],v(I)+[self.ui.real]),level,v(TO)+[op(10,6)]))
        push(v(ROW),v(PLACE))
        save(I,self.m.inc(v(I)))
        require(self.m.eq(v(I),n(LINE)),'glowRow')
        push(v(LANES),v(ROW))
        save(NEW,[self.ui.view])
        self.do(invoke(v(NEW),8,v(LANES),f(WIDTH)))
        for k in (A,B,TIE):
            # Look for the trail by its name, asking for a missing one could stop the script.
            tag=self.tag()
            save(AT,invoke(invoke(v(NEW)+[op(10,7)],4,n(k)),4,self.empty))
            save(I,invoke(v(AT)+[op(10,10)],15))
            b.label(tag)
            require(invoke(v(I),6)+[op(33)],'glowBad')      # 6 is true past the last entry
            require(invoke(v(I),5)+self.normal+[op(60,8)],tag+'found')
            self.do(invoke(v(I),7))
            go(tag)
            b.label(tag+'found')
            save(N,invoke(invoke(v(I),4),32))
            require(self.m.lt(n(0),v(N)),'glowBad')
            require(self.m.lt(v(N),self.m.inc(invoke(v(AT)+[op(10,11)],13))),'glowBad')
        save(I,[op(2)])                         # stock lets go of an iterator before the dict changes
        put(GLOW,v(NEW))
        self.do(invoke(get(GLOW),10))
        for k in (B,TIE):self.do(invoke(self.lane(k),19))
        put(BASE,invoke(v(TO),8))
        put(HERE,invoke(v(TO),8))
        put(SIZE_A,f(BORN))
        put(OPEN,n(0))
        put(PHASE,f(0))
        self.done('rings ready',' N=',v(N))
        go('glowOut')
        b.label('glowBad')
        save(I,[op(2)])
        self.do(invoke(v(NEW),9))
        self.done('rings unknown')
        go('return')
    # ---- every frame
    def ease(self,centre,size):
        """Move a ring towards TO and WANT. MOVED: 1 the size changed, 2 the place too."""
        v,n,f,save,put,get,require=self.v,self.n,self.f,self.save,self.put,self.get,self.require
        tag=self.tag()
        minus=lambda x,y:x+y+[op(44)]
        near=lambda x,k:(x+f(k)+[op(62,9)],f(-k)+x+[op(62,9)])
        save(NEW,self.offset(get(centre),self.invoke(v(TO),15,get(centre)),v(PART)))
        require(self.dist(v(NEW),v(TO))+f(.02)+[op(62,9)],tag+'far')
        save(NEW,self.invoke(v(TO),8))
        b=self.b
        b.label(tag+'far')
        save(GROWN,get(size)+minus(v(WANT),get(size))+v(PART)+[op(47),op(40)])
        for test in near(minus(v(WANT),v(GROWN)),.002):require(test,tag+'grows')
        save(GROWN,v(WANT))
        b.label(tag+'grows')
        save(MOVED,n(2))
        require(self.m.le(self.dist(v(NEW),get(centre)),f(0)),tag+'moved')
        save(MOVED,n(1))
        for test in near(minus(v(GROWN),get(size)),1e-6):require(test,tag+'moved')
        save(MOVED,n(0))
        b.label(tag+'moved')
        put(centre,v(NEW))
        put(size,v(GROWN))
    def frame(self):
        from mouse_c25 import DRAGGING,HEAD_NODE,EVENT
        from controls_c19 import HELD,DRAG
        b,v,n,f,save,put,get,require,go,invoke=self.b,self.v,self.n,self.f,self.save,self.put,self.get,self.require,self.go,self.invoke
        m,real=self.m,[self.ui.real]
        mul=lambda x,y:x+y+[op(47)]
        plus=lambda x,y:x+y+[op(40)]
        minus=lambda x,y:x+y+[op(44)]
        self.empty,self.normal=self.lit(b'EMPTY'),self.lit(b'NORMAL')
        b.label('glow')
        require(m.lt(self.count,n(2)),'return')
        require(get(BAD)+n(1)+[op(60,8)],'return')
        # An error in the game ends a frame halfway. Found at the next one: no more rings, clicks plan at once.
        require(m.eq(get(BAD),n(2)),'glowSound')
        put(BAD,n(1))
        put(GLOW,[op(2)])
        put(GOAL,[op(2)])
        self.done('rings broken')
        go('return')
        b.label('glowSound')
        put(BAD,n(2))
        save(5,self.ui.native(953))
        require(self.valid(v(5)),'glowOut')
        # Frames stop before the map guards that fill local 2, so ask for the manager here.
        root=b.constant(constants(self.ui.s,'GetPlansManager')[0])
        session=b.constant(constants(self.ui.s,'InEagleMode')[1])
        save(2,[op(9,(root>>8)-0x800000),session,*call(7,1),*call(246)])
        cam=v(2)+[op(10,22)]
        save(HIT,[op(2)])
        require(invoke(cam,35)+[op(33)],'glowHit')
        save(71,invoke(cam,31))
        require(self.valid(v(71)),'glowHit')
        require(invoke(v(71),8),'glowHit')
        save(HIT,invoke(invoke(v(71),6),8))
        self.ground(v(HIT))
        b.label('glowHit')
        def cursor(otherwise):
            """TO: under the cursor, or where the ring is while the cursor is over the panel."""
            tag=self.tag()
            save(TO,otherwise)
            require(self.valid(v(HIT)),tag)
            save(TO,v(HIT))
            b.label(tag)
        first=invoke(self.pts,4,n(0))
        require([*get(GLOW),op(2),op(60,7)],'glowMove')
        save(TO,v(HIT))
        require(m.eq(self.count,n(1)),'glowFree')
        save(TO,first)
        b.label('glowFree')
        require(self.valid(v(TO)),'glowOut')
        self.make()
        b.label('glowMove')
        # Seconds since the last frame, from the frames between two map ticks.
        put(FRAMES,m.inc(get(FRAMES)))
        save(DT,f(1/60))
        require(m.lt(n(0),get(RATE)),'glowRate')
        save(DT,f(.1)+get(RATE)+real+[op(50)])
        b.label('glowRate')
        save(PART,mul(v(DT),f(FOLLOW)))
        require(m.le(f(1),v(PART)),'glowPart')
        save(PART,f(1))
        b.label('glowPart')
        put(PHASE,plus(get(PHASE),mul(v(DT),f(1/PULSE))))
        require(m.le(f(1),get(PHASE)),'glowPhase')
        put(PHASE,f(0))
        b.label('glowPhase')
        # 0 to 1 and back, rounded at both ends.
        save(WIDE,minus(mul(get(PHASE),f(2)),f(1)))
        require(m.le(v(WIDE),f(0)),'glowBack')
        save(WIDE,mul(v(WIDE),f(-1)))
        b.label('glowBack')
        save(WIDE,mul(mul(v(WIDE),v(WIDE)),minus(f(3),mul(v(WIDE),f(2)))))
        # The same steps of size as the marks, which take over once there is a road.
        cursor(get(HERE))
        require(m.eq(self.count,n(1)),'glowZoom')
        save(TO,first)
        b.label('glowZoom')
        save(101,invoke(invoke(cam+[op(10,8)],25),30,invoke(cam,48)))
        save(Z,mul(self.ui.ux.whole(mul(m.far(v(101),v(TO)),f(3/SIZE)))+real,f(1/3)))
        for limit,low in ((1.,True),(3.,False)):
            require(m.le(v(Z),f(limit)) if low else m.le(f(limit),v(Z)),f'glowSize{int(low)}')
            save(Z,f(limit))
            b.label(f'glowSize{int(low)}')
        save(WIDE,mul(v(Z),plus(f(LOW),mul(v(WIDE),f(HIGH-LOW)))))
        # ---- the start: under the cursor until it is clicked, and again while it is dragged
        require(m.eq(self.count,n(1)),'glowLoose')
        require(m.eq(get(HELD),n(DRAGGING)),'glowFixed')
        require(m.eq(get(DRAG),n(HEAD_NODE)),'glowFixed')
        b.label('glowLoose')
        require(m.eq(get(OPEN),n(1)),'glowShut')
        put(OPEN,n(0))
        for k in (B,TIE):self.do(invoke(self.lane(k),19))
        b.label('glowShut')
        cursor(get(HERE))
        save(WANT,v(WIDE))
        self.ease(HERE,SIZE_A)
        require(m.lt(n(0),v(MOVED)),'glowOut')
        self.ring(A,HERE,SIZE_A)
        go('glowOut')
        b.label('glowFixed')
        save(TO,first)
        save(WANT,v(Z))
        self.ease(HERE,SIZE_A)
        require(m.lt(n(0),v(MOVED)),'glowStill')
        self.ring(A,HERE,SIZE_A)
        b.label('glowStill')
        # ---- the end and the line to it
        save(STARTED,v(MOVED))
        require(m.eq(get(OPEN),n(0)),'glowOpen')
        cursor(first)
        put(THERE,invoke(v(TO),8))
        put(SIZE_B,mul(v(Z),f(BORN)))
        save(STARTED,n(2))
        b.label('glowOpen')
        cursor(get(THERE))
        require(self.valid(get(GOAL)),'glowSeek')
        save(TO,get(GOAL))
        go('glowEnd')
        b.label('glowSeek')
        save(WANT,v(WIDE))
        b.label('glowEnd')
        self.ease(THERE,SIZE_B)
        require(m.lt(n(0),v(MOVED)),'glowRest')
        self.ring(B,THERE,SIZE_B)
        b.label('glowRest')
        # The line costs as much as both rings. It is put right every other frame, and once more at rest.
        require([*v(STARTED),*v(MOVED),op(39),*n(1),op(61,10)],'glowTaut')
        put(LOOSE,m.inc(get(LOOSE)))
        require([*get(OPEN),op(3,0),op(60,7)],'glowTurn')
        put(LOOSE,n(2))
        b.label('glowTurn')
        require(m.lt(n(1),get(LOOSE)),'glowTied')
        b.label('glowTaut')
        require(m.lt(n(0),get(LOOSE)),'glowTied')
        put(LOOSE,n(0))
        self.tie()
        b.label('glowTied')
        require(m.eq(get(OPEN),n(0)),'glowShown')
        put(OPEN,n(1))                          # shown only now, in place
        for k in (B,TIE):self.do(invoke(self.lane(k),18))
        b.label('glowShown')
        require(self.valid(get(GOAL)),'glowOut')
        put(WAITED,plus(get(WAITED),v(DT)))
        require(m.le(f(WAIT),get(WAITED)),'glowOut')
        save(HIT,get(GOAL))
        put(GOAL,[op(2)])
        save(EVENT,n(SETTLED))
        put(BAD,n(0))
        go('mOther')
        b.label('glowOut')
        put(BAD,n(0))
        go('return')
