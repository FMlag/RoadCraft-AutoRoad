"""C24 interaction layer: what the next key press does, exact reasons, kept drafts and a trace.

Only catalog builds use it, those are the ones that get installed. The route search itself is
untouched. Trace lines go to the window caption, the one output seen working in the retail
game. logger_c24.py samples it from outside.
"""
from i18n_c54 import DISPLAY_VERSION
from i18n_c54 import Messages, is_en, tr
from trial_c9 import Script,Code,op,call,check,field,constants,interface,DRAFT
from trial_c13 import named
from smart_c11 import PENDING,STATUS,ERROR
from corridor_c12 import WAYS,MAX_WAYS,LIMIT,MAX_SECTIONS,EXTRA_SAMPLES
from controls_c19 import (HELD,DRAG,HIST,INTENT,NUM,DIST,SEQ,DIRTY,SLEEP,VIEWER,CLOCK,PRE,NWAYS,
                          EDGE,DEPTH,snapshot,commit,nearest)
from hazard_c16 import WET,WARN,DEEP,DEEP_X,DEEP_Z
from manage_c15 import TIMES
from supply_c19 import TRIPS,TONNES
from catalog_c20 import SLOT, LIMIT as ROAD_LIMIT

VERSION=DISPLAY_VERSION
PLANNING='【规划模式】'
LENGTH=86
TICK=4
FORGET,EXPIRE=50,80             # map ticks of 100 ms: cancel presses, messages
START,UNSTART,NEAR_A,FAR_A,END,SUBMIT,CLEARWAYS,REMOVE,FULL,ADD,DISCARD=range(1,12)
READY,NOWHERE,TOONEAR,TOOFAR=range(1,5)     # PRE: settled preview with only a start
RESTORED,SHORT,LONG=27,28,29
END_ZONE,END_WALL,END_WET=30,31,32
DISCARDED,TOOMANY=33,36
NOROUTE,VIA_ZONE,VIA_WALL,VIA_WET,SPENT=40,41,42,43,44
GATE_ZONE,GATE_WALL,GATE_WET=45,46,47
ZONE_START,ZONE_END,ZONE_BOTH,ZONE_CONFIRM,ZONE_SNAPPED=61,62,63,64,65
ZONE_BASE,ZONE_ACK=10,14

