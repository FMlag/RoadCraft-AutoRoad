"""The road planning page of the map screen, tab 4 of its bar (tab_c45).

The road manager owns the page, not the road list, so it needs no list to exist. Opening the tab
starts planning, any other tab ends it. The route is kept on the manager and comes back.

In a co-op game the host sees two more switches, for what all members may do (permissions_c46).
Members see the same page with the difficulty only, and plan or switch it when the host lets them.

C47: a second view lists the roads made with the mod, the stock list keeps those of the game (see
key_c26). A road is picked in the list or on the map, there it never competes with drawing.

C53: up to 16 roads on two pages of the same eight rows, see pages(). VIEWING is 0 for new roads, else
the page of the list. SELECTED is the number of the road, never that of its row, and always one of the
page shown. LIVE belongs to the rows. A press on the open tab turns the page.

C53: a row below the settings gathers the trucks that are missing (rescue_ui_c51), not for members.

C53.1: a press counts anywhere on the box of a button, not on its word only. A click on a truck gets in,
as on the stock tabs; tab 4 has no stock controller that would do it. With a route begun it asks first.
A route that was never submitted is brought up again: when the tab is left, once the player sits in the
truck, and by a dot on the tab. What happens once is told by the game's own message box, what lasts is
amber on the page. No new fields: numbers of the view that is not shown serve as scratch, see below.

C54: Chinese and English. T holds each text as a pair and gives the one of the build (rescue_ui_c51), so
nothing here reads T while loading. fitted() puts the English words where they belong. That this is a beta,
tested with two players, and where to report is said in lines that were there before.
"""
import re
from i18n_c54 import is_en
from trial_c9 import op,call,check,field,add_fields
from trial_c13 import named
from panel_c34 import MOUSE,VIEW,HINT,PARENT,PLACE,VISIBLE,HOVER,LABEL
import settings_c32 as settings
import rescue_ui_c51 as rescue
from controls_c19 import SEQ,SLEEP,PRE,HELD,UNDO
from mouse_c25 import MODE,ERROR
from preview_c14 import DROP,TICK
from tab_c45 import TAB,STOCK,title as caption,CONTROLLER,HEADERS,ACTIVE,REQUEST,STATE as CURRENT_TAB,ROADS

# RoadPlansManager on build 27055285
STATE,SCREEN,PLANS,ALL_SHOWN,NEARBY,TIMER,SINGLE=24,25,28,31,34,40,42
# RoadPlan
IS_SHOWN,SHOW,HIDE,ZONES=19,60,61,62
OPEN,INFO,HELP,HEAD,TITLE,RULES,NAME,VALUE=117,118,119,120,121,122,123,128     # texts, five rows each
OWNER,EDIT,SEEN,PRESS,AGE,ONE,MANY,ROAD,DONE,FACE,LAID,STAMP,COUNT,HEARD=range(133,147)
BODY,HEADER,ACCENT,ROW,CURSOR=147,148,149,150,155
# The two views, and the list of roads: eight of everything, one per number.
TAB_PLAN,TAB_ROADS,GO,CUT,RNAME,RSTATE,MARK,RROW,PICK,GO_BOX,CUT_BOX=156,157,158,159,160,168,176,177,185,186,187
VIEWING,LOOK,SELECTED,SCAN,ROWS,DIRTY,NOTE,FRESH=range(188,196)
LIVE,LIVE_ROADS=196,8           # per row: 0 no such road, else its state plus one
ASKER,ASKED,GROUND=204,205,206
DISPATCH=207                    # the road whose details are being opened, for the stock list
READY,READY_MARK=208,4900       # the numbers below have been set once
RESCUE,RESCUE_BOX=rescue.RESCUE,rescue.RESCUE_BOX   # 209..216 are those of rescue_ui_c51
FILL,COLOR=rescue.FILL_AFTER,rescue.COLOR_AFTER     # 217, 218. COLOR stays last, sync_c20 follows it
# 1920 x 1080 units. The left column of the map starts at 110, its zone line ends at 162.
X,Y,WIDTH=110,193,518
STEP=48
SET,ALLOW=3,2                   # rows: settings, then what members may do
HOST,MEMBER=1,2                 # FACE: what this player is, 0 in single player. LAID: what the page shows
TABS=48                         # height of the line with the two views
OPEN_AT=(X+310,Y,WIDTH-310,56)   # the way back has no box of its own, the right half of the header is it
ROW_AT=lambda k:Y+192+TABS+STEP*k+(STEP+44 if k>=SET else 0)
GATHER_AT=ROW_AT(SET-1)+STEP    # right below the settings, before what members may do
CO_LABELS={OPEN:(X+326,Y+13),INFO:(X+18,Y+74+TABS),HELP:(X+18,Y+108+TABS),HEAD:(X+18,Y+154+TABS),TITLE:(X+18,Y+13),
        TAB_PLAN:(X+87,Y+69),TAB_ROADS:(X+334,Y+69),
        RULES:(X+18,ROW_AT(SET)-38),
        **{NAME+k:(X+32,ROW_AT(k)+6) for k in range(SET+ALLOW)},**{VALUE+k:(X+394,ROW_AT(k)+6) for k in range(SET+ALLOW)}}
# Back to front: x, y, width, height, RGBA. Tones of the stock map lists.
CO_SHAPES={BODY:(X,Y,WIDTH,ROW_AT(SET+ALLOW-1)+56-Y,(20,24,27,214)),
        HEADER:(X,Y,WIDTH,56,(41,53,60,242)),
        ACCENT:(X,Y,6,56,(247,192,60,255)),
        MARK:(X+16,Y+64,239,40,(88,109,120,220)),
        **{ROW+k:(X+16,ROW_AT(k),WIDTH-32,42,(70,87,96,150)) for k in range(SET+ALLOW)},
        CURSOR:(X+16,ROW_AT(0),5,42,(247,192,60,255))}
CO_LABELS,CO_SHAPES=rescue.extend_plan(CO_LABELS,CO_SHAPES,ROW_AT(SET+ALLOW))
CO_LABELS,CO_SHAPES=rescue.extend_gather(CO_LABELS,CO_SHAPES,GATHER_AT)
# Single player has no rows for members. Members have one row, the difficulty, in the first place.
EXTRA=(RULES,rescue.NAME_RESCUE,rescue.VALUE_RESCUE,rescue.ROW_RESCUE,*(k+i for k in (NAME,VALUE,ROW) for i in range(SET,SET+ALLOW)))
LABELS={k:x for k,x in CO_LABELS.items() if k not in EXTRA}
SHAPES={k:x for k,x in CO_SHAPES.items() if k not in EXTRA}
SHAPES[BODY]=(X,Y,WIDTH,GATHER_AT+56-Y,SHAPES[BODY][4])
LEVEL=1                         # row of the difficulty
HOST_ONLY=(*EXTRA,*rescue.GATHER_ROW,*(k+i for k in (NAME,VALUE,ROW) for i in (0,2)),CURSOR)
MEMBER_HEIGHT=250+TABS
PLAN_ONLY=(HEAD,*EXTRA,*rescue.GATHER_ROW,*(k+i for k in (NAME,VALUE,ROW) for i in range(SET)),CURSOR)
# The list of roads. Rows close up, a road that is done or gone leaves no gap.
ROADS_AT,ROAD_STEP,MARK_AT=Y+252+TABS,44,(X+16,X+263)
ROAD_LABELS={GO:(X+87,Y+198+TABS),CUT:(X+334,Y+198+TABS),
             **{RNAME+k:(X+32,ROADS_AT+5+ROAD_STEP*k) for k in range(8)},**{RSTATE+k:(X+394,ROADS_AT+5+ROAD_STEP*k) for k in range(8)}}
ROAD_SHAPES={**{RROW+k:(X+16,ROADS_AT+ROAD_STEP*k,WIDTH-32,38,(70,87,96,150)) for k in range(8)},
             PICK:(X+16,ROADS_AT,5,38,(247,192,60,255)),
             GO_BOX:(X+16,Y+192+TABS,239,42,(88,109,120,220)),CUT_BOX:(X+263,Y+192+TABS,239,42,(88,109,120,220))}
