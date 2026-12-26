"""What planning mode looks like: rings around the clicked points, words on entering and leaving.

The rings are one more RoadPlanView. Its Init takes any number of separate lines and draws each
of them, so all marks share a view. They are only made again when a point or the zoom changed.
"""
import math
from trial_c9 import op

RESUME,MARKS,MARKED=132,133,134         # window fields: planning was on when the map hid the roads,
SIZE=300.                               # the view, what it shows. Camera distance for marks as drawn here
WIDTH=2.
COUNT,INDEX,POINT,SCALE,SUM,LANES,RING,LAST,HOLD,NEW=range(184,194)     # locals
Z_SIDE,Z_S1,Z_S2,Z_E,Z_K,Z_TMP=range(194,200)                           # work-zone wireframe locals

def outline(radius,corners,turn=0.):
    """Closed line around a point. Straight sides are cut so that they follow the ground."""
    p=[(radius*math.cos(turn+2*math.pi*k/corners),radius*math.sin(turn+2*math.pi*k/corners)) for k in range(corners+1)]
    if corners>4:return p
    return [p[0]]+[tuple(a[i]+(b[i]-a[i])*t for i in (0,1)) for a,b in zip(p,p[1:]) for t in (.34,.67,1.)]
START,WAY,END=outline(10.,14),outline(6.5,10),outline(13.,4,math.pi/4)   # big ring, small ring, square

def glow_fields():
    from glow_c35 import fields
    return fields()

def fields():return [(RESUME,b'autoResume',43),(MARKS,b'autoMarks','view'),(MARKED,b'autoMarked',44),*glow_fields()]