class UX:
    mouse=None
    def __init__(self,s,b,live,**kw):
        self.s,self.b,self.live=s,b,live
        self.__dict__.update(kw)
        idx=lambda t:(b.constant(field(1,5)+field(6,t))>>8)-0x800000
        self.string,self.integer=op(66,idx(named(s,'string'))),op(66,idx(43))
    def v(self,i):return [op(6,-i)]
    def n(self,i):return [op(3,i)]
    def valid(self,x):return x+[op(2),op(60,8)]
    def eq(self,x,y):return x+y+[op(60,7)]
    def lt(self,x,y):return x+y+[op(61,9)]
    def le(self,x,y):return y+x+[op(62,12)]       # floats
    def whole(self,x):return x+self.f(.5)+[op(40),self.integer]
    # ---- trace
    def join(self,parts):
        out=[]
        for x in parts:
            out+=[self.b.constant(field(1,4)+field(5,self.s.append(6,x.encode())))] if isinstance(x,str) else x+[self.string]
            if len(out)>1 and x is not parts[0]:out.append(op(41))
        return out
    def xz(self,p):return [p+[op(10,4),self.integer],',',p+[op(10,6),self.integer]]
    def caption(self,x):self.b.emit(op(8),*x,op(7,1),op(3,1),op(16,493),op(1))
    def step(self):self.put(SEQ,self.get(SEQ)+self.n(1)+[op(39)])
    def begin(self,kind,*parts):
        """Written before the work starts. If it stays the last line, that work never ended."""
        self.step()
        self.caption(self.join([f'RoadCraft AutoRoad {VERSION} | #',self.get(SEQ),f' > {kind} a=',[op(6,1)],*parts]))
    def trace(self):
        get,save,v=self.get,self.save,self.v
        self.step()
        parts=[f'RoadCraft AutoRoad {VERSION} | #',get(SEQ),' < a=',[op(6,1)]]
        for key,slot in (('e',ERROR),('s',STATUS),('i',INTENT),('k',NUM),('d',DIST),('r',PRE),('h',HELD),
                         ('t',TIMES),('o',SLOT),('w',NWAYS),('L',LENGTH)):
            parts+=[f' {key}=',get(slot)]
        save(140,self.join(parts+[' n=',self.count]))
        def more(*parts):save(140,v(140)+self.join(['',*parts])+[op(41)])
        self.require(self.lt(self.n(0),self.count),'traceA')
        more(' A=',*self.xz(self.invoke(self.pts,4,self.n(0))))
        self.require(self.lt(self.n(1),self.count),'traceA')
        more(' B=',*self.xz(self.invoke(self.pts,11)))
        more(' b=',get(WARN))         # boxes beside the road with a tree or rock in them
        self.b.label('traceA')
        self.require(self.valid(get(PENDING)),'traceP')
        more(' P=',*self.xz(get(PENDING)))
        self.b.label('traceP')
        if self.mouse:
            # How deep, in centimetres, and where: the last water this step refused.
            self.require(get(DEEP)+self.f(0)+[op(62,10)],'traceU')
            more(' u=',self.whole(get(DEEP)+self.f(100)+[op(47)]),' U=',get(DEEP_X)+[self.integer],',',get(DEEP_Z)+[self.integer])
            self.b.label('traceU')
        save(148,self.n(0))
        self.b.label('traceWay')
        self.require(self.lt(v(148),get(NWAYS)),'traced')
        more(' W=',*self.xz(self.invoke(get(WAYS),4,v(148))))
        save(148,v(148)+self.n(1)+[op(39)])
        self.go('traceWay')
        self.b.label('traced')
        self.caption(v(140))
    # ---- flow hooks, in the order they appear in GetRoadPlan
    def entry(self):
        self.require(self.lt([op(6,1)],self.n(2)),'uxQuiet')
        self.put(DIRTY,self.n(1))
        self.begin('key')
        self.b.label('uxQuiet')
    def stashed(self,no):
        """Fall through when a key press finds the draft an earlier map visit left behind."""
        self.require(self.lt([op(6,1)],self.n(2)),no)
        self.require(self.eq(self.count,self.n(0)),no)
        self.require(self.get(PENDING)+[op(2),op(60,7)],no)
        self.save(149,self.v(2)+[op(10,self.live.slot)])
        old=self.v(149)
        self.require(self.valid(old),no)
        self.require(self.eq(old+[op(10,SLEEP)],self.n(1)),no)
        self.require(self.lt(self.n(0),self.invoke(old+[op(10,52)],13)),no)
    def awake(self):
        """Map ticks only: skip a stored draft and let old presses and messages run out."""
        from catalog_c20 import CURRENT
        from settings_c32 import active
        atlas=active(CURRENT.get())
        get,put,require,n=self.get,self.put,self.require,self.n
        require(self.eq([op(6,1)],n(TICK)),'uxAwake')
        require(self.eq(get(SLEEP),n(0)),'uxBare')
        put(CLOCK,get(CLOCK)+n(1)+[op(39)])
        require(get(TIMES)+n(0)+[op(60,8)],'uxMessage')
        require(get(CLOCK)+n(FORGET)+[op(61,12)],'uxAwake')
        put(TIMES,n(0))
        self.go('uxExpire')
        self.b.label('uxMessage')
        require(get(ERROR)+n(0)+[op(60,8)],'uxAwake')
        require(get(CLOCK)+n(EXPIRE)+[op(61,12)],'uxAwake')
        self.b.label('uxExpire')
        if atlas:
            # Keep uneven work-zone warnings (PRE 11..13 -> ERROR 61..63) persistent while route stays active.
            require(self.lt(n(1),self.count),'uxClear')
            require(self.lt(n(ZONE_BASE),get(PRE)),'uxClear')
            require(self.lt(get(PRE),n(ZONE_ACK)),'uxClear')
            require(self.eq(get(ERROR),get(PRE)+n(ZONE_START-ZONE_BASE-1)+[op(39)]),'uxRestoreZone')
            self.go('uxAwake')
            self.b.label('uxRestoreZone')
            put(ERROR,get(PRE)+n(ZONE_START-ZONE_BASE-1)+[op(39)])
            self.go('uxExpired')
            self.b.label('uxClear')
        put(ERROR,n(0))
        self.b.label('uxExpired')
        put(DIRTY,n(1))
        self.b.label('uxAwake')
    def wake(self):
        from controls_c19 import enable
        self.stashed('uxFresh')
        old,v,n,put,save=self.v(149),self.v,self.n,self.put,self.save
        source=old+[op(10,52)]
        save(148,n(0))
        self.b.label('wakeCopy')
        self.add(self.invoke(source,4,v(148)))
        save(148,v(148)+n(1)+[op(39)])
        self.require(v(148)+self.invoke(source,13)+[op(61,12)],'wakeCopy')
        self.b.emit(*self.invoke(source,22),op(1))
        for slot in (WAYS,STATUS,LENGTH,WARN,TRIPS,TONNES,HIST):put(slot,old+[op(10,slot)])
        # A slope under a work zone is still there. Its warning comes back after "restored".
        self.require(self.lt(n(ZONE_BASE),old+[op(10,PRE)]),'wakeEven')
        self.require(self.lt(old+[op(10,PRE)],n(ZONE_ACK)),'wakeEven')
        put(PRE,old+[op(10,PRE)])
        self.b.label('wakeEven')
        put(ERROR,n(RESTORED))
        from catalog_c20 import CURRENT
        catalog=CURRENT.get()
        if catalog.network and catalog.maps:
            # A road sent to the host still waits for its answer. This window takes the place of
            # the one that sent it, otherwise the answer would go to a draft nobody looks at.
            from permissions_c46 import pending_slot,SENT,TIMEOUT
            self.require(self.eq(self.v(2)+[op(10,pending_slot())],old),'wakeIdle')
            self.b.emit(op(6),*self.v(2),op(73,pending_slot()),op(1))
            put(ERROR,n(SENT))
            self.b.label('wakeIdle')
            self.require(self.eq(old+[op(10,ERROR)],n(TIMEOUT)),'wakeKnown')
            put(ERROR,n(TIMEOUT))
            self.b.label('wakeKnown')
        self.live.link()
        enable(self.live,True)
        put(90,n(0))
        put(89,[op(2)])
        self.go('return')
        self.b.label('uxFresh')
    def intent(self):
        """Say what a second press on this very point will do. Same limits as the handler."""
        put,require,go,n,v=self.put,self.require,self.go,self.n,self.v
        p=v(4)
        def is_(k):
            put(INTENT,n(k))
            go('return')
        put(DIST,n(0))
        put(NUM,n(0))
        require(self.lt(n(0),self.count),'iStart')
        self.save(148,self.dist(self.invoke(self.pts,4,n(0)),p))
        put(DIST,self.whole(v(148)))
        require(self.eq(self.count,n(1)),'iRoute')
        for test,kind in ((v(148)+self.f(3)+[op(62,9)],UNSTART),(v(148)+self.f(20)+[op(62,9)],NEAR_A),
                          (self.le(v(148),self.f(LIMIT)),END)):
            require(test,f'iPast{kind}')
            is_(kind)
            self.b.label(f'iPast{kind}')
        is_(FAR_A)
        self.b.label('iStart')
        is_(START)
        self.b.label('iRoute')
        require(self.le(self.dist(self.invoke(self.pts,11),p),self.f(EDGE)),'iNotEnd')
        is_(SUBMIT)
        self.b.label('iNotEnd')
        require(self.le(v(148),self.f(EDGE)),'iNotStart')
        require(self.lt(n(0),self.get(NWAYS)),'iDiscard')
        is_(CLEARWAYS)
        self.b.label('iDiscard')
        is_(DISCARD)
        self.b.label('iNotStart')
        nearest(self,p,148,'intent')
        put(NUM,v(148))
        require(self.eq(v(148),n(0)),'iRemove')
        require(self.lt(self.get(NWAYS),n(MAX_WAYS)),'iFull')
        is_(ADD)
        self.b.label('iFull')
        is_(FULL)
        self.b.label('iRemove')
        is_(REMOVE)
    def endpoint(self,water,height):
        """A blocked end is certain. Report it instead of whatever the search met last."""
        import room_c37
        room_c37.snap(water,7,6,'snapEnd','uxEnd')
        self.save(9,self.dist(self.v(6),self.v(7)))
        self.require(self.v(9)+self.f(20)+[op(62,12)],'uxNear')
        self.require(self.f(LIMIT)+self.v(9)+[op(62,12)],'uxFar')
        self.save(75,self.invoke(self.v(7),8))
        water.check(self.v(75),height(self.v(75)),'uxEnd')
    def restart(self):
        """F twice on the start: first the waypoints go, then the draft."""
        self.require(self.get(NWAYS)+self.n(0)+[op(61,10)],'uxDiscard')
    def by_reason(self,tag,items,other):
        for reason,code in items:
            self.require(self.eq(self.v(WET),self.n(reason)),f'{tag}{reason}')
            self.put(ERROR,self.n(code))
            self.go('return')
            self.b.label(f'{tag}{reason}')
        self.put(ERROR,self.n(other))
        self.go('return')
    def fail(self,j):
        if j==3:
            self.require(self.lt(self.n(0),self.count),'uxStartBad')
            self.require(self.lt(self.v(99),self.n(EXTRA_SAMPLES+1)),'uxSpent')
            self.by_reason('via',((3,VIA_ZONE),(4,VIA_WALL),(1,VIA_WET)),NOROUTE)
            self.b.label('uxSpent')
            # Keep the actionable highway advice when a wide search also
            # exhausted its sample allowance at a protected road.
            self.by_reason('spent',((3,VIA_ZONE),),SPENT)
            self.b.label('uxStartBad')
            self.by_reason('start',((3,16),(4,17)),3)
        else:self.by_reason('keep',((3,18),(4,19),(1,14),(2,15)),4)
    def exits(self):
        put,n,v,save=self.put,self.n,self.v,self.save
        for label,code in (('uxNear',SHORT),('uxFar',LONG)):
            self.b.label(label)
            put(DIST,self.whole(v(9)))
            put(ERROR,n(code))
            self.go('return')
        self.b.label('uxEnd')
        self.by_reason('end',((3,END_ZONE),(4,END_WALL)),END_WET)
        self.b.label('uxFull')
        if self.live:self.live.divert('pFail')
        put(ERROR,n(TOOMANY))
        self.go('return')
        # The last check walks the finished curve, so the distance along the road is exact.
        self.b.label('uxGate')
        save(148,n(0))
        save(147,self.f(0))
        at=lambda i:self.invoke(self.pts,4,i)
        self.b.label('gateMile')
        self.require(self.lt(v(148),v(75)),'gateMiled')
        save(147,v(147)+self.dist(at(v(148)),at(v(148)+n(1)+[op(39)]))+[op(40)])
        save(148,v(148)+n(1)+[op(39)])
        self.go('gateMile')
        self.b.label('gateMiled')
        put(DIST,self.whole(v(147)+self.dist(at(v(75)),v(86))+[op(40)]))
        self.by_reason('gate',((3,GATE_ZONE),(4,GATE_WALL)),GATE_WET)
        self.b.label('uxDiscard')
        if self.live:commit(self.live)
        self.clear()
        put(WAYS,[op(2)])
        put(STATUS,n(0))
        put(LENGTH,n(0))
        put(ERROR,n(DISCARDED))
        self.go('return')
    def leave(self):
        """Common exit. Ordinary ticks change nothing and stop at the first test."""
        get,put,require,n=self.get,self.put,self.require,self.n
        require(self.eq(get(DIRTY),n(1)),'uxBare')
        put(DIRTY,n(0))
        if self.mouse:
            from mouse_c25 import LAST
            # An edit counts as the previous one only when it went through.
            require(self.eq(get(ERROR),n(0)),'uxWarnLast')
            self.go('uxFlipLast')
            self.b.label('uxWarnLast')
            require(self.lt(n(ZONE_START-1),get(ERROR)),'uxLast')
            self.b.label('uxFlipLast')
            require(self.lt(get(LAST),n(0)),'uxLast')
            put(LAST,n(0)+get(LAST)+[op(43)])
            self.b.label('uxLast')
        put(CLOCK,n(0))
        require(self.lt(self.count,n(2)),'uxKeepPre')
        require(self.lt(n(ZONE_BASE),get(PRE)),'uxKeepPre')
        put(PRE,n(0))
        self.b.label('uxKeepPre')
        put(NWAYS,n(0))
        require(self.valid(get(WAYS)),'uxNoWays')
        put(NWAYS,self.invoke(get(WAYS),13))
        self.b.label('uxNoWays')
        self.trace()
        # The stock header is redrawn by F only. A released key or an expired message is not F.
        require([op(6,1)]+n(TICK)+[op(61,12)] if self.mouse else self.eq([op(6,1)],n(TICK)),'uxBare')
        require(self.valid(get(VIEWER)),'uxBare')
        self.b.emit(*self.invoke(get(VIEWER),30),op(1))
        self.b.label('uxBare')

