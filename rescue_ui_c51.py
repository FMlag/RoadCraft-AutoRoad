"""C53: taking over a stuck truck of the crew, as the planning page shows it.

Two parts of the page (map_panel_c42) live here: the third right of the members, "成员接管脱困", and
the middle button of the road list, which takes a truck over and hands it back. What happens to the
truck is up to takeover_c51. This file only reads its numbers and calls GetRoadPlan with one of
three arguments, the way the button that cancels a road does.

C53: a row under the settings, "集结缺车", brings the trucks that are missing to the work zone. Single
player and the host have it, members see nothing of it. relay_c16 counts while it does so.

Nothing is imported from the page while loading, the page imports this file.

C54: every word is a pair, Chinese and English. T gives the one of the language the build is made in,
so nothing here may read T while loading. From outside the names work as before, see __getattr__.
"""
from i18n_c54 import REPO_URL,RESCUE_RESULTS,is_en,language,tr
from trial_c9 import op,call

class Texts(dict):
    """Pairs by name. T.NAME: what the current language says, T['NAME']: both."""
    def __init__(self,**pairs):
        for name,(zh,en) in pairs.items():
            if type(zh) is not type(en) or type(zh) is not str and len(zh)!=len(en) or type(zh) is dict and zh.keys()!=en.keys():
                raise ValueError('Unpaired translation: '+name)
        super().__init__(pairs)
    def __getattr__(self,name):
        if name not in self:raise AttributeError(name)
        return tr(*self[name])

def both(table):
    """A table of i18n_c54 as the pair that Texts wants, whatever the language is right now."""
    def read(lang):
        with language(lang):return dict(table)
    return read('zh'),read('en')
SHARED=both(RESCUE_RESULTS)     # results 11 and 16, their words belong to the backend

# RoadPlansManager, between LIVE.. and the last two of the page. FILL and COLOR move to 217 and 218.
NAME_RESCUE,VALUE_RESCUE,ROW_RESCUE,RESCUE,RESCUE_BOX=range(209,214)
NAME_GATHER,VALUE_GATHER,ROW_GATHER=GATHER_ROW=tuple(range(214,217))
SLOTS=8
FILL_AFTER,COLOR_AFTER=217,218

# takeover_c51, by contract. agree() compares them when the page is made.
IDLE,RELEASING,RELEASED,DRIVING,RECLAIMING,RECOVERING=STATES=range(6)
ACT_TAKEOVER,ACT_HANDOVER,ACT_ABORT=15,16,17
ACT_GATHER=18                   # C53, for the host only
NO_ROAD=15
# What a press does. The states not named here are busy, the button is only a word then.
PRESSES={IDLE:ACT_TAKEOVER,RELEASED:ACT_ABORT,DRIVING:ACT_HANDOVER}

