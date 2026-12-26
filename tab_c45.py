"""C45: road planning is a tab of the map screen, to the right of construction.

The stock tab bar makes one tab per header, so a fifth header is a fifth stock tab: same look,
same keys, same column animation. The map state has no work of its own for tab 4, it only ends
the previous tab. The page itself belongs to the road manager, see map_panel_c42.
"""
from i18n_c54 import tr
from trial_c9 import Script,Code,op,call,field,constants,check,digest
from trial_c13 import named

SCREEN='ui_eagle_mode_screen_controller'
PINS={SCREEN:'6a1c1b85b19a9928dcb28acd21214b34342feafdef1b5c81973d533f35ccad8a'}
TAB,STOCK=4,4                   # index of the new tab, number of stock tabs
CONTROLLER,GETVIEW=67,27        # UiEagleModeScreenController.tabController, UiTabController.GetView
HEADERS,ACTIVE,REQUEST=45,49,51 # UiTabController: tabHeaders, GetActiveTabIndex, RequestChangeTab
UPDATE=321                      # UiTabpanelView.UpdateTabs
STATE=142                       # GameContextFsmStateEagleMode.GetActiveEagleModeState
ROADS=147                       # UiEagleModeScreenController.SwitchToRoadPlanning: the infrastructure tab

def title():
    """The header. The page finds its own tab by these words, so both ask here, at build time."""
    return tr('道路规划','Road Planning')

def swap(s,fn,at,old,new):
    """Replace instructions one for one, so that no jump moves."""
    c=s.original[fn].copy()
    check(c[at:at+len(old)]==old and len(old)==len(new),'tab layout '+fn)
    c[at:at+len(old)]=new
    s.replace(fn,c)

def screen(raw,catalog):
    check(digest(raw)==PINS[SCREEN],'map screen build')
    s=Script(raw)
    # Tab 4 opens like construction: other lists hidden, map layers shown. Stock asserts on it.
    swap(s,'RequestModeChange',251,[op(6,1),op(3,3),op(60,7)],[op(6,1),op(3,3),op(61,12)])
    # The enum has no name for 4. Pass the plain index instead of converting it.
    swap(s,'ChangeTab',20,[op(6),op(10,98),op(66)],[op(6,1),op(3,0),op(39)])
    swap(s,'GetCurrentTab',5,[op(66),op(21,1)],[op(21,1),op(21,1)])
    root,session=constants(s,'RequestModeChange')[:2]
    fn='Show'
    old=s.original[fn]
    check(old[:2]==[op(0,1),op(6)],'map screen prologue')
    b=Code(s,len(constants(s,fn)))
    b.emit(op(0,2),op(32,len(old)),*old[2:])
    text=lambda t:b.constant(field(1,4)+field(5,s.append(6,t.encode())))
    def need(*x):
        b.emit(*x)
        b.jump('shown')
    tabs=[op(6),op(10,CONTROLLER)]
    headers=[*tabs,op(10,HEADERS)]
    here=[op(6,-2)]
    # Once per level: the screen is made before the level is known, so not in InitContent.
    # Members of a co-op game get the tab as well. What they may do there is up to the page.
    need(*headers,*call(13),op(3,STOCK),op(60,7))
    b.emit(op(9,(b.constant(root)>>8)-0x800000),b.constant(session),*call(7,1),op(72,-2),op(1))
    need(*here,op(2),op(60,8))
    for k,m in enumerate(catalog.maps):
        b.emit(*here,*call(204),text(m.level),op(60,7))
        b.jump(f'level{k}')
        b.jump('add',False)
        b.label(f'level{k}')
    b.jump('shown',False)
    b.label('add')
    info=b.constant(field(1,5)+field(6,named(s,'UiTabPanelInfo')))
    made=[op(70,(info>>8)-0x800000),text(title()),op(7,1),op(3,1),info,op(71)]
    b.emit(*headers,*made,*call(7,1),op(1))
    b.emit(*tabs,*call(GETVIEW),*headers,*call(UPDATE,1),op(1))
    b.label('shown')
    b.emit(old[1],op(32,2))
    b.finish(fn)
    return s.encode()