def fields_for(s):
    from preview_c14 import array_type
    from catalog_c20 import CURRENT
    from mouse_c25 import layout
    screen=named(s,'UiScreenController')
    return [(VIEWER,b'autoViewer',screen),(CLOCK,b'autoClock',43),(PRE,b'autoPreviewState',43),(NWAYS,b'autoWayCount',43),*((k,name,named(s,'RoadPlanView') if t=='view' else t) for k,name,t in (layout() if CURRENT.get().mouse else ()))]

def link_viewer(raw):
    """Hand the list widget to the draft right before each key press reaches it."""
    s=Script(raw)
    fn='SwitchRequestsFilterRequest'
    c=s.original[fn].copy()
    sites=[i for i in range(len(c)) if c[i:i+2]==[op(6),op(10,DRAFT)] and c[i+2] in (op(3,0),op(3,1)) and c[i+3:i+6]==call(73,1)]
    check(len(sites)==2,'draft key calls')
    for i in sites:
        at=len(c)
        saved,c[i]=c[i],op(32,at)
        c+=[op(6),op(6),op(10,DRAFT),op(73,VIEWER),op(1),saved,op(32,i+1)]
    s.replace(fn,c)
    return s.encode()

# {d} DIST, {k} NUM, {w} waypoints, {o} road number, {L} length, {r} metres left of the limit,
# {f} metres left for a detour, {T} tonnes, {K} loads, {g} dragged waypoint
INTENTS={START:'再按 F 设为起点',UNSTART:'再按 F 取消起点',
    NEAR_A:'离起点只有 {d} 米 · 终点至少要 20 米',FAR_A:f'离起点 {{d}} 米 · 上限 {LIMIT} 米，请移近',
    END:'再按 F 设为终点 · 直距 {d} 米 · 可绕行 {f} 米',SUBMIT:'再按 F 提交施工 · 道路 {o} · {L} 米',
    CLEARWAYS:'再按 F 清空 {w} 个途经点，恢复自动路线',DISCARD:'再按 F 清除整条草稿',
    REMOVE:'再按 F 删除途经点 {k}',FULL:f'途经点已满 {MAX_WAYS} 个 · 只能拖动或删除',
    ADD:f'再按 F 添加途经点 · 已有 {{w}}/{MAX_WAYS}'}