ADDRESS=REPO_URL.removeprefix('https://')
RELEASED_=('已原地释放 · 请上车开过障碍后下车交还','Released · Drive past, get out')
T=Texts(
    RESCUE_NAME=('成员接管脱困 · 车卡住可接管','Members take over trucks'),
    SWITCH=(('[ 关 ]','[ 开 ]'),('[ Off ]','[ On ]')),
    GATHER_NAME=('集结缺车 · 传送未到位施工车','Gather missing trucks'),
    GATHER_WORDS=(('[ 集结 ]','[ 集结中 ]'),('[ Gather ]','[ Gathering ]')),
    GATHERING=('正在集结 · 未到位的施工车会传送过来','Gathering · Trucks teleport in'),
    GATHERING_ONLY=('正在集结 · 车队已关闭，到位后请手动派工','Gathering · Crew off: assign later'),
    GATHER_NOT_NOW=('暂时不能集结 · 没有待施工道路或正在接管','Not now · No road, or takeover on'),
    BUTTONS=(('原地接管','释放中…','取消接管','交还 AI','交还中…','续修中…'),
             ('Take Over','Releasing','Cancel','Hand Back','Returning','Resuming')),
    # A member cannot take over, cancel or hand back: a press only says that the host does it.
    ASK_HOST=('请找房主','Ask Host'),
    RESULTS=({1:'该路当前没有在途施工车',2:'房主未开放成员接管脱困',3:'已有其他车辆在接管脱困中',
              4:'该车暂不可接管（传送/牵引或非房主权威）',5:'请先停稳并下车后再点交还',
              6:'请停在道路 15 米内并朝向施工方向',7:'车辆权威回迁超时，请手动处理或重试',
              8:RELEASED_[0],9:'已交还 AI · 从当前位置继续施工',
              10:'已结束接管 · 自动车队已恢复',11:SHARED[0][11],
              12:'已越过未铺缺口或路线不明 · 请略微倒回',13:'车辆正开往起点 · 进场后再点接管',
              14:'该车为旧档任务 · 请取消后重新派车',15:'同路多车暂不可接管 · 请稍后再试',
              16:SHARED[0][16]},
             {1:'No truck is working on this road',2:'Host has not allowed takeovers',3:'Another truck is being taken over',
              4:'Truck is busy or not host-owned',5:'Stop and get out, then hand back',
              6:'Park within 15m, face the work',7:'Handback timed out · Try again',
              8:RELEASED_[1],9:'Handed back · Crew continues here',
              10:'Takeover ended · Crew resumed',11:SHARED[1][11],
              12:'Passed the gap · Back up a little',13:'Truck still on its way · Wait',
              14:'Old job · Cancel, then redispatch',15:'Several trucks here · Try later',
              16:SHARED[1][16]}),
    # The two lines above the buttons while the picked road has a truck out.
    GUIDE=({RELEASING:('正在原地释放施工车…','请稍候，先不要上车'),
            RELEASED:(RELEASED_[0],'不用脱困了，可点“取消接管”'),
            DRIVING:('脱困驾驶中 · 开过障碍后停稳下车','手开不补沙 · 车头朝施工方向点交还'),
            RECLAIMING:('正在把车交还给自动车队…','请不要再上车'),
            RECOVERING:('正在从当前位置续修…','完成后会自动继续施工')},
           {RELEASING:('Releasing the truck…','Wait, do not get in yet'),
            RELEASED:(RELEASED_[1],'Not needed? Press "Cancel"'),
            DRIVING:('Drive past, stop, then get out','No auto sand · Face work, hand back'),
            RECLAIMING:('Returning the truck to the crew…','Do not get in again'),
            RECOVERING:('Resuming from this position…','Work then goes on by itself')}),
    PICKED_HELP=('再点打开详情 · 车卡住可点“原地接管”','Again: details · Stuck: Take Over'),
    # The second line for a member, where the one above speaks of a button that only works for the host.
    MEMBER_HELP=({IDLE:'再点打开详情 · 车卡住请房主点“原地接管”',RELEASED:'任何人可驾驶 · 不用了请房主取消',
                  DRIVING:'车头朝施工方向停好 · 请房主点交还'},
                 {IDLE:'Again: details · Stuck: Ask host',RELEASED:'Anyone can drive · Host can cancel',
                  DRIVING:'Face the work · Host hands it back'}),
    ON_ITS_WAY=('已发送 · 等待房主响应','Sent · Waiting for the host'),
    CANNOT_RESCUE=('现在不能操作，请稍后再试','Cannot do that now · Try later'),
    # Second line of a message box about something the player may not be able to mend.
    REPORT=('仍失败请导出诊断包，反馈到 '+ADDRESS,'Still failing? Send diagnostics: '+ADDRESS))
REPORTED=(2,4,7)                # results that get REPORT: refused, not possible, timed out
def __getattr__(name):
    if name in T:return getattr(T,name)
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')

