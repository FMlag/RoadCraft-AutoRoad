"""C25 planning mode: draw a road with the mouse, the way stock convoy routes are drawn.

N (key_c26) enters and leaves. Left click continues the road, holding a point or the road
drags it. Right click removes a point or undoes a step. Stock pans the map with the right
button held and turns it with the middle one, so a press during which the camera moved is no click.
Two clicks on the end submit. Buttons are sampled every frame, 100 ms ticks miss quick clicks.
"""
from i18n_c54 import Messages, tr
from trial_c9 import Script,op,call,constants,check,field,fields
from smart_c11 import PENDING,STATUS,ERROR
from corridor_c12 import WAYS,MAX_WAYS,LIMIT,ANCHORS
from controls_c19 import HELD,UNDO,DRAG,DIST,DIRTY,DROPPED,NUM

MODE,INS,SEG,LOCK,PRESS,CAMERA,REACH,LAST,READY=range(113,122)
FRAME=8                         # GetRoadPlan argument. 7 belongs to co-op
DRAGGING,IGNORED,GROUND,DOWN=range(1,5)     # HELD: moving, void, open ground, pressed on the road
HEAD_NODE,TAIL_NODE=-1,-2       # DRAG for both ends, waypoints are 1..n
READY_TO_SUBMIT=99              # TIMES after the first click on the end
ARMED,HINT,TIGHT,OVERLONG,BROKEN=50,51,52,53,55
DESCRIPTIONS=33,34,35            # container, point, zone
EXTENDED,DELETED=1,2            # LAST: what the previous edit did
AIM,IDLE,LENGTH,TIMES=89,90,86,92
LOCK_TURN,FREE_TURN,LOCK_MOVE,FREE_MOVE=145,146,147,148      # EagleCameraController
EVENT=151                       # local: which button changed
LEG=20.
from marks_c33 import RESUME,say
from glow_c35 import Glow,GLOW,GOAL,HIT,WAITED,SETTLED
PICK=(.015,8.,40.)              # share of the camera distance, least and most metres
STILL=(.006,1.5,30.)             # allow some movement on a right click
MOVE=(.0015,.45,2.)              # shorter left drags must not arm a submission
EDGE_PIN=60

def layout():
    return [(MODE,b'autoMode',43),(INS,b'autoInsert',43),(SEG,b'autoSegment',43),(LOCK,b'autoLock',43),
            (PRESS,b'autoPress',52),(CAMERA,b'autoCamera',52),(REACH,b'autoReach',44),(LAST,b'autoLast',43),(READY,b'autoButtons',43),
            *((READY+1+k,name,58) for k,name in enumerate((b'autoRoadNodes',b'autoRoadLinks',b'autoRoadState',b'autoRoadBlocks'))),
            *menu_fields()]

def menu_fields():
    from settings_c32 import window_fields
    return window_fields()          # fields without a menu stay unused

def hook(s,slot):
    """Ask the draft once per frame, only while it is in planning mode."""
    fn='UpdateZonesState'
    c=s.original[fn].copy()
    check(len(c)==52 and c[:2]==[op(6),op(10,36)] and not any(w&255 in (28,29,30,31,32) and w>>8==0x800000 for w in c),'zone frame')
    draft=[op(6),op(10,slot)]
    at=len(c)
    saved,c[0]=c[0],op(32,at)
    done=at+18
    block=[*draft,op(2),op(60,8),op(28,done),*draft,op(10,MODE),op(3,1),op(60,7),op(28,done),
           *draft,op(3,FRAME),*call(73,1),op(1)]
    check(len(block)==done-at,'frame block')
    s.replace(fn,c+block+[saved,op(32,1)])

def lock(ui,on):
    """Hold the map still while a point is dragged, with the calls stock route editing uses.

    SetControlEnabled also stops the ray under the cursor, which the drag preview needs.
    """
    b=ui.b
    tag=f'lock{len(b.words)}'
    ui.require(ui.get(LOCK)+ui.n(int(not on))+[op(60,7)],tag)
    root=b.constant(constants(ui.s,'GetPlansManager')[0])
    session=b.constant(constants(ui.s,'InEagleMode')[1])
    ui.save(150,[op(9,(root>>8)-0x800000),session,*call(7,1),*call(199)])
    ui.require(ui.v(150)+[op(2),op(60,8)],tag)
    for slot in (LOCK_MOVE,LOCK_TURN) if on else (FREE_MOVE,FREE_TURN):b.emit(*ui.invoke(ui.v(150),slot),op(1))
    ui.put(LOCK,ui.n(int(on)))
    b.label(tag)