STAGES={READY:'可规划约 {d} 米 · 双按 F 设为终点',NOWHERE:'[!] 到这里没找到路线 · 换个终点',
    TOONEAR:'离起点太近 · 至少 20 米',TOOFAR:f'离起点 {{d}} 米 · 上限 {LIMIT} 米'}
ERRORS={1:'光标处没有地面 · 换个角度',3:'[!] 这里不能设为起点 · 换个位置',5:'此处读不到地形高度',
    6:'起点已取消 · 重新选起点',
    4:'途经点附近走不通',14:'途经点附近水太深',15:'途经点处转弯太急 · 向弯道外侧移动',
    18:'途经点会进入禁止施工区',19:'途经点贴近建筑 · 向外移开',
    16:'[!] 起点在原版公路或禁止施工区内 · 移到边界外',17:'[!] 起点贴近建筑 · 移开再试',
    25:'终点 5 米内松开不生效 · 双按 F 才会提交',26:'起点 5 米内松开不生效 · 换个位置',
    27:'已恢复上次的草稿',28:'离起点只有 {d} 米 · 终点至少要 20 米',29:f'离起点 {{d}} 米 · 上限 {LIMIT} 米，请移近或分两次修',
    30:'[!] 终点在原版公路或禁止施工区内 · 移到边界外',31:'[!] 终点贴近建筑 · 移开再试',32:'[!] 终点水太深 · 换个位置',
    33:'草稿已清除',35:'已放弃这次拖动',36:f'途经点已满 {MAX_WAYS} 个 · 先删除一个',
    40:'[!] 没找到可行路线 · 起点已保留，换个终点',41:'[!] 没找到路线，途中被原版公路或禁止施工区隔断 · 分两段修到公路边',
    42:'[!] 没找到路线，途中有建筑 · 换个终点或移近',43:'[!] 没找到路线，途中水太深 · 换个终点或移近',
    44:'[!] 搜索次数已用完，可能仍有路线 · 把终点移近再试',
    45:'[!] 不能提交：距起点 {d} 米处是禁止施工区',46:'[!] 不能提交：距起点 {d} 米处有建筑或障碍',
    47:'[!] 不能提交：距起点 {d} 米处水太深',
    ZONE_START:'起点作业区在斜坡或深水 · 建议移到平地',
    ZONE_END:'终点作业区在斜坡或深水 · 建议移到平地',
    ZONE_BOTH:'起终点作业区在斜坡或深水 · 建议移到平地',
    ZONE_CONFIRM:'作业区在斜坡或深水 · 再次确认仍可提交',
    ZONE_SNAPPED:'起终点作业区已自动微调至平地',
    9:'道路 {k} · 再按两次 F 取消这条路',10:'道路 {k} · 再按一次 F 就会取消',
    11:'道路 {k} 有车在施工 · 停工后才能取消',12:'道路 {k} 已取消 · 可重新选起点',
    22:'已暂停派新车，在路上的车会干完 · 先指路再指路外各按 F 继续',23:'车队已恢复派车',24:f'{ROAD_LIMIT} 个道路编号已用完 · 全部完工后保存并重进'}
