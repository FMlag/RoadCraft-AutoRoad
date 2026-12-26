"""One straight or two connected sections with optional automatic handoff."""
from i18n_c54 import tr
from trial_c9 import (Script,op,call,check,CONTAINER,WINDOW,UI,PINS,EXPECTED,digest,
                      drawing,interface,library,reward_view,LIB,BOX,init_arrays)

def sections(raw):
    s=Script(init_arrays(raw))
    old=s.original['DbgInit']
    check(old[55:58]==[op(70,8),op(72,-9),op(1)] and old[103]==op(6,-13)
          and old[379]==op(32,64) and old[216:220]==[op(6,-8),*call(11)],'container loop')
    # Match the retail section builder. Each terrain array begins with its own start.
    # Endpoints shared by lanes are counted once. Preserve all stock jump targets.
    code=old.copy()
    code[103]=op(32,len(code))
    code+=old[55:58]+[op(6,-9),op(8),op(6,-12),op(7,1),op(3,1),op(16,1002),*call(6,1),op(1),
                      old[103],op(32,104)]
    code[216]=op(32,len(code))
    code += [op(6,-11),op(3,2),op(39),op(6,1),*call(13),op(60,7),op(28,228),old[216],op(32,217)]
    s.replace('DbgInit',code)
    return s.encode()

def modules(src):
    for k,h in {**PINS,**EXPECTED}.items():
        check(digest(src[k])==h,'unexpected game module: '+k)
    return {WINDOW:drawing(src[WINDOW],src[WINDOW+'_debug'],bend=True),UI:hints(src[UI]),
            CONTAINER:sections(src[CONTAINER+'_debug']),LIB:library(src[LIB]),BOX:reward_view(src[BOX])}

def assemble(src,relay):
    from relay_c10 import CTRL,MANAGER,manager,controller
    result=modules(src)
    if relay:
        result.update({MANAGER:manager(src[MANAGER]),CTRL:controller(src[CTRL])})
    return result

def hints(raw):
    """Use the native filter header while a draft exists. Leave stock labels intact otherwise."""
    from trial_c9 import Code,DRAFT,constants,field
    s=Script(interface(raw))
    fn='GetViewData'
    old=s.original[fn]
    check(old[48:51]==[op(6),op(10,65),op(28,53)] and old[55]==op(73,5),'widget header')
    b=Code(s,len(constants(s,fn)))
    b.emit(*old)
    b.words[48]=op(32,len(old))
    def caption(msg):
        b.emit(b.constant(field(1,4)+field(5,s.append(6,msg.encode('utf8')))),op(32,54))
    draft=[op(6),op(10,DRAFT)]
    count=[*draft,op(10,52),*call(13)]
    b.emit(*draft,op(2),op(60,8))
    b.jump('native')
    b.emit(*count,op(3,0),op(60,7))
    b.jump('picking')
    b.emit(*draft,op(10,53))
    b.jump('native')
    caption(tr('已提交 · 重开道路列表','Submitted. Reopen the road list'))
    b.label('picking')
    b.emit(op(6),op(10,65))
    b.jump('confirm')
    b.emit(*count,op(3,1),op(60,7))
    b.jump('next')
    caption(tr('起点已定 · 选下一点','Start set. Pick the next point'))
    b.label('next')
    b.emit(*count,op(3,2),op(60,7))
    b.jump('last')
    caption(tr('原地双按提交 · 可续一段','Press twice to submit or extend'))
    b.label('last')
    caption(tr('原地双按提交','Press twice here to submit'))
    b.label('confirm')
    b.emit(*draft,op(10,53))
    b.jump('confirm_point')
    caption(tr('再按一次提交道路','Press again to submit road'))
    b.label('confirm_point')
    caption(tr('再按一次确认选点','Press again to confirm point'))
    b.label('native')
    b.emit(old[48],op(32,49))
    b.finish(fn)
    return s.encode()
