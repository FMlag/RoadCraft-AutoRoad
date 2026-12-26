"""Planning has its own key, N. F runs the stock code, byte for byte.

C45: with the planning tab present N in the road list goes there, unless it points at a road of
ours. Without that tab, on test rigs, planning still runs in the list.

C27: C26 froze the game when the road list opened. Its key was the Backspace action of a spare
draft window, moved to N afterwards. Now the key is made the way the stock input screen makes
its own on every menu: a new hold action, one SetDeviceShortcuts, nothing removed or read back.
Opening the list writes a caption line per step, so a freeze names the step it happened in.
"""
from trial_c9 import Script,Code,DRAFT,op,call,constants,check,field,fields,pack,add_fields
from trial_c13 import named
from controls_c19 import VIEWER

KEY,SYMBOL=49,'N'               # no stock binding uses this key, debug tools included
SESSION,TABS,MANAGER_OF,ROADS=56,59,246,10
REFRESH=101                     # widget flag for a new replicated request
REFILTER=92                     # UpdateLastFilteredRequests, also redraws the header
ARGUMENT=2                      # the same for the menu key
PANEL=3                         # and the mouse button of the planning page
DOWN,LIST=1,2                   # manager fields after the action
FRESH=-1                        # DOWN: the list has just opened
VALID=[op(2),op(60,8)]

def words(text):
    """Texts written for F, on the new key."""
    return text.replace('F',SYMBOL)

def array(s,element):
    """array<element>, a copy of a stock record with another element type."""
    types=[v for t,v in s.data if t==5]
    base=next(dict(fields(x)) for x in types if dict(fields(x))[1]==12)
    head=list(fields(base[6]))
    check([k for k,_ in head]==[1,2,3] and head[2][1]<128,'array layout')
    made=field(1,12)+field(6,base[6][:-2]+field(3,element))
    return types.index(made) if made in types else s.append(5,made)

def tools(s):
    """Import InputActionGetTools with the record the stock input screen has for it."""
    result,action=array(s,named(s,'InputActionTool')),named(s,'InputActionBase')
    sig=s.append(5,field(1,11)+field(4,field(1,result)+field(2,action)))
    text=s.append(6,b'InputActionGetTools')
    i,=[i for i,(t,_) in enumerate(s.data) if t==4]
    table=list(fields(s.data[i][1]))
    table.insert(sum(k<=2 for k,_ in table),(2,pack([(1,text),(2,sig),(3,716),(4,1)])))
    s.data[i]=(4,pack(table))

def step(s,constant,name):
    from ux_c24 import VERSION
    text=f'RoadCraft AutoRoad {VERSION} | list: {name}'
    return [op(8),constant(field(1,4)+field(5,s.append(6,text.encode()))),op(7,1),op(3,1),op(16,493),op(1)]

def on_return(s,fn,block,extra,more=0):
    """Run block at every return of fn. Its jumps to None leave for that return."""
    c=s.original[fn].copy()
    if more:c[0]=op(0,(c[0]>>8)-0x800000+more)
    ends=[i for i,w in enumerate(c) if w==op(22,1)]
    check(ends,'no return')
    at=len(c)
    done=at+len(block)
    for i in ends:c[i]=op(32,at)
    s.replace(fn,c+[op(w[0],done if w[1] is None else at+w[1]) if isinstance(w,tuple) else w for w in block]+[op(22,1)],extra)

def before(s,fn,points):
    """Write a step in front of the given instructions."""
    c=s.original[fn].copy()
    extra=[]
    base=len(constants(s,fn))
    def constant(raw):
        extra.append(raw)
        return op(5,base+len(extra)-1)
    for i,name in points:
        at=len(c)
        saved,c[i]=c[i],op(32,at)
        c+=[*step(s,constant,name),saved,op(32,i+1)]
    s.replace(fn,c,extra)