CREW={9:'道路 {k} · 再按两次 F 取消，指路外按 F 则暂停或继续派车',11:'道路 {k} 有车在施工 · 指路外按 F 可暂停或继续派车'}
INTENTS=Messages(INTENTS,{
    START:'Press F again to set start',UNSTART:'Press F again to clear start',
    NEAR_A:'{d}m away · Minimum 20m',FAR_A:f'{{d}}m away · Limit {LIMIT}m',
    END:'F to end · {d}m + {f}m spare',SUBMIT:'F to submit road {o} · {L}m',
    CLEARWAYS:'F to clear {w} points and reroute',DISCARD:'F to discard draft',
    REMOVE:'F to remove waypoint {k}',FULL:f'{MAX_WAYS} points · Move or delete one',
    ADD:f'F to add waypoint · {{w}}/{MAX_WAYS}'})
STAGES=Messages(STAGES,{
    READY:'{d}m · Press F twice to set end',NOWHERE:'No route. Try another end',
    TOONEAR:'Too close · Minimum 20m',TOOFAR:f'{{d}}m away · Limit {LIMIT}m'})
ERRORS=Messages(ERRORS,{
    1:'No ground. Rotate the camera',3:'Pick a different start',5:'Terrain height unavailable',
    6:'Start cleared. Pick a new start',4:'Waypoint blocked',14:'Deep water at waypoint',
    15:'Widen the turn',18:'Waypoint in no-build zone',19:'Too close to a building',
    16:'Start on road or in no-build zone',17:'Start near a building',
    25:'At end · Press F twice',26:'Move over 5m from start',27:'Draft restored',
    28:'{d}m away · Minimum 20m',29:f'{{d}}m away · Split at {LIMIT}m',
    30:'End on road or in no-build zone',31:'End near a building',32:'End in deep water',
    33:'Draft cleared',35:'Drag canceled',36:f'{MAX_WAYS} points · Delete one',
    40:'Start kept. Try another end',41:'Road or no-build zone. Split route',
    42:'Building ahead. Try another end',43:'Deep water. Try another end',
    44:'Search limit. Try a closer end',45:'No-build zone at {d}m',
    46:'Obstacle at {d}m',47:'Deep water at {d}m',
    ZONE_START:'Start zone steep or deep',ZONE_END:'End zone steep or deep',
    ZONE_BOTH:'Both zones steep or deep',ZONE_CONFIRM:'Risky zones. Confirm again',
    ZONE_SNAPPED:'Zones moved to level ground',
    9:'Road {k} · F twice to cancel',10:'Road {k} · F again to cancel',
    11:'Road {k} busy. Stop trucks first',12:'Road {k} canceled. Pick a start',
    22:'Paused. F on road, then off road',23:'Auto dispatch resumed',
    24:f'{ROAD_LIMIT} roads. Finish, save and reload'})
