"""Settings the player changes in the game, and what one build needs to know about every map.

M in the road list opens a one line menu in the list header. M goes on to the next entry, N
switches it. The values live in the road manager and in the campaign save of each map.
"""
from i18n_c54 import is_en, tr
from trial_c9 import op,call

NEXT,TOGGLE=9,10                # GetRoadPlan arguments
CREW,CARRY,SAND,ROADS=range(108,112)    # manager fields: 0 as installed, 1 off, 2 on
BASE=112                        # manager field: stock roads of this map plus one, 0 unknown
MENU=126                        # window fields: open entry, then what the header shows, 1 on
SHOWN=127
ITEMS=((CREW,'crew','自动车队'),(CARRY,'carry','传送车辆'),(SAND,'sand','自动补沙'),(ROADS,'roads','沿土路'))
SAVED='AutoRoadSet_'
OFF,ON_=1,2
KEY,SYMBOL=50,'M'               # no stock binding uses it

def active(catalog):return catalog is not None and catalog.defaults is not None

def options():
    # New save key prevents either legacy switch from silently enabling both.
    return ((CREW,'crew',tr(ITEMS[0][2],'Auto crew')),
            (CARRY,'difficulty',tr('难度','Difficulty')),
            (ROADS,'roads',tr(ITEMS[3][2],'Follow dirt roads')))

def on(catalog,manager,slot):
    """Both aids follow one difficulty value. Keep the old fields for ABI stability."""
    if slot==SAND:slot=CARRY
    k=[i for i,_,_ in ITEMS].index(slot)
    return [*manager,op(10,slot),op(3,OFF),op(60,8)] if catalog.defaults[k] else [*manager,op(10,slot),op(3,ON_),op(60,7)]

def window_fields():
    from marks_c33 import fields
    return [(MENU,b'autoMenu',43),*((SHOWN+k,b'autoShown%d'%k,43) for k in range(len(ITEMS))),(131,b'autoZones',58),*fields()]

def manager_fields(integer):
    return [*((slot,b'autoSet_'+name.encode(),integer) for slot,name,_ in ITEMS),(BASE,b'autoRoadBase',integer)]

def base(catalog,where,extra=0):
    """Number of stock roads on the current map, plus extra."""
    if not active(catalog):return [op(3,catalog.base+extra)]
    return [*where,op(3,extra),op(39)] if extra else list(where)

def recognise(catalog,constant,emit,jump,label,level,found,unknown,tag):
    """Find the current map by name. found(k, map) stores what depends on it."""
    for k,m in enumerate(catalog.maps):
        emit(*level,constant(m.level.encode()),op(60,7))
        jump(f'{tag}{k}')
        found(k,m)
        jump(f'{tag}Known',False)
        label(f'{tag}{k}')
    jump(unknown,False)
    label(f'{tag}Known')

def menu(ux,catalog,manager):
    """In GetRoadPlan, once the map and its manager are known."""
    from relay_c16 import ON as RUNS,GATHER,arm
    b,n,get,put,require,go=ux.b,ux.n,ux.get,ux.put,ux.require,ux.go
    eq,DIRTY=ux.eq,104
    require([op(6,1)]+n(NEXT)+[op(61,12)],'setPassed')
    require(eq([op(6,1)],n(NEXT)),'setToggle')
    put(MENU,get(MENU)+n(1)+[op(39)])
    require(ux.lt(n(len(options())),get(MENU)),'setShow')
    put(MENU,n(0))
    go('setShow')
    b.label('setToggle')
    require(eq([op(6,1)],n(TOGGLE)),'return')
    for k,(slot,_,_) in enumerate(options()):
        require(eq(get(MENU),n(k+1)),f'setItem{k}')
        def store(x):b.emit(op(3,x),*manager,op(73,slot),op(1))
        require(on(catalog,manager,slot),f'setOn{k}')
        store(OFF)
        if slot in (CARRY,CREW):
            # Release outstanding teleport controllers before another vehicle
            # can be moved. Already issued native moves cannot be undone.
            from relay_c16 import CARRIERS
            require(ux.lt(n(0),manager+[op(10,GATHER)]),f'setReleased{k}')
            for i in range(4):
                carrier=manager+[op(10,CARRIERS+i)]
                require(carrier+[op(2),op(60,8)],f'setFree{k}_{i}')
                b.emit(*carrier,*call(21),op(1),op(2),*manager,op(73,CARRIERS+i),op(1))
                b.label(f'setFree{k}_{i}')
            b.emit(op(3,0),*manager,op(73,GATHER),op(1))
            b.label(f'setReleased{k}')
        if slot==CREW:
            # As pausing does: trucks on the road finish what they are doing.
            require(eq(manager+[op(10,RUNS)],n(1)),'setShow')
            b.emit(op(3,-1),*manager,op(73,RUNS),op(1))
        go('setShow')
        b.label(f'setOn{k}')
        store(ON_)
        go('wakeCrew' if slot in (CREW,CARRY) else 'setShow')
        b.label(f'setItem{k}')
    go('return')
    b.label('wakeCrew')
    from relay_c16 import first_open
    require(on(catalog,manager,CREW),'setShow')
    require(ux.lt(ux.first(),ux.invoke(manager+[op(10,28)],13)),'setShow')
    first_open(b,catalog,manager,ux.first(),range(43,49),'setShow','setShow')
    require(manager+[op(10,RUNS)]+n(1)+[op(60,8)],'alreadyRunning')
    b.emit(*arm(manager))
    b.label('alreadyRunning')
    require(on(catalog,manager,CARRY),'setShow')
    b.emit(op(3,1),*manager,op(73,GATHER),op(1))
    b.label('setShow')
    for k,(slot,_,_) in enumerate(options()):
        put(SHOWN+k,n(0))
        require(on(catalog,manager,slot),f'setSeen{k}')
        put(SHOWN+k,n(1))
        b.label(f'setSeen{k}')
    put(DIRTY,n(1))
    go('return')
    b.label('setPassed')

def words(slot):
    """What the player reads for off and on."""
    return (tr('普通','Normal'),tr('简单','Easy')) if slot==CARRY else (tr('关','Off'),tr('开','On'))

def caption(when,say_parts,get,is_):
    """In the header. The open entry stands in brackets."""
    def body():
        for k in range(len(options())):
            def line(k=k):
                if is_en():
                    # The English filter header fits one selected setting.
                    slot=options()[k][0]
                    name={CREW:'Auto crew',CARRY:'Mode',ROADS:'Dirt roads'}[slot]
                    say_parts([name,(SHOWN+k,*words(slot)),
                               ' · N toggle, M '+('next' if k<len(options())-1 else 'exit')])
                    return
                parts=['设置 · ']
                for j,(slot,_,name) in enumerate(options()):
                    parts+=['【' if j==k else ' ',name,(SHOWN+j,*words(slot)),'】' if j==k else ' ']
                parts.append(f' · N 切换 · {SYMBOL} '+('下一项' if k<len(options())-1 else '关闭'))
                say_parts(parts)
            when(is_(MENU,k+1),line)
    when([*get(MENU),op(3,0),op(61,10)],body)