def widget(raw,stock,pad,menu=0):
    """menu: manager field for the second key, 0 without one."""
    s=Script(raw)
    fn='SwitchRequestsFilterRequest'
    plain=Script(stock)
    check(not constants(plain,fn),'filter constants')
    s.replace(fn,plain.original[fn])
    tools(s)
    c=s.original['Show']
    def site(slot,kind=14):
        i,=[i for i,w in enumerate(c) if w==op(kind,slot)]
        check(c[i-3:i]==[op(6),op(7),op(3)],'step site')
        return i-3
    before(s,'Show',[(7,'open'),(site(REFILTER),'fill'),(site(43,18),'filled')])
    n=len(constants(s,'Show'))
    extra=[]
    def constant(raw):
        extra.append(raw)
        return op(5,n+len(extra)-1)
    cls=lambda t:op(70,(constant(field(1,5)+field(6,t))>>8)-0x800000)
    ints=array(s,named(s,'int'))
    action,inner,outer=cls(named(s,'InputActionHold')),cls(ints),cls(array(s,ints))
    device=lambda name:constant(field(1,4)+field(5,s.append(6,name)))
    keyboard=device(b'keyboard')
    manager=[op(6),op(10,SESSION),*call(MANAGER_OF)]
    first=s.original['Show'][0]
    check(first&255==0,'locals')
    last=(first>>8)-0x800000
    # New locals: the action, its tool, [KEY] and [[KEY]].
    a,tool,one,all_=([op(6,-last-k)] for k in range(1,5))
    keep=lambda k,x:[*x,op(72,-last-k),op(1)]
    def key(code,slot,name,where=keyboard):
        return [*step(s,constant,name+' new'),
          *keep(1,[action]),
          *step(s,constant,name+' tool'),
          *keep(2,[op(8),*a,op(7,1),op(3,1),op(16,716),op(3,0),*call(4,1)]),
          *keep(3,[inner]),*one,op(3,code),*call(6,1),op(1),
          *keep(4,[outer]),*all_,*one,*call(6,1),op(1),
          *step(s,constant,name+' bind'),
          *tool,*all_,where,*call(7,2),op(1),
          *step(s,constant,name+' on'),
          *a,op(4,1),*call(10,1),op(1),
          *a,*manager,op(73,slot),op(1)]
    make=key(KEY,pad,'key')
    if menu:
        from settings_c32 import KEY as SECOND
        make+=key(SECOND,menu,'menu key')
        make+=key(0,menu+PANEL,'panel mouse',device(b'mouse'))
    head=[*manager,*VALID,(28,None)]
    from catalog_c20 import CURRENT
    if menu and CURRENT.get().network:
        from settings_c32 import BASE
        head+=[op(6),*manager,op(73,pad+LIST),op(1),
               op(6),op(10,SESSION),*call(233),(28,None),
               *manager,op(10,BASE),op(3,0),op(61,10),(28,None)]
    head+=[*manager,op(10,pad),op(2),op(60,7)]
    block=[*head,(28,len(head)+1+len(make)),*make]
    block+=[
           op(6),*manager,op(73,pad+LIST),op(1),
           op(3,FRESH),*manager,op(73,pad+DOWN),op(1),
           *step(s,constant,'ready')]
    on_return(s,'Show',block,extra,4)
    if menu and CURRENT.get().network:
        add_fields(s,b'UiEagleModeInfrastructureWidgetController',DRAFT,[(REFRESH,b'autoRefreshRows',named(s,'int'))])
    # The list is gone, so is the key.
    on_return(s,'Hide',[*manager,*VALID,(28,None),op(2),*manager,op(73,pad+LIST),op(1)],[])
    return stock_roads(s.encode()) if menu else s.encode()

def prologue(s,fn,block,extra):
    """Run block before the first instruction of fn."""
    c=s.original[fn].copy()
    at=len(c)
    saved,c[1]=c[1],op(32,at)
    check(saved==op(6) and op(32,1) not in c,'prologue '+fn)
    s.replace(fn,c+[w if isinstance(w,int) else op(w[0],at+w[1]) for w in block]+[saved,op(32,2)],extra)