ROAD_LABELS,ROAD_SHAPES=rescue.extend_roads(ROAD_LABELS,ROAD_SHAPES,GO,CUT,GO_BOX,CUT_BOX)
ROAD_ONLY=(*ROAD_LABELS,*ROAD_SHAPES)
ROAD_LAST=[*ROAD_LABELS][-1]     # made last
MANAGE=14                       # GetRoadPlan argument: cancel the road SELECTED, host only
T=rescue.Texts(
    VIEWS=(('规划新路','玩家道路'),('Plan Road','Player Roads')),
    ACTIONS=(('派车详情','取消道路'),('Dispatch','Cancel Road')),
    ROAD_STATES=(('待铺沙','待铺沥青','待压实'),('Sand','Asphalt','Rolling')),
    NO_ROADS=(('还没有未完成的玩家道路','在“规划新路”画好并提交后显示在这里'),
              ('No unfinished player roads','Plan and submit one, it shows here')),
    UNPICKED=(('未完成的玩家道路 · {r} 条','点一行，或直接点地图上的路'),
              ('Unfinished player roads: {r}','Click a row or a road on the map')),
    # The same with two pages. AWAY: a truck is taken over on the other page, by the page shown.
    PAGE_TABS=(('玩家道路 1/2','玩家道路 2/2'),('Player Roads 1/2','Player Roads 2/2')),
    NO_ROADS_HERE=((('第 1 页没有未完成的玩家道路','再点页签看第 2 页 · 新路请先规划提交'),
                    ('第 2 页没有未完成的玩家道路','这里是道路 9 至 15 · 再点页签回第 1 页')),
                   (('No unfinished roads on page 1','Click the tab again for page 2'),
                    ('No unfinished roads on page 2','Roads 9 to 15 · Tab again: page 1'))),
    UNPICKED_HERE=(('本页未完成的玩家道路 · {r} 条','点一行或地图上的路 · 再点页签翻页'),
                   ('Unfinished roads on this page: {r}','Click a road · Tab flips the page')),
    AWAY=((('道路 {m} 正在接管脱困 · 在第 2 页','再点页签翻到第 2 页，选中后可操作'),
           ('道路 {m} 正在接管脱困 · 在第 1 页','再点页签翻到第 1 页，选中后可操作')),
          (('Road {m}: takeover, see page 2','Click the tab again, then pick it'),
           ('Road {m}: takeover, see page 1','Click the tab again, then pick it'))),
    PICKED=(('已选中道路 {n}',rescue.T['PICKED_HELP'][0]),('Road {n} selected',rescue.T['PICKED_HELP'][1])),
    # for members who may not take over
    PICKED_PLAIN=('再点这条路打开详情，可手动派车','Click again to open and dispatch'),
    CANCEL=({9:'道路 {N} · 再点两次“取消道路”',10:'道路 {N} · 再点一次就会取消',11:'道路 {N} 有车在施工，停工后再取消',12:'道路 {N} 已取消'},
            {9:'Road {N} · Click 2x more to cancel',10:'Road {N} · Click again to cancel',11:'Road {N} in use · Stop crew first',12:'Road {N} cancelled'}),
    CANNOT=('现在不能取消，请稍后再试','Cannot cancel now · Try later'),
    HELP_TEXT=('左键画/拖点 · 双击提交 · 右键删点或撤销','LMB: draw · x2: submit · RMB: undo'),
    # The first one is what the page mostly shows. It tells about the beta, that the rows can be clicked is plain to see.
    HEAD_TEXT=(('测试版反馈 GitHub RoadCraft-AutoRoad','施工设置 · N 切换，M 下一项'),
               ('Beta · GitHub: RoadCraft-AutoRoad','Settings · N: switch, M: next')),
    BACK_TEXT=('返回列表 [ N ]','To list [ N ]'),
    SIDES=((' · 房主',' · 成员'),(' · Host',' · Member')),
    # Above what members may do. The rows below begin with that word, so there is room for this.
    RULES_TEXT=('多人仅实测 2 人联机 · 问题反馈 GitHub','Co-op: 2 players tested · GitHub'),
    RULE_NAMES=(('成员规划 · 可画路并提交','成员调难度 · 可切换难度'),('Members can plan roads','Members set difficulty')),
    MEMBER_HEAD=(('由房主控制 · 仅实测 2 人 · GitHub 反馈','点击切换难度 · 仅实测 2 人 · GitHub','已请求切换 · 等待房主同步'),
                 ('Host sets this · 2P tested · GitHub','Click to set · 2P tested · GitHub','Requested · Waiting for the host')),
    LOCKED=(('房主未开放成员规划','开放后可在这里画路并提交'),('Host has not opened planning','Once allowed, draw and submit here')),
    WAITING=(('已发送 · 等待房主同步','等待时不能改路线 · 可以切换标签'),('Sent · Waiting for the host','Route is locked · Tabs still work')),
    SYNCED=('道路已同步 · 可以继续画下一条','Road synced · Draw the next one'),
    REFUSED=('现在不能规划，请切换标签后再试','Cannot plan now · Reopen this tab'),
    ABOUT=({settings.CREW:'提交后自动开工',settings.CARRY:'简单可传送和补沙',settings.ROADS:'优先走现有土路'},
           {settings.CREW:'after submit',settings.CARRY:'TP/sand aid',settings.ROADS:''}),
    # Single-line labels have 482 units between the insets.
    SHORT=({16:'起点在公路或禁区内，请移出边界',25:'双击终点提交施工',
            28:'距起点 {d} 米，至少需要 20 米',29:'直距 {d} 米，超过 1200 米上限',
            30:'终点在公路或禁区内，请移出边界',40:'未找到路线，请换个终点',
            41:'公路或禁区阻断路线，请分段规划',42:'前方有建筑，请换个终点',
            43:'前方水太深，请换个终点',44:'搜索次数已用完，请缩短路线',
            45:'前方 {d} 米是禁区，无法提交',46:'前方 {d} 米有障碍，无法提交',
            47:'前方 {d} 米水太深，无法提交',50:'再点一次终点提交 · {L} 米',
            53:'全长 {d} 米，超过 1200 米上限',55:'资源缺失（{k}），请导出诊断包',
            57:'未能发送，路线已保留 · 请稍后再试',
            59:'未收到确认 · 路线保留，可重试',60:'已贴近公路边缘 · 请沿路肩拖动',24:'道路编号已满，完工后保存并重进'},
           {16:'Start inside road or no-build zone',25:'Double-click the end to submit',
            28:'{d}m from start · Minimum is 20m',29:'{d}m straight · Limit is 1200m',
            30:'End inside road or no-build zone',40:'No route found · Try another end',
            41:'Blocked by road/zone · Split route',42:'Building ahead · Try another end',
            43:'Water too deep · Try another end',44:'Search limit hit · Shorten route',
            45:'No-build zone at {d}m · Blocked',46:'Obstacle at {d}m · Cannot submit',
            47:'Too deep at {d}m · Cannot submit',50:'Click end again to submit · {L}m',
            53:'{d}m long · Limit is 1200m',55:'Missing asset ({k}) · Report it',
            57:'Not sent · Route kept, try later',
            59:'No answer · Route kept, try again',60:'Near road edge · Drag along it',24:'Slots full · Finish, save, reload'}),
    SAND_ROUTE=('路线 {L}米 · {c}段 · 沙约{T}吨 {K}趟','{L}m · {T}t sand · {K} trips'),
    POINTS=(('选择起点','已选起点 · 选择终点'),('Click the start point','Start set · Click the end')),
    # By whether the crew is on.
    SUBMITTED=(('道路 {o} 已提交 · 重开地图后可派工','道路 {o} 已提交 · 自动车队会来施工'),
               ('Road {o} sent · Reopen to dispatch','Road {o} submitted · Crew starts')),
    REMIND=(('道路草稿还没提交','打开地图 → 道路规划，双击终点提交'),
            ('Road draft not submitted yet','Map → Road Planning, double-click the end')),
    UNSENT=('道路规划 · 路线未提交','Road Planning · Unsent'),      # the title while a route on the map still has to be sent
    ASK_ENTER=('再点一次上车 · 草稿会保留','Click again to enter · Draft kept'))
REPORTED=(55,57,59)             # EVENTS that point to GitHub: something is missing, the host refused or never answered
PAGE_TAB_AT=X+307               # 54 units longer than without the page
def __getattr__(name):
    if name in T:return getattr(T,name)
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
FORGET=600                      # frames until the presses that cancel a road no longer count
BLANK=' '
LIST_ONLY=(9,10,11,12,22,23)    # cancelling and pausing belong to the road list
RETIRED=(54,)                   # C47 undoes a deletion right away
# CameraCdtChecker, the ground under the cursor
RAY,RAY_ON,RAY_START,RAY_STOP,RAY_NOW,RAY_UI=22,11,27,28,32,35
UTILS=26                        # RoadPlansManager.eagleModeRoadPlanUtils
WIDGET,OPEN_ROAD,CAMERA=140,151,60  # map screen, a camera of its road list
FOCUS,CAMERA_ON=125,130
# C53.1, stock classes on build 27055285. The numbers are checked by test_trial_c48_ui.
CURSOR_UI,CURSOR_AT,TO_LOCAL=9,30,159       # CameraCdtChecker.uiSystem, UiSystem.GetCursorPositionInUiSpace, GlobalToLocal
TRUCKS=27                                   # RoadPlansManager.workableTrucks: the actors of all trucks
HOVERED,CAN_ENTER=138,25                    # GameContextFsmStateEagleMode.GetHoveredTruckHintState, its IsVisible
TRUCK_3D,TRUCK_ICON,ON_ICON,ACTOR=10,11,20,18       # HoveredTruckHintState: the truck, that of an icon, which one. PropTruck.owner
PICKER,TAKEN,MANAGING,ENTER=86,51,108,36    # eagleCameraObjectSelector.CheckConstraint, managementStateController.TrySelectActor
NOTICES,NOTIFY,DRIVING_STATE=222,12,186     # GameSession, NotificationSystem.Notify
DOT_ON,DOT_OFF,HAS_DOT=56,57,5              # UiTabController.SetTabActiveState, ResetTabActiveState, UiTabPanelInfo.isHasNewInfo
SCALE,EFFECT,TINT=148,71,2                  # SetScale2D (in percent, 100 is normal), combinedColorEffect, UiColorEffectType.TINT
# Scratch. The page for new roads has no rows of roads, the list no draft; laying out either starts over.
AT_X,AT_Y,ASKED_TRUCK,ASKED_FOR,TOLD_ZONE=ROAD,SCAN,ROWS,NOTE,DIRTY     # for new roads
LIST_X,LIST_Y=SEEN,DONE                                                 # for the list
# While the page is closed AGE counts: 0 nothing to say, 1 the map is open, then frames in the truck.
# -1: no more to say, but a dot may still be on the tab.
SOON,AGAIN,ASK_FRAMES=90,10800,180          # 1.5 s, 3 min and 3 s at 60 frames
ALARM=(255,192,60)
STRIP=(10,56+TABS+88)                       # ACCENT while something waits for the player, down to the second line
# Told by the message box as well, once. True: with its sound, the player has to do something.
EVENTS={24:True,45:True,46:True,47:True,55:True,57:True,59:True,61:True,62:True,63:True,64:True,65:False}
LASTING=(61,62,63)                          # come back after every other message, but are news only once
LOUD=(27,*(k for k,on in EVENTS.items() if on))

NUMBERS=(SEEN,PRESS,AGE,ROAD,DONE,FACE,LAID,STAMP,COUNT,HEARD,*range(VIEWING,FRESH+1),*range(LIVE,LIVE+LIVE_ROADS))

def pages():
    """Pages of the road list. One while the numbers fit into its rows."""
    from catalog_c20 import LIMIT
    check(LIMIT<=2*LIVE_ROADS,'Too many roads for two pages')
    return 1+(LIMIT>LIVE_ROADS)

def sizes(text):
    """How much larger a line may be drawn without leaving the page."""
    wide=rescue.wide(re.sub(r'\{\w\}','1200',text))
    return next(x for x in (1.12,1.06,1.) if wide*x<=rescue.LINE or x==1.)