# What watch() leaves for each number in STAMP. sync_c20 lets a road up to 15 and a result up to 16 pass.
ROAD_BITS,RESULT_BITS=4,5
NEEDS_HOST=11
TOLD_HERE=(2,NEEDS_HOST)        # GetRoadPlan of the member itself says no, with a line in the log
# In which states of the picked road a result is news. A number left over from before is not.
OPEN_STATES=(IDLE,RELEASED,DRIVING)
SAID_IN={1:(IDLE,),2:OPEN_STATES,3:(IDLE,),4:OPEN_STATES,5:OPEN_STATES,6:OPEN_STATES,7:OPEN_STATES,
         8:(RELEASED,),9:(IDLE,),10:(IDLE,),NEEDS_HOST:OPEN_STATES,12:OPEN_STATES,
         13:(IDLE,),14:(IDLE,),15:(IDLE,),16:(IDLE,)}

# NOTE of the page: what the status line of the picked road is about. 0 and 1 are older.
CANCELLING=1                    # the answer to a press that cancels the road
ANSWER,WAITING_HOST,FOLLOW=2,3,4    # something new, a press without news so far, a truck is out
# Below zero: like ANSWER, and the message box has told this result already.
FINE=(8,9,10)                   # results that ask nothing of the player, told without the sound

ROW_TONE,BUTTON_TONE=(70,87,96,150),(88,109,120,220)
BUTTON,GAP,HALF=156,9,239       # three buttons for a host, two for a member
WORD=96                         # four Chinese characters of 24 units
LINE=482                        # units between the insets of the page
VALUE_AT,LONG_AT=394,372        # where the word on the right begins. The longer one has to start earlier
EN_VALUE_AT,EN_LONG_AT=364,326  # the same for "[ Normal ]" and "[ Gathering ]"
ON_THE_WAY=2                    # DONE of the page: the status line is about trucks that are gathering
GATHER_BIT=32                   # in STAMP, above everything else in it

def wide(text):return sum(24 if ord(c)>0x2e7f else 13.5 for c in text)

def extend_plan(labels,shapes,row):
    """Tables of the host's page with the third right. row: top of the new row."""
    body,*_,cursor=shapes
    x,y,width,_,tone=shapes[body]
    labels={**labels,NAME_RESCUE:(x+32,row+6),VALUE_RESCUE:(x+394,row+6)}
    new={k:v for k,v in shapes.items() if k!=cursor}
    new[body]=(x,y,width,row+56-y,tone)
    new[ROW_RESCUE]=(x+16,row,width-32,42,ROW_TONE)
    new[cursor]=shapes[cursor]                      # stays in front
    return labels,new

def extend_gather(labels,shapes,row):
    """Tables of a page for new roads with the row that gathers trucks. row: its top."""
    body,*_,cursor=shapes
    x=shapes[body][0];width=shapes[body][2]
    labels={**labels,NAME_GATHER:(x+32,row+6),VALUE_GATHER:(x+VALUE_AT,row+6)}
    new={k:v for k,v in shapes.items() if k!=cursor}
    new[ROW_GATHER]=(x+16,row,width-32,42,ROW_TONE)
    new[cursor]=shapes[cursor]
    return labels,new

def places(x,member=False):
    """Left edges of the boxes and their width, x: left edge of the first one."""
    width,gap=(HALF,486-2*HALF) if member else (BUTTON,GAP)
    return [x+(width+gap)*i for i in range(2 if member else 3)],width

def value_at(long=False):return ((EN_VALUE_AT,EN_LONG_AT) if is_en() else (VALUE_AT,LONG_AT))[long]

def word_at(x,width,words=()):
    """Left edge of the word of a button. words: all that English may write there, it stays in one place."""
    size=WORD
    if words and is_en():sizes=[*map(wide,words)];size=round((min(sizes)+max(sizes))/2)
    return x+(width-size)//2

