"""Deep water on the route is refused, a puddle only costs. Physical trees and rocks beside it are only counted.

Water: WaterSampler.GetWaterDepthAt on a terrain point, the call stock uses for teleports.
Obstacles: HasPhysLwiAt with the arguments of the stock work zone check. Buildings are
not lightweight instances and stay undetected.
"""
from trial_c9 import op,call,field

SAMPLER,WET=108,109              # locals
WARN=93                         # window field: obstructed boxes on the accepted route
DEPTH=.9                        # metres. The lowest crew truck, the roller, floods at 1.1. Up to C35 this was .3
SHALLOW=.3                      # from here on the search counts a wet metre as WET_COST more
WET_COST=4.
WADE=218                        # local: depth at the last checked point
DEEP,DEEP_X,DEEP_Z=149,150,151  # window fields for the log: the last point that was too deep
CHUNK=12.                       # metres of road per box
LOW,HIGH=1.,3.                  # box bottom above ground, box height
BLOCKED,KEPT,SHARP=13,14,15     # ERROR values. WET is 2 after a corner nobody can drive

def imports(s,spatial=False):
    """Register both engine functions the way stock modules do: name, signature, id, flag."""
    from trial_c9 import fields,pack
    from trial_c13 import named
    def function(name,ident,flag,*types):
        slots=[named(s,t) for t in types]
        sig=field(1,11)+field(4,field(1,slots[0])+b''.join(field(2,i) for i in slots[1:]))
        known=[i for i,v in enumerate([v for t,v in s.data if t==5]) if v==sig]
        slot=known[0] if known else s.append(5,sig)
        text=s.append(6,name)
        i,=[i for i,(t,_) in enumerate(s.data) if t==4]
        table=list(fields(s.data[i][1]))
        table.insert(sum(k<=2 for k,_ in table),(2,pack([(1,text),(2,slot),(3,ident),(4,flag)])))
        s.data[i]=(4,pack(table))
    if spatial:
        function(b'ShootRayEx',626,1,'CdtInfo','Vector3d','Vector3d','float','CdtRefine')
    function(b'GetWaterSampler',1117,0,'WaterSampler')
    function(b'HasPhysLwiAt',418,1,'bool','Obb','float','bool')

class Water:
    def __init__(self,b,f,save,require,go,invoke,native):
        self.__dict__.update(b=b,f=f,save=save,require=require,go=go,invoke=invoke,native=native)
        self.n,self.reason,self.note=0,WET,False
    def setup(self):
        if self.note:self.b.emit(*self.f(0),op(6),op(73,DEEP),op(1))
        self.save(SAMPLER,self.native(1117))
        self.save(WET,[op(3,0)])
    def check(self,point,height,fail,cost=None):
        """point is a scratch vector on the centre line. Its height is set to the ground.

        cost: words to run at a point in shallow water, to keep dry ground the first choice."""
        self.spatial.query(point,fail)
        self.n+=1
        ok,wet=f'dry{self.n}',f'wet{self.n}'
        self.b.emit(*height,*point,op(73,5),op(1))
        self.require([op(6,-SAMPLER),op(2),op(60,8)],ok)
        wade=[op(6,-WADE)]
        self.save(WADE,self.invoke([op(6,-SAMPLER)],8,point))
        self.require(wade+self.f(SHALLOW)+[op(62,10)],ok)
        self.require(wade+self.f(DEPTH)+[op(62,10)],wet)
        if self.note:
            for slot,x in ((DEEP,wade),(DEEP_X,point+[op(10,4)]),(DEEP_Z,point+[op(10,6)])):
                self.b.emit(*x,op(6),op(73,slot),op(1))
        self.save(WET,[op(3,1)])
        self.go(fail)
        self.b.label(wet)
        if cost:cost()
        self.b.label(ok)

def scan(s,b,f,save,put,require,go,invoke,native,dist,offset,perp,height,pts,count):
    """Count boxes along the accepted route that hold a physical tree or rock."""
    from trial_c13 import named
    from room_c37 import WIDE
    v=lambda i:[op(6,-i)]
    n=lambda i:[op(3,i)]
    idx=lambda t:(b.constant(field(1,5)+field(6,t))>>8)-0x800000
    box,real=op(70,idx(named(s,'Obb'))),op(66,idx(44))
    inc=lambda x:x+n(1)+[op(39)]
    lt=lambda x,y:x+y+[op(61,9)]
    div=lambda x,y:x+y+[op(50)]
    do=lambda x:b.emit(*x,op(1))
    up=native(72,f(0),f(1),f(0))
    # 110 leg, 111 start, 112 end, 113 length, 114 pieces, 115 piece, 116 box, 117 centre, 118 side
    put(WARN,n(0))
    save(110,n(1))
    b.label('hLeg')
    save(111,invoke(pts,4,v(110)+n(1)+[op(43)]))
    save(112,invoke(pts,4,v(110)))
    save(113,dist(v(111),v(112)))
    save(114,n(1))
    b.label('hCount')
    require(div(v(113),v(114)+[real])+f(CHUNK)+[op(62,10)],'hCounted')
    save(114,inc(v(114)))
    go('hCount')
    b.label('hCounted')
    save(112,invoke(v(112),15,v(111)))
    save(118,invoke(perp(v(112)),16,div(f(-1),v(113))))   # right, up, forward: a proper rotation
    save(115,n(0))
    b.label('hPiece')
    save(117,offset(v(111),v(112),div(v(115)+[real],v(114)+[real])))
    save(117,offset(v(117),v(118),div(f(WIDE),f(-2))))
    save(116,[box])
    do(invoke(v(116),15,v(118)))
    do(invoke(v(116),16,up))
    do(invoke(v(116),17,native(72,div(v(112)+[op(10,4)],v(113)),f(0),div(v(112)+[op(10,6)],v(113)))))
    do(invoke(v(116),31,native(72,f(WIDE),f(HIGH),div(v(113),v(114)+[real]))))
    b.emit(*height(v(117)),*f(LOW),op(40),*v(117),op(73,5),op(1))
    do(invoke(v(116),30,v(117)))
    require(native(418,v(116),f(.5),[op(4,1)]),'hClear')
    put(WARN,inc([op(6),op(10,WARN)]))
    b.label('hClear')
    save(115,inc(v(115)))
    require(lt(v(115),v(114)),'hNext')
    go('hPiece')
    b.label('hNext')
    save(110,inc(v(110)))
    require(lt(v(110),count),'hDone')
    go('hLeg')
    b.label('hDone')