def stock_roads(raw):
    """The list shows the roads of the game, those made with the mod are on the planning page.

    Details only open for a road in the list. So the one that is asked for gets in, from the page,
    a click on the map or a marker alike, and leaves when the list comes back.
    """
    from catalog_c20 import CURRENT,opened,string
    s=Script(raw)
    catalog=CURRENT.get()
    pin=opened(catalog)
    add_fields(s,b'UiEagleModeInfrastructureWidgetController',pin-1,[(pin,b'autoOpenedRoad',named(s,'InfrastructureRequest'))])
    # OpenRequest on the screen first shows the list, then calls the widget.
    # Include the target in that first pass. Do this after the visible guard
    # so a redundant Show cannot mark a request as already filtered.
    from map_panel_c42 import DISPATCH
    manager=[op(6),op(10,SESSION),*call(MANAGER_OF)]
    c=s.original['Show'].copy()
    check(c[4:6]==[op(14,21),op(28,7)],'Show visibility guard')
    at=len(c)
    saved,c[7]=c[7],op(32,at)
    c.extend([op(2),op(6),op(73,pin),op(1)])
    exits=[]
    for receiver in ([op(6),op(10,SESSION)],manager):
        c.extend([*receiver,*VALID,op(28,0)])
        exits.append(len(c)-1)
    c.extend([*manager,op(10,DISPATCH),op(6),op(73,pin),op(1)])
    for i in exits:c[i]=op(28,len(c))
    s.replace('Show',c+[saved,op(32,8)])
    s=Script(s.encode())
    for fn in ('OpenRequest','HighlightRequest'):
        # Only a road of ours has to be let in, all others keep the stock path.
        n=len(constants(s,fn))
        ours=7*len(catalog.keys)+1
        block=[w for k in range(len(catalog.keys))
               for w in (op(6,1),*call(39),op(5,n+k),op(60,8),(28,ours))]
        check(len(block)==ours-1,'opened road')
        block+=[(32,ours+9),op(6,1),op(6),op(73,pin),op(1),op(6),*call(REFILTER),op(1)]
        if fn=='OpenRequest':
            # A matching pin alone may be left over from an earlier request.
            # Only skip the duplicate refresh inside the panel's call to 151.
            prefix=[]
            for expr in ([op(6),op(10,pin),op(6,1),op(60,7)],
                         [op(6),op(10,SESSION),*VALID],manager+VALID):
                prefix.extend([*expr,None])
            prefix.extend([*manager,op(10,DISPATCH),op(6,1),op(60,8)])
            offset=len(prefix)+1
            prefix.append((28,offset+len(block)))
            block=[w if w is not None else (28,offset) for w in prefix]+[
                w if isinstance(w,int) else (w[0],w[1]+offset) for w in block]
        prologue(s,fn,block,[string(s,k) for k in catalog.keys])
    return s.encode()