def extend_roads(labels,shapes,go,cut,go_box,cut_box):
    """Tables of the road list with three buttons in a row. The order of the rest is kept."""
    x,y,_,height,tone=shapes[go_box]
    (a,m,c),width=places(x)
    line=labels[go][1]
    words={go:(word_at(a,width),line),RESCUE:(word_at(m,width),line),cut:(word_at(c,width),line)}
    boxes={go_box:(a,y,width,height,tone),RESCUE_BOX:(m,y,width,height,BUTTON_TONE),cut_box:(c,y,width,height,tone)}
    keep=lambda old,new:{**new,**{k:v for k,v in old.items() if k not in new}}
    return keep(labels,words),{**{k:v for k,v in shapes.items() if k not in boxes},**boxes}

def agree(takeover):
    from trial_c9 import check
    check((takeover.ACT_TAKEOVER,takeover.ACT_HANDOVER,takeover.ACT_ABORT)==(ACT_TAKEOVER,ACT_HANDOVER,ACT_ABORT),
          'takeover arguments')
    check(getattr(takeover,'ACT_GATHER',ACT_GATHER)==ACT_GATHER,'gather argument')

def low_bits(meta):return [*meta,op(3,15),op(55)]       # 55 is & of two numbers, see Color.SetPacked

class Rescue:
    """Writes the parts of the frame hook. page: the helpers of map_panel_c42.emit.

    Labels start with rescue. The stock function has no locals, so FRESH of the page holds what is
    worked out on the way. The page itself sets it before each use.
    """
    def __init__(self,b,need,page,slots=None,perm=None,epoch=None,road_of=None):
        import map_panel_c42 as panel
        self.b,self.need,self.panel=b,need,panel
        for k in 'get put n eq lit cls invoke show label go tell net typ'.split():setattr(self,k,page[k])
        # A page of words only, as in test_trial_c51_ui_unit, has no message box and no colours.
        for k in 'banner logged loud quiet strip'.split():setattr(self,k,page.get(k,lambda *a,**b:None))
        if slots is None:
            import takeover_c51 as takeover
            agree(takeover)
            slots,road_of=takeover.manager_slots(self.net),takeover.road_of_meta
        if self.net and perm is None:
            import permissions_c46 as rights
            perm,epoch=rights.rescue_slot(),rights.slots()[2]
        self.perm,self.epoch=perm,epoch
        self.state,self.result=self.get(slots['state']),self.get(slots['result'])
        self.road=(road_of or low_bits)(self.get(slots['meta']))
    def shout(self,text):
        """The status line in the colour of a warning, for what lasts or has to be done."""
        self.tell(text)
        self.loud(self.panel.INFO,self.panel.sizes(text))
        self.strip(True)
    def is_(self,x,i,tag):self.need(self.eq(x,i),tag)
    def not_(self,x,i,tag):self.need([*x,op(3,i),op(60,8)],tag)
    def least(self,x,i,tag):self.need([*x,op(3,i),op(61,12)],tag)

    # The page for new roads: a right, for the host only.
    def rights(self):
        """Fields that go back to 0 with a new host."""
        return (self.perm,) if self.net else ()
    def switch(self,tag):
        """The word of the switch, also right after the row is made: no blank and no placeholder."""
        if not self.net:return
        for on,word in enumerate(T.SWITCH):
            self.is_(self.get(self.perm),on,f'rescue{tag}{on}')
            self.label(VALUE_RESCUE,word)
            self.b.label(f'rescue{tag}{on}')
    def row(self):
        if not self.net:return
        self.label(NAME_RESCUE,T.RESCUE_NAME)
        self.switch('First')
    def targets(self):return [(k,'rescueRight') for k in (NAME_RESCUE,VALUE_RESCUE)] if self.net else []
    def toggle(self):
        """Pressed. The epoch moves on, as with the two other rights."""
        if not self.net:return
        self.b.label('rescueRight')
        self.put(self.perm,[op(3,1),*self.get(self.perm),op(43)])
        self.put(self.epoch,[*self.get(self.epoch),op(3,1),op(39)])
        self.go('mapRefresh')
    def stamp(self,x):
        """x tells when the page has to be drawn again. Add this right to it."""
        return [*x,*x,op(39),*self.get(self.perm),op(39)] if self.net else x

    # The page for new roads: the row that gathers trucks, for all but members.
    def gather_seen(self,tag=''):
        """FRESH: GATHER_BIT while trucks are on their way, else 0. Once per frame of that page. The
        counter itself moves all the time, the page would be drawn again and again."""
        from relay_c16 import GATHER
        fresh=self.panel.FRESH
        self.put(fresh,self.n(0))
        self.need([*self.get(GATHER),op(3,0),op(61,10)],'rescueGatherSeen'+tag)
        self.put(fresh,self.n(GATHER_BIT))
        self.b.label('rescueGatherSeen'+tag)
    def gather_stamp(self,x=None):
        fresh=self.get(self.panel.FRESH)
        return [*x,*fresh,op(39)] if x else fresh
    def gather_word(self,tag):
        p,number=self.panel,self.b.number
        x,y=p.CO_LABELS[VALUE_GATHER]
        x-=VALUE_AT
        for bit,word in zip((0,GATHER_BIT),T.GATHER_WORDS):
            self.is_(self.get(p.FRESH),bit,f'rescueGather{tag}{bit}')
            self.label(VALUE_GATHER,word)
            self.invoke(VALUE_GATHER,p.PLACE,number(y),number(x+value_at(bit>0)))
            self.b.label(f'rescueGather{tag}{bit}')
    def gather_row(self):
        self.label(NAME_GATHER,T.GATHER_NAME)
        self.gather_seen('First')
        self.gather_word('First')                       # the redraw waits for the draft, no blank button until then
    def gather_targets(self):return [(k,'rescueGather') for k in (NAME_GATHER,VALUE_GATHER)]
    def gather_press(self,stamp,crew):
        """Pressed. The status line says what came of it: while trucks come until they are there or a
        road begins, else until something happens on the page. crew: the setting of the crew is on."""
        from relay_c16 import GATHER
        p,b=self.panel,self.b
        b.label('rescueGather')
        self.is_(self.get(GATHER),0,'captured')         # they are on their way
        self.send(ACT_GATHER)
        self.gather_seen('Press')
        self.put(p.STAMP,stamp)
        self.gather_word('Press')
        self.put(p.DONE,self.n(0))                      # what was submitted has been read
        self.is_(self.get(p.FRESH),GATHER_BIT,'rescueGatherNot')
        self.put(p.DONE,self.n(ON_THE_WAY))
        self.quiet(p.INFO)
        self.need(crew,'rescueGatherOnly')
        # How it ends is told by relay_c16, wherever the player is by then.
        self.tell(T.GATHERING)
        self.banner(T.GATHERING,'gather')
        self.go('captured')
        b.label('rescueGatherOnly')                     # relay_c16 brings them all the same, once
        self.tell(T.GATHERING_ONLY)
        self.banner(T.GATHERING_ONLY,'gather without crew')
        self.go('captured')
        b.label('rescueGatherNot')
        self.shout(T.GATHER_NOT_NOW)
        self.banner(T.GATHER_NOT_NOW,'gather not now',sound=True)
        self.go('captured')
    def gather_over(self,news):
        """In the redraw: words about trucks on their way end with that."""
        self.is_(self.get(self.panel.DONE),ON_THE_WAY,'rescueGatherOver')
        self.not_(self.get(self.panel.FRESH),0,news)
        self.b.label('rescueGatherOver')
    def send(self,act):
        """GetRoadPlan with this argument, through a window of its own that is dropped again."""
        p,b=self.panel,self.b
        self.put(p.ASKER,[op(70,self.cls(self.typ))])
        b.emit(op(3,0),*self.get(p.ASKER),op(73,p.ERROR),op(1))
        b.emit(*self.get(p.ASKER),op(3,act),*call(73,1),op(1))
        self.put(p.ASKER,[op(2)])

    # The road list: the button between "派车详情" and "取消道路".
    def arrange(self):
        """After the list is made or moved to another map screen. Members have no third button."""
        p=self.panel
        self.label(RESCUE,T.BUTTONS[IDLE])
        if not self.net:return
        x,y,*_=p.ROAD_SHAPES[p.GO_BOX]
        line=p.ROAD_LABELS[p.GO][1]
        number=self.b.number
        for side,other in ((p.HOST,'rescueWide'),(p.MEMBER,'rescueNarrow')):
            self.is_(self.get(p.FACE),side,other)
            if side==p.MEMBER:self.label(RESCUE,T.ASK_HOST)
            at,width=places(x,side==p.MEMBER)
            for left,box,word,words in zip(at,(p.GO_BOX,RESCUE_BOX),(p.GO,RESCUE),(p.T.ACTIONS[:1],T.BUTTONS)):
                self.invoke(box,168,number(width))
                self.invoke(box,p.PLACE,number(y),number(left))
                self.invoke(word,p.PLACE,number(line),number(word_at(left,width,words)))
            self.b.label(other)
    def allowed(self,tag,fail):
        """The host always may, a member while the host lets it. Goes on below."""
        if not self.net:return
        p=self.panel
        self.not_(self.get(p.FACE),p.HOST,tag)
        self.is_(self.get(self.perm),1,fail)
        self.b.label(tag)
    def buttons(self,picked):
        """picked: expression, a road is picked."""
        for k in (RESCUE,RESCUE_BOX):
            if self.net:
                self.show(k,False)
                self.allowed(f'rescueMay{k}',f'rescueNot{k}')
            self.b.emit(*self.get(k),*picked,*call(self.panel.VISIBLE,1),op(1))
            if self.net:self.b.label(f'rescueNot{k}')
    def look(self,tag):
        """FRESH: the state as far as the picked road is concerned, IDLE if another one has it."""
        p=self.panel
        self.put(p.FRESH,self.n(IDLE))
        self.not_(self.state,IDLE,tag)
        self.need([*self.road,*self.get(p.SELECTED),op(60,7)],tag)
        self.put(p.FRESH,self.state)
        self.b.label(tag)
    def press(self):
        """Target 'roadsRescue' of a press. Other presses of the same road start over afterwards."""
        p,b=self.panel,self.b
        b.label('roadsRescue')
        self.least(self.get(p.SELECTED),0,'roadsKeys')
        self.allowed('rescueMayPress','roadsKeys')
        self.look('rescuePressed')
        for state,act in PRESSES.items():
            self.is_(self.get(p.FRESH),state,f'rescueAct{state}')
            # Never the window that counts presses for cancelling: that starts from zero again.
            self.send(act)
            self.go('rescueAsked')
            b.label(f'rescueAct{state}')
        self.go('roadsKeys')                        # busy
        b.label('rescueAsked')
        self.put(p.NOTE,self.n(WAITING_HOST))
        self.put(p.AGE,self.n(0))
        self.put(p.DIRTY,self.n(1))
        self.go('roadsKeys')
    def watch(self):
        """On every frame of the list: draw again when the numbers change, whoever changed them."""
        p,sum_=self.panel,self.get(self.panel.FRESH)
        def shift(bits):
            for _ in range(bits):self.put(p.FRESH,[*sum_,*sum_,op(39)])
        self.put(p.FRESH,self.state)
        for bits,x in ((ROAD_BITS,self.road),(RESULT_BITS,self.result),*(((1,self.get(self.perm)),) if self.net else ())):
            shift(bits)
            self.put(p.FRESH,[*sum_,*x,op(39)])
        self.need([*self.get(p.STAMP),*sum_,op(60,8)],'rescueSame')
        self.put(p.STAMP,sum_)
        self.put(p.DIRTY,self.n(1))
        self.least(self.get(p.NOTE),WAITING_HOST,'rescueSame')
        self.put(p.NOTE,self.n(ANSWER))
        self.put(p.AGE,self.n(0))
        self.b.label('rescueSame')
    def fades(self,tag):
        """Go on below if the status line shows something that ends by itself, after FORGET frames."""
        self.not_(self.get(self.panel.NOTE),0,tag)
        self.not_(self.get(self.panel.NOTE),FOLLOW,tag)
    def speak(self,picked,plain):
        """The last part of the redraw, for a picked road. picked: its two lines. plain: the second
        one for those who have no button."""
        p,b=self.panel,self.b
        seen,note=self.get(p.FRESH),self.get(p.NOTE)
        self.look('rescueSeen')
        for state in STATES:
            self.is_(seen,state,f'rescueWord{state}')
            self.label(RESCUE,T.BUTTONS[state])
            if self.net and state in PRESSES:
                self.is_(self.get(p.FACE),p.MEMBER,f'rescueWord{state}')
                self.label(RESCUE,T.ASK_HOST)
            b.label(f'rescueWord{state}')
        # No word about a button that is not there.
        self.label(p.HELP,plain)
        self.allowed('rescueMayHelp','rescueHelped')
        for state in STATES:
            self.is_(seen,state,f'rescueHelp{state}')
            self.label(p.HELP,T.GUIDE[state][1] if state in T.GUIDE else picked[1])
            if self.net and state in T.MEMBER_HELP:
                self.is_(self.get(p.FACE),p.MEMBER,f'rescueHelp{state}')
                self.label(p.HELP,T.MEMBER_HELP[state])
            b.label(f'rescueHelp{state}')
        if self.net:b.label('rescueHelped')
        self.not_(note,CANCELLING,'captured')
        # A truck of this road is out: stay with it, so that its end is told as well.
        self.is_(note,0,'rescueNoted')
        self.not_(seen,IDLE,'rescuePlain')
        self.put(p.NOTE,self.n(FOLLOW))
        b.label('rescueNoted')
        self.not_(note,FOLLOW,'rescuePlain')
        for state in STATES:
            if state not in OPEN_STATES:self.not_(seen,state,'rescuePlain')
        self.is_(note,WAITING_HOST,'rescueResult')
        if self.net:
            self.is_(self.get(p.FACE),p.MEMBER,'rescueResult')
            self.not_(self.result,NEEDS_HOST,'rescueResult')
            self.shout(T.ON_ITS_WAY)
            self.go('captured')
        b.label('rescueResult')
        for code,text in T.RESULTS.items():
            self.is_(self.result,code,f'rescueSay{code}')
            for state in OPEN_STATES:
                if state not in SAID_IN[code]:self.not_(seen,state,'rescueSilent')
            (self.tell if code in FINE else self.shout)(text)
            # Once per result, not with every redraw while it is on the page.
            self.not_(note,-code,'captured')
            self.not_(note,WAITING_HOST,'captured')
            # No line for the log from a host: takeover_c51 wrote its own a frame ago, with the reason in
            # it, and the recorder only ever sees the last title. A member has nothing else to go by.
            self.banner(text,None,T.REPORT if code in REPORTED else '',sound=code not in FINE)
            if self.net and code not in TOLD_HERE:
                self.is_(self.get(p.FACE),p.MEMBER,f'rescueLogged{code}')
                self.logged(f'rescue result {code}')
                b.label(f'rescueLogged{code}')
            self.put(p.NOTE,self.n(-code))
            self.go('captured')
            b.label(f'rescueSay{code}')
        b.label('rescueSilent')
        # Pressed, and neither the state nor the result says anything about it.
        self.is_(note,WAITING_HOST,'rescuePlain')
        self.shout(T.CANNOT_RESCUE)
        self.go('captured')
        b.label('rescuePlain')
        self.is_(seen,IDLE,'rescueOut')
        self.tell(picked[0])
        self.go('captured')
        b.label('rescueOut')
        for state,(text,_) in T.GUIDE.items():
            self.is_(seen,state,f'rescueGuide{state}')
            self.shout(text)
            self.go('captured')
            b.label(f'rescueGuide{state}')
        self.go('captured')

# For "import *". T stays here, the page has one of its own.
__all__=[k for k in globals() if k[0]!='_' and k!='T']+[*T]