def road_name(title,room=14):
    """'AutoRoad 01 · name' as the page writes it, cut to the width of the row."""
    number,_,name=title.partition(' · ')
    number=int(number.split()[-1])
    if is_en():
        text=f'Road {number}'
        for i in range(len(name)):
            if rescue.wide(f'{text} · {name[:i+1]}…')>350:return f'{text} · {name[:i].rstrip()}…'
        return text+(' · '+name if name else '')
    text=f'道路 {number}'
    size=.5625*(len(text)-4)        # a second digit takes room as well
    for i,c in enumerate(name):
        size+=1 if ord(c)>0x2e7f else .5625
        if size>room-4.5:return f'{text} · {name[:i].rstrip()}…'
    return text+(' · '+name if name else '')

def fitted(labels):
    """The tables hold the places of the Chinese words. The same with those of the language of the build."""
    if not is_en():return labels
    at={k:X+rescue.value_at() for k in (*range(VALUE,VALUE+SET+ALLOW),rescue.VALUE_RESCUE,rescue.VALUE_GATHER)}
    for k,left,word in zip((TAB_PLAN,TAB_ROADS),MARK_AT,T.VIEWS):at[k]=rescue.word_at(left,rescue.HALF,[word])
    (go,middle,cut),width=rescue.places(X+16)
    for k,left,words in ((GO,go,T.ACTIONS[:1]),(RESCUE,middle,rescue.T.BUTTONS),(CUT,cut,T.ACTIONS[1:])):at[k]=rescue.word_at(left,width,words)
    return {k:(at.get(k,x),y) for k,(x,y) in labels.items()}

def present(need,fail):
    """The tab exists: not for guests, not on maps the mod does not know."""
    screen=[op(6),op(10,SCREEN)]
    need([*screen,op(2),op(60,8)],fail)
    need([*screen,op(10,CONTROLLER),op(10,HEADERS),*call(13),op(3,STOCK),op(61,10)],fail)

def open_tab(b):b.emit(op(6),op(10,SCREEN),op(10,CONTROLLER),op(3,TAB),*call(REQUEST,1),op(1))

def layout(s,last,typ):
    from key_c26 import tools,array
    tools(s)
    button=named(s,'UiNavLegendButtonView')
    rect=named(s,'UiElementShapeRect')
    number=named(s,'int')            # its index differs from module to module
    ints=array(s,number)
    fields=[(k,b'autoMapText%d'%k,button) for k in (*CO_LABELS,*ROAD_LABELS)]
    fields.extend([(OWNER,b'autoMapParent',named(s,'UiSilverContainer')),(EDIT,b'autoMapEdit',typ),
                   (SEEN,b'autoMapSeen',number),(PRESS,b'autoMapPress',number),(AGE,b'autoMapAge',number),
                   (ONE,b'autoMapOne',ints),(MANY,b'autoMapMany',array(s,ints)),(ROAD,b'autoMapRoad',number),(DONE,b'autoMapDone',number),
                   (FACE,b'autoMapFace',number),(LAID,b'autoMapLaid',number),(STAMP,b'autoMapStamp',number),(COUNT,b'autoMapCount',number),(HEARD,b'autoMapHeard',number)])
    fields.extend((k,b'autoCard%d'%k,rect) for k in (*CO_SHAPES,*ROAD_SHAPES))
    fields.extend((k,b'autoMapView%d'%k,number) for k in (*range(VIEWING,FRESH+1),*range(LIVE,LIVE+8)))
    fields.extend([(ASKER,b'autoMapAsker',typ),(ASKED,b'autoMapRequest',named(s,'InfrastructureRequest')),
                   (GROUND,b'autoMapGround',named(s,'RbCdtInfo')),
                   (DISPATCH,b'autoMapDispatch',named(s,'InfrastructureRequest')),(READY,b'autoMapReady',number)])
    fields.extend([(FILL,b'autoCardFill',named(s,'UiShapeFillstyleSolid')),
                   (COLOR,b'autoCardColor',named(s,'Color'))])
    add_fields(s,b'RoadPlansManager',last,sorted(fields,key=lambda x:x[0]))
    return button,ints,array(s,ints)

