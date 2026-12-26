"""Lead a route along the roads the map already has.

Between two clicked points the shortest way over the painted roads is looked up first. Points
on it, about SPACING metres apart, join the clicked ones as fixed points of the ordinary route
search, which still checks slope, water, buildings and bends and fills in the open ground. If
that does not work out, the search runs again without them, exactly as before.
"""
import math
from trial_c9 import op,field
from corridor_c12 import ANCHORS,LEG,MAX_SECTIONS,SAMPLES,STEP,_array

NODES,EXTRAS,STATE,BLOCKS,KEPT,MODE=50,51,52,53,160,161      # MODE: 0 off, 1 automatic, 2 with waypoints
PARTS,STOP=162,163              # samples per section, as a number and as the loop's end
BASED,MAP,CX,CZ=168,169,170,171  # which map this is: stock roads, number, middle of the terrain
WHOLE=3                        # automatic route fitted across all bends
LOCAL_PATH=104                 # previous anchors for a failed whole-route fit
FIT_MIN=155
COUNT=253                       # locals 219..252 are used for C37 clearance and snapping
ROAD=.4                         # a metre on an existing road counts as this much open ground
REACH=(45.,130.,.45)            # how far a click may be from the road: least, most, share of the leg
SPACING=25.
FAR=45.                         # open ground longer than this is left to the search
SHORT=32.                       # shorter links cannot fit two 20 m sections with a legal turn
TRACK_HINT=154                  # survives a rejected curve and fallback to the fast search
WET_METRES=220                  # per candidate only, between snapping and clearance
PUDDLE=14.                      # sampled wet metres exempt on a short, well-matched straight
MATCH=.65                       # best cost must beat an open-ground chord by at least 35%
SNAP=3.
ORIGINAL_PATH=103              # mouse anchor scratch, free during corridor search
SHIFT=11.5                     # maximum travel to a nearby turn
CUT=.5                        # minimum excess of the broken line over its chord
CURVE_MIN=14.                  # only for redistributed automatic anchors
BEND_MIN=11.
BANDS=3                         # search widths tried before giving up on the road
TRIES,STEEP,TILT,BAD=159,158,157,156    # locals: repairs made, the two slope limits, curve sample refused
REPAIRS=8
HOPELESS=6                      # sections of open ground that could not be bridged either
ROUGH=(.5,.7)                   # slope along and across: a painted road is driven on as it is
COARSE=6                        # samples per section there, 4.7 m apart. Small bumps get filled with sand
BRIDGE=(.55,.6)                 # the same around a spot where the painted road is broken
HELD_MAP=122                    # window fields: the four tables above, kept between routes
UNSEEN=1e8
BLOCK=8                         # nodes looked at together
KINK=1.1                        # 2 cos 57 degrees
SOFT=.2                         # how far a corner gives way in one pass
PASSES=10
HAIRPIN=1.                      # 2 cos 60 degrees, what the search refuses

GRID=4096                       # packed coordinates: half metres from the corner of the terrain
CORNER=1024.

def flat(graph,center=(0.,0.)):
    """The road map in few numbers, one float per node and one per side road.

    A node is x*GRID+z+1, negative when it is not joined to the following one. A side road is
    the pair of nodes it joins, lower*GRID+higher+1.
    """
    if not graph.nodes:return ()
    nodes,extras=[],[]
    for i,(p,arcs) in enumerate(zip(graph.nodes,graph.arcs)):
        for m in sorted(arcs):
            assert i in graph.arcs[m] and m<GRID-1
            if m>i+1:extras.append(i*GRID+m+1)
        x,z=(round((p[k]-center[k]+CORNER)*2) for k in (0,1))
        assert 0<=x<GRID and 0<=z<GRID-1
        value=x*GRID+z+1
        nodes.append(value if i+1 in arcs else -value)
    return tuple(nodes),tuple(extras)

def unpack(value,center=(0.,0.)):
    x,z=divmod(abs(value)-1,GRID)
    return x/2-CORNER+center[0],z/2-CORNER+center[1]

def load_vectors(b,f,slot,words):
    """Append packed triples in input order with one call sequence per batch.

    Stage at most four frames, last first. Each holds a last-row flag below
    the array receiver and Vector3d arguments. The conditional jump consumes
    the flag after both calls, leaving an empty stack at each batch boundary.
    """
    for start in range(0,len(words),12):
        batch=words[start:start+12]
        for i in reversed(range(0,len(batch),3)):
            xyz=(batch[i:i+3]+(0,0))[:3]
            b.emit(op(4,int(i+3>=len(batch))),op(6,-slot),op(8))
            for q in reversed(xyz):b.emit(*f(float(q)))
        loop=len(b.words)
        b.emit(op(7,3),op(3,3),op(16,72),op(7,1),op(3,1),op(14,6),op(1),op(28,loop))