def manager(raw,slot,pad,menu=0):
    """Every frame: a fresh press of the key goes to the draft of the visible road list."""
    s=Script(raw)
    from trial_campaign import export_title
    imports=[dict(fields(x)) for t,x in fields(dict(s.data)[4]) if t==2]
    if not any(x[3]==493 for x in imports):export_title(s)
    typ=named(s,'DebugActivateBuildRoadWindow')
    hold=named(s,'InputActionHold')
    screen=named(s,'UiScreenController')
    integer=named(s,'int')
    add_fields(s,b'RoadPlansManager',pad-1,[(pad,b'autoRoadKey',hold),(pad+DOWN,b'autoRoadKeyDown',integer),
                                            (pad+LIST,b'autoRoadList',screen)])
    if menu:
        import settings_c32 as settings,panel_c34 as panel
        extra=settings.manager_fields(integer)
        check(pad+LIST+1==extra[0][0] and menu==extra[-1][0]+1,'settings fields')
        add_fields(s,b'RoadPlansManager',pad+LIST,[*extra,(menu,b'autoMenuKey',hold),(menu+DOWN,b'autoMenuKeyDown',integer),(menu+ARGUMENT,b'autoMenuArgument',integer),*panel.manager_fields(menu+PANEL,hold)])
    if menu:
        import map_panel_c42 as root
        types=root.layout(s,menu+PANEL,typ)
    fn='UpdateZonesState'
    c=s.original[fn].copy()
    check(c[0]&255==32 and c[-1]==op(32,1),'frame hook')
    old=c[0]
    at=(old>>8)-0x800000            # planning mode frame events come after the key
    b=Code(s,len(constants(s,fn)))
    b.emit(*c)
    b.words[0]=op(32,len(c))
    key,view,down=([op(6),op(10,pad+k)] for k in (0,LIST,DOWN))
    draft=[*view,op(10,DRAFT)]
    def need(x,fail='frame'):
        b.emit(*x)
        b.jump(fail)
    def put(x):b.emit(op(3,x),op(6),op(73,pad+DOWN),op(1))
    from catalog_c20 import CURRENT
    from mouse_c25 import MODE as PLANNING
    from preview_c14 import DROP
    if menu:root.emit(s,b,need,pad,menu,types,typ)
    if menu and CURRENT.get().network:
        # From here on it is about the road list, which only the host may manage. Members have
        # the keys as well once they opened the page, BASE stays 0 for them.
        need([op(6),op(10,settings.BASE),op(3,0),op(61,10)])
    need([*key,*VALID])
    need([*view,*VALID])
    need([*down,op(3,FRESH),op(60,7)],'poll')
    b.emit(*step(s,b.constant,'frame'))
    b.emit(*key,*call(7),op(1))
    if menu:b.emit(op(6),op(10,menu),*call(7),op(1),op(3,0),op(6),op(73,menu+DOWN),op(1),op(6),op(10,menu+PANEL),*call(7),op(1))
    b.emit(*step(s,b.constant,'running'))
    put(0)
    b.jump('frame',False)
    b.label('poll')
    if menu:
        # This stock function has no locals. The argument for the draft waits in a field.
        ask=[op(6),op(10,menu+ARGUMENT)]
        asked=[op(6),op(73,menu+ARGUMENT),op(1)]
        second,held=[op(6),op(10,menu)],[op(6),op(10,menu+DOWN)]
        need([*second,*VALID],'planning')
        need([*second,*call(7)],'menuUp')
        need([*held,op(3,0),op(60,7)],'planning')
        b.emit(op(3,1),op(6),op(73,menu+DOWN),op(1),*step(s,b.constant,'menu'),op(3,settings.NEXT),*asked)
        b.jump('open',False)
        b.label('menuUp')
        b.emit(op(3,0),op(6),op(73,menu+DOWN),op(1))
        b.label('planning')
    need([*key,*call(7)],'up')
    need([*down,op(3,0),op(60,7)])
    put(1)
    b.emit(*step(s,b.constant,'pressed'))
    if menu:b.emit(op(3,0),*asked)
    b.label('open')
    need([*view,op(10,TABS),*call(52),op(3,ROADS),op(60,7)])
    need([*draft,op(2),op(60,7)],'use')
    b.emit(*step(s,b.constant,'draft new'))
    made=(b.constant(field(1,5)+field(6,typ))>>8)-0x800000
    b.emit(op(70,made),*view,op(73,DRAFT),op(1))
    b.label('use')
    b.emit(*view,*draft,op(73,VIEWER),op(1))
    if menu:
        # With the menu open the planning key switches the entry shown.
        need([*ask,op(3,0),op(60,7)],'ask')
        need([*draft,op(10,settings.MENU),op(3,0),op(61,10)],'ask')
        b.emit(op(3,settings.TOGGLE),*asked)
        b.label('ask')
        b.emit(*draft,*ask,*call(73,1),op(1))
    else:b.emit(*draft,op(3,0),*call(73,1),op(1))
    if menu:
        # Pointing at a road of ours manages it, that draft never starts planning. Any other press
        # did start it, and planning belongs to the tab. Its route is kept and comes back there.
        need([*ask,op(3,0),op(60,7)],'listed')
        need([*draft,op(10,PLANNING),op(3,1),op(60,7)],'listed')
        root.present(need,'listed')
        b.emit(*draft,op(3,DROP),*call(73,1),op(1),op(2),*view,op(73,DRAFT),op(1))
        root.open_tab(b)
        b.jump('captured',False)
        b.label('listed')
    # The rows of a cancelled road go away here, as they did when F refreshed the list.
    b.emit(*view,*call(REFILTER),op(1))
    b.jump('frame',False)
    b.label('up')
    put(0)
    b.label('frame')
    b.emit(op(32,at))
    if menu:
        check(c[-1]==op(32,1) and c[at+4]&255==28 and c[at+4]>>8==len(c)-2+0x800000,'draft frame')
        b.label('captured')
        b.emit(op(32,len(c)-2))     # past the draft, on with the stock frame
    b.finish(fn)
    return s.encode()