# Codes per draft action: left or R, right or Backspace.
BUTTONS={31:((b'mouse',0),(b'keyboard',19)),32:((b'mouse',1),(b'keyboard',14))}

def buttons(ui):
    """Make both actions of this draft, once, like the planning key.

    The ones that come with the window resource never reported a press in the game.
    """
    from key_c26 import tools,array
    from trial_c13 import named
    s,b,v,n=ui.s,ui.b,ui.v,ui.n
    tag=f'buttons{len(b.words)}'
    ui.require(ui.get(READY)+n(0)+[op(60,7)],tag)
    if not any(dict(fields(x))[3]==716 for t,x in fields(dict(s.data)[4]) if t==2):tools(s)
    cls=lambda t:op(70,(b.constant(field(1,5)+field(6,t))>>8)-0x800000)
    ints=array(s,named(s,'int'))
    hold,inner,outer=cls(named(s,'InputActionHold')),cls(ints),cls(array(s,ints))
    do=lambda x:b.emit(*x,op(1))
    for slot,keys in BUTTONS.items():
        ui.save(150,[hold])
        ui.save(149,ui.invoke(ui.native(716,v(150)),4,n(0)))
        for device,code in keys:
            ui.save(148,[inner])
            do(ui.invoke(v(148),6,n(code)))
            ui.save(147,[outer])
            do(ui.invoke(v(147),6,v(148)))
            do(ui.invoke(v(149),7,[b.constant(field(1,4)+field(5,s.append(6,device)))],v(147)))
        ui.put(slot,v(150))
    ui.put(READY,n(1))
    b.label(tag)