def emit(s,b,need,pad,menu,types,typ):
    from key_c26 import KEY,DOWN,PANEL,step
    from ux_c24 import VERSION,LENGTH,ERRORS,NUM,DIST,ZONE_BASE
    from catalog_c20 import SLOT,CURRENT,LIMIT
    from supply_c19 import TONNES,TRIPS
    from mouse_c25 import ERRORS as mouse_errors
    from smart_c11 import STATUS
    from glow_c35 import GOAL
    catalog=CURRENT.get()
    net=catalog.network
    labels,shapes=(fitted(CO_LABELS),CO_SHAPES) if net else (fitted(LABELS),SHAPES)
    if net:
        from permissions_c46 import slots,pending_slot,ASK,CONFIRMED
        from ux_c24 import CLOCK
        PENDING_ROAD=pending_slot()
        PLAN,DIFF,EPOCH=slots()
        rules=PLAN,DIFF
    button,ints,groups=types
    items=settings.options()
    mouse=menu+PANEL+MOUSE
    get=lambda k:[op(6),op(10,k)]
    draft=get(EDIT)
    read=lambda k:[*draft,op(10,k)]
    valid=[op(2),op(60,8)]
    def put(k,x):b.emit(*x,op(6),op(73,k),op(1))
    def n(i):return [op(3,i)]
    def eq(x,i):return [*x,op(3,i),op(60,7)]
    def lit(t):return b.constant(field(1,4)+field(5,s.append(6,t.encode())))
    def cls(t):return (b.constant(field(1,5)+field(6,t))>>8)-0x800000
    def invoke(k,fn,*args):b.emit(*get(k),*args,*call(fn,len(args)),op(1))
    def show(k,on):invoke(k,VISIBLE,op(4,int(on)))
    def label(k,t):invoke(k,LABEL,lit(t))
    def put_away(tag):
        """Hide the list of roads, if it was ever made."""
        need([*get(ROAD_LAST),*valid],tag)
        for k in ROAD_ONLY:show(k,False)
        b.label(tag)
    def go(t):b.jump(t,False)
    def ask(i):b.emit(*draft,op(3,i),*call(73,1),op(1))
    def drop():
        """The route waits on the manager. The slope under its ends too, ux_c24 brings it back with it."""
        put(ROAD,read(PRE))
        ask(DROP)
        b.emit(*get(ROAD),*draft,op(73,PRE),op(1))
        put(EDIT,[op(2)])
    string=op(66,cls(named(s,'string')))
    values={'o':[*read(SLOT),op(3,1),op(39)],'d':read(DIST),'k':read(NUM),'L':read(LENGTH),'T':read(TONNES),
            'K':read(TRIPS),'c':[*read(52),*call(13),op(3,1),op(43)]}
    def push(text):
        """The text on the stack, with numbers of the draft filled in."""
        for j,t in enumerate(re.split(r'\{(\w)\}',text)):
            if j%2:b.emit(*values[t],string)
            else:b.emit(lit(t))
            if j:b.emit(op(41))
    def tell(text):
        """The status line."""
        b.emit(*get(INFO))
        push(text)
        b.emit(*call(LABEL,1),op(1))
    serial=iter(range(1<<20))
    def notifier(tag):
        """Goes on below if the game can show a message."""
        notices=[*session,*call(NOTICES)]
        need([*session,*valid],tag)
        need([*notices,*valid],tag)
        return notices
    def logged(name):b.emit(*step(s,b.constant,'banner '+name))
    def banner(text,name,more='',sound=False):
        """The game's own message box, bottom centre on the map and in the truck. Only ever when something
        changes. The level is WARNING as in relay_c16, stock never sends NORMAL. name goes to the log."""
        tag=f'said{next(serial)}'
        notices=notifier(tag)
        b.emit(*notices,lit(more),op(3,1),op(3,0),op(4,1),op(4,int(sound)))
        push(text)
        b.emit(*call(NOTIFY,6),op(1))
        if name:logged(name)
        b.label(tag)
    def quiet(k,more=lambda:None):
        """Back to normal. Most of the time it is, that costs one look."""
        tag=f'quiet{next(serial)}'
        ratio=[*get(k),op(10,EFFECT)]
        need([*ratio,op(10,6),b.number(0.),op(62,10)],tag)
        invoke(k,SCALE,b.number(100.),b.number(100.))
        b.emit(b.number(0.),*ratio,op(73,6),op(1))
        strip(False)
        more()
        b.label(tag)
    def title():
        """Whose page it is. The same words the layout begins with."""
        for side,text in zip((HOST,MEMBER),T.SIDES) if net else ((None,''),):
            tag=f'title{next(serial)}'
            if net:need(eq(get(FACE),side),tag)
            label(TITLE,caption()+text)
            b.label(tag)
    def loud(k,size):
        """Amber and a little larger, the way stock tints its icons."""
        invoke(k,SCALE,b.number(100*size),b.number(100*size))
        paint=cls(named(s,'Color'))
        put(COLOR,[op(70,paint),op(7),op(3),op(5,paint),op(71)])
        for slot,value in zip((5,6,7,4),(*ALARM,255)):b.emit(b.number(value),*get(COLOR),op(73,slot),op(1))
        for slot,value in ((4,[op(3,TINT)]),(5,get(COLOR)),(6,[b.number(100.)])):
            b.emit(*value,*get(k),op(10,EFFECT),op(73,slot),op(1))
        put(COLOR,[op(2)])
    def strip(on):
        for slot,value in zip((168,170),STRIP if on else (6,56)):invoke(ACCENT,slot,b.number(value))
    session=[op(9,(lit('globalStorage')>>8)-0x800000),b.constant(field(1,5)+field(6,named(s,'GameSession'))),*call(13,1)]
    kept=[op(6),op(10,pad-1)]                       # the draft, also while no page is open
    header=[*get(SCREEN),op(10,CONTROLLER),op(10,HEADERS),op(3,TAB),*call(4,1)]
    def owes(no):
        """Goes on below if a route was left behind that could be submitted."""
        need([*kept,*valid],no)
        need(eq([*kept,op(10,SLEEP)],1),no)
        need([*kept,op(10,52),*call(13),op(3,2),op(61,12)],no)
        need([*kept,op(10,STATUS),op(3,20),op(60,8)],no)
        if net:
            need([*get(PENDING_ROAD),*kept,op(60,8)],no)       # sent, the host has not answered yet
            need(eq(get(FACE),MEMBER),f'{no}Free')
            need([*get(PLAN),op(3,0),op(60,8)],no)              # the host has closed planning
            b.label(f'{no}Free')
    whole=op(66,cls(named(s,'int')))
    ray=get(RAY)
    def aim(x,y):
        """Where the cursor is on the page, in the units of the tables above. -1: not over any panel.

        Asked on the frame of a press only. The boxes count while the game itself sees a panel under the
        cursor, so a wrong place could at worst press nothing."""
        tag=f'aim{x}'
        for k in (x,y):put(k,n(-1))
        need([*ray,*call(RAY_UI)],tag)
        need([*ray,op(10,CURSOR_UI),*valid],tag)
        at=[*get(OWNER),*ray,op(10,CURSOR_UI),*call(CURSOR_AT),*call(TO_LOCAL,1)]
        for k,axis in ((x,4),(y,5)):put(k,[*at,op(10,axis),whole])
        b.emit(op(8),lit(f'RoadCraft AutoRoad {VERSION} | list: press x='),*get(x),string,op(41),lit(' y='),op(41),
               *get(y),string,op(41),op(7,1),op(3,1),op(16,493),op(1))
        b.label(tag)
    def over(x,y,box,miss):
        """box: left, top, width, height."""
        left,top,width,tall=box[:4]
        for k,first,size in ((y,top,tall),(x,left,width)):
            need([*get(k),op(3,first),op(61,12)],miss)
            need([*get(k),op(3,first+size),op(61,9)],miss)
    def press(tag,x,y,boxes,texts,target):
        """boxes: side of the game (None for any), box."""
        for i,(side,box) in enumerate(boxes):
            miss=f'{tag}Box{i}'
            if side is not None:need([*get(FACE),op(3,MEMBER),op(60,7 if side==MEMBER else 8)],miss)
            over(x,y,box,miss)
            go(target)
            b.label(miss)
        for k in texts:
            need([*get(k),*call(HOVER)],f'{tag}Word{k}')
            go(target)
            b.label(f'{tag}Word{k}')
    def board(tag,fail,ask=None):
        """The truck under the cursor, as the management tab enters it. Stock knows which one may be entered."""
        hint=[*get(STATE),*call(HOVERED)]
        need([*hint,*valid],fail)
        need([*hint,*call(CAN_ENTER)],fail)
        def enter(slot):
            truck=[*hint,op(10,slot)]
            need([*truck,*valid],fail)
            actor=[*truck,op(10,ACTOR)]
            # Somebody else has it. The game says so itself.
            need([*get(STATE),op(10,PICKER),*actor,*call(TAKEN,1),op(33)],'captured')
            if ask:ask(actor,f'{tag}{slot}')
            b.emit(*step(s,b.constant,'truck entered from the page'))
            b.emit(*get(STATE),op(10,MANAGING),*actor,*call(ENTER,1),op(1))
            go('captured')
        need([*hint,op(10,ON_ICON)],tag+'Ground')
        enter(TRUCK_ICON)
        b.label(tag+'Ground')
        need([*ray,*call(RAY_UI),op(33)],fail)          # a truck behind a panel
        enter(TRUCK_3D)
    def ask_first(actor,tag):
        """With a route begun the first click only says what the second one will do."""
        need([*draft,*valid],tag+'Go')
        need([*read(52),*call(13),op(3,0),op(61,10)],tag+'Go')
        trucks=get(TRUCKS)
        need([*get(ASKED_TRUCK),op(3,0),op(61,10)],tag+'Find')
        need([*get(ASKED_TRUCK),*trucks,*call(13),op(61,11)],tag+'Find')
        need([*trucks,*get(ASKED_TRUCK),op(3,1),op(43),*call(4,1),*actor,op(60,7)],tag+'Find')
        go(tag+'Go')
        b.label(tag+'Find')
        put(ASKED_TRUCK,n(0))
        b.label(tag+'Next')
        need([*get(ASKED_TRUCK),*trucks,*call(13),op(61,9)],tag+'Go')
        put(ASKED_TRUCK,[*get(ASKED_TRUCK),op(3,1),op(39)])
        need([*trucks,*get(ASKED_TRUCK),op(3,1),op(43),*call(4,1),*actor,op(60,7)],tag+'Next')
        put(ASKED_FOR,n(ASK_FRAMES))
        tell(T.ASK_ENTER)
        loud(INFO,sizes(T.ASK_ENTER))
        strip(True)
        banner(T.ASK_ENTER,'click again to enter')
        go('captured')
        b.label(tag+'Go')
    def calm():
        quiet(INFO)
        quiet(TITLE,title)
    aid=rescue.Rescue(b,need,locals())
    def roads(tag,body):
        """Run body for every road of the map. The stock frame function has no locals."""
        put(ROAD,n(0))
        b.label(tag)
        need([*get(ROAD),*get(PLANS),*call(13),op(61,9)],tag+'Done')
        body([*get(PLANS),*get(ROAD),*call(4,1)],tag+'Next')
        b.label(tag+'Next')
        put(ROAD,[*get(ROAD),op(3,1),op(39)])
        go(tag)
        b.label(tag+'Done')
    def reveal(tag):
        # Not ShowAll: its cursor task turns a click on a road into a change of tab.
        def body(road,skip):
            need([*road,op(10,IS_SHOWN),op(33)],skip)
            for fn in (SHOW,ZONES):b.emit(*road,*call(fn),op(1))
        roads(tag,body)
    root=(lit('globalStorage')>>8)-0x800000
    paged=pages()>1
    listed=[*get(VIEWING),op(3,0),op(60,8)]
    # Start from known numbers. In C47 the view was neither 0 nor 1 at first, so both were on the page.
    need([*get(READY),op(3,READY_MARK),op(60,8)],'mapReady')
    for k in NUMBERS:put(k,n(-1 if k==SELECTED else 0))
    put(READY,n(READY_MARK))
    b.label('mapReady')
    if net:
        # On every frame, not only on the page: the rights end with the host that gave them.
        need([*session,*valid],'mapHide')
        for side,other in ((HOST,MEMBER),(MEMBER,HOST)):
            if side==HOST:need([*session,*call(233)],'mapMember')
            need([*get(FACE),op(3,side),op(60,8)],'mapFaced')
            need(eq(get(FACE),other),f'mapFirst{side}')
            for k in (*rules,*aid.rights()):put(k,n(0))
            if side==HOST:put(EPOCH,[*get(EPOCH),op(3,1),op(39)])
            b.label(f'mapFirst{side}')
            put(FACE,n(side))
            go('mapFaced')
            if side==HOST:b.label('mapMember')
        b.label('mapFaced')
    # The scheduler also runs while driving. The bar changes first, the map state follows.
    need([*get(SCREEN),*valid],'mapHide')
    need([*get(STATE),*valid],'mapHide')
    need([*get(STATE),*call(22)],'mapHide')
    need([*get(SCREEN),*call(21)],'mapHide')
    need(eq([*get(SCREEN),op(10,CONTROLLER),*call(ACTIVE)],TAB),'mapHide')
    need(eq([*get(STATE),*call(CURRENT_TAB)],TAB),'mapHide')
    parent=[*get(SCREEN),op(10,VIEW)]
    need([*parent,*valid],'mapHide')
    if net:
        # The crew learns the map up to half a second after the start. Until then nothing of
        # the host's page works.
        need(eq(get(FACE),HOST),'mapKnown')
        need([*get(settings.BASE),op(3,0),op(61,10)],'mapHide')
        b.label('mapKnown')
        need([*get(LAID),*get(FACE),op(60,8)],'mapSame')
        put(LAID,get(FACE))
        put(OWNER,[op(2)])              # lay it out again, the roads on the map stay
        b.label('mapSame')
    need([*get(LOOK),*get(VIEWING),op(60,8)],'mapLook')
    if paged:
        # The rows are about to stand for other roads. Going 0 <-> 1 they stay the same.
        need([*get(LOOK),*get(VIEWING),op(39),op(3,2),op(61,12)],'mapSameRows')
        for k in range(LIVE_ROADS):put(LIVE+k,n(0))
        b.label('mapSameRows')
    put(LOOK,get(VIEWING))
    put(OWNER,[op(2)])
    b.label('mapLook')
    def member_only(tag):need(eq(get(FACE),MEMBER),tag)
    def waiting(tag):
        """The draft on the page was sent and the host has not answered yet."""
        need([*draft,*valid],tag)
        need([*get(PENDING_ROAD),*draft,op(60,7)],tag)
    def when_locked(tag):
        member_only(tag)
        need(eq(get(PLAN),0),tag)
    # The keys the road list makes. That list may never have opened.
    need([*get(pad),op(2),op(60,7)],'mapBound')
    hold=cls(named(s,'InputActionHold'))
    for slot,code,device in ((pad,KEY,'keyboard'),(menu,settings.KEY,'keyboard'),(mouse,0,'mouse')):
        put(slot,[op(70,hold)])
        put(ONE,[op(70,cls(ints))])
        invoke(ONE,6,op(3,code))
        put(MANY,[op(70,cls(groups))])
        b.emit(*get(MANY),*get(ONE),*call(6,1),op(1))
        b.emit(op(8),*get(slot),op(7,1),op(3,1),op(16,716),op(3,0),*call(4,1),
               *get(MANY),lit(device),*call(7,2),op(1))
        invoke(slot,10,op(4,1))
    for k in (ONE,MANY):put(k,[op(2)])
    b.label('mapBound')
    need([*get(OWNER),*parent,op(60,8)],'mapMounted')
    put(OWNER,parent)
    b.emit(*step(s,b.constant,'planning tab mount >'))
    # UiElementShape is a display object, not a movie clip. It has no
    # IsMouseOver method. The base surface registers as UI for camera picking.
    rect=cls(named(s,'UiElementShapeRect'))
    fill=cls(named(s,'UiShapeFillstyleSolid'))
    color=cls(named(s,'Color'))
    def member(k,slot,value):b.emit(*value,*get(k),op(73,slot),op(1))
    def attach(k,x,y,make):
        # Reparent on map recreation. A hidden page is reused on reopen.
        need([*get(k),op(2),op(60,7)],f'attach{k}')
        make()
        b.label(f'attach{k}')
        b.emit(*get(k),*parent,*call(PARENT,1),op(1))
        invoke(k,PLACE,b.number(y),b.number(x))
        show(k,k!=CURSOR and k not in ROAD_ONLY)        # the rows show themselves
    kind=cls(button)
    def attach_shape(k,x,y,width,height,rgba):
        def make():
            put(k,[op(70,rect),op(7),op(3),op(5,rect),op(71)])
            put(FILL,[op(70,fill)])
            put(COLOR,[op(70,color),op(7),op(3),op(5,color),op(71)])
            for slot,value in zip((5,6,7,4),rgba):member(COLOR,slot,[b.number(value)])
            member(FILL,4,get(COLOR))
            member(k,220,get(FILL))
            member(k,75,[op(4,int(k==BODY))])
            invoke(k,168,b.number(width))
            invoke(k,170,b.number(height))
        attach(k,x,y,make)
    # These get their words further down in the same frame, whether they are new or not.
    named_below={TITLE,OPEN,INFO,HELP,TAB_PLAN,TAB_ROADS,rescue.NAME_GATHER,*(NAME+k for k in range(len(items)))}
    if net:named_below|={RULES,*(NAME+SET+k for k in range(ALLOW))}
    def attach_label(k,x,y):
        def make():
            put(k,[op(70,kind),op(7),op(3),op(5,kind),op(71)])
            invoke(k,HINT,op(2),op(2))
            if k not in named_below:label(k,BLANK)      # the stock button says 'Test text'
        attach(k,x,y,make)
    for k,x in shapes.items():attach_shape(k,*x)
    for k,x in labels.items():attach_label(k,*x)
    # The other view is made when it is first opened, that is half of the work.
    need(listed,'mapPlanOnly')
    for k,x in ROAD_SHAPES.items():attach_shape(k,*x)
    for k,x in fitted(ROAD_LABELS).items():attach_label(k,*x)
    for k,t in zip((GO,CUT),T.ACTIONS):label(k,t)
    for page in range(pages()):
        if paged:need(eq(get(VIEWING),page+1),f'mapNamed{page}')
        for k,i in enumerate(range(page*LIVE_ROADS,(page+1)*LIVE_ROADS)):
            label(RNAME+k,road_name(catalog.titles[i]) if i<LIMIT else BLANK)
        b.label(f'mapNamed{page}')
    aid.arrange()
    b.label('mapPlanOnly')
    for k in (FILL,COLOR):put(k,[op(2)])
    label(TITLE,caption()+(T.SIDES[0] if net else ''))
    label(OPEN,T.BACK_TEXT)
    # The status follows one frame later. Until then nothing of the other view stays.
    for k in (INFO,HELP):label(k,BLANK)
    put(SEEN,n(-1))
    for k,(slot,_,text) in enumerate(items):label(NAME+k,text+(' · '+T.ABOUT[slot] if T.ABOUT[slot] else ''))
    for k,t in zip((TAB_PLAN,TAB_ROADS),T.VIEWS):label(k,t)
    def height(x):invoke(BODY,170,b.number(x))
    aid.gather_row()
    if not net:height(shapes[BODY][3])
    if net:
        label(RULES,T.RULES_TEXT)
        for k,t in enumerate(T.RULE_NAMES):label(NAME+SET+k,t)
        aid.row()
        def place(row):
            for k in (NAME,VALUE,ROW):
                x,y=(labels if k!=ROW else shapes)[k+LEVEL][:2]
                invoke(k+LEVEL,PLACE,b.number(y-ROW_AT(LEVEL)+ROW_AT(row)),b.number(x))
        height(shapes[BODY][3])
        place(LEVEL)
        member_only('mapLaid')
        label(TITLE,caption()+T.SIDES[1])
        height(MEMBER_HEIGHT)
        place(0)
        for k in HOST_ONLY:show(k,False)
        b.label('mapLaid')
        put(COUNT,[*get(PLANS),*call(13)])
    put(STAMP,n(-1))
    for view in range(2):
        need(listed if view else eq(get(VIEWING),0),f'mapView{view}')
        if view:
            for k in PLAN_ONLY:
                if k in labels or k in shapes:show(k,False)
            if paged:
                # Mounting has put the tab back to where its shorter text belongs.
                invoke(TAB_ROADS,PLACE,b.number(labels[TAB_ROADS][1]),b.number(rescue.word_at(MARK_AT[1],rescue.HALF,T.PAGE_TABS) if is_en() else PAGE_TAB_AT))
                for page,t in enumerate(T.PAGE_TABS):
                    need(eq(get(VIEWING),page+1),f'mapPage{page}')
                    label(TAB_ROADS,t)
                    b.label(f'mapPage{page}')
        else:put_away('mapListAway')
        invoke(MARK,PLACE,b.number(shapes[MARK][1]),b.number(MARK_AT[view]))
        b.label(f'mapView{view}')
    for k in (SCAN,ROWS,NOTE):put(k,n(0))
    put(ASKER,[op(2)])
    put(DIRTY,n(1))
    # What is held down now was pressed for something else, the tab itself for one.
    for k in (AGE,DONE):put(k,n(0))
    put(PRESS,n(2))
    put(pad+DOWN,n(1))
    put(menu+DOWN,n(1))
    reveal('mapRoad')
    need([*session,*valid],'mapOpenPlain')
    need([*session,*call(204),lit(''),op(60,8)],'mapOpenPlain')
    b.emit(op(8),lit(f'RoadCraft AutoRoad {VERSION} | list: planning tab open map='),*session,*call(204),op(41),
           op(7,1),op(3,1),op(16,493),op(1))
    go('captured')
    b.label('mapOpenPlain')
    b.emit(*step(s,b.constant,'planning tab open'))
    go('captured')
    b.label('mapHide')
    need([*get(OWNER),*valid],'mapAway')
    put(VIEWING,n(0))
    put(AGE,n(1))
    b.emit(*get(RAY),op(6),*call(RAY_STOP,1),op(1))         # does nothing while another tab holds it
    need([*draft,*valid],'mapGone')
    drop()
    b.label('mapGone')
    # Another tab was opened. Leaving the map is no moment for a message, it takes its messages along.
    for x in (get(SCREEN),get(STATE)):need([*x,*valid],'mapTold')
    need([*get(STATE),*call(22)],'mapTold')
    need([*get(SCREEN),*call(21)],'mapTold')
    need([*get(SCREEN),op(10,CONTROLLER),*call(ACTIVE),op(3,TAB),op(60,8)],'mapTold')
    owes('mapTold')
    banner(T.REMIND[0],'draft left on another tab',T.REMIND[1])
    b.label('mapTold')
    for k in (*labels,*shapes):show(k,False)
    put_away('mapListGone')
    put(OWNER,[op(2)])
    # The road list shows all roads by itself and a truck those nearby. Leave these alone.
    need([*get(ALL_SHOWN),op(33)],'legacy')
    def leave(road,skip):
        need([*road,*get(SINGLE),op(60,8)],skip)
        need([*get(NEARBY),*road,*call(18,1),op(33)],skip)
        b.emit(*road,*call(HIDE),op(1))
    roads('mapLeave',leave)
    go('legacy')
    b.label('mapAway')
    # No page. A few numbers per frame, also while driving.
    need([*get(STATE),*valid],'legacy')
    need([*get(STATE),*call(22)],'mapDrives')
    def dot(tag):
        for x in (get(SCREEN),[*get(SCREEN),op(10,CONTROLLER)]):need([*x,*valid],tag)
        need([*get(SCREEN),op(10,CONTROLLER),op(10,HEADERS),*call(13),op(3,STOCK),op(61,10)],tag)
    owes('mapClear')
    put(AGE,n(1))
    dot('legacy')
    need([*header,op(10,HAS_DOT),op(33)],'legacy')
    b.emit(*get(SCREEN),op(10,CONTROLLER),op(3,1),lit(caption()),*call(DOT_ON,2),op(1))
    go('legacy')
    b.label('mapClear')
    need([*get(AGE),op(3,0),op(60,8)],'legacy')     # there never was a dot
    dot('legacy')
    put(AGE,n(0))
    need([*header,op(10,HAS_DOT)],'legacy')
    b.emit(*get(SCREEN),op(10,CONTROLLER),lit(caption()),*call(DOT_OFF,1),op(1))
    go('legacy')
    b.label('mapDrives')
    need([*get(AGE),op(3,0),op(61,10)],'legacy')
    owes('mapPaid')
    # The bar of the truck takes messages only once the player is in it.
    need([*session,*valid],'legacy')
    need([*session,*call(DRIVING_STATE),*valid],'legacy')
    need([*session,*call(DRIVING_STATE),*call(22)],'legacy')
    put(AGE,[*get(AGE),op(3,1),op(39)])
    need([*get(AGE),op(3,SOON),op(60,8)],'mapRemind')
    need(eq(get(AGE),AGAIN),'legacy')
    put(AGE,n(-1))
    b.label('mapRemind')
    banner(T.REMIND[0],'draft reminder',T.REMIND[1])
    go('legacy')
    b.label('mapPaid')
    put(AGE,n(-1))
    go('legacy')
    b.label('mapMounted')
    # Stock tabs start the ray under the cursor when they open and stop it when they close. Tab 4 has
    # no controller to do so: the ray stood still, with the end ring and the ribbon where it last was.
    need([*get(RAY),op(10,RAY_ON),op(33)],'mapRay')
    b.emit(*get(RAY),op(6),*call(RAY_START,1),op(1))
    b.label('mapRay')
    if net:
        need([*get(COUNT),*get(PLANS),*call(13),op(60,8)],'mapCounted')
        put(COUNT,[*get(PLANS),*call(13)])          # a road came from the other side
        reveal('mapCame')
        b.label('mapCounted')
    need(eq(get(VIEWING),0),'roads')
    aid.gather_seen()
    need([*get(ASKED_FOR),op(3,0),op(61,10)],'mapAsked')
    put(ASKED_FOR,[*get(ASKED_FOR),op(3,1),op(43)])
    need(eq(get(ASKED_FOR),0),'mapAsked')
    put(ASKED_TRUCK,n(0))
    put(SEEN,n(-1))                                 # the line goes back to what it said
    b.label('mapAsked')
    if net:
        when_locked('mapOpen')
        need([*draft,*valid],'mapClosed')
        drop()                                      # the host closed planning, the route waits
        go('mapRefresh')
        b.label('mapOpen')
    need([*draft,*valid],'mapUpdate')
    if net:b.label('mapClosed')
    # Only the initial press is actionable. A held press and its release
    # never reach the terrain picker, even if the pointer leaves the page.
    need([*get(mouse),*call(7)],'mapUp')
    need(eq(get(PRESS),0),'mapHeld')
    put(PRESS,n(2))
    aim(AT_X,AT_Y)
    row=lambda i:shapes[ROW+i]
    def settings_row(i):
        if not net:return [(None,row(i))]
        return [(HOST,row(i)),*([(MEMBER,row(0))] if i==LEVEL else [])]     # members have the difficulty, on top
    targets=[(TAB_ROADS,'mapRoads',[(None,(MARK_AT[1],*shapes[MARK][1:4]))]),(OPEN,'mapBack',[(None,OPEN_AT)]),
             *((k,f'mapSet{i}',settings_row(i) if k==NAME+i else []) for i in range(len(items)) for k in (NAME+i,VALUE+i)),
             *((k,go_,[(HOST if net else None,shapes[rescue.ROW_GATHER])] if k==rescue.NAME_GATHER else []) for k,go_ in aid.gather_targets())]
    if net:targets+=[*((k+SET+i,f'mapRule{i}',[(HOST,row(SET+i))] if k==NAME else []) for i in range(ALLOW) for k in (NAME,VALUE)),
                     *((k,go_,[(HOST,shapes[rescue.ROW_RESCUE])] if k==rescue.NAME_RESCUE else []) for k,go_ in aid.targets())]
    targets+=[(k,'captured',[]) for k in (*([RULES] if net else []),TITLE,INFO,HELP,HEAD,TAB_PLAN)]
    for k,target,boxes in targets:
        press(f'press{k}',AT_X,AT_Y,boxes,(),target)
        # Hidden widgets keep their place, so ask only those this side can see.
        if net and k in HOST_ONLY:need(eq(get(FACE),HOST),f'miss{k}')
        need([*get(k),*call(HOVER)],f'miss{k}')
        go(target)
        b.label(f'miss{k}')
    # The bare page. What lies below it does not hear of the click.
    whole_page=(X,Y,WIDTH,shapes[BODY][3])
    press('pressPage',AT_X,AT_Y,[(HOST,whole_page),(MEMBER,(X,Y,WIDTH,MEMBER_HEIGHT))] if net else [(None,whole_page)],(),'captured')
    if net:
        waiting('mapDraws')
        go('captured')
        b.label('mapDraws')
    # A truck. Not while a point is held or the end waits to be planned: that click is for the road.
    need([*draft,*valid],'mapBoards')
    need([*read(GOAL),op(2),op(60,7)],'mapPress')
    for k in (HELD,UNDO):need(eq(read(k),0),'mapPress')
    b.label('mapBoards')
    board('mapBoard','mapPress',ask_first)
    b.label('mapPress')
    put(PRESS,n(1))
    b.label('mapHeld')
    need(eq(get(PRESS),1),'captured')
    go('mapKeys')
    b.label('mapUp')
    need([*get(PRESS),op(3,0),op(60,8)],'mapKeys')  # nothing was held, on most frames
    need(eq(get(PRESS),2),'mapFree')
    put(PRESS,n(0))
    go('captured')
    b.label('mapFree')
    put(PRESS,n(0))
    b.label('mapKeys')
    for k,target in ((pad,'mapN'),(menu,'mapNext')):
        need([*get(k),*call(7)],f'release{k}')
        need(eq(get(k+DOWN),0),f'held{k}')
        put(k+DOWN,n(1))
        go(target)
        b.label(f'release{k}')
        put(k+DOWN,n(0))
        b.label(f'held{k}')
    go('mapUpdate')
    b.label('mapN')
    if net:need([*draft,*valid],'mapLeft')
    need(eq(read(settings.MENU),0),'mapSwitch')
    b.label('mapBack')
    if net:need([*draft,*valid],'mapLeft')
    drop()
    if net:b.label('mapLeft')
    b.emit(*get(SCREEN),op(4,0),*call(ROADS,1),op(1))
    go('captured')
    b.label('mapRoads')
    need([*draft,*valid],'mapListed')
    drop()                                              # the route waits, as on another tab
    b.label('mapListed')
    put(VIEWING,n(1))
    put(SELECTED,n(-1))
    go('captured')
    b.label('mapNext')
    if net:need(eq(get(FACE),HOST),'captured')      # M walks through settings of the host
    ask(settings.NEXT)
    go('mapRefresh')
    b.label('mapSwitch')
    ask(settings.TOGGLE)
    go('mapRefresh')
    for i in range(len(items)):
        # A click switches this entry and leaves none selected, so N still goes back.
        b.label(f'mapSet{i}')
        if net and i==LEVEL:
            member_only('mapHostSets')
            need(eq(get(DIFF),1),'captured')
            # The host decides. This asks through a window of its own, a member may have no draft.
            b.emit(op(70,cls(typ)),op(3,ASK),*call(73,1),op(1))
            label(HEAD,T.MEMBER_HEAD[2])
            go('captured')
            b.label('mapHostSets')
        b.emit(op(3,i+1),*draft,op(73,settings.MENU),op(1))
        ask(settings.TOGGLE)
        b.emit(op(3,0),*draft,op(73,settings.MENU),op(1))
        go('mapRefresh')
    for i,slot in enumerate(rules if net else ()):
        b.label(f'mapRule{i}')
        put(slot,[op(3,1),*get(slot),op(43)])
        put(EPOCH,[*get(EPOCH),op(3,1),op(39)])
        go('mapRefresh')
    aid.toggle()
    if net:
        # Rights and difficulty change from the other side too.
        twice=lambda x:[*x,*x,op(39)]
        stamp=aid.stamp([*twice([*twice(get(settings.CARRY)),*get(DIFF),op(39)]),*get(PLAN),op(39)])
    stamp=aid.gather_stamp(stamp if net else None)
    aid.gather_press(stamp,settings.on(catalog,[op(6)],settings.CREW))
    def begin():
        put(EDIT,[op(70,cls(typ))])
        ask(0)
    b.label('mapUpdate')
    if net:
        when_locked('mapMay')
        need([*get(STAMP),*stamp,op(60,8)],'captured')
        go('mapRefresh')
        b.label('mapMay')
        need([*draft,*valid],'mapStamped')
        need([*get(STAMP),*stamp,op(60,7)],'mapRefresh')
        # The answer of the host is written from outside. Give it its full time on the page.
        need([*get(HEARD),*read(ERROR),op(60,8)],'mapStamped')
        b.emit(op(3,0),*draft,op(73,CLOCK),op(1))
        go('mapRefresh')
        b.label('mapStamped')
    need([*draft,op(2),op(60,7)],'mapPlanning')
    begin()
    go('mapRefresh')
    b.label('mapPlanning')
    if not net:
        # The trucks have left or arrived, that happens without a word from the draft.
        need([*get(STAMP),*stamp,op(60,8)],'mapGathered')
        go('mapRefresh')
        b.label('mapGathered')
    # The stock 100 ms road cursor task only runs beside the road list.
    # Supply its ticks here and never do a search on every frame.
    need([*get(TIMER),op(2),op(60,7)],'mapChanged')
    put(AGE,[*get(AGE),op(3,1),op(39)])
    need(eq(get(AGE),6),'mapChanged')
    put(AGE,n(0))
    ask(TICK)
    b.label('mapChanged')
    need([*get(SEEN),*read(SEQ),op(60,8)],'mapIdle')
    b.label('mapRefresh')
    put(STAMP,stamp)
    for k in (ASKED_TRUCK,ASKED_FOR):put(k,n(0))    # the question is gone from the page
    need([*header,op(10,HAS_DOT)],'mapDotless')
    b.emit(*get(SCREEN),op(10,CONTROLLER),lit(caption()),*call(DOT_OFF,1),op(1))
    b.label('mapDotless')
    aid.gather_word('Row')
    if net:
        need([*draft,*valid],'mapEditing')
        need(eq(read(ERROR),CONFIRMED),'mapUnsent')
        tell(T.SYNCED)
        banner(T.SYNCED,None)
        go('mapSubmitted')
        b.label('mapUnsent')
    need(eq(read(STATUS),20),'mapEditing')
    # Submitted. The next road starts right away, the click that did it is over first.
    need(settings.on(catalog,[op(6)],settings.CREW),'mapByHand')
    tell(T.SUBMITTED[1])
    banner(T.SUBMITTED[1],None)
    go('mapSubmitted')
    b.label('mapByHand')
    tell(T.SUBMITTED[0])
    banner(T.SUBMITTED[0],None)
    b.label('mapSubmitted')
    drop()
    begin()
    # The recorder reads the last line of a frame, and the new draft has just written its own.
    notifier('mapLogged')
    logged('road submitted')
    b.label('mapLogged')
    put(PRESS,n(2))
    put(DONE,n(1))
    put(HEARD,n(0))
    label(HELP,T.HELP_TEXT)
    calm()
    put(SEEN,read(SEQ))
    reveal('mapFresh')
    need(eq(read(MODE),0),'captured')
    b.label('mapEditing')
    count=[*read(52),*call(13)]
    def unsent(tag):
        """The title and the strip: the route on the map still has to be sent."""
        quiet(INFO)
        need([*count,op(3,2),op(61,12)],f'mapNoRoute{tag}')
        label(TITLE,T.UNSENT)
        loud(TITLE,1.)
        strip(True)
        go(f'mapRoute{tag}')
        b.label(f'mapNoRoute{tag}')
        quiet(TITLE,title)
        b.label(f'mapRoute{tag}')
    if net:
        for i,slot in enumerate(rules):
            for on,word in enumerate(rescue.T.SWITCH):
                need(eq(get(slot),on),f'mapRule{i}_{on}')
                label(VALUE+SET+i,word)
                b.label(f'mapRule{i}_{on}')
        aid.switch('Row')
    for i,(slot,_,_) in enumerate(items):
        words=settings.words(slot)
        need(settings.on(catalog,[op(6)],slot),f'mapOff{i}')
        label(VALUE+i,f'[ {words[1]} ]')
        go(f'mapValue{i}')
        b.label(f'mapOff{i}')
        label(VALUE+i,f'[ {words[0]} ]')
        b.label(f'mapValue{i}')
    if net:
        member_only('mapHostHead')
        for on in (0,1):
            need(eq(get(DIFF),on),f'mapHead{on}')
            label(HEAD,T.MEMBER_HEAD[on])
            b.label(f'mapHead{on}')
        when_locked('mapUnlocked')
        for k,t in zip((INFO,HELP),T.LOCKED):label(k,t)
        calm()
        go('captured')
        b.label('mapUnlocked')
        put(SEEN,read(SEQ))
        waiting('mapNotWaiting')
        put(DONE,n(0))
        for k,t in zip((INFO,HELP),T.WAITING):label(k,t)
        calm()
        go(f'mapLoud{sizes(T.WAITING[0])}')
        b.label('mapNotWaiting')
        label(HELP,T.HELP_TEXT)
        unsent('Member')
        go('mapState')
        b.label('mapHostHead')
    label(HELP,T.HELP_TEXT)
    unsent('Host')
    put(SEEN,read(SEQ))
    b.emit(*get(CURSOR),*read(settings.MENU),op(3,0),op(61,10),*call(VISIBLE,1),op(1))
    for i in range(len(items)):
        need(eq(read(settings.MENU),i+1),f'mapItem{i}')
        invoke(CURSOR,PLACE,b.number(ROW_AT(i)),b.number(SHAPES[CURSOR][0]))
        label(HEAD,T.HEAD_TEXT[1])
        go('mapState')
        b.label(f'mapItem{i}')
    label(HEAD,T.HEAD_TEXT[0])
    b.label('mapState')
    # Moving marks redraw the page. What was submitted stays readable until the next road begins.
    need([*get(DONE),op(3,0),op(60,8)],'mapNews')
    aid.gather_over('mapNews')
    need(eq(read(ERROR),0),'mapNews')
    need(eq(count,0),'mapNews')
    need(eq(read(MODE),0),'mapFinish')
    b.label('mapNews')
    put(DONE,n(0))
    need([*read(PRE),op(3,ZONE_BASE),op(61,11)],'mapUneven')
    put(TOLD_ZONE,n(0))                             # even ground, or no route: the next slope is news again
    b.label('mapUneven')
    need(eq(read(ERROR),27),'mapFresh27')
    put(TOLD_ZONE,[*read(PRE),op(3,LASTING[0]-ZONE_BASE-1),op(39)])     # an old route, its slope was told before
    b.label('mapFresh27')
    for code,msg in {**ERRORS,**mouse_errors,**T.SHORT}.items():
        if code in LIST_ONLY+RETIRED:continue
        need(eq(read(ERROR),code),f'mapErr{code}')
        tell(msg)
        if code in EVENTS:
            known=get(TOLD_ZONE if code in LASTING else HEARD)
            need([*known,op(3,code),op(60,8)],f'mapOld{code}')
            banner(msg,f'code {code}',rescue.T.REPORT if code in REPORTED else '',sound=EVENTS[code])
            if code in LASTING:put(TOLD_ZONE,n(code))
            b.label(f'mapOld{code}')
        go(f'mapLoud{sizes(msg)}' if code in LOUD else 'mapFinish')
        b.label(f'mapErr{code}')
    need(eq(read(MODE),0),'mapMode')
    # All numbers taken, the usual reason. BASE is the count of stock roads plus one.
    need([*get(settings.BASE),op(3,0),op(61,10)],'mapRefused')
    need([*get(PLANS),*call(13),*get(settings.BASE),op(3,LIMIT-1),op(39),op(61,12)],'mapRefused')
    tell(T.SHORT[24])
    go(f'mapLoud{sizes(T.SHORT[24])}')
    b.label('mapRefused')
    tell(T.REFUSED)
    go('mapFinish')
    b.label('mapMode')
    for i,t in enumerate(T.POINTS):
        need(eq(count,i),f'mapCount{i}')
        tell(t)
        go('mapFinish')
        b.label(f'mapCount{i}')
    tell(T.SAND_ROUTE)
    go('mapFinish')
    for size in (1.12,1.06,1.):
        b.label(f'mapLoud{size}')
        loud(INFO,size)
        strip(True)
        go('mapFinish')
    b.label('mapFinish')
    put(HEARD,read(ERROR))
    need(eq(get(PRESS),2),'mapIdle')
    go('captured')
    b.label('mapIdle')
    if net:
        # The draft gets no mouse while its road is on the way.
        waiting('frame')
        go('captured')
    else:go('frame')
    roads_view(s,b,need,catalog,mouse,pad,DOWN,typ,NUM,locals())
    b.label('legacy')