CREW=Messages(CREW,{9:'Road {k} · F twice to cancel',
                    11:'Road {k} busy · F off road pauses'})
KEEP=(4,14,15,18,19,25,26,27,35,36,45,46,47,ZONE_START,ZONE_END,ZONE_BOTH,ZONE_CONFIRM,ZONE_SNAPPED)   # the route is still there, so show it too

def header(raw,preview,crew):
    from catalog_c20 import CURRENT
    mouse=preview and CURRENT.get().mouse
    errors_,keep_,stages_,intents_,crew_=ERRORS,KEEP,STAGES,INTENTS,CREW
    if mouse:
        import mouse_c25 as m
        from key_c26 import words, SYMBOL
        if is_en():
            # Only replace the key binding, never the first letter of Finish.
            import re
            def words(x):return re.sub(r'\bF\b',SYMBOL,x)
        errors_,keep_,stages_={**ERRORS,**m.ERRORS},(*m.KEEP,ZONE_START,ZONE_END,ZONE_BOTH,ZONE_CONFIRM,ZONE_SNAPPED),{**STAGES,**m.STAGES}
        errors_,stages_,intents_,crew_=({k:words(x) for k,x in t.items()} for t in (errors_,stages_,INTENTS,CREW))
    if CURRENT.get() and CURRENT.get().network:
        from permissions_c46 import SENT,DENIED,CONFIRMED,TIMEOUT
        errors_={**errors_,SENT:tr('已发送 · 等待房主同步','Sent. Waiting for host'),
                 DENIED:tr('未能发送 · 保留草稿，请重试','Not sent. Draft kept. Retry'),
                 CONFIRMED:tr('道路已同步','Road synced'),
                 TIMEOUT:tr('未收到确认 · 重试或反馈至 GitHub','Host timeout. Retry or use GitHub')}
    s=Script(interface(raw))
    fn='GetViewData'
    old=s.original[fn]
    check(old[48:51]==[op(6),op(10,65),op(28,53)] and old[55]==op(73,5),'widget header')
    b=Code(s,len(constants(s,fn)))
    b.emit(*old)
    b.words[48]=op(32,len(old))
    string=op(66,(b.constant(field(1,5)+field(6,named(s,'string')))>>8)-0x800000)
    draft=[op(6),op(10,DRAFT)]
    get=lambda k:[*draft,op(10,k)]
    count=[*get(52),*call(13)]
    left=lambda k:[op(3,LIMIT),*get(k),op(43)]
    values=dict(d=get(DIST),k=get(NUM),w=get(NWAYS),o=[*get(SLOT),op(3,1),op(39)],L=get(LENGTH),r=left(LENGTH),
                f=left(DIST),T=get(TONNES),K=get(TRIPS),g=get(DRAG))
    lit=lambda x:b.constant(field(1,4)+field(5,s.append(6,x.encode())))
    def text(template,first=True):
        """Leave the filled template on the stack, or append it to the string already there."""
        import re
        for j,x in enumerate(re.split(r'\{(\w)\}',template)):
            if j%2:b.emit(*values[x],string)
            elif x or first:b.emit(lit(x))
            else:continue
            if not first:b.emit(op(41))
            first=False
    if mouse:
        check(old[0]==op(0,2),'header locals')
    # English names the mode on entry, leaving 35 characters for each action.
    prefix=mouse and not is_en()
    if prefix:b.words[0]=op(0,3)
    done=lambda:b.jump('planned',False) if prefix else b.emit(op(32,54))
    serial=[0]
    def when(test,body):
        serial[0]+=1
        label=f'h{serial[0]}'
        b.emit(*test)
        b.jump(label)
        body()
        b.label(label)
    is_=lambda slot,k:[*get(slot),op(3,k),op(60,7)]
    def say(template):
        text(template)
        done()
    b.emit(*draft,op(2),op(60,8))
    b.jump('native')
    from settings_c32 import active,caption
    menu=active(CURRENT.get())
    if menu:
        def parts(items):
            for j,x in enumerate(items):
                if isinstance(x,tuple):
                    label=f'shown{len(b.words)}'
                    b.emit(*get(x[0]),op(3,1),op(60,7))
                    b.jump(label+'off')
                    b.emit(lit(' '+x[2]),op(41))
                    b.jump(label,False)
                    b.label(label+'off')
                    b.emit(lit(' '+x[1]),op(41))
                    b.label(label)
                else:
                    b.emit(lit(x))
                    if j:b.emit(op(41))
            done()
        caption(when,parts,get,is_)
    if mouse:
        def moving():
            when([*get(DRAG),op(3,0),op(61,10)],lambda:say(tr('正在拖动途经点 {g} · 松开重新算路，右键放弃','Move point {g} · Right-click stops')))
            for k,x in ((m.HEAD_NODE,tr('起点','start')),(m.TAIL_NODE,tr('终点','end'))):
                when(is_(DRAG,k),lambda:say(tr(f'正在拖动{x} · 松开重新算路，右键放弃',f'Move {x} · Right-click cancels')))
            say(tr('松开就在这里加途经点 · 右键放弃','Release to add · Right-click undo'))
        when(is_(HELD,m.DRAGGING),moving)
    elif preview:
        def held():
            when([*get(DRAG),op(3,0),op(61,10)],lambda:say(tr('正在拖动途经点 {g} · 尚未复核 · 松开复核，退格放弃','Point {g} · Release to check route')))
            when([*count,op(3,0),op(60,7)],lambda:say(tr('松开设为起点 · 退格放弃','Release to start · Backspace quits')))
            when([*count,op(3,1),op(60,7)],lambda:say(tr('松开设为终点 · 退格放弃','Release to end · Backspace cancels')))
            say(tr('松开添加途经点 · 退格放弃','Release to add · Backspace cancels'))
        when(is_(HELD,1),held)
    def pending():
        for k,x in intents_.items():when(is_(INTENT,k),lambda:say(x))
        say(tr('再按 F 确认选点','Press again to confirm point'))
    when([*get(PENDING),op(2),op(60,8)],pending)
    if mouse and is_en():
        keep_=set(keep_).difference((16,30,m.BROKEN))
    def errors():
        for k,x in {**errors_,**(crew_ if crew else {})}.items():
            def body():
                text(x)
                if k in keep_:when([*count,op(3,1),op(61,10)],lambda:text(tr(' · 路线保留 {L} 米',' · {L}m'),False))
                if preview and not mouse and k==33:text(tr(' · 退格可恢复',' · Backspace restores'),False)
                done()
            when(is_(ERROR,k),body)
    when([*get(ERROR),op(3,0),op(60,8)],errors)
    submitted=tr('道路 {o} 已提交 · 自动车队开着会自行开工，否则重开地图派工','Road {o} submitted · Check crew') if menu else (
        tr('道路 {o} 已提交 · 关闭再打开地图即可派工','Road {o} sent. Reopen map to assign') if not crew else
        tr('道路 {o} 已提交 · 车队会自动开工','Road {o} sent. Crew starts now'))
    when(is_(STATUS,20),lambda:say(submitted))
    if mouse:
        def outside():
            when([*count,op(3,0),op(60,7)],lambda:b.jump('native',False))
            say(tr('草稿已保留 · {L} 米 · 按 N 继续规划','Draft saved · {L}m · N to resume'))
        when(is_(m.MODE,0),outside)
        when([*count,op(3,0),op(60,7)],lambda:say(tr('左键点起点 · 右键拖动地图 · N 退出','Plan: Click start · N exit')+(tr(' · M 设置',' · M menu') if menu else '')))
    else:when([*count,op(3,0),op(60,7)],lambda:b.jump('native',False))
    def one():
        for k,x in stages_.items():when(is_(PRE,k),lambda:say(x))
        say(tr('起点已定 · 左键点下一个点 · 右键撤销','Click next point · Right-click undo') if mouse else
            tr('起点已定 · 移动光标停稳可预览，双按 F 设终点','Hover to preview · F twice to end') if preview else
            tr('起点已定 · 移到终点双按 F','Press F twice at the end'))
    when([*count,op(3,1),op(60,7)],one)
    for k in (ZONE_START,ZONE_END,ZONE_BOTH):
        def zwarn(k=k):
            text(ERRORS[k])
            text(tr(' · 路线保留 {L} 米',' · {L}m'),False)
            done()
        when(is_(PRE,ZONE_BASE+k-ZONE_START+1),zwarn)
    if is_en():
        # Show hazards and section limits before the ordinary estimate.
        when([*count,op(3,MAX_SECTIONS),op(61,10)],lambda:say('Section limit · {L}m · {T}t sand'))
        def obstacles():
            text('Road {o} · {L}m · Obstacles ')
            b.emit(*get(WARN),string,op(41))
            done()
        when([*get(WARN),op(3,0),op(61,10)],obstacles)
        text('R{o} {L}m · ~{T}t sand, {K} trips')
    else:
        text('可提交 · 道路 {o} · {L} 米 余 {r} · 途经点 {w}'+f'/{MAX_WAYS}'+' · 沙约 {T} 吨 {K} 趟')
        when([*get(WARN),op(3,0),op(61,10)],lambda:(b.emit(lit(' · 树石 '),op(41),*get(WARN),string,op(41),lit(' 处'),op(41))))
        when([*count,op(3,MAX_SECTIONS),op(61,10)],lambda:text(' · 段数已满',False))
        text(' · 左键续画或拖点 · 双击终点提交' if mouse else ' · 终点双按 F 提交'+(' · 按住 R 加点或拖点' if preview else ''),False)
    done()
    if prefix:
        b.label('planned')
        b.emit(op(72,-3),op(1))
        b.emit(*is_(m.MODE,1))
        b.jump('plain')
        b.emit(lit(PLANNING),op(6,-3),op(41),op(32,54))
        b.label('plain')
        b.emit(op(6,-3),op(32,54))
    b.label('native')
    b.emit(old[48],op(32,49))
    b.finish(fn)
    return s.encode()