class Mouse:
    def __init__(self,ui,ux,water):
        self.ui,self.ux,self.water=ui,ux,water
        self.__dict__.update({k:getattr(ui,k) for k in ('b','v','n','save','get','put','require','go','invoke','f','dist','offset','pts','count','add','clear')})
        self.glow=Glow(self)
    def eq(self,x,y):return x+y+[op(60,7)]
    def lt(self,x,y):return x+y+[op(61,9)]
    def le(self,x,y):return y+x+[op(62,12)]
    def inc(self,x,k=1):return x+self.n(k)+[op(39)]
    def far(self,p,q):return self.invoke(self.invoke(p,15,q),29)
    def tell(self,k):
        self.put(ERROR,self.n(k))
        self.go('return')
    def before_build(self):
        """EndEdit constructs the road from three descriptions in the window resource.

        Without them it stops halfway and nothing tells the player, as C28 did.
        """
        for k,slot in enumerate(DESCRIPTIONS):
            self.require(self.get(slot)+[op(2),op(60,7)],f'desc{slot}')
            self.put(NUM,self.n(k+1))
            self.tell(BROKEN)
            self.b.label(f'desc{slot}')
        self.ux.begin('build')
    def limit(self,out,rule):
        """A distance on screen, as metres on the ground at the pressed depth."""
        share,low,high=rule
        tag=f'limit{len(self.b.words)}'
        self.save(out,self.get(REACH)+self.f(share)+[op(47)])
        self.require(self.le(self.v(out),self.f(low)),tag+'a')
        self.save(out,self.f(low))
        self.b.label(tag+'a')
        self.require(self.le(self.f(high),self.v(out)),tag+'b')
        self.save(out,self.f(high))
        self.b.label(tag+'b')
    def aim(self,miss,why=lambda k:None):
        """Local 4: ground under the cursor. 101: the camera."""
        save,require,invoke,v=self.save,self.require,self.invoke,self.v
        why(1)
        cam=v(2)+[op(10,22)]
        require(invoke(cam,35)+[op(33)],miss)
        why(2)
        save(100,invoke(cam,32))
        require(v(100)+[op(2),op(60,8)],miss)
        require(invoke(v(100),8),miss)
        save(4,invoke(invoke(v(100),6),8))
        why(3)
        save(5,self.ui.native(953))
        require(v(5)+[op(2),op(60,8)],miss)
        why(0)
        self.b.emit(*self.ui.height(v(4)),*v(4),op(73,5),op(1))
        save(101,invoke(invoke(cam+[op(10,8)],25),30,invoke(cam,48)))
    def remember(self):
        self.put(PRESS,self.invoke(self.v(4),8))
        self.put(CAMERA,self.v(101))
        self.put(REACH,self.far(self.v(101),self.v(4)))
    def panned(self,label):
        """Leave when the camera moved since the press: that was panning or turning, not a click."""
        self.limit(102,(.01,.5,1e6))
        self.require(self.le(self.far(self.v(101),self.get(CAMERA)),self.v(102)),label)
    def nodes(self):
        """Local 103: start, waypoints, end."""
        b,v,n,save,require,invoke=self.b,self.v,self.n,self.save,self.require,self.invoke
        tag=f'nodes{len(b.words)}'
        push=lambda x:b.emit(*invoke(v(103),6,x),op(1))
        save(103,[self.ui.vectors])
        require(self.lt(n(0),self.count),tag)
        push(invoke(self.pts,4,n(0)))
        require(self.lt(n(1),self.count),tag)
        require(self.get(WAYS)+[op(2),op(60,8)],tag+'End')
        save(104,n(0))
        b.label(tag+'Way')
        require(self.lt(v(104),invoke(self.get(WAYS),13)),tag+'End')
        push(invoke(self.get(WAYS),4,v(104)))
        save(104,self.inc(v(104)))
        self.go(tag+'Way')
        b.label(tag+'End')
        push(invoke(self.pts,11))
        b.label(tag)
    def pick(self):
        """Local 105: index of the point under local 4, or -1."""
        b,v,n,save,require=self.b,self.v,self.n,self.save,self.require
        tag=f'pick{len(b.words)}'
        self.nodes()
        self.limit(106,PICK)
        save(105,n(-1))
        save(104,n(0))
        b.label(tag)
        require(self.lt(v(104),self.invoke(v(103),13)),tag+'Done')
        save(107,self.dist(self.invoke(v(103),4,v(104)),v(4)))
        require(self.le(v(107),v(106)),tag+'Next')
        save(106,v(107))
        save(105,v(104))
        b.label(tag+'Next')
        save(104,self.inc(v(104)))
        self.go(tag)
        b.label(tag+'Done')
    def line(self):
        """INS and SEG: where on the drawn road local 4 lies. INS stays 0 away from it."""
        b,v,n,f,save,require,invoke=self.b,self.v,self.n,self.f,self.save,self.require,self.invoke
        mul=lambda x,y:x+y+[op(47)]
        plus=lambda x,y:x+y+[op(40)]
        self.put(INS,n(0))
        self.limit(106,PICK)
        save(104,n(1))                  # section end
        save(108,n(1))                  # place in the list of points
        b.label('lineLeg')
        require(self.lt(v(104),self.count),'lineDone')
        save(109,invoke(self.pts,4,self.inc(v(104),-1)))
        require(self.lt(n(1),v(104)),'linePast')
        require(self.lt(self.inc(v(108)),invoke(v(103),13)),'linePast')
        require(self.le(self.dist(invoke(v(103),4,v(108)),v(109)),f(.1)),'linePast')
        save(108,self.inc(v(108)))
        b.label('linePast')
        save(110,invoke(invoke(self.pts,4,v(104)),15,v(109)))
        save(111,invoke(v(4),15,v(109)))
        dot=lambda p,q:plus(mul(p+[op(10,4)],q+[op(10,4)]),mul(p+[op(10,6)],q+[op(10,6)]))
        save(112,dot(v(111),v(110))+dot(v(110),v(110))+[op(50)])
        require(self.le(v(112),f(0)),'lineLow')
        save(112,f(0))
        b.label('lineLow')
        require(self.le(f(1),v(112)),'lineHigh')
        save(112,f(1))
        b.label('lineHigh')
        save(107,self.dist(self.offset(v(109),v(110),v(112)),v(4)))
        require(self.le(v(107),v(106)),'lineNext')
        save(106,v(107))
        self.put(INS,v(108))
        self.put(SEG,v(104))
        b.label('lineNext')
        save(104,self.inc(v(104)))
        self.go('lineLeg')
        b.label('lineDone')
    def head(self):
        """Fall through with the event in a local, before any map guard. Most frames stop here."""
        b,n,get,save,require,go,invoke=self.b,self.n,self.get,self.save,self.require,self.go,self.invoke
        require([op(6,1)]+n(FRAME)+[op(60,7)],'mOther')
        require(self.eq(get(MODE),n(1)),'return')
        from key_c26 import step
        require(self.eq(get(READY),n(1)),'mReady')
        self.put(READY,n(2))
        b.emit(*step(self.ui.s,b.constant,'mouse ready'))
        b.label('mReady')
        for k,(slot,state) in enumerate(((31,HELD),(32,UNDO))):
            require(get(slot)+[op(2),op(60,8)],'return')
            require(invoke(get(slot),7),f'mUp{k}')
            require(self.eq(get(state),n(0)),f'mSame{k}')
            save(EVENT,n(2*k))
            go('mOther')
            b.label(f'mUp{k}')
            require(get(state)+n(0)+[op(60,8)],f'mSame{k}')
            save(EVENT,n(2*k+1))
            go('mOther')
            b.label(f'mSame{k}')
        go('glow')
        b.label('mOther')
    def leaving(self):
        """The key during planning mode only leaves it. The road stays."""
        from controls_c19 import enable
        tag=f'mStay{len(self.b.words)}'
        self.require(self.eq(self.get(MODE),self.n(1)),tag)
        enable(self.ui,False)
        say(self.ui,tr('已退出规划模式 · 再按 N 继续','Planning paused. Press N to resume.'))
        self.rest()
        self.go('return')
        self.b.label(tag)
    def rest(self):
        for slot in (ERROR,TIMES,IDLE):self.put(slot,self.n(0))
        self.put(AIM,[op(2)])
    def enter(self):
        from controls_c19 import enable
        self.leaving()                  # maps without a finished AutoRoad skip management
        self.ui.link()
        enable(self.ui,True)
        from catalog_c20 import CURRENT
        from settings_c32 import active
        # Builds with the menu have the planning page, which says so itself.
        if not active(CURRENT.get()):say(self.ui,tr('规划模式已开启 · 左键画点，双击终点提交，N 退出',
                                                   'Click to draw. Double-click the end to submit. N exits.'))
        self.rest()
        self.put(LAST,self.n(0))
        self.go('return')
    def tick(self):
        """A pressed point becomes a drag once the cursor has moved visibly."""
        v,save,require,invoke=self.v,self.save,self.require,self.invoke
        cam=v(2)+[op(10,22)]
        require(self.eq(self.get(HELD),self.n(DOWN)),'mSteady')
        require(invoke(cam,35)+[op(33)],'return')
        save(71,invoke(cam,32))
        require(v(71)+[op(2),op(60,8)],'return')
        require(invoke(v(71),8),'return')
        self.limit(102,MOVE)
        require(self.le(self.v(102),self.dist(invoke(v(71),6),self.get(PRESS))),'return')
        self.put(HELD,self.n(DRAGGING))
        self.put(DIRTY,self.n(1))
        self.put(IDLE,self.n(0))
        self.b.label('mSteady')
    def body(self):
        b,v,n,f,get,put,save,require,go,invoke=(self.b,self.v,self.n,self.f,self.get,self.put,self.save,self.require,self.go,self.invoke)
        from controls_c19 import snapshot,commit,pop
        eq,lt,le=self.eq,self.lt,self.le
        LISTED,KIND,POS=113,114,115          # REPLACE, INSERT, DELETE and where
        REPLACE,INSERT,DELETE=1,2,3
        def check_snap(old):
            # A legal edge can be the very same spot the user dragged
            # from. Report it and do not consume a step of undo history.
            if self.water.spatial.boxes:
                require(le(f(.1),self.dist(v(4),old)),'mEdge')
        def edit(kind,where):
            save(KIND,n(kind))
            save(POS,where)
            go('mEdit')
        b.label('mouse')
        require(eq(get(MODE),n(1)),'return')
        put(DIRTY,n(1))
        from catalog_c20 import CURRENT
        from settings_c32 import active,MENU
        if active(CURRENT.get()):put(MENU,n(0))      # drawing goes on, the menu closes
        for k in range(3):
            require(eq(v(EVENT),n(k)),f'mEvent{k}')
            go(('mPress','mRelease','mRight')[k])
            b.label(f'mEvent{k}')
        require(eq(v(EVENT),n(SETTLED)),'mRightUp')
        put(PENDING,v(HIT))
        self.ux.begin('end',' P=',*self.ux.xz(v(HIT)))
        save(4,invoke(v(HIT),8))
        go('confirm')
        self.glow.frame()
        # ---- left button down
        b.label('mPress')
        put(HELD,n(IGNORED))
        require(get(GOAL)+[op(2),op(60,7)],'return')     # the end is about to be planned
        require(eq(get(UNDO),n(0)),'return')
        # A press that is ignored leaves its reason as k in the log: panel, no ground, no terrain, truck.
        why=lambda k:put(NUM,n(k))
        self.aim('return',why)
        # A click on a truck belongs to the game.
        from trial_c13 import named
        why(4)
        save(116,invoke(v(100),9))
        require(v(116)+[op(2),op(60,8)],'mGround')
        require(invoke(v(116),34,[b.constant(field(1,5)+field(6,named(self.ui.s,'PropTruck')))])+[op(2),op(60,7)],'return')
        b.label('mGround')
        why(0)
        self.remember()
        put(DRAG,n(0))
        put(INS,n(0))
        self.pick()
        require(eq(v(105),n(-1)),'mOnNode')
        require(lt(n(1),self.count),'mOpen')
        # Too close to the end for another point, so the end itself is meant.
        require(self.dist(invoke(self.pts,11),v(4))+f(LEG-.1)+[op(62,9)],'mNotEnd')
        save(105,self.inc(invoke(v(103),13),-1))
        go('mOnNode')
        b.label('mNotEnd')
        self.line()
        require(eq(get(INS),n(0)),'mHold')
        b.label('mOpen')
        put(HELD,n(GROUND))
        go('return')
        b.label('mOnNode')
        put(DRAG,v(105))
        require(eq(v(105),n(0)),'mNotFirst')
        put(DRAG,n(HEAD_NODE))
        go('mHold')
        b.label('mNotFirst')
        require(eq(self.inc(v(105)),invoke(v(103),13)),'mHold')
        put(DRAG,n(TAIL_NODE))
        b.label('mHold')
        put(HELD,n(DOWN))
        lock(self.ui,True)
        go('return')
        # ---- left button up
        b.label('mRelease')
        save(117,get(HELD))
        save(118,get(DRAG))
        put(HELD,n(0))
        put(DRAG,n(0))
        lock(self.ui,False)
        put(IDLE,n(0))
        put(AIM,[op(2)])
        require(v(117)+n(IGNORED)+[op(60,8)],'return')
        self.aim('mLost')
        require(eq(v(117),n(GROUND)),'mGrip')
        self.panned('return')
        b.label('mGrip')
        self.limit(102,MOVE)
        save(LISTED,get(TIMES))
        put(TIMES,n(0))
        put(ERROR,n(0))
        self.ux.begin('click',' P=',*self.ux.xz(v(4)))
        require(eq(v(117),n(GROUND)),'mRoad')
        # Open ground: the road goes on from its end. The first two points use the stock checks.
        put(LAST,n(-EXTENDED))
        require(lt(self.count,n(2)),'mExtend')
        require(eq(self.count,n(1)),'mFirst')
        save(9,self.dist(invoke(self.pts,4,n(0)),v(4)))
        require(le(f(LEG),v(9)),'uxNear')
        # The end ring closes first. Planning can hold the game for a moment, that would eat it.
        require(get(GLOW)+[op(2),op(60,8)],'mFirst')
        put(GOAL,v(4))
        put(WAITED,f(0))
        go('return')
        b.label('mFirst')
        put(PENDING,v(4))
        go('confirm')
        b.label('mExtend')
        self.nodes()
        from room_c37 import snap
        save(225,invoke(v(103),11))
        snap(self.water,4,225,'snapExtend','uxEnd')
        edit(INSERT,invoke(v(103),13))
        b.label('mRoad')
        put(LAST,n(0))
        save(119,n(0))
        require(le(v(102),self.dist(v(4),get(PRESS))),'mClicked')
        save(119,n(1))
        b.label('mClicked')
        require(eq(v(118),n(0)),'mNode')
        require(eq(v(119),n(0)),'mInsert')
        save(4,invoke(get(PRESS),8))
        b.label('mInsert')
        save(119,n(0))
        edit(INSERT,get(INS))
        b.label('mNode')
        require(eq(v(119),n(0)),'mMove')
        require(eq(v(118),n(TAIL_NODE)),'mHint')
        require(eq(v(LISTED),n(READY_TO_SUBMIT)),'mArm')
        put(PENDING,invoke(invoke(self.pts,11),8))
        go('confirm')
        b.label('mArm')
        put(TIMES,n(READY_TO_SUBMIT))
        self.tell(ARMED)
        b.label('mHint')
        self.tell(HINT)
        b.label('mMove')
        save(119,n(0))
        require(eq(v(118),n(HEAD_NODE)),'mMoveEnd')
        self.nodes()
        require(lt(n(1),invoke(v(103),13)),'mOnlyStart')
        save(225,invoke(v(103),4,n(1)))
        snap(self.water,4,225,'snapHead','mBad')
        go('mHeadReady')
        b.label('mOnlyStart')
        snap(self.water,4,None,'snapSingle','mBad')
        b.label('mHeadReady')
        check_snap(invoke(self.pts,4,n(0)))
        edit(REPLACE,n(0))
        b.label('mMoveEnd')
        self.nodes()
        require(eq(v(118),n(TAIL_NODE)),'mMoveWay')
        save(225,invoke(v(103),4,self.inc(invoke(v(103),13),-2)))
        snap(self.water,4,225,'snapTail','uxEnd')
        check_snap(invoke(self.pts,11))
        edit(REPLACE,self.inc(invoke(v(103),13),-1))
        b.label('mMoveWay')
        edit(REPLACE,v(118))
        b.label('mEdge')
        self.tell(EDGE_PIN)
        b.label('mLost')
        require(v(117)+n(GROUND)+[op(60,8)],'return')
        self.tell(DROPPED)
        # ---- right button or Backspace
        b.label('mRight')
        put(UNDO,n(IGNORED))
        require([*get(GOAL),op(2),op(60,8)],'mCalm')
        put(GOAL,[op(2)])               # taken back before it was planned
        go('return')
        b.label('mCalm')
        require(eq(get(HELD),n(0)),'mAbort')
        put(UNDO,n(GROUND))              # over the panel: still a plain undo
        self.aim('return')
        self.remember()
        put(UNDO,n(1))
        go('return')
        b.label('mAbort')
        save(117,get(HELD))
        put(HELD,n(IGNORED))
        put(DRAG,n(0))
        put(IDLE,n(0))
        lock(self.ui,False)
        require(v(117)+n(IGNORED)+[op(60,8)],'return')
        require(v(117)+n(GROUND)+[op(60,8)],'return')
        self.tell(DROPPED)
        b.label('mRightUp')
        save(117,get(UNDO))
        put(UNDO,n(0))
        require(v(117)+n(IGNORED)+[op(60,8)],'return')
        require(eq(v(117),n(1)),'mUndo')
        self.aim('return')  # a map pan ending over UI must never delete a pin
        self.panned('return')
        self.limit(102,STILL)
        require(le(self.dist(v(4),get(PRESS)),v(102)),'return')
        self.pick()
        require(v(105)+n(-1)+[op(60,8)],'mUndo')
        # The end that was just placed: step back, so repeated presses keep walking back.
        require(eq(self.inc(v(105)),invoke(v(103),13)),'mDelete')
        require(eq(get(LAST),n(EXTENDED)),'mDelete')
        go('mUndo')
        b.label('mDelete')
        put(TIMES,n(0))
        put(ERROR,n(0))
        put(LAST,n(-DELETED))
        self.ux.begin('delete',' P=',*self.ux.xz(v(4)))
        edit(DELETE,v(105))
        b.label('mUndo')
        put(TIMES,n(0))
        put(ERROR,n(0))
        put(LAST,n(0))
        put(IDLE,n(0))
        put(AIM,[op(2)])
        self.ui.kill('mUndoClean')
        pop(self.ui,'mTrim')
        go('return')
        b.label('mTrim')
        # After deletion or history eviction, shorten the current route
        # rather than replaying obsolete edits or ignoring the click.
        require(lt(n(0),self.count),'return')
        self.nodes()
        save(4,invoke(self.pts,11))
        save(105,self.inc(invoke(v(103),13),-1))
        go('mDelete')
        # ---- one list of points in, a planned road or the old one out
        b.label('mEdit')
        put(IDLE,n(0))
        snapshot(self.ui)
        self.nodes()
        save(ANCHORS,[self.ui.vectors])
        push=lambda x:b.emit(*invoke(v(ANCHORS),6,x),op(1))
        save(104,n(0))
        b.label('mBuild')
        require(eq(v(104),v(POS)),'mOld')
        require(v(KIND)+n(DELETE)+[op(60,8)],'mSkip')
        push(v(4))
        require(eq(v(KIND),n(INSERT)),'mSkip')
        b.label('mOld')
        require(lt(v(104),invoke(v(103),13)),'mSkip')
        push(invoke(v(103),4,v(104)))
        b.label('mSkip')
        save(104,self.inc(v(104)))
        require(lt(invoke(v(103),13),v(104)),'mBuild')
        size=invoke(v(ANCHORS),13)
        require(lt(size,n(2)),'mRoute')
        require(eq(size,n(1)),'mNone')
        save(6,invoke(v(ANCHORS),4,n(0)))
        self.water.spatial.query(v(6),'mBad')
        commit(self.ui)
        self.clear()
        self.add(v(6))
        put(STATUS,n(1))
        b.label('mBare')
        put(WAYS,[op(2)])
        put(LENGTH,n(0))
        go('return')
        b.label('mNone')
        commit(self.ui)
        self.clear()
        put(STATUS,n(0))
        put(ERROR,n(6))
        go('mBare')
        b.label('mRoute')
        require(lt(size,n(MAX_WAYS+3)),'uxFull')
        save(6,invoke(v(ANCHORS),4,n(0)))
        save(7,invoke(v(ANCHORS),11))
        save(9,f(0))
        save(104,n(1))
        b.label('mLegs')
        require(lt(v(104),size),'mLegsDone')
        save(107,self.dist(invoke(v(ANCHORS),4,self.inc(v(104),-1)),invoke(v(ANCHORS),4,v(104))))
        require(le(f(LEG),v(107)),'mTight')
        save(9,v(9)+v(107)+[op(40)])
        save(104,self.inc(v(104)))
        go('mLegs')
        b.label('mLegsDone')
        require(le(v(9),f(LIMIT)),'mOverlong')
        for k,bad in ((6,'mBad'),(7,'uxEnd')):
            save(75,invoke(v(k),8))
            self.water.check(v(75),self.ui.height(v(75)),bad)
        go('manualLong')
        b.label('mTight')
        self.tell(TIGHT)
        b.label('mOverlong')
        put(DIST,self.ux.whole(v(9)))
        self.tell(OVERLONG)
        b.label('mBad')
        self.ux.by_reason('mbad',((3,16),(4,17)),3)