class Follow:
    wanted=None                 # the player's setting, if there is one
    def __init__(self,b,f,save,put,get,require,go,invoke,native,dist,offset,height,water):
        self.__dict__.update(b=b,f=f,save=save,put=put,get=get,require=require,go=go,invoke=invoke,native=native,
                             dist=dist,offset=offset,height=height,water=water)
    def start(self):
        self.save(FIT_MIN,self.f(20))
        self.save(TRACK_HINT,[op(3,0)])
        self.save(MODE,[op(3,0)])
        self.save(BAD,[op(2)])
    def enter(self,mode):
        """Try the road once. The ordinary search continues behind this point if it fails."""
        if self.wanted:self.require(self.wanted,f'Tplain{mode}')
        self.save(MODE,[op(3,mode)])
        self.save(TRIES,[op(3,0)])
        self.save(LEG,[op(3,0)])
        self.go('Troads')
        self.b.label(f'Tplain{mode}')
    def original(self):
        """Clicked points only, for the stored waypoints."""
        self.require([op(6,-MODE),op(3,0),op(60,8)],'Tstored')
        self.save(ANCHORS,[op(6,-KEPT)])
        self.b.label('Tstored')
    def give_up(self):
        """At the end of a failed search."""
        self.require([op(6,-MODE),op(3,0),op(60,8)],'Tnothing')
        self.repair()
        self.b.label('Tdrop')
        v=lambda i:[op(6,-i)]
        n=lambda i:[op(3,i)]
        save,require=self.save,self.require
        # Retry the untouched uniform chain once after local repairs fail.
        require(v(ORIGINAL_PATH)+[op(2),op(60,8)],'Tregular')
        save(ANCHORS,v(ORIGINAL_PATH))
        save(ORIGINAL_PATH,[op(2)])
        save(FIT_MIN,self.f(20))
        save(BAD,[op(2)])
        save(self.water.reason,n(0))
        save(TRIES,n(0))
        self.go('long')
        self.b.label('Tregular')
        self.save(ANCHORS,[op(6,-KEPT)])
        self.save(self.water.reason,[op(3,0)])
        self.go('Tback')
        self.b.label('Tnothing')
    def repair(self):
        """Take out the road points at the leg that failed and let the search bridge the hole."""
        b,save,require,invoke,dist,f=self.b,self.save,self.require,self.invoke,self.dist,self.f
        v=lambda i:[op(6,-i)]
        n=lambda i:[op(3,i)]
        inc=lambda x,k=1:x+n(k)+[op(39)]
        at=lambda a,i:invoke(v(a),4,i)
        b.label('Trepair')
        require(v(MODE)+n(WHOLE)+[op(60,7)],'TlocalRepair')
        save(ANCHORS,v(LOCAL_PATH))
        save(MODE,n(1))
        save(FIT_MIN,f(20))
        require(v(ORIGINAL_PATH)+[op(2),op(60,8)],'TrestoreFit')
        save(FIT_MIN,f(CURVE_MIN))
        b.label('TrestoreFit')
        save(BAD,[op(2)])
        save(self.water.reason,n(0))
        self.go('long')
        b.label('TlocalRepair')
        # Spend only two local repairs on the optional fit. The original
        # chain keeps its full budget, even on an impassable crossing.
        require(v(ORIGINAL_PATH)+[op(2),op(60,8)],'TfullRepair')
        require(v(TRIES)+n(2)+[op(61,9)],'Tdrop')
        b.label('TfullRepair')
        require(v(TRIES)+n(REPAIRS)+[op(61,9)],'Tdrop')
        # A bend that hits something says nothing about the width of the hole.
        require(v(BAD)+[op(2),op(60,7)],'Tworth')
        require(v(17)+n(HOPELESS)+[op(61,9)],'Tdrop')
        b.label('Tworth')
        save(TRIES,inc(v(TRIES)))
        save(47,_array(b))
        save(19,n(0))
        b.label('Thole')
        save(40,at(ANCHORS,v(19)))
        # Preserve both ends even when projected away from the raw clicks.
        require(v(19)+n(0)+[op(60,8)],'Thold')
        require(inc(v(19))+invoke(v(ANCHORS),13)+[op(61,9)],'Thold')
        save(37,n(0))
        b.label('Tclicked')
        require(dist(v(40),at(KEPT,v(37)))+f(.01)+[op(62,10)],'Thold')
        save(37,inc(v(37)))
        require(v(37)+invoke(v(KEPT),13)+[op(60,7)],'Tclicked')
        require(v(BAD)+[op(2),op(60,8)],'Tbyleg')
        require(dist(v(40),v(BAD))+f(SPACING)+[op(62,9)],'Thold')
        self.go('Tgone')
        b.label('Tbyleg')
        require(v(19)+v(LEG)+[op(61,11)],'Thold')
        require(inc(v(19))+v(LEG)+[op(61,12)],'Thold')
        self.go('Tgone')
        b.label('Thold')
        b.emit(*invoke(v(47),6,v(40)),op(1))
        b.label('Tgone')
        save(19,inc(v(19)))
        require(v(19)+invoke(v(ANCHORS),13)+[op(60,7)],'Thole')
        save(BAD,[op(2)])
        require(invoke(v(47),13)+invoke(v(ANCHORS),13)+[op(61,9)],'Tdrop')
        require(invoke(v(KEPT),13)+invoke(v(47),13)+[op(61,9)],'Tdrop')
        save(ANCHORS,v(47))
        save(self.water.reason,n(0))
        self.go('long')
    def refused(self):
        """The finished curve hits something at v86."""
        self.b.label('Tcurve')
        self.save(BAD,self.invoke([op(6,-86)],8))
        self.require([op(6,-MODE),op(3,0),op(60,8)],'Lfail')
        self.go('Trepair')
    def slopes(self,sections,grade,cross):
        def limits(along,across,samples):
            self.save(STEEP,self.f(along**2))
            self.save(TILT,self.f(across**2))
            self.save(PARTS,self.f(samples))
            self.save(STOP,[op(3,samples+1)])
        limits(grade,cross,SAMPLES)
        self.require([op(6,-MODE),op(3,0),op(60,8)],'Tslopes')
        limits(*BRIDGE,SAMPLES)
        self.require(sections+[op(3,1),op(60,7)],'Tslopes')
        self.require([op(6,-MODE),op(3,WHOLE),op(60,7)],'Tcoarse')
        limits(*ROUGH,SAMPLES)
        self.go('Tslopes')
        self.b.label('Tcoarse')
        limits(*ROUGH,COARSE)
        self.b.label('Tslopes')
    def limited(self,band,sections):
        self.require([op(6,-MODE),op(3,0),op(60,8)],'Tbands')
        # One section straight between two fixed points is the same in every band.
        self.require(sections+[op(3,1),op(60,8)],'exhausted')
        self.require(band+[op(3,BANDS),op(61,9)],'exhausted')
        self.b.label('Tbands')
    def emit(self,roads,options,keep,maps=(),center=(0.,0.)):
        b,f,save,require,go,invoke,native,dist,offset,height=(getattr(self,k) for k in
            'b f save require go invoke native dist offset height'.split())
        get=self.get
        v=lambda i:[op(6,-i)]
        n=lambda i:[op(3,i)]
        real,integer=(op(66,(b.constant(field(1,5)+field(6,t))>>8)-8388608) for t in (44,43))
        inc=lambda x,k=1:x+n(k)+[op(39)]
        lt=lambda x,y:x+y+[op(61,9)]
        eq=lambda x,y:x+y+[op(60,7)]
        less=lambda x,y:x+y+[op(62,9)]
        plus=lambda x,y:x+y+[op(40)]
        minus=lambda x,y:x+y+[op(44)]
        mul=lambda x,y:x+y+[op(47)]
        div=lambda x,y:x+y+[op(50)]
        sq=lambda x:mul(x,x)
        at=lambda a,i:invoke(a,4,i)
        size=lambda a:invoke(a,13)
        array=_array(b)
        blank=native(72,f(UNSEEN),f(-1),f(0))
        push=lambda a,x:b.emit(*invoke(v(a),6,x),op(1))
        vec=lambda x,y,z:native(72,x,y,z)
        part=lambda x,k:x+[op(10,4+k)]
        whole=lambda x:x+[integer]
        put=lambda x,k,y:b.emit(*y,*x,op(73,4+k),op(1))
        # link of a node: its first side road, counted from 1. Joined to the next node: -(link+1).
        # 14 leg, 15/16 its ends, 17 length, 18 reach, 19 node, 20/21 to the ends,
        # 22 best, 23 best node, 24 queue, 25 head, 26 current, 27 arc, 28 neighbour,
        # 29 cost, 30 path, 31/32 part to divide, 33 its length, 34 pieces, 35 done,
        # 36 mark, 37 piece, 38 points, 39/40/41 neighbours, 42 pass, 43 found any,
        # 44 metres between points, 45 gap, 46 scratch, 47 result
        b.label('Troads')
        save(ORIGINAL_PATH,[op(2)])
        save(KEPT,v(ANCHORS))
        go('Tdata')
        b.label('Tloaded')
        save(43,n(0))
        save(47,array)
        push(47,invoke(at(v(KEPT),n(0)),8))
        # A long road needs wider spacing to stay inside the section budget.
        save(44,f(0))
        save(14,n(1))
        b.label('Ttotal')
        save(44,plus(v(44),dist(at(v(KEPT),inc(v(14),-1)),at(v(KEPT),v(14)))))
        save(14,inc(v(14)))
        require(lt(v(14),size(v(KEPT))),'Ttotalled')
        go('Ttotal')
        b.label('Ttotalled')
        save(44,div(v(44),f(22)))
        require(less(v(44),f(SPACING)),'Tspaced')
        save(44,f(SPACING))
        b.label('Tspaced')
        save(14,n(1))
        b.label('Tleg')
        save(15,invoke(v(47),11))
        save(16,invoke(at(v(KEPT),v(14)),8))
        save(17,dist(v(15),v(16)))
        require(less(f(SHORT),v(17)),'TlegDone')
        save(18,mul(v(17),f(REACH[2])))
        for limit,label,flip in ((REACH[0],'Tleast',False),(REACH[1],'Tmost',True)):
            require(less(f(limit),v(18)) if flip else less(v(18),f(limit)),label)
            save(18,f(limit))
            b.label(label)
        # Cheapest way over the roads. Open ground at both ends counts in full.
        save(24,array)
        save(22,v(17))
        save(23,n(-1))
        save(27,n(0))
        b.label('Tblock')
        save(46,at(v(BLOCKS),v(27)))
        require(less(dist(v(46),v(15)),plus(v(18),part(v(46),1))),'Tfar')
        save(45,at(v(BLOCKS),inc(v(27))))
        save(19,whole(part(v(45),0)))
        save(28,whole(part(v(45),1)))
        b.label('Tnode')
        save(20,dist(at(v(NODES),v(19)),v(15)))
        require(less(v(20),v(18)),'Tnoted')
        save(45,at(v(STATE),v(19)))
        put(v(45),0,v(20))
        put(v(45),1,f(-1))
        put(v(45),2,f(1))
        push(24,vec(v(19)+[real],f(0),f(0)))
        b.label('Tnoted')
        save(19,inc(v(19)))
        require(eq(v(19),v(28)),'Tnode')
        b.label('Tfar')
        save(27,inc(v(27),2))
        require(eq(v(27),size(v(BLOCKS))),'Tblock')
        # The queue only grows by nodes that got cheaper.
        save(25,n(0))
        b.label('Tnext')
        require(lt(v(25),size(v(24))),'Treached')
        save(26,whole(part(at(v(24),v(25)),0)))
        save(25,inc(v(25)))
        save(46,at(v(STATE),v(26)))
        put(v(46),2,f(0))
        save(31,at(v(NODES),v(26)))
        save(32,part(v(46),0))
        save(21,dist(v(31),v(16)))
        # Even a straight road from here would not beat the best way so far.
        require(less(plus(v(32),mul(f(ROAD),v(21))),v(22)),'Tnext')
        require(less(v(21),v(18)),'Tgoes')
        require(less(plus(v(32),v(21)),v(22)),'Tgoes')
        save(22,plus(v(32),v(21)))
        save(23,v(26))
        b.label('Tgoes')
        link=part(v(31),1)
        save(27,n(-2))
        save(28,inc(v(26),-1))
        require(lt(n(0),v(26)),'Tarc')
        require(less(part(at(v(NODES),v(28)),1),f(0)),'Tarc')
        go('Trelax')
        b.label('Tarc')
        require(eq(v(27),n(-2)),'Tside')
        save(27,n(-1))
        require(less(link,f(0)),'Tarc')
        save(28,inc(v(26)))
        go('Trelax')
        b.label('Tside')
        require(eq(v(27),n(-1)),'Tfollow')
        save(27,whole(link))
        require(lt(v(27),n(0)),'Tfirst')
        save(27,n(-1)+v(27)+[op(43)])
        go('Tfirst')
        b.label('Tfollow')
        save(27,whole(part(at(v(EXTRAS),inc(v(27),-1)),1)))
        b.label('Tfirst')
        require(lt(n(0),v(27)),'Tnext')
        save(28,whole(part(at(v(EXTRAS),inc(v(27),-1)),0)))
        b.label('Trelax')
        # A thinned straight may have only one node between the clicks. Its
        # outgoing road must agree with the chord, not merely cross the puddle.
        require(less(v(17),f(41)),'Tpriced')
        require(less(plus(dist(v(31),v(15)),v(21)),plus(v(17),f(.8))),'Tpriced')
        neighbor=at(v(NODES),v(28))
        save(33,dist(v(31),neighbor))
        tip=offset(v(31),invoke(v(16),15,v(15)),div(v(33),v(17)))
        require(less(dist(tip,neighbor),mul(v(33),f(.24))),'Tpriced')
        save(TRACK_HINT,n(1))
        b.label('Tpriced')
        save(45,at(v(STATE),v(28)))
        save(29,plus(v(32),mul(f(ROAD),dist(v(31),at(v(NODES),v(28))))))
        require(less(plus(v(29),f(.01)),part(v(45),0)),'Tarc')
        put(v(45),0,v(29))
        put(v(45),1,v(26)+[real])
        require(less(part(v(45),2),f(.5)),'Tarc')
        put(v(45),2,f(1))
        push(24,vec(v(28)+[real],f(0),f(0)))
        go('Tarc')
        b.label('Treached')
        # Even when too short to fit an anchor, a strong road match informs the fast search.
        require(eq(v(MODE),n(1)),'Tmatched')
        require(less(v(17),f(41)),'Tmatched')
        require(less(v(22),mul(f(MATCH),v(17))),'Tmatched')
        save(TRACK_HINT,n(1))
        b.label('Tmatched')
        # From the far end back to the click it started from.
        save(30,array)
        push(30,v(16))
        save(19,v(23))
        b.label('Tback1')
        require(lt(n(-1),v(19)),'Tclean')
        push(30,at(v(NODES),v(19)))
        save(19,whole(part(at(v(STATE),v(19)),1)))
        go('Tback1')
        b.label('Tclean')
        push(30,v(15))
        # The table stays with the window. Leave it as it was found.
        save(25,n(0))
        b.label('Twipe')
        require(lt(v(25),size(v(24))),'Twiped')
        put(at(v(STATE),whole(part(at(v(24),v(25)),0))),0,f(UNSEEN))
        put(at(v(STATE),whole(part(at(v(24),v(25)),0))),2,f(0))
        save(25,inc(v(25)))
        go('Twipe')
        b.label('Twiped')
        require(lt(n(-1),v(23)),'TlegDone')
        # Project onto the two outer edges of this path only. The path and
        # result share private copies of the clicks, never the undo history.
        require(eq(v(MODE),n(1)),'Tunsnapped')
        # On long routes a small shift can change the approach and make
        # the next manual turn impossible. Keep the original survey points.
        require(less(v(17),f(REACH[1])),'Tunsnapped')
        require(lt(n(3),size(v(30))),'Tunsnapped')
        require(less(v(22),mul(f(.78),v(17))),'Tunsnapped')
        save(37,n(0))
        b.label('Tsnap')
        require(eq(v(37),n(0)),'TsnapEnd')
        save(38,v(15))
        save(39,at(v(30),inc(size(v(30)),-2)))
        save(40,at(v(30),inc(size(v(30)),-3)))
        go('Tproject')
        b.label('TsnapEnd')
        save(38,v(16))
        save(39,at(v(30),n(1)))
        save(40,at(v(30),n(2)))
        b.label('Tproject')
        save(41,dist(v(39),v(40)))
        require(less(f(.01),v(41)),'TsnapNext')
        save(45,dist(v(38),v(39)))
        save(46,dist(v(38),v(40)))
        save(42,div(minus(plus(sq(v(45)),sq(v(41))),sq(v(46))),mul(f(2),sq(v(41)))))
        require(less(v(42),f(1)),'TsnapNext')
        require(less(v(42),f(0)),'Tinside')
        save(42,f(0))
        b.label('Tinside')
        save(36,offset(v(39),invoke(v(40),15,v(39)),v(42)))
        save(45,dist(v(36),v(38)))
        require(less(f(.05),v(45)),'TsnapNext')
        require(less(v(45),f(SNAP)),'TsnapNext')
        self.water.check(v(36),height(v(36)),'Tback')
        for k in range(3):put(v(38),k,part(v(36),k))
        save(43,n(1))
        b.label('TsnapNext')
        save(37,inc(v(37)))
        require(eq(v(37),n(2)),'Tsnap')
        save(6,v(15))
        save(7,v(16))
        save(17,dist(v(15),v(16)))
        b.label('Tunsnapped')
        # Path runs backwards: 31 is its start, 32 its end. Long open ground stays out.
        save(31,inc(size(v(30)),-1))
        save(32,n(0))
        require(less(f(FAR),dist(at(v(30),v(31)),at(v(30),inc(v(31),-1)))),'TnearA')
        save(31,inc(v(31),-1))
        b.label('TnearA')
        require(less(f(FAR),dist(at(v(30),n(0)),at(v(30),n(1)))),'TnearB')
        save(32,n(1))
        b.label('TnearB')
        save(33,f(0))
        save(19,v(31))
        b.label('Tmeasure')
        require(lt(v(32),v(19)),'Tmeasured')
        save(33,plus(v(33),dist(at(v(30),v(19)),at(v(30),inc(v(19),-1)))))
        save(19,inc(v(19),-1))
        go('Tmeasure')
        b.label('Tmeasured')
        save(34,whole(plus(div(v(33),v(44)),f(.4))))
        require(eq(v(MODE),n(1)),'TfitDone')
        require(less(v(17),f(48)),'TfitDone')
        require(less(v(33),mul(v(17),f(1.15))),'TfitDone')
        require(less(plus(v(17),f(.05)),v(33)),'TfitDone')
        save(FIT_MIN,f(BEND_MIN))
        save(38,array)
        save(19,v(31))
        b.label('TfitCopy')
        save(39,at(v(30),v(19)))
        push(38,vec(part(v(39),0),f(0),part(v(39),2)))
        save(19,inc(v(19),-1))
        require(lt(v(19),v(32)),'TfitCopy')
        go('TfitCorners')
        b.label('TfitDone')
        save(38,array)
        push(38,vec(part(at(v(30),v(31)),0),f(0),part(at(v(30),v(31)),2)))
        require(lt(n(1),v(34)),'Tdivided')
        save(35,f(0))
        save(37,n(1))
        save(19,v(31))
        b.label('Tpiece')
        save(45,dist(at(v(30),v(19)),at(v(30),inc(v(19),-1))))
        b.label('Tmark')
        save(36,minus(div(mul(v(33),v(37)+[real]),v(34)+[real]),v(35)))
        require(v(36)+v(45)+[op(62,11)],'Tpassed')
        save(39,at(v(30),v(19)))
        save(40,at(v(30),inc(v(19),-1)))
        save(36,div(v(36),plus(v(45),f(1e-4))))
        push(38,vec(*(x for k in (0,2) for x in ([plus(part(v(39),k),mul(v(36),minus(part(v(40),k),part(v(39),k))))]+([f(0)] if not k else [])))))
        save(37,inc(v(37)))
        require(lt(v(37),v(34)),'Tdivided')
        go('Tmark')
        b.label('Tpassed')
        save(35,plus(v(35),v(45)))
        save(19,inc(v(19),-1))
        require(lt(v(19),n(1)),'Tpiece')
        b.label('Tdivided')
        push(38,vec(part(at(v(30),v(32)),0),f(0),part(at(v(30),v(32)),2)))
        b.label('TfitCorners')
        # Round off corners at junctions. The search allows 60 degrees per point.
        save(42,n(0))
        b.label('Tpass')
        save(35,n(0))
        save(19,n(1))
        b.label('Tcorner')
        require(lt(inc(v(19)),size(v(38))),'Tpassed2')
        save(39,at(v(38),inc(v(19),-1)))
        save(40,at(v(38),v(19)))
        save(41,at(v(38),inc(v(19))))
        save(45,dist(v(39),v(40)))
        save(46,dist(v(40),v(41)))
        require(less(sq(dist(v(39),v(41))),plus(plus(sq(v(45)),sq(v(46))),mul(f(KINK),mul(v(45),v(46))))),'Tsoft')
        save(35,n(1))
        for k in (0,2):put(v(40),k,plus(mul(part(v(40),k),f(1-SOFT)),mul(plus(part(v(39),k),part(v(41),k)),f(SOFT/2))))
        b.label('Tsoft')
        save(19,inc(v(19)))
        go('Tcorner')
        b.label('Tpassed2')
        require(eq(v(35),n(1)),'Tsteady')
        save(42,inc(v(42)))
        require(eq(v(42),n(PASSES)),'Tpass')
        b.label('Tsteady')
        # Copy them behind the leg's start, leaving out what comes too close to a neighbour.
        save(19,n(0))
        b.label('Tcopy')
        save(40,at(v(38),v(19)))
        require(less(plus(v(FIT_MIN),f(.3)),dist(v(40),invoke(v(47),11))),'Tskip')
        require(less(plus(v(FIT_MIN),f(.3)),dist(v(40),v(16))),'Tskip')
        b.emit(*height(v(40)),*v(40),op(73,5),op(1))
        push(47,v(40))
        save(43,n(1))
        b.label('Tskip')
        save(19,inc(v(19)))
        require(eq(v(19),size(v(38))),'Tcopy')
        b.label('TlegDone')
        push(47,v(16))
        save(14,inc(v(14)))
        require(eq(v(14),size(v(KEPT))),'Tleg')
        require(eq(v(43),n(1)),'Tback')
        # A corner still too sharp for the search goes, unless it was clicked.
        save(38,array)
        push(38,at(v(47),n(0)))
        save(19,n(1))
        b.label('Tsharp')
        save(40,at(v(47),v(19)))
        require(lt(inc(v(19)),size(v(47))),'Tstays')
        save(39,invoke(v(38),11))
        save(41,at(v(47),inc(v(19))))
        save(45,dist(v(39),v(40)))
        save(46,dist(v(40),v(41)))
        require(less(sq(dist(v(39),v(41))),plus(plus(sq(v(45)),sq(v(46))),mul(f(HAIRPIN),mul(v(45),v(46))))),'Tstays')
        # A longer leg gets points of its own and can take part of the turn.
        require(less(v(45),f(STEP)),'Tstays')
        require(less(v(46),f(STEP)),'Tstays')
        save(37,n(0))
        b.label('Tpicked')
        require(less(f(.01),dist(v(40),at(v(KEPT),v(37)))),'Tstays')
        save(37,inc(v(37)))
        require(eq(v(37),size(v(KEPT))),'Tpicked')
        go('Tleft')
        b.label('Tstays')
        push(38,v(40))
        b.label('Tleft')
        save(19,inc(v(19)))
        require(eq(v(19),size(v(47))),'Tsharp')
        save(47,v(38))
        require(lt(size(v(47)),n(MAX_SECTIONS+2)),'Tback')
        # Reuse an existing anchor at a bend that uniform sampling cuts.
        # Walk the selected chain once in travel order. Each road vertex
        # belongs to its nearest sample. Compare the extra distance via
        # that vertex on the side where it lies, ignoring nearly straight
        # links. Do not edit clicks, the cached graph, or the backup.
        require(eq(v(MODE),n(1)),'Tbent')
        require(less(f(REACH[1]),v(17)),'Tbent')
        require(lt(n(2),size(v(47))),'Tbent')
        save(38,array)
        push(38,at(v(47),n(0)))
        save(19,n(1))
        save(20,inc(v(31),-1))
        b.label('Bsample')
        save(39,at(v(47),inc(v(19),-1)))
        save(40,at(v(47),v(19)))
        save(41,at(v(47),inc(v(19))))
        save(42,v(40))
        save(43,f(CUT))
        b.label('Bvertex')
        require(lt(v(32),v(20)),'Baccept')
        save(21,at(v(30),v(20)))
        save(22,dist(v(21),v(40)))
        save(23,dist(v(21),v(41)))
        require(less(v(22),v(23)),'Baccept')
        save(20,inc(v(20),-1))
        require(less(v(22),f(SHIFT)),'Bvertex')
        save(24,dist(v(21),v(39)))
        require(less(v(22),v(24)),'Bvertex')
        require(less(v(24),v(23)),'Bright')
        save(25,minus(plus(v(22),v(24)),dist(v(39),v(40))))
        go('Bscore')
        b.label('Bright')
        save(25,minus(plus(v(22),v(23)),dist(v(40),v(41))))
        b.label('Bscore')
        require(less(v(43),v(25)),'Bvertex')
        save(26,dist(v(21),invoke(v(38),11)))
        for j in (23,26):
            require(less(f(CURVE_MIN+.1),v(j)),'Bvertex')
            require(less(v(j),f(STEP)),'Bvertex')
        # Junction spurs and sharp corners must retain the rounded chain.
        save(27,at(v(30),inc(v(20),2)))
        save(28,at(v(30),v(20)))
        save(45,dist(v(21),v(27)))
        save(46,dist(v(21),v(28)))
        for j in (45,46):require(less(f(10),v(j)),'Bvertex')
        # A move that recovers one turn must not cut off the next one.
        # Score both sides against the original anchors so a prior move
        # cannot make the next bend look easier in only one direction.
        for j,k,l,r in ((45,24,27,v(39)),(46,23,28,v(41))):
            require(less(v(j),v(k)),f'Boutside{j}')
            require(less(plus(v(j),dist(v(l),r)),plus(v(k),f(1.3))),'Bvertex')
            b.label(f'Boutside{j}')
        save(29,div(minus(minus(sq(dist(v(27),v(28))),sq(v(45))),sq(v(46))),mul(v(45),v(46))))
        require(less(f(1.25),v(29)),'Bvertex')
        require(less(v(29),f(1.87)),'Bvertex')
        require(less(plus(plus(sq(v(23)),sq(v(26))),mul(f(1.03),mul(v(23),v(26)))),sq(dist(invoke(v(38),11),v(41)))),'Bvertex')
        save(42,v(21))
        save(43,v(25))
        go('Bvertex')
        b.label('Baccept')
        require(less(f(CUT),v(43)),'Bkeep')
        save(ORIGINAL_PATH,v(47))
        save(42,vec(part(v(42),0),height(v(42)),part(v(42),2)))
        b.label('Bkeep')
        push(38,v(42))
        save(19,inc(v(19)))
        require(eq(inc(v(19)),size(v(47))),'Bsample')
        require(v(ORIGINAL_PATH)+[op(2),op(60,8)],'Tbent')
        push(38,invoke(v(47),11))
        save(47,v(38))
        save(FIT_MIN,f(CURVE_MIN))
        b.label('Tbent')
        # Optimize all bends as a single polyline. Leave the local fit in
        # reserve for broken roads, steep shoulders and blocked crossings.
        require(eq(v(MODE),n(1)),'Fdone')
        require(less(f(300),v(33)),'Fdone')
        require(less(v(33),f(1300)),'Fdone')
        require(eq(v(32),n(0)),'Fdone')
        require(eq(inc(v(31)),size(v(30))),'Fdone')
        require(lt(v(31),n(110)),'Fdone')
        require(lt(n(2),v(31)),'Fdone')
        # Dampen small sampling kinks before measuring arc excess.
        save(43,at(v(30),inc(v(31),-1)))
        save(44,at(v(30),n(1)))
        save(34,array)
        push(34,at(v(30),n(0)))
        save(19,n(1))
        b.label('Ffilter')
        save(39,at(v(30),inc(v(19),-1)))
        save(40,at(v(30),v(19)))
        save(41,at(v(30),inc(v(19))))
        require(less(f(2),dist(v(39),v(40))),'Fraw')
        require(less(f(2),dist(v(41),v(40))),'Fraw')
        save(40,offset(v(40),invoke(invoke(v(39),14,v(41)),15,invoke(v(40),16,f(2))),f(.054)))
        b.label('Fraw')
        push(34,v(40))
        save(19,inc(v(19)))
        require(eq(v(19),v(31)),'Ffilter')
        push(34,at(v(30),v(31)))
        save(30,v(34))
        # On densely sampled roads, half-metre rounding makes isolated
        # 12 m edges just long enough to compete with two-sample chords.
        # Avoid alternating tiny and long links on those uniform bends.
        save(46,f(12.25))
        require(less(v(33),mul(v(31)+[real],f(12.25))),'Fspacing')
        save(46,f(12.5))
        b.label('Fspacing')
        # DP runs from the finish to the start, using only nearby nodes.
        # Each link pays for cutting across the arc: excess length times
        # chord length approximates squared lateral error on shallow bends.
        # Charge more per link on long routes to respect the section cap.
        save(35,div(v(33),f(1050)))
        # Keep resolution for successive bends, then raise the segment
        # cost as the trip approaches the 32-section limit.
        save(36,plus(f(2.6),mul(f(22.5),sq(sq(v(35))))))
        save(37,n(0))
        b.label('Fpass')
        save(38,array)
        push(38,vec(f(0),f(-1),f(0)))
        save(19,n(1))
        b.label('Fnode')
        save(20,v(19))
        save(21,at(v(30),v(19)))
        save(22,v(21))
        save(23,f(0))
        save(24,f(1e7))
        save(25,n(-1))
        b.label('Fedge')
        require(lt(n(0),v(20)),'Frecord')
        save(20,inc(v(20),-1))
        save(26,at(v(30),v(20)))
        save(23,plus(v(23),dist(v(22),v(26))))
        save(22,v(26))
        require(less(v(23),f(70)),'Frecord')
        save(27,dist(v(21),v(26)))
        require(less(v(46),v(27)),'Fedge')
        require(less(v(27),f(49.9)),'Fedge')
        save(28,plus(part(at(v(38),v(20)),0),mul(v(27),minus(v(23),v(27)))))
        require(less(v(28),v(24)),'Fedge')
        save(24,v(28))
        save(25,v(20))
        go('Fedge')
        b.label('Frecord')
        push(38,vec(plus(v(24),v(36)),v(25)+[real],f(0)))
        save(19,inc(v(19)))
        require(lt(v(31),v(19)),'Fnode')
        save(19,v(31))
        save(34,array)
        b.label('Fchain')
        save(39,at(v(30),v(19)))
        push(34,vec(part(v(39),0),f(0),part(v(39),2)))
        require(lt(n(0),v(19)),'Fround')
        save(19,whole(part(at(v(38),v(19)),1)))
        require(lt(n(-1),v(19)),'Fdone')
        require(lt(size(v(34)),n(MAX_SECTIONS+1)),'Fbudget')
        go('Fchain')
        b.label('Fbudget')
        require(eq(v(37),n(0)),'Fdone')
        save(37,n(1))
        save(36,mul(v(36),f(2)))
        go('Fpass')
        b.label('Fround')
        save(38,v(34))
        # Bias only the first and last interior anchors toward the
        # entry and exit tangents. Keep both clicks fixed.
        for end,raw in enumerate((43,44)):
            skip='Fskip'+str(end)
            save(39,at(v(38),inc(size(v(38)),-1) if end else n(0)))
            save(40,at(v(38),inc(size(v(38)),-2) if end else n(1)))
            save(41,dist(v(39),v(raw)))
            require(less(f(5),v(41)),skip)
            require(less(v(41),f(14)),skip)
            require(less(dist(v(39),v(40)),f(24)),skip)
            for k in (0,2):put(v(40),k,plus(mul(f(.6),part(v(40),k)),mul(f(.4),part(v(raw),k))))
            b.label(skip)
        save(42,n(0))
        b.label('FpassTurn')
        save(19,n(1))
        save(35,n(0))
        b.label('Fturn')
        require(lt(inc(v(19)),size(v(38))),'FpassEnd')
        save(39,at(v(38),inc(v(19),-1)))
        save(40,at(v(38),v(19)))
        save(41,at(v(38),inc(v(19))))
        save(45,dist(v(39),v(40)))
        save(46,dist(v(40),v(41)))
        require(less(sq(dist(v(39),v(41))),plus(plus(sq(v(45)),sq(v(46))),mul(f(1.03),mul(v(45),v(46))))),'Fnext')
        save(35,n(1))
        for k in (0,2):put(v(40),k,plus(mul(part(v(40),k),f(.92)),mul(plus(part(v(39),k),part(v(41),k)),f(.04))))
        b.label('Fnext')
        save(19,inc(v(19)))
        go('Fturn')
        b.label('FpassEnd')
        require(eq(v(35),n(1)),'Fgrade')
        save(42,inc(v(42)))
        require(lt(v(42),n(12)),'Fdone')
        go('FpassTurn')
        b.label('Fgrade')
        save(19,n(0))
        b.label('Fheight')
        save(39,at(v(38),v(19)))
        put(v(39),1,height(v(39)))
        save(19,inc(v(19)))
        require(eq(v(19),size(v(38))),'Fheight')
        save(LOCAL_PATH,v(47))
        save(47,v(38))
        save(MODE,n(WHOLE))
        save(FIT_MIN,f(BEND_MIN))
        b.label('Fdone')
        save(ANCHORS,v(47))
        save(12,n(0))
        require(eq(v(MODE),n(2)),'Tauto')
        save(12,n(options))
        b.label('Tauto')
        save(17,n(0))
        go('long')
        b.label('Tback')
        save(6,at(v(KEPT),n(0)))
        save(7,invoke(v(KEPT),11))
        save(self.water.reason,n(0))
        save(FIT_MIN,f(20))
        require(eq(v(MODE),n(1)),'Tback2')
        save(MODE,n(0))
        go('Tplain1')
        b.label('Tback2')
        save(MODE,n(0))
        go('Tplain2')
        # The map itself comes last in the function, far from the code that runs all the time.
        def data():
            b.label('Tdata')
            if keep:
                # Built on the first route of this window only.
                require(get(HELD_MAP)+[op(2),op(60,7)],'Tstocked')
            for slot in (NODES,EXTRAS,BLOCKS,STATE):save(slot,array)
            def load(roads,x,z):
                if not roads:
                    go('Tback')
                    return
                nodes,extras=roads
                save(20,array)
                load_vectors(b,f,20,nodes)
                save(33,array)
                load_vectors(b,f,33,extras)
                save(21,f(x-CORNER))
                save(22,f(z-CORNER))
            if maps:
                for k,m in enumerate(maps):
                    require(eq(v(MAP),n(k)),f'Tmap{k}')
                    load(m.roads,*m.center)
                    if m.roads:go('Tlisted')
                    b.label(f'Tmap{k}')
                go('Tback')
            else:load(roads,*center)
            b.label('Tlisted')
            # 19 word, 20 words, 21/22 corner, 23 part of the word, 24 value, 25 x, 26 joined,
            # 27 first node of the piece, 28 its length, 29 node, 30 the node before
            save(19,n(0))
            save(27,n(0))
            save(28,f(0))
            b.label('Tword')
            # Decode a whole packed vector per iteration on the first click.
            save(35,at(v(20),v(19)))
            # Reuse the same decoder for all three components. Local 23
            # is dead until the side-road pass. Zero only pads the last row.
            save(23,n(0))
            b.label('Tcomponent')
            for k in range(3):
                if k<2:require(eq(v(23),n(k)),f'Tcomponent{k}')
                save(24,part(v(35),k))
                if k<2:
                    go('Tvalue')
                    b.label(f'Tcomponent{k}')
            b.label('Tvalue')
            require(v(24)+f(0)+[op(60,8)],'Twords')
            save(26,f(-1))
            require(less(v(24),f(0)),'Tjoined')
            save(26,f(0))
            save(24,mul(v(24),f(-1)))
            b.label('Tjoined')
            save(24,minus(v(24),f(1)))
            save(25,whole(div(v(24),f(GRID)))+[real])
            save(29,vec(plus(mul(v(25),f(.5)),v(21)),v(26),plus(mul(minus(v(24),mul(v(25),f(GRID))),f(.5)),v(22))))
            push(NODES,v(29))
            push(STATE,blank)
            require(eq(v(27),inc(size(v(NODES)),-1)),'Tlonger')
            save(28,f(1))
            go('Tpieced')
            b.label('Tlonger')
            save(28,plus(v(28),dist(v(30),v(29))))
            b.label('Tpieced')
            save(30,v(29))
            require(less(v(26),f(0)),'Tcut')
            require(lt(size(v(NODES))+v(27)+[op(43)],n(BLOCK)),'Tcut')
            go('Tcarry')
            b.label('Tcut')
            push(BLOCKS,vec(part(at(v(NODES),v(27)),0),v(28),part(at(v(NODES),v(27)),2)))
            push(BLOCKS,vec(v(27)+[real],size(v(NODES))+[real],f(0)))
            save(27,size(v(NODES)))
            b.label('Tcarry')
            save(23,inc(v(23)))
            require(eq(v(23),n(3)),'Tcomponent')
            b.label('Twords')
            save(19,inc(v(19)))
            require(eq(v(19),size(v(20))),'Tword')
            # Side roads, entered at both ends. 24/25 the two nodes, 29 the node that gets it.
            save(19,n(0))
            b.label('Thead')
            require(lt(v(19),size(v(33))),'Theaded')
            save(23,n(0))
            b.label('Tlink')
            for k in range(3):
                if k<2:require(eq(v(23),n(k)),f'Tlink{k}')
                save(26,part(at(v(33),v(19)),k))
                if k<2:
                    go('TlinkReady')
                    b.label(f'Tlink{k}')
            b.label('TlinkReady')
            require(less(f(0),v(26)),'Theaded')
            save(26,minus(v(26),f(1)))
            save(24,whole(div(v(26),f(GRID)))+[real])
            save(25,minus(v(26),mul(v(24),f(GRID))))
            for a,z in ((24,25),(25,24)):
                save(29,at(v(NODES),whole(v(a))))
                require(less(part(v(29),1),f(0)),f'Tloose{a}')
                push(EXTRAS,vec(v(z),minus(f(-1),part(v(29),1)),v(a)))
                put(v(29),1,minus(f(-1),size(v(EXTRAS))+[real]))
                go(f'Tended{a}')
                b.label(f'Tloose{a}')
                push(EXTRAS,vec(v(z),part(v(29),1),v(a)))
                put(v(29),1,size(v(EXTRAS))+[real])
                b.label(f'Tended{a}')
            save(23,inc(v(23)))
            require(eq(v(23),n(3)),'Tlink')
            save(19,inc(v(19)))
            go('Thead')
            b.label('Theaded')
            if keep:
                for k,slot in enumerate((NODES,EXTRAS,STATE,BLOCKS)):self.put(HELD_MAP+k,v(slot))
                go('Tloaded')
                b.label('Tstocked')
                for k,slot in enumerate((NODES,EXTRAS,STATE,BLOCKS)):save(slot,get(HELD_MAP+k))
            go('Tloaded')
        self.data=data
