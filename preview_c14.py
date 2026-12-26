"""Live ribbon drawn with the stock RoadPlanView. It never touches RoadPlansManager plans."""
from trial_c9 import op,field,fields,check
from smart_c11 import PENDING,STATUS
from corridor_c12 import WAYS,NEAR

VIEW,AIM,IDLE,LENGTH=88,89,90,86   # window fields
TICK,DROP,HIDE=4,5,6            # GetRoadPlan arguments, next to C13's 2 and 3
SMART=200.                      # metres. Longer routes are only planned on F.
HOVER=80.                       # metres from the route within which a waypoint is offered
CALM=2                          # ticks at rest before that. Never rebuilt while moving
REST=-2                         # ticks skipped after each ribbon while the cursor moves
SETTLE=3                        # ticks of 100 ms without movement before planning
SPACING=10.
FLAG=70                         # local: 1 while the planner runs for the ribbon

def array_type(s):
    """array<array<Vector3d>>. The module only has array<Vector3d>."""
    types=[v for t,v in s.data if t==5]
    d=dict(fields(types[58]))
    check(d[1]==12 and dict(fields(d[6]))[3]==52,'vector array layout')
    # Field 2 is a ten byte -1 in the stock record. Keep its bytes and only swap field 3.
    raw=d[6]
    check(raw[-2:]==b'\x18\x34','element type field')
    made=field(1,12)+field(6,raw[:-1]+b'\x3a')
    return types.index(made) if made in types else s.append(5,made)