ERRORS={4:'这里走不通 · 换个位置',14:'这里水太深 · 换个位置',15:'这个弯太急 · 向弯道外侧移动',
    18:'会进入禁止施工区 · 换个位置',19:'贴近建筑 · 向外移开',3:'[!] 这里不能设为起点 · 换个位置',
    6:'起点已删除 · 左键重新选起点',27:'已恢复上次的草稿',35:'已放弃这次拖动',36:f'途经点已满 {MAX_WAYS} 个 · 右键先删一个',
    ARMED:'再点一次终点提交施工 · 道路 {o} · {L} 米',HINT:'按住可拖动这个点 · 右键删除',
    TIGHT:'相邻两个点至少隔 20 米',OVERLONG:f'全长会到 {{d}} 米 · 上限 {LIMIT} 米',BROKEN:'[!] 游戏资源缺失（{k}），不能生成道路 · 请退出并导出诊断包'}
ERRORS=Messages(ERRORS,{
    4:'Path blocked. Move point',14:'Too deep. Move point',15:'Widen the turn',
    18:'No-build zone. Move point',19:'Move away from building',3:'Pick a different start',
    6:'Start removed. Click to restart',27:'Draft restored',35:'Drag canceled',
    36:'Right-click to free a slot',ARMED:'Click end again · Road {o}, {L}m',
    HINT:'Drag to move · Right-click to cut',TIGHT:'Keep points 20m apart',
    OVERLONG:f'{{d}}m exceeds {LIMIT}m',BROKEN:'Missing asset {k} · GitHub Issues'})
STAGES=Messages({1:'左键设为终点 · 直线 {d} 米',2:'[!] 到这里没找到路线 · 换个终点'},
                {1:'Click to set end · {d}m direct',2:'No route. Try another end'})
KEEP=(4,14,15,18,19,16,17,3,27,30,31,32,35,36,TIGHT,OVERLONG,45,46,47,BROKEN)