class Marks:
    def __init__(self,live):self.live=live
    def kill(self,name):
        ui=self.live
        ui.require(ui.get(MARKS)+[op(2),op(60,8)],name)
        ui.b.emit(*ui.invoke(ui.get(MARKS),9),op(1))
        ui.put(MARKS,[op(2)])
        ui.b.label(name)
    def body(self):
        """On map ticks, before the ribbon. Leaves every local below 184 but 5, 100, 101, 103 and 104 alone."""
        from mouse_c25 import MODE,DRAGGING,HEAD_NODE,TAIL_NODE,HELD,DRAG
        from preview_c14 import AIM
        ui=self.live;m=ui.mouse
        b,v,n,f,save,put,get,require,go,invoke=ui.b,ui.v,ui.n,ui.f,ui.save,ui.put,ui.get,ui.require,ui.go,ui.invoke
        real=[ui.real]
        mul=lambda x,y:x+y+[op(47)]
        plus=lambda x,y:x+y+[op(40)]
        minus=lambda x,y:x+y+[op(44)]
        eq,lt,le,inc=m.eq,m.lt,m.le,m.inc
        valid=lambda x:x+[op(2),op(60,8)]
        push=lambda a,x:b.emit(*invoke(a,6,x),op(1))
        # With fewer than two points the moving rings of glow_c35 are the marks.
        glow=m.glow
        glow.clock()
        require(eq(get(MODE),n(1)),'markNone')
        require(valid(get(glow.GLOW)),'markOwn')
        require(lt(ui.count,n(2)),'markOwn')
        go('markGone')
        b.label('markOwn')
        require(lt(n(0),ui.count),'markNone')
        save(5,ui.native(953))
        require(valid(v(5)),'markDone')
        m.nodes()                               # local 103
        # The point in the hand is where the cursor was last seen.
        save(HOLD,n(-1))
        require(eq(get(HELD),n(DRAGGING)),'markHeld')
        require(valid(get(AIM)),'markHeld')
        save(HOLD,get(DRAG))
        require(eq(v(HOLD),n(HEAD_NODE)),'markNotHead')
        save(HOLD,n(0))
        go('markHeld')
        b.label('markNotHead')
        require(eq(v(HOLD),n(TAIL_NODE)),'markNotTail')
        save(HOLD,inc(invoke(v(103),13),-1))
        go('markHeld')
        b.label('markNotTail')
        require(eq(v(HOLD),n(0)),'markHeld')
        save(HOLD,n(-2))                        # a new point pulled out of the road
        b.label('markHeld')
        # Marks grow with the camera distance, in steps so that zooming does not redraw them all the time.
        cam=v(2)+[op(10,22)]
        save(101,invoke(invoke(cam+[op(10,8)],25),30,invoke(cam,48)))
        save(SCALE,mul(ui.ux.whole(mul(m.far(v(101),invoke(v(103),4,n(0))),f(3/SIZE)))+real,f(1/3)))
        for limit,big in ((1.,False),(3.,True)):
            require(le(v(SCALE),f(limit)) if not big else le(f(limit),v(SCALE)),f'markSize{int(big)}')
            save(SCALE,f(limit))
            b.label(f'markSize{int(big)}')
        def points(tag,each):
            save(COUNT,invoke(v(103),13))
            save(INDEX,n(0))
            b.label(tag)
            require(lt(v(INDEX),v(COUNT)),tag+'End')
            save(POINT,invoke(v(103),4,v(INDEX)))
            require(eq(v(INDEX),v(HOLD)),tag+'Own')
            save(POINT,get(AIM))
            b.label(tag+'Own')
            each()
            save(INDEX,inc(v(INDEX)))
            go(tag)
            b.label(tag+'End')
        # A number that changes with every point, their order and the zoom.
        save(SUM,mul(v(SCALE),f(37.)))
        def weigh():
            save(SUM,plus(v(SUM),plus(mul(v(POINT)+[op(10,4)],plus(f(1.),mul(v(INDEX)+real,f(.37)))),
                                     mul(v(POINT)+[op(10,6)],plus(f(1.7),mul(v(INDEX)+real,f(.61)))))))
        points('markSum',weigh)
        require(eq(v(HOLD),n(-2)),'markWeighed')
        save(POINT,get(AIM))
        weigh()
        b.label('markWeighed')
        save(SUM,plus(v(SUM),v(COUNT)+real))
        from catalog_c20 import CURRENT
        import settings_c32 as settings
        atlas=settings.active(CURRENT.get())
        require(lt(n(1),ui.count),'markSumZ')
        save(SUM,plus(v(SUM),plus(mul(invoke(ui.pts,4,n(1))+[op(10,4)],f(1.13)),
                                 mul(invoke(ui.pts,4,inc(ui.count,-2))+[op(10,6)],f(1.29)))))
        if not atlas:
            from ux_c24 import PRE
            save(SUM,plus(v(SUM),mul(get(PRE)+real,f(7.))))
        b.label('markSumZ')
        require(valid(get(MARKS)),'markMake')
        require(minus(v(SUM),get(MARKED))+f(.2)+[op(62,9)],'markMake')
        require(f(-.2)+minus(v(SUM),get(MARKED))+[op(62,9)],'markMake')
        go('markTaken')
        b.label('markMake')
        put(MARKED,v(SUM))
        save(LANES,[ui.lanes])
        def ring(shape):
            save(RING,[ui.vectors])
            for x,z in shape:push(v(RING),ui.native(72,f(round(x,3)),f(0),f(round(z,3))))
            go('markRingFix')
        def draw():
            require(eq(v(INDEX),n(0)),'markNotStart')
            ring(START)
            b.label('markNotStart')
            require(eq(inc(v(INDEX)),v(COUNT)),'markWay')
            ring(END)
            b.label('markWay')
            ring(WAY)
            b.label('markRingFix')
            save(Z_K,n(0))
            b.label('markRingPt')
            require(lt(v(Z_K),invoke(v(RING),13)),'markRingEnd')
            save(LAST,invoke(v(RING),4,v(Z_K)))
            b.emit(*plus(v(POINT)+[op(10,4)],mul(v(SCALE),v(LAST)+[op(10,4)])),*v(LAST),op(73,4),op(1))
            b.emit(*plus(v(POINT)+[op(10,6)],mul(v(SCALE),v(LAST)+[op(10,6)])),*v(LAST),op(73,6),op(1))
            b.emit(*ui.height(v(LAST)),*v(LAST),op(73,5),op(1))
            save(Z_K,inc(v(Z_K)))
            go('markRingPt')
            b.label('markRingEnd')
            push(v(LANES),v(RING))
            require(eq(v(INDEX),v(COUNT)),'markDrawn')
            go('markShow')
            b.label('markDrawn')
        points('markDraw',draw)
        require(eq(v(HOLD),n(-2)),'markShow')
        save(POINT,get(AIM))
        go('markWay')
        b.label('markShow')
        # Work-zone preview wireframes (8m x 18m, 16m behind each end, terrain-hugging).
        require(lt(n(1),ui.count),'markView')
        if not atlas:
            from ux_c24 import PRE,ZONE_BASE
            require(lt(n(ZONE_BASE),get(PRE)),'markView')
        save(Z_SIDE,n(0))
        b.label('markZSide')
        require(eq(v(Z_SIDE),n(0)),'markZEnd')
        save(POINT,invoke(ui.pts,4,n(0)))
        require(eq(v(HOLD),n(0)),'markZStartAdj')
        save(POINT,get(AIM))
        b.label('markZStartAdj')
        save(Z_TMP,invoke(ui.pts,4,n(1)))
        go('markZVec')
        b.label('markZEnd')
        save(POINT,invoke(ui.pts,11))
        require(eq(v(HOLD),inc(v(COUNT),-1)),'markZEndAdj')
        save(POINT,get(AIM))
        b.label('markZEndAdj')
        save(Z_TMP,invoke(ui.pts,4,inc(ui.count,-2)))
        b.label('markZVec')
        save(Z_S1,invoke(v(POINT),15,v(Z_TMP)))
        b.emit(*f(0),*v(Z_S1),op(73,5),op(1))
        require(le(f(.1),invoke(v(Z_S1),29)),'markZNext')
        save(Z_S1,invoke(v(Z_S1),19))
        save(Z_S2,ui.native(72,mul(v(Z_S1)+[op(10,6)],f(-1.)),f(0),v(Z_S1)+[op(10,4)]))
        save(LAST,ui.offset(v(POINT),v(Z_S1),f(16.)))
        save(Z_S1,invoke(v(Z_S1),16,f(9.)))
        save(Z_S2,invoke(v(Z_S2),16,f(4.)))
        save(LAST,invoke(invoke(v(LAST),15,v(Z_S1)),15,v(Z_S2)))
        save(RING,[ui.vectors])
        save(Z_E,n(0))
        b.label('markZEdge')
        save(Z_K,n(0))
        b.label('markZStep')
        save(LAST,invoke(v(LAST),14,v(Z_S1)))
        b.emit(*ui.height(v(LAST)),*v(LAST),op(73,5),op(1))
        push(v(RING),v(LAST))
        save(Z_K,inc(v(Z_K)))
        require(lt(v(Z_K),n(2)),'markZTurn')
        go('markZStep')
        b.label('markZTurn')
        save(Z_TMP,invoke(v(Z_S1),16,f(-1.)))
        save(Z_S1,v(Z_S2))
        save(Z_S2,v(Z_TMP))
        save(Z_E,inc(v(Z_E)))
        require(lt(v(Z_E),n(4)),'markZClose')
        go('markZEdge')
        b.label('markZClose')
        push(v(RING),invoke(v(RING),4,n(0)))
        push(v(LANES),v(RING))
        b.label('markZNext')
        save(Z_SIDE,inc(v(Z_SIDE)))
        require(lt(v(Z_SIDE),n(2)),'markView')
        go('markZSide')
        b.label('markView')
        save(NEW,[ui.view])
        b.emit(*invoke(v(NEW),8,v(LANES),mul(v(SCALE),f(WIDTH))),op(1))
        b.emit(*invoke(v(NEW),10),op(1))
        self.kill('markSwap')
        put(MARKS,v(NEW))
        b.label('markTaken')
        glow.kill('markGlow')
        go('markDone')
        b.label('markNone')
        glow.kill('markGone')
        self.kill('markDone')

def say(ui,words):
    """The game's own message box."""
    from trial_c9 import constants,field,call
    b=ui.b
    root=b.constant(constants(ui.s,'GetPlansManager')[0])
    session=b.constant(constants(ui.s,'InEagleMode')[1])
    lit=lambda x:b.constant(field(1,4)+field(5,ui.s.append(6,x.encode())))
    tag=f'say{len(b.words)}'
    ui.save(NEW,[op(9,(root>>8)-0x800000),session,*call(7,1),*call(222)])
    ui.require(ui.v(NEW)+[op(2),op(60,8)],tag)
    b.emit(*ui.v(NEW),lit(''),op(3,1),op(3,0),op(4,1),op(4,0),lit(words),*call(12,6),op(1))
    b.label(tag)