class Live:
    ux=None
    def __init__(self,slot):self.slot=slot
    def bind(self,s,b,**kw):
        self.s,self.b=s,b
        self.__dict__.update(kw)
        from trial_c13 import named
        def cls(t):return (b.constant(field(1,5)+field(6,t))>>8)-0x800000
        self.vectors,self.lanes=op(70,cls(58)),op(70,cls(array_type(s)))
        self.view=op(70,cls(named(s,'RoadPlanView')))
        self.real,self.integer=op(66,cls(44)),op(66,cls(43))
        from catalog_c20 import CURRENT
        catalog=CURRENT.get()
        self.mouse=bool(catalog and catalog.mouse)
    def v(self,i):return [op(6,-i)]
    def n(self,i):return [op(3,i)]
    def when(self,arg,label):
        self.b.emit(op(6,1),op(3,arg),op(60,8))
        self.b.jump(label)
    def head(self):
        self.save(FLAG,self.n(0))
        self.when(DROP,'pDrop')
        self.when(HIDE,'pHide')
    def kill(self,name):
        view=self.get(VIEW)
        self.require(view+[op(2),op(60,8)],name)
        self.b.emit(*self.invoke(view,9),op(1))
        self.put(VIEW,[op(2)])
        self.b.label(name)
    def link(self):
        self.b.emit(op(6),*self.v(2),op(73,self.slot),op(1))
    def divert(self,label):
        """Leave shared planner code when it was running for the ribbon."""
        self.b.emit(*self.v(FLAG),op(3,1),op(60,8))
        self.b.jump(label)
    def body(self):
        b,v,n,save,put,get,go,require,invoke,native,dist,offset,height,f=(self.b,self.v,self.n,self.save,self.put,
            self.get,self.go,self.require,self.invoke,self.native,self.dist,self.offset,self.height,self.f)
        from catalog_c20 import CURRENT
        extended=CURRENT.get() is not None
        pts,count,add,clear=self.pts,self.count,self.add,self.clear
        eq=lambda x,y:x+y+[op(60,7)]
        lt=lambda x,y:x+y+[op(61,9)]
        ge=lambda x,y:x+y+[op(62,12)]
        inc=lambda x,k=1:x+n(k)+[op(39)]
        fl=lambda x:x+[self.real]
        mul=lambda x,y:x+y+[op(47)]
        sub=lambda x,y:x+y+[op(44)]
        div=lambda x,y:x+y+[op(50)]
        valid=lambda x:x+[op(2),op(60,8)]
        def grade(p):b.emit(*height(p),*p,op(73,5),op(1))
        def append(a,x):b.emit(*invoke(a,6,x),op(1))
        cam=v(2)+[op(10,22)]
        def keep():
            if self.ux and not self.kept:self.ux.begin('preview',' P=',*self.ux.xz(v(4)))
            # The planner edits the draft. Remember it, and mark the run as a rehearsal.
            save(FLAG,n(1))
            save(88,get(STATUS))
            save(89,get(LENGTH))
            save(87,[self.vectors])
            save(83,n(0))
            b.label(f'pKeep{self.kept}')
            append(v(87),invoke(pts,4,v(83)))
            save(83,inc(v(83)))
            require(eq(v(83),count),f'pKeep{self.kept}')
            self.kept+=1
        self.kept=0
        if extended:
            from ux_c24 import PRE,DIRTY,DIST,VIEWER,SLEEP,READY,NOWHERE,TOONEAR,TOOFAR
            def stage(k,metres=None):
                if metres:put(DIST,metres)
                put(PRE,n(k))
                put(DIRTY,n(1))
        from controls_c19 import poll,enable,DRAG,HELD
        b.label('preview')
        if self.mouse:
            from marks_c33 import Marks,RESUME
            from controls_c19 import SLEEP as STORED
            marks=Marks(self)
            # The map took all roads off the screen and shows them again: go on planning.
            require(eq(get(RESUME),n(1)),'pAwake')
            put(RESUME,n(0))
            require(eq(get(STORED),n(0)),'pAwake')
            enable(self,True)
            b.label('pAwake')
            self.mouse.tick()
        else:poll(self)
        require(eq(get(HELD),n(1)),'noDrag')
        save(119,get(DRAG))
        b.label('noDrag')
        if self.mouse:marks.body()
        require(lt(n(0),count),'pEmpty')
        # Each ribbon is new geometry for the renderer: one every third tick at most.
        require(lt(get(IDLE),n(0)),'pReady')
        put(IDLE,inc(get(IDLE)))
        go('return')
        b.label('pReady')
        save(5,native(953))
        require(valid(v(5)),'return')
        require(eq(count,n(1)),'pRoute')
        if self.mouse:
            from mouse_c25 import MODE,SEG,GROUND,HEAD_NODE,TAIL_NODE
            require(eq(get(MODE),n(1)),'pKill')
            from glow_c35 import GLOW
            require(valid(get(GLOW)),'pLoose')
            self.kill('pLoose')             # the ribbon of a road that was taken back
            require(get(HELD)+n(1)+[op(60,8)],'return')
        require(valid(get(PENDING)),'pCursor')
        save(4,invoke(get(PENDING),8))
        go('pAimed')
        b.label('pCursor')
        require(invoke(cam,35)+[op(33)],'return')
        save(71,invoke(cam,31))
        require(valid(v(71)),'return')
        require(invoke(v(71),8),'return')
        save(4,invoke(invoke(v(71),6),8))
        b.label('pAimed')
        grade(v(4))
        save(6,invoke(pts,4,n(0)))
        save(9,dist(v(6),v(4)))
        require(valid(get(AIM)),'pMoved')
        require(ge(f(1.5),dist(v(4),get(AIM))),'pMoved')
        require(lt(get(IDLE),n(SETTLE)),'return')
        put(IDLE,inc(get(IDLE)))
        require(eq(get(IDLE),n(SETTLE)),'return')
        require(ge(v(9),f(20)),'pNear' if extended else 'return')
        require(ge(f(1200 if extended else SMART),v(9)),'pFar' if extended else 'return')
        if self.mouse:
            # The search blocks the game while it runs. It waits until both ends are chosen.
            stage(READY,self.ux.whole(v(9)))
            go('return')
        else:
            keep()
            save(7,v(4))
            add(v(7))
            go('auto')
        if extended:
            for name,k in (('pNear',TOONEAR),('pFar',TOOFAR)):
                b.label(name)
                stage(k,self.ux.whole(v(9)))
                go('return')
        b.label('pMoved')
        put(AIM,v(4))
        put(IDLE,n(REST))
        if extended:
            require(get(PRE)+n(0)+[op(60,8)],'pStage')
            stage(0)
            b.label('pStage')
        if self.mouse:require(get(GLOW)+[op(2),op(60,7)],'return')     # its own line is up to date
        require(ge(v(9),f(20)),'pKill')
        require(ge(f(1200),v(9)),'pKill')
        # Straight ribbon while moving. At most 60 pieces, whatever the length.
        save(73,[self.vectors])
        save(78,invoke(v(4),15,v(6)))
        save(80,n(1))
        b.label('pQuickN')
        require(ge(f(SPACING),div(v(9),fl(v(80)))),'pQuickMore')
        go('pQuick')
        b.label('pQuickMore')
        require(lt(v(80),n(60)),'pQuick')
        save(80,inc(v(80)))
        go('pQuickN')
        b.label('pQuick')
        save(83,n(0))
        b.label('pQuickLoop')
        save(86,offset(v(6),v(78),div(fl(v(83)),fl(v(80)))))
        grade(v(86))
        append(v(73),v(86))
        save(83,inc(v(83)))
        require(lt(v(80),v(83)),'pQuickLoop')
        go('pPublish')
        b.label('pKill')
        self.kill('pKilled')
        go('return')
        # Confirmed route: draw once per change, then leave it alone.
        b.label('pRoute')
        require(valid(get(PENDING)),'pHover')
        # First press beside a finished route: show it with that waypoint added or removed.
        require(get(IDLE)+n(98)+[op(60,8)],'return')
        put(IDLE,n(98))
        save(4,invoke(get(PENDING),8))
        save(6,invoke(pts,4,n(0)))
        save(7,invoke(pts,11))
        for end in (6,7):require(ge(dist(v(end),v(4)),f(5)),'return')
        keep()
        go('manual')
        # Nothing pressed: rest the cursor beside the route to see it with a waypoint there.
        b.label('pHover')
        if extended:
            # Never run the entire graph at pointer frequency. Editing is
            # speculative until the release handler validates all anchors.
            require(eq(get(HELD),n(1)),'pNotHeld')
            require(invoke(cam,35)+[op(33)],'pFixed')
            save(71,invoke(cam,32 if self.mouse else 31))
            require(valid(v(71)),'pFixed')
            require(invoke(v(71),8),'pFixed')
            save(4,invoke(invoke(v(71),6),8))
            grade(v(4))
            require(valid(get(AIM)),'localMotion')
            require(ge(dist(v(4),get(AIM)),f(.5)),'return')
            b.label('localMotion')
            put(AIM,v(4))
            put(IDLE,n(0))
            # Moving a pin replaces that exact vertex. For a new pin use
            # the segment on which insertion adds the least distance.
            save(100,n(1))
            save(101,n(1))
            save(102,f(1e8))
            require(eq(v(119),n(0)),'localEnds' if self.mouse else 'localPin')
            if self.mouse:
                save(101,get(SEG))
                go('localCopy')
                b.label('localEnds')
                for end,at,beside in ((HEAD_NODE,n(0),n(1)),(TAIL_NODE,inc(count,-1),inc(count,-2))):
                    require(eq(v(119),n(end)),f'localEnd{end}')
                    save(101,at)
                    require(ge(dist(invoke(pts,4,beside),v(4)),f(.1)),'pFixed')
                    go('localPrepare')
                    b.label(f'localEnd{end}')
                go('localPin')
            b.label('localFind')
            require(lt(v(100),count),'localCopy')
            p=invoke(pts,4,inc(v(100),-1))
            q=invoke(pts,4,v(100))
            save(103,sub(dist(p,v(4))+dist(v(4),q)+[op(40)],dist(p,q)))
            require(ge(v(102),v(103)),'localNext')
            save(102,v(103))
            save(101,v(100))
            b.label('localNext')
            save(100,inc(v(100)))
            go('localFind')
            b.label('localPin')
            save(104,invoke(get(WAYS),4,inc(v(119),-1)))
            b.label('localLocate')
            require(lt(inc(v(100)),count),'pFixed')
            require(ge(f(.1),dist(invoke(pts,4,v(100)),v(104))),'localSeek')
            save(101,v(100))
            go('localCopy')
            b.label('localSeek')
            save(100,inc(v(100)))
            go('localLocate')
            b.label('localCopy')
            for j in (-1,0):
                # Prevent a zero-length tangent during a drag across a vertex.
                require(ge(dist(invoke(pts,4,inc(v(101),j)),v(4)),f(.1)),'pFixed')
            require(eq(v(119),n(0)),'localRight')
            go('localPrepare')
            b.label('localRight')
            require(ge(dist(invoke(pts,4,inc(v(101))),v(4)),f(.1)),'pFixed')
            b.label('localPrepare')
            keep()
            clear()
            save(100,n(0))
            b.label('localLoop')
            require(lt(v(100),invoke(v(87),13)),'pCurve')
            require(eq(v(100),v(101)),'localOld')
            add(v(4))
            require(eq(v(119),n(0)),'localAdvance')
            b.label('localOld')
            add(invoke(v(87),4,v(100)))
            b.label('localAdvance')
            save(100,inc(v(100)))
            go('localLoop')
            b.label('pNotHeld')
            if self.mouse:go('pFixed')
            # Long confirmed roads stay visible until an explicit edit.
            require(ge(f(SMART),get(LENGTH)+[self.real]),'pFixed')
        require(invoke(cam,35)+[op(33)],'pFixed')
        save(71,invoke(cam,31))
        require(valid(v(71)),'pFixed')
        require(invoke(v(71),8),'pFixed')
        save(4,invoke(invoke(v(71),6),8))
        save(6,invoke(pts,4,n(0)))
        save(7,invoke(pts,11))
        for end in (6,7):require(ge(dist(v(end),v(4)),f(NEAR)),'pFixed')
        require(eq(v(119),n(0)),'pApart')
        ways=get(WAYS)
        require(valid(ways),'pApart')
        save(83,n(0))
        b.label('pWay')
        require(lt(v(83),invoke(ways,13)),'pApart')
        require(ge(dist(invoke(ways,4,v(83)),v(4)),f(NEAR)),'pFixed')
        save(83,inc(v(83)))
        go('pWay')
        b.label('pApart')
        save(83,n(0))
        b.label('pBeside')
        require(lt(v(83),count),'pFixed')
        require(ge(f(HOVER),dist(invoke(pts,4,v(83)),v(4))),'pFarther')
        go('pOffer')
        b.label('pFarther')
        save(83,inc(v(83)))
        go('pBeside')
        b.label('pOffer')
        require(valid(get(AIM)),'pHoverMoved')
        require(ge(f(1.5),dist(v(4),get(AIM))),'pHoverMoved')
        require(lt(get(IDLE),n(CALM)),'return')
        put(IDLE,inc(get(IDLE)))
        require(eq(get(IDLE),n(CALM)),'return')
        grade(v(4))
        keep()
        go('manual')
        b.label('pHoverMoved')
        put(AIM,v(4))
        put(IDLE,n(0))
        go('return')
        b.label('pFixed')
        require(get(IDLE)+n(99)+[op(60,8)],'return')
        put(IDLE,n(99))
        put(AIM,[op(2)])
        b.label('pCurve')
        # Same curve as trial_c132.curve, so the ribbon matches the road that gets built.
        save(73,[self.vectors])
        save(75,n(0))
        b.label('pSection')
        save(76,invoke(pts,4,v(75)))
        save(77,invoke(pts,4,inc(v(75))))
        save(78,invoke(v(77),15,v(76)))
        save(79,invoke(v(78),29))
        save(80,n(1))
        b.label('pCount')
        require(lt(v(80),n(12)),'pCounted')
        require(v(79)+mul(fl(v(80)),f(SPACING))+[op(62,10)],'pCounted')
        save(80,inc(v(80)))
        go('pCount')
        b.label('pCounted')
        save(81,v(78))
        save(82,v(78))
        def tangent(slot,p,q):save(slot,invoke(invoke(invoke(q,15,p),19),16,v(79)))
        first=eq(v(75),n(0))
        last=eq(inc(v(75),2),count)
        require(first+[op(33)],'pNoPrev')
        tangent(81,invoke(pts,4,inc(v(75),-1)),v(77))
        b.label('pNoPrev')
        require(last+[op(33)],'pNoNext')
        tangent(82,v(76),invoke(pts,4,inc(v(75),2)))
        b.label('pNoNext')
        for k,(mine,other,test) in enumerate(((81,82,first),(82,81,last))):
            require(test,f'pNatural{k}')
            save(mine,invoke(invoke(v(78),16,f(1.5)),15,invoke(v(other),16,f(.5))))
            b.label(f'pNatural{k}')
        save(83,n(0))
        b.label('pSample')
        save(84,div(fl(v(83)),fl(v(80))))
        save(85,sub(f(1),v(84)))
        save(86,offset(v(76),v(78),v(84)))
        save(86,offset(v(86),invoke(v(81),15,v(78)),mul(mul(v(84),v(85)),v(85))))
        save(86,invoke(v(86),15,invoke(invoke(v(82),15,v(78)),16,mul(mul(v(84),v(84)),v(85)))))
        grade(v(86))
        append(v(73),v(86))
        save(83,inc(v(83)))
        require(lt(v(83),v(80)),'pSectionEnd')
        go('pSample')
        b.label('pSectionEnd')
        save(75,inc(v(75)))
        require(eq(inc(v(75)),count),'pSection')
        save(86,invoke(invoke(pts,11),8))
        grade(v(86))
        append(v(73),v(86))
        b.label('pPublish')
        save(72,[self.lanes])
        append(v(72),v(73))
        save(74,[self.view])
        b.emit(*invoke(v(74),8,v(72),v(2)+[op(10,11)]),op(1))
        b.emit(*invoke(v(74),10),op(1))
        self.kill('pSwap')              # after the new one exists, so it does not blink
        put(VIEW,v(74))
        require(eq(v(FLAG),n(1)),'return')
        if extended:
            require(eq(invoke(v(87),13),n(1)),'pRestore')
            stage(READY,get(LENGTH))
        go('pRestore')
        # Planning for the ribbon must leave the draft exactly as it was: as before.
        b.label('pFail')
        require(eq(invoke(v(87),13),n(1)),'pRefused')
        self.kill('pFailed')
        if extended:stage(NOWHERE)
        go('pRestore')
        b.label('pRefused')
        save(FLAG,n(2))
        # A waypoint that does not work: back to the route as it stands.
        b.label('pRestore')
        clear()
        save(83,n(0))
        b.label('pBack')
        add(invoke(v(87),4,v(83)))
        save(83,inc(v(83)))
        require(eq(v(83),invoke(v(87),13)),'pBack')
        put(STATUS,v(88))
        put(LENGTH,v(89))
        require(eq(v(FLAG),n(2)),'return')
        save(FLAG,n(0))
        go('pCurve')
        if extended:
            # An empty draft still answers Backspace while it has something to give back.
            b.label('pEmpty')
            self.kill('pBlank')
            put(IDLE,n(0))
            put(AIM,[op(2)])
            from controls_c19 import HIST
            if self.mouse:go('return')
            require(get(HIST)+[op(2),op(60,7)],'return')
            enable(self,False)
            go('return')
        b.label('pDrop')
        if extended:put(SLEEP,n(1))     # kept on the manager until the next F, see UX.wake
        else:clear()
        put(PENDING,[op(2)])
        b.label('pHide')
        if extended:
            put(VIEWER,[op(2)])
            put(PRE,n(0))
        else:b.label('pEmpty')
        if self.mouse:
            from mouse_c25 import MODE as PLANNING
            save(184,get(PLANNING))
            require(eq(get(RESUME),n(1)),'pPlanned')     # hidden twice in a row
            save(184,n(1))
            b.label('pPlanned')
            enable(self,False)
            require(eq(get(SLEEP),n(0)),'pStored')
            put(RESUME,v(184))
            b.label('pStored')
            marks.kill('pUnmarked')
            self.mouse.glow.kill('pUnlit')
        else:enable(self,False)
        self.kill('pHidden')
        put(IDLE,n(0))
        put(AIM,[op(2)])
        go('return')