def roads_view(s,b,need,catalog,mouse,pad,DOWN,typ,NUM,page):
    """The second view. No draft lives here, so every click on the map means a road."""
    get,put,n,eq,lit,cls,invoke,show,label,go,tell,net,root,values,VERSION,string=(page[k] for k in
        ('get','put','n','eq','lit','cls','invoke','show','label','go','tell','net','root','values','VERSION','string'))
    aid,aim,press,board,calm=(page[k] for k in ('aid','aim','press','board','calm'))
    valid=[op(2),op(60,8)]
    screen,asker,request,ray=(get(k) for k in (SCREEN,ASKER,ASKED,RAY))
    real=op(66,cls(named(s,'float')))
    from catalog_c20 import LIMIT
    paged=pages()>1
    page_of=lambda i:i//LIVE_ROADS+1
    def here(i,tag,body,none):
        """Run body for the road that has row i on the page shown. none: where to go if there is none."""
        for p in range(pages()):
            road=p*LIVE_ROADS+i
            if p+1<pages():need(eq(get(VIEWING),p+1),f'{tag}{i}_{p}')
            if road<LIMIT:body(road)
            else:go(none)
            if p+1<pages():
                go(f'{tag}{i}')
                b.label(f'{tag}{i}_{p}')
        b.label(f'{tag}{i}')
    values.update({'m':[*aid.road,op(3,1),op(39)],'n':[*get(SELECTED),op(3,1),op(39)],'r':get(ROWS),'N':[*asker,op(10,NUM)]})
    system=[op(9,root),b.constant(field(1,5)+field(6,named(s,'InfrastructureRequestSystem'))),*call(13,1)]
    def find(i,fail):
        """By its key, the way members know a road as well. They have no count of stock roads."""
        need([*system,*valid],fail)
        put(ASKED,[*system,*call(10),*call(15),op(2),lit(catalog.keys[i].decode()),*call(7,2)])
        need([*request,*valid],fail)
    def open_(i,fail):
        find(i,fail)
        need([*request,*call(32),op(33)],fail)          # finished, by work or by cancelling
        need([*request,*call(41)],fail)
    def at(k,x,drop):
        y=[*get(ROWS),real,b.number(float(ROAD_STEP)),op(47),b.number(float(drop)),op(40)]
        b.emit(*get(k),*y,b.number(float(x)),*call(PLACE,2),op(1))
    b.label('roads')
    need([*get(mouse),*call(7)],'roadsUp')
    need(eq(get(PRESS),0),'roadsKeys')
    put(PRESS,n(2))
    aim(LIST_X,LIST_Y)
    tab=CO_SHAPES[MARK][1:4]
    for k,target,box in ((OPEN,'roadsBack',OPEN_AT),(TAB_PLAN,'roadsPlan',(MARK_AT[0],*tab)),
                         *([(TAB_ROADS,'roadsFlip',(MARK_AT[1],*tab))] if paged else ())):
        press(f'roadsPress{k}',LIST_X,LIST_Y,[(None,box)],(k,),target)
    need([*get(SELECTED),op(3,0),op(61,12)],'roadsNone')    # hidden buttons keep their place
    _,line,_,tall=ROAD_SHAPES[GO_BOX][:4]
    for i,(k,target) in enumerate(((GO,'roadsOpen'),(RESCUE,'roadsRescue'),(CUT,'roadsCut'))):
        boxes=[]
        for side in (HOST,MEMBER) if net else (None,):
            left,width=rescue.places(X+16,side==MEMBER)
            if i<len(left):boxes.append((side,(left[i],line,width,tall)))
        press(f'roadsPress{k}',LIST_X,LIST_Y,boxes,(k,),target)
    b.label('roadsNone')
    # Rows close up. FRESH: the top of the next one.
    put(FRESH,n(ROADS_AT))
    left,_,width,tall=ROAD_SHAPES[RROW][:4]
    for i in range(LIVE_ROADS):
        need([*get(LIVE+i),op(3,0),op(60,8)],f'roadsRow{i}')
        miss=f'roadsBox{i}'
        need([*get(LIST_Y),*get(FRESH),op(61,12)],miss)
        need([*get(LIST_Y),*get(FRESH),op(3,tall),op(39),op(61,9)],miss)
        need([*get(LIST_X),op(3,left),op(61,12)],miss)
        need([*get(LIST_X),op(3,left+width),op(61,9)],miss)
        go(f'roadsTake{i}')
        b.label(miss)
        press(f'roadsPress{i}',LIST_X,LIST_Y,(),(RNAME+i,RSTATE+i),f'roadsTake{i}')
        put(FRESH,[*get(FRESH),op(3,ROAD_STEP),op(39)])
        b.label(f'roadsRow{i}')
    # The bare page, 12 units below its last row.
    need([*get(LIST_X),op(3,X),op(61,12)],'roadsBeside')
    need([*get(LIST_X),op(3,X+WIDTH),op(61,9)],'roadsBeside')
    need([*get(LIST_Y),op(3,Y),op(61,12)],'roadsBeside')
    need([*get(LIST_Y),*get(FRESH),op(3,12),op(39),op(61,9)],'roadsBeside')
    go('roadsKeys')
    b.label('roadsBeside')
    # Nothing is drawn here, so a truck is entered with the first click.
    board('roadsBoard','roadsGround')
    b.label('roadsGround')
    # The map: the stock test for a road under the cursor.
    need([*ray,*call(RAY_UI),op(33)],'roadsKeys')
    put(GROUND,[*ray,*call(RAY_NOW)])
    ground=get(GROUND)
    need([*ground,*valid],'roadsKeys')
    need([*ground,*call(8)],'roadsKeys')
    if paged:
        # Where roads cross, one of the page shown comes first. FRESH: the page looked at.
        put(FRESH,get(VIEWING))
        b.label('roadsPass')
    for i in range(LIMIT):
        if paged:need(eq(get(FRESH),page_of(i)),f'roadsFar{i}')
        open_(i,f'roadsFar{i}')
        plan=[*request,*call(57)]
        need([*plan,*valid],f'roadsFar{i}')
        need([*plan,*call(55),*ground,*call(6),*call(13,1)],f'roadsFar{i}')
        need([*get(UTILS),*plan,*call(54),*ground,*call(6),*call(6,2),*valid],f'roadsFar{i}')
        need([*get(SELECTED),op(3,i),op(60,8)],'roadsOpen')
        put(SELECTED,n(i))
        go('roadsFound')
        b.label(f'roadsFar{i}')
    if paged:
        need([*get(FRESH),*get(VIEWING),op(60,7)],'roadsKeys')
        put(FRESH,[op(3,3),*get(VIEWING),op(43)])
        go('roadsPass')
    else:go('roadsKeys')
    b.label('roadsFound')
    if paged:
        # On the other page: turn to it, the next frame starts it like any other.
        need([*get(FRESH),*get(VIEWING),op(60,8)],'roadsPicked')
        put(VIEWING,get(FRESH))
        go('captured')
    else:go('roadsPicked')
    for i in range(LIVE_ROADS):
        b.label(f'roadsTake{i}')
        def take(i):
            need([*get(SELECTED),op(3,i),op(60,8)],'roadsOpen')
            put(SELECTED,n(i))
            find(i,'roadsPicked')
        here(i,'roadsTaken',take,'roadsKeys')
        go('roadsLook')
    b.label('roadsLook')
    # The view from space has no such camera. There the road is only marked.
    camera=[*screen,*call(WIDGET),op(10,CAMERA)]
    need([*camera,*valid],'roadsPicked')
    need([*camera,*call(CAMERA_ON)],'roadsPicked')
    b.emit(*camera,op(4,1),*request,*call(31),*call(FOCUS,2),op(1))
    b.label('roadsPicked')
    put(ASKER,[op(2)])                                  # another road, count from the start
    put(NOTE,n(0))
    put(DIRTY,n(1))
    go('roadsKeys')
    b.label('roadsOpen')
    for i in range(LIMIT):
        need(eq(get(SELECTED),i),f'roadsOther{i}')
        open_(i,'roadsKeys')
        go('roadsEnter')
        b.label(f'roadsOther{i}')
    go('roadsKeys')
    b.label('roadsEnter')
    # The stock list comes and goes within this call. It lets this road in from the start.
    def say_dispatch(tag):
        b.emit(op(8),lit(f'RoadCraft AutoRoad {VERSION} | list: {tag}'),*get(SELECTED),op(3,1),op(39),string,op(41),
               op(7,1),op(3,1),op(16,493),op(1))
    say_dispatch('dispatch > road=')
    put(DISPATCH,request)
    b.emit(*screen,op(4,1),*request,*call(OPEN_ROAD,2),op(1))
    put(DISPATCH,[op(2)])
    need(eq([*screen,op(10,CONTROLLER),*call(ACTIVE)],TAB),'roadsEntered')
    say_dispatch('dispatch ignored road=')
    go('captured')
    b.label('roadsEntered')
    say_dispatch('dispatch < road=')
    go('captured')
    aid.press()
    b.label('roadsCut')
    if net:need(eq(get(FACE),HOST),'roadsKeys')
    # One window for all presses, it counts them.
    need([*asker,op(2),op(60,7)],'roadsAsk')
    put(ASKER,[op(70,cls(typ))])
    b.label('roadsAsk')
    b.emit(op(3,0),*asker,op(73,ERROR),op(1))
    b.emit(*asker,op(3,MANAGE),*call(73,1),op(1))
    put(NOTE,n(1))
    put(AGE,n(0))
    for code,text in T.CANCEL.items():
        need(eq([*asker,op(10,ERROR)],code),f'roadsSay{code}')
        tell(text)
        go('roadsKeys')
        b.label(f'roadsSay{code}')
    tell(T.CANNOT)
    go('roadsKeys')
    if paged:
        b.label('roadsFlip')
        put(VIEWING,[op(3,3),*get(VIEWING),op(43)])
        put(SELECTED,n(-1))
        go('captured')
    b.label('roadsPlan')
    put(VIEWING,n(0))
    go('captured')
    b.label('roadsBack')
    b.emit(*screen,op(4,0),*call(ROADS,1),op(1))
    go('captured')
    b.label('roadsUp')
    put(PRESS,n(0))
    b.label('roadsKeys')
    need([*get(pad),*call(7)],'roadsFree')
    need(eq(get(pad+DOWN),0),'roadsScan')
    put(pad+DOWN,n(1))
    go('roadsBack')
    b.label('roadsFree')
    put(pad+DOWN,n(0))
    b.label('roadsScan')
    # One number per frame.
    for i in range(LIVE_ROADS):
        need(eq(get(SCAN),i),f'roadsSkip{i}')
        put(FRESH,n(0))
        here(i,'roadsScans',lambda i:open_(i,f'roadsSeen{i%LIVE_ROADS}'),f'roadsSeen{i}')
        for k in range(len(T.ROAD_STATES)):
            need(eq([*request,*call(55)],k),f'roadsState{i}_{k}')
            put(FRESH,n(k+1))
            b.label(f'roadsState{i}_{k}')
        b.label(f'roadsSeen{i}')
        # Done or gone. Not left to the drawing: a road picked on the map may wait for its row.
        need(eq(get(FRESH),0),f'roadsStays{i}')
        def lose(i):
            need(eq(get(SELECTED),i),f'roadsStays{i%LIVE_ROADS}')
            put(SELECTED,n(-1))
            put(DIRTY,n(1))
        here(i,'roadsLost',lose,f'roadsStays{i}')
        b.label(f'roadsStays{i}')
        need([*get(LIVE+i),*get(FRESH),op(60,8)],'roadsScanned')
        put(LIVE+i,get(FRESH))
        put(DIRTY,n(1))
        go('roadsScanned')
        b.label(f'roadsSkip{i}')
    b.label('roadsScanned')
    put(SCAN,[*get(SCAN),op(3,1),op(39)])
    need([*get(SCAN),op(3,LIVE_ROADS),op(61,12)],'roadsRound')
    put(SCAN,n(0))
    b.label('roadsRound')
    aid.watch()
    aid.fades('roadsCalm')
    put(AGE,[*get(AGE),op(3,1),op(39)])
    need([*get(AGE),op(3,FORGET),op(61,12)],'roadsCalm')
    put(ASKER,[op(2)])
    put(NOTE,n(0))
    put(DIRTY,n(1))
    b.label('roadsCalm')
    need(eq(get(DIRTY),1),'captured')
    put(DIRTY,n(0))
    put(ROWS,n(0))
    calm()
    show(PICK,False)
    for i in range(LIVE_ROADS):
        parts=((RROW+i,ROAD_SHAPES[RROW][0],ROADS_AT),(RNAME+i,*ROAD_LABELS[RNAME]),(RSTATE+i,*ROAD_LABELS[RSTATE]))
        need([*get(LIVE+i),op(3,0),op(60,8)],f'roadsGone{i}')
        for part in parts:at(*part)
        for k,t in enumerate(T.ROAD_STATES):
            need(eq(get(LIVE+i),k+1),f'roadsWord{i}_{k}')
            label(RSTATE+i,t)
            b.label(f'roadsWord{i}_{k}')
        for k,_,_ in parts:show(k,True)
        here(i,'roadsMarks',lambda i:need(eq(get(SELECTED),i),f'roadsPlain{i%LIVE_ROADS}'),f'roadsPlain{i}')
        at(PICK,ROAD_SHAPES[PICK][0],ROADS_AT)
        show(PICK,True)
        b.label(f'roadsPlain{i}')
        put(ROWS,[*get(ROWS),op(3,1),op(39)])
        go(f'roadsLaid{i}')
        b.label(f'roadsGone{i}')
        for k,_,_ in parts:show(k,False)
        b.label(f'roadsLaid{i}')
    b.emit(*get(BODY),*get(ROWS),real,b.number(float(ROAD_STEP)),op(47),b.number(float(ROADS_AT-Y+12)),op(40),*call(170,1),op(1))
    for k in (GO,GO_BOX,CUT,CUT_BOX):
        picked=[*get(SELECTED),op(3,0),op(61,12)]
        if net and k in (CUT,CUT_BOX):
            show(k,False)
            need(eq(get(FACE),HOST),f'roadsMay{k}')
        b.emit(*get(k),*picked,*call(VISIBLE,1),op(1))
        if net and k in (CUT,CUT_BOX):b.label(f'roadsMay{k}')
    aid.buttons([*get(SELECTED),op(3,0),op(61,12)])
    def words(tag,pair):
        # The answer to a cancelling press stays until the next road is picked.
        need(eq(get(NOTE),0),'roadsKept'+tag)
        tell(pair[0])
        b.label('roadsKept'+tag)
        label(HELP,pair[1])
        go('captured')
    need([*get(SELECTED),op(3,0),op(61,9)],'roadsHas')
    for p in range(pages() if paged else 0):
        # By the number of the road, its row is not on this page.
        need([*aid.state,op(3,rescue.IDLE),op(60,8)],'roadsNear')
        need(eq(get(VIEWING),p+1),f'roadsAway{p}')
        need([*aid.road,op(3,LIVE_ROADS),op(61,9 if p else 12)],'roadsNear')
        words(f'Away{p}',T.AWAY[p])
        b.label(f'roadsAway{p}')
    b.label('roadsNear')
    need(eq(get(ROWS),0),'roadsSome')
    for p in range(pages()):
        if paged:need(eq(get(VIEWING),p+1),f'roadsNone{p}')
        words(f'None{p}',T.NO_ROADS_HERE[p] if paged else T.NO_ROADS)
        b.label(f'roadsNone{p}')
    b.label('roadsSome')
    words('Some',T.UNPICKED_HERE if paged else T.UNPICKED)
    b.label('roadsHas')
    aid.speak(T.PICKED,T.PICKED_PLAIN)

# For "import *".
__all__=[k for k in globals() if k[0]!='_' and k!='T']+[*T]
