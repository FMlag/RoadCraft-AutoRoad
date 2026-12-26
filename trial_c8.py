"""C8 independent request for the isolated solo C6 route."""
from trial_ssl import Script,check,fields,field,digest,op,call,EXPECTED,PANEL,WINDOW,panel,window

UID=b'AutoRoad_Storm_Solo_001'
TITLE=b'AutoRoad 01'
BOX='ui_eagle_mode_infrastructure_box_default_controller'
LIB='infrastructure_requests_library'
UI='ui_eagle_mode_infrastructure_widget_controller'
PINS={BOX:'ba2ab6884fb2e49c3057d180971bd060ad833f110824f5163d94d60d75ada673',
      LIB:'78f33519c28abc5720f70a33c87c7375f8f1f781ecf84da9bd211149157e00f3',
      UI:'dfdd01afbc3e3f9b3e91b11c2f10b4f27f7d6d5e7995e4ba8a12135ebcc36eba'}

def constants(s,fn):
    data,=[list(fields(v)) for k,v in s.data if k==9 and
           s.names[dict(fields(dict(fields(v))[2]))[1]]==fn.encode()]
    return [v for k,v in data if k==4]

def literal(s):
    return field(1,4)+field(5,s.append(6,UID))

def marker(s,extra,base,message):
    from trial_campaign import export_title
    export_title(s)
    index=base+len(extra)
    extra.append(field(1,4)+field(5,s.append(6,b'RoadCraft C8 '+message)))
    return [op(8),op(5,index),op(7,1),op(3,1),op(16,493),op(1)]

def registration(c6):
    s=Script(c6)
    old=s.original['EndEdit']
    check(old[0]==op(0,11) and len(constants(s,'EndEdit'))==7 and old[-19:-17]==[op(14,88),op(1)],'C6 initializer')
    extra=[constants(s,'GetPlansManager')[0]]
    for cls in ('InfrastructureRequestSystem','InfrastructureRequestRoadPlan'):
        extra.append(field(1,5)+field(6,s.external(cls)))
    extra.append(literal(s))
    extra.append(field(1,4)+field(5,s.append(6,TITLE)))
    # EndEdit local 11 holds the newly constructed Iactor. Only the guarded
    # C6 factory calls this code. Avoid replacing a request already in the library.
    body=[op(9,7),op(5,8),*call(13,1),op(72,-12),op(1)]
    skips=[]
    def guard(test):
        body.extend(test)
        skips.append(len(body))
        body.append(None)
    guard([op(6,-12),op(2),op(60,8)])
    body.extend([op(6,-12),*call(10),op(72,-12),op(1)])
    guard([op(6,-12),op(2),op(60,8)])
    guard([op(6,-12),*call(15),op(2),op(5,10),*call(7,2),op(2),op(60,7)])
    guard([op(6,-11),op(5,6),*call(33,1),*call(76),op(2),op(60,8)])
    # SSL pushes arguments right-to-left. Add(uid, request) needs the object first.
    body.extend([op(70,9),op(72,-13),op(1),op(6,-11),op(6,-13),op(73,51),op(1),
                 op(5,11),op(6,-13),op(73,15),op(1),
                 op(6,-12),op(6,-13),op(5,10),*call(17,2),op(1)])
    for i in skips:body[i]=op(28,len(old)-17+len(body))
    s.replace('EndEdit',[op(0,13)]+old[1:-17]+body+old[-17:],extra)
    return s.encode()

def library(src):
    check(digest(src)==PINS[LIB],'library version')
    s=Script(src)
    add=s.original['Add']
    check(add[-1]==op(22,3) and not constants(s,'Add'),'Add shape')
    # Only for the new UID. Reuse Init's own delegates, without reinitializing
    # any stock requests. Library.Terminate already cleans these subscriptions.
    init=s.original['Init'][26:58]
    bound=[{op(6,-2):op(6,2),op(6,-3):op(6,1)}.get(w,w) for w in init]
    code=add[:-1]+[op(6,1),op(5,3),op(60,7),op(28,0)]+bound+[op(6,2),*call(42),op(1),add[-1]]
    extra=constants(s,'Init')[:3]+[literal(s)]
    code[-1:-1]=marker(s,extra,0,b'request ready')
    code[len(add)+2]=op(28,len(code)-1)
    s.replace('Add',code,extra)
    return s.encode()

def widget(src):
    check(digest(src)==PINS[UI],'widget version')
    s=Script(src)
    old=s.original['Show']
    init=s.original['InitContent']
    base=len(constants(s,'Show'))
    extra=constants(s,'InitContent')+[literal(s)]
    check(old[0]==op(0,1) and old[5]==op(28,7) and len(extra)==13,'widget shape')
    def part(a,b):
        result=[]
        for w in init[a:b]:
            k=w&255
            check(k not in (28,29,30,31,32),'unexpected branch')
            result.append(w+256*base if k in (5,9,70) else w)
        return result
    # The widget was initialized before GameSession.Ready. Look up the
    # late request by UID on Show and skip a box already bound by identity.
    body=part(17,27)+[op(6,-2),*call(15),op(2),op(5,base+12),*call(7,2),
                      op(72,-8),op(1),op(6,-8),op(2),op(60,8)]
    missing=len(body)
    body.extend([None,op(6),op(10,69),op(72,-5),op(1)])
    body+=part(79,88)
    loop=7+len(body)
    body.extend([op(6,-7),op(6,-6),op(61,9)])
    create=len(body)
    body.extend([None,op(6,-5),op(6,-7),*call(4,1),*call(32),op(6,-8),op(60,8)])
    found=len(body)
    body.append(None)
    body+=part(191,196)+[op(32,loop)]
    body[create]=op(28,7+len(body))
    body+=part(66,73)+part(99,131)+part(150,191)
    # Stock Show calls UpdateLastFilteredRequests, which displays available rows.
    body+=marker(s,extra,base,b'row created')
    body[missing]=body[found]=op(28,7+len(body))
    check(not any(w&255 in (28,29,30,31,32) for w in old[7:]),'unexpected Show jump')
    s.replace('Show',[op(0,10)]+old[1:7]+body+old[7:],extra)
    return s.encode()

def reward_view(src):
    # The details view reads rewardData.withPool even for an unrewarded road.
    # Supply an empty display model only. No campaign reward is created.
    check(digest(src)==PINS[BOX],'request view version')
    s=Script(src)
    fn='CreateDefaultRequestInfo'
    old=s.original[fn]
    check(old[14]==op(28,193) and old[15]==op(70,1) and old[191]==op(73,13)
          and len(constants(s,fn))==3,'reward view shape')
    code=old.copy()
    code[14]=op(28,len(old))
    code+=old[193:196]+[op(5,3),op(60,7),op(28,193),op(70,1),*old[190:193],op(32,193)]
    s.replace(fn,code,[field(1,4)+field(5,s.append(6,TITLE))])
    return s.encode()

def candidate(stock,c6,debug,points):
    check(digest(stock[PANEL])==EXPECTED[PANEL] and c6[PANEL]==panel(stock[PANEL]),'unexpected bridge')
    check(digest(stock[WINDOW])==EXPECTED[WINDOW] and digest(debug)==EXPECTED[WINDOW+'_debug'],'window version')
    check(points==[[-106,64.31434,-120],[-74,64.1146,-120]],'C6 route only')
    check(c6[WINDOW]==window(stock[WINDOW],debug,points),'wrong C6 window')
    return {PANEL:stock[PANEL],WINDOW:registration(c6[WINDOW]),LIB:library(c6[LIB]),
            UI:widget(c6[UI]),BOX:reward_view(c6[BOX])}
