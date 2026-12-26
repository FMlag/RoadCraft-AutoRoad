"""Existing dirt and gravel roads of a map, as centre lines in world metres.

The scene stores every painted road as a Bezier spline with a width and an opacity profile.
"""
import re,math,struct
from autoroad import Scene

OVERLAY=re.compile(rb'prop_overlay = ')
TEXTURE=re.compile(rb'diffuseTexture = "([^"]*)"')
SEGMENT=re.compile(rb'position = \[([-.\d]+),([-.\d]+)\];tangentBefore = \[([-.\d]+),([-.\d]+)\];tangentAfter = \[([-.\d]+),([-.\d]+)\]')

def curve(points,step=2.):
    """Bezier pieces, sampled about every step metres."""
    out=[points[0][:2]]
    for a,b in zip(points,points[1:]):
        p=(a[:2],a[4:],b[2:4],b[:2])
        n=max(2,math.ceil(sum(math.dist(x,y) for x,y in zip(p,p[1:]))/step))
        for i in range(1,n+1):
            t=i/n;w=((1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3)
            out.append(tuple(sum(k*q[j] for k,q in zip(w,p)) for j in (0,1)))
    return out

def splines(cd):
    """(name, type, texture, base width, world points) of every overlay with its own spline."""
    for a in Scene(cd).actors:
        if not OVERLAY.search(a.desc):continue
        points=[tuple(map(float,m.groups())) for m in SEGMENT.finditer(a.desc)]
        if len(points)<2:continue
        m=struct.unpack('<16f',a.transform)
        world=lambda x,z:(x*m[0]+z*m[8]+m[12],x*m[2]+z*m[10]+m[14])
        points=[world(*p[:2])+world(*p[2:4])+world(*p[4:]) for p in points]
        kind=re.search(rb'__type = "([^"]*)";?\s*$',a.desc)
        texture=TEXTURE.search(a.desc)
        width=re.search(rb'baseWidth = ([.\d]+)',a.desc)
        yield a.name.decode(),kind[1].decode() if kind else '',texture[1].decode() if texture else '',float(width[1]) if width else 0.,curve(points)

# Painted streams, shore lines, kerb lines and bare ground patches are not roads.
ROAD=re.compile(r'road|asphalt|gravel|dirt|tile',re.I)
OTHER=re.compile(r'stream|edge|salt|road_line|road_mark|crossroad|stones|ocean|decal|cracks',re.I)
STEP=12.                        # metres between nodes
SAME=6.                         # a second layer of paint this close is the same road
GAP=22.                         # roads fade out before they meet
FADE=45.                        # the same, straight ahead

def roads(cd):
    from trial_c9 import check
    out=[]
    for name,kind,texture,width,points in splines(cd):
        what=(kind.split('__')[1] if '__' in kind else kind)+' '+texture
        if OTHER.search(what) or not ROAD.search(what):continue
        if sum(map(math.dist,points,points[1:]))>=20:out.append(points)
    return sorted(out,key=lambda p:-sum(map(math.dist,p,p[1:])))

def resample(points,step):
    length=sum(map(math.dist,points,points[1:]))
    n=max(1,round(length/step));gap=length/n
    out=[points[0]];done=0.;k=1
    for a,b in zip(points,points[1:]):
        d=math.dist(a,b)
        while k<n and done+d>=k*gap:
            t=(k*gap-done)/d;out.append((a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])));k+=1
        done+=d
    return out+[points[-1]]

class Graph:
    def __init__(self):self.nodes=[];self.arcs=[];self.grid={};self.broken=self.mended=0
    def cell(self,p):return math.floor(p[0]/GAP),math.floor(p[1]/GAP)
    def near(self,p,r):
        i,j=self.cell(p)
        return sorted((math.dist(p,self.nodes[k]),k) for x in (-1,0,1) for y in (-1,0,1) for k in self.grid.get((i+x,j+y),()) if math.dist(p,self.nodes[k])<=r)
    def around(self,box,r):
        return [(0,k) for k,(x,z) in enumerate(self.nodes) if box[0]-r<x<box[2]+r and box[1]-r<z<box[3]+r]
    def off(self,p,limit):
        """Distance to the painted roads so far, not only to their nodes."""
        best=limit
        for d,k in self.near(p,GAP):
            best=min(best,d)
            for m in self.arcs[k]:
                a,b=self.nodes[k],self.nodes[m];l=math.dist(a,b)
                t=max(0.,min(1.,((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/(l*l or 1.)))
                best=min(best,math.dist(p,(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))))
        return best
    def add(self,p):
        k=len(self.nodes);self.nodes.append(p);self.arcs.append(set());return k
    def link(self,a,b):
        if a!=b:self.arcs[a].add(b);self.arcs[b].add(a)
    def index(self,first):
        for k in range(first,len(self.nodes)):self.grid.setdefault(self.cell(self.nodes[k]),[]).append(k)
    def reach(self,a,limit):
        """Nodes within limit metres along the roads."""
        import heapq
        seen={};heap=[(0.,a)]
        while heap:
            d,k=heapq.heappop(heap)
            if k in seen or d>limit:continue
            seen[k]=d
            for m in self.arcs[k]:heapq.heappush(heap,(d+math.dist(self.nodes[k],self.nodes[m]),m))
        return seen

def middle(cd):
    """Where the centre of the terrain lies. Salt Mines is shifted by half a kilometre."""
    found=[a for a in Scene(cd).actors if b'terrain_roadbuilder__x__actor' in a.desc]
    if len(found)!=1:return 0.,0.
    m=struct.unpack('<16f',found[0].transform)
    return tuple(round(x,2) if abs(x)>5 else 0. for x in (m[12],m[14]))

class Ground:
    """Heights of the untouched map, from the same file the game loads."""
    def __init__(self,cd,raw):
        from trial_c9 import check
        from terrain import Terrain
        a,=[a for a in Scene(cd).actors if b'terrain_roadbuilder__x__actor' in a.desc]
        limits=[float(x) for x in re.findall(rb'heightM(?:in|ax) = ([-.0-9]+)',a.desc)] or [0.,75.]
        check(len(limits)==2,'Unknown terrain heights')
        self.low,high=limits;self.scale=(high-self.low)/140
        self.terrain=Terrain(raw)
        self.x,self.z=struct.unpack('<16f',a.transform)[12:15:2]
    def height(self,x,z):return self.low+self.terrain.height(x-self.x,z-self.z)*self.scale
    def slope(self,a,b,along,across):
        """Mean squared slope between two points, None where it is too steep to build on."""
        length=math.dist(a,b);n=max(1,round(length/4.));dx,dz=(b[0]-a[0])/length,(b[1]-a[1])/length
        last=None;total=0.
        for i in range(n+1):
            x,z=a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n
            y=self.height(x,z)
            if last is not None:
                s=abs(y-last)/length*n
                if s>along:return None
                total+=s*s
            last=y
            for s in (2,-2):
                if abs(self.height(x-dz*s,z+dx*s)-y)>2*across:return None
        return total/n

MENDED=(.5,.7)                  # new pieces of the network
PASS=(.42,.6)                   # a little less than follow_c30.ROUGH allows
AROUND=((.34,.45),(.46,.58))    # open ground beside a broken road, gentle first
CELL=8.
WIDE=220.                       # breaks longer than this stay open
AWAY=100.                       # how far beside the break to look

def detour(ground,blocked,a,b,rule):
    """Shortest gentle way over open ground, or None."""
    import heapq
    x0,z0=min(a[0],b[0])-AWAY,min(a[1],b[1])-AWAY
    n,m=(int((abs(a[k]-b[k])+2*AWAY)/CELL)+1 for k in (0,1))
    moves=[(i,j) for i in range(-2,3) for j in range(-2,3) if math.gcd(i,j)==1]
    A,B=(-9,0),(-9,1)           # both ends, no cells of the grid
    at=lambda k:a if k==A else b if k==B else (x0+k[0]*CELL,z0+k[1]*CELL)
    ends={}
    for e,p in ((A,a),(B,b)):
        i,j=(math.floor((p[0]-x0)/CELL),math.floor((p[1]-z0)/CELL))
        ends[e]=[(i+u,j+w) for u in (-1,0,1,2) for w in (-1,0,1,2)]
    last=set(ends[B]);limit=3*math.dist(a,b)+120
    best={A:0.};back={};done=set();heap=[(math.dist(a,b),A)]
    while heap:
        _,k=heapq.heappop(heap)
        if k in done:continue
        done.add(k)
        if k==B:
            way=[B]
            while way[-1]!=A:way.append(back[way[-1]])
            return [at(k) for k in reversed(way)]
        steps=ends[A] if k==A else [(k[0]+i,k[1]+j) for i,j in moves]+([B] if k in last else [])
        p=at(k)
        for q in steps:
            if q in done or q!=B and not (0<=q[0]<=n and 0<=q[1]<=m):continue
            r=at(q);d=math.dist(p,r)
            if d<.5 or best[k]+d>=best.get(q,limit) or blocked(*r):continue
            try:s=ground.slope(p,r,*rule)
            except ValueError:continue
            if s is None:continue
            c=best[k]+d*(1+12*s)
            if c<best.get(q,limit):best[q]=c;back[q]=k;heapq.heappush(heap,(c+math.dist(r,b),q))
    return None

def mend(g,ground,blocked,open_):
    """Take slides, ditches and missing bridges out of the network and lead it around them."""
    def bad(a,b):
        try:return ground.slope(g.nodes[a],g.nodes[b],*PASS) is None
        except ValueError:return True
    broken=[(a,b) for a in range(len(g.nodes)) for b in sorted(g.arcs[a]) if a<b and bad(a,b)]
    part={}
    def root(k):
        while part.setdefault(k,k)!=k:k=part[k]
        return k
    for a,b in broken:
        g.arcs[a].discard(b);g.arcs[b].discard(a);part[root(a)]=root(b)
    groups={}
    for k in sorted(part):
        if g.arcs[k]:groups.setdefault(root(k),[]).append(k)
    found=0
    for ends in [*groups.values(),*open_]:
        for a,b in zip(ends,ends[1:]):
            gap=math.dist(g.nodes[a],g.nodes[b])
            if gap>WIDE or b in g.reach(a,2*gap+60):continue
            way=next(filter(None,(detour(ground,blocked,g.nodes[a],g.nodes[b],rule) for rule in AROUND)),None)
            if not way:continue
            def fits(way):
                try:return not any(blocked(*p) for p in way[1:-1]) and all(ground.slope(p,q,*MENDED) is not None for p,q in zip(way,way[1:]))
                except ValueError:return False
            # Smooth the steps of the grid as long as the ground allows it.
            good=resample(way,STEP)
            for _ in range(4):
                nodes=resample(way,STEP)
                if fits(nodes):good=nodes
                way=[way[0],*(tuple((p[i]+2*q[i]+r[i])/4 for i in (0,1)) for p,q,r in zip(way,way[1:],way[2:])),way[-1]]
            keys=[a,*(g.add(p) for p in good[1:-1]),b]
            for p,q in zip(keys,keys[1:]):g.link(p,q)
            found+=1
    g.broken,g.mended=len(broken),found

def join_faded_ends(g,ground,blocked):
    """Continue facing dirt tracks over a short unpainted strip.

    Only actual dead ends compete. Do not reconnect a cut made by mend(), or
    cross a closed area. Depth is only known at runtime and is checked there.
    """
    ends={k:next(iter(adj)) for k,adj in enumerate(g.arcs) if len(adj)==1}
    def aligned(k,m,d):
        a,b,c=g.nodes[k],g.nodes[ends[k]],g.nodes[m]
        return sum((a[i]-b[i])*(c[i]-a[i]) for i in (0,1))>.90*math.dist(a,b)*d
    candidates=[]
    for k in ends:
        a=g.nodes[k]
        for _,m in g.around((*a,*a),72.):
            if m<=k or m not in ends:continue
            d=math.dist(a,g.nodes[m])
            if FADE<d<=72. and aligned(k,m,d) and aligned(m,k,d):
                candidates.append((d,k,m))
    first=len(g.nodes)
    for d,k,m in sorted(candidates):
        if len(g.arcs[k])!=1 or len(g.arcs[m])!=1 or m in g.reach(k,2*d):continue
        line=[g.nodes[k],g.nodes[m]]
        if any(blocked(*p) for p in resample(line,2.)):continue
        pieces=resample(line,STEP)
        try:
            if any(ground.slope(a,b,*PASS) is None for a,b in zip(pieces,pieces[1:])):continue
        except ValueError:continue
        keys=[k,*(g.add(p) for p in pieces[1:-1]),m]
        for a,b in zip(keys,keys[1:]):g.link(a,b)
    g.index(first)

def network(cd,usable=lambda x,z:True,ground=None,blocked=None):
    g=Graph();cx,cz=middle(cd);open_=[]
    for line in roads(cd):
        points=resample(line,STEP);first=len(g.nodes);run=[];ends=[];before=None
        def close():
            if len(run)>=2:
                keys=[g.add(p) for p in run]
                for a,b in zip(keys,keys[1:]):g.link(a,b)
                ends.extend((keys[0],keys[-1]))
                if before is not None:open_.append((before,keys[0]))
            run.clear()
        for p in points:
            free=abs(p[0]-cx)<985 and abs(p[1]-cz)<985 and usable(*p)
            if free and g.off(p,SAME)>=SAME:run.append(p)
            else:
                last=len(run)>=2
                close()
                # Lead on behind a closed area, but not where another road took over.
                before=len(g.nodes)-1 if last and not free else before if not free else None
        close()
        g_first=first
        for k in ends:
            hit=[m for d,m in g.near(g.nodes[k],GAP) if m<g_first]
            if hit:g.link(k,hit[0])
        g.index(first)
    # Loose ends, also of roads that were laid down before their neighbour.
    for k in [k for k,a in enumerate(g.arcs) if len(a)==1]:
        close_by=g.reach(k,GAP*3)
        if len(g.arcs[k])!=1:continue        # joined from the other side meanwhile
        a,(b,)=g.nodes[k],g.arcs[k]
        way=(a[0]-g.nodes[b][0],a[1]-g.nodes[b][1])
        for d,m in sorted((math.dist(a,g.nodes[m]),m) for _,m in g.around((*a,*a),FADE)):
            if m in close_by:continue
            to=(g.nodes[m][0]-a[0],g.nodes[m][1]-a[1])
            if d<=GAP or d<=FADE and to[0]*way[0]+to[1]*way[1]>.85*d*math.hypot(*way):g.link(k,m);break
    if ground:
        join_faded_ends(g,ground,blocked)
        mend(g,ground,blocked,open_)
    # Short islands carry nobody anywhere.
    seen=set();keep=set()
    for k in range(len(g.nodes)):
        if k in seen:continue
        part={k};todo=[k]
        while todo:
            for m in g.arcs[todo.pop()]:
                if m not in part:part.add(m);todo.append(m)
        seen|=part
        if len(part)>=4:keep|=part
    order={k:i for i,k in enumerate(sorted(keep))}
    out=Graph();out.nodes=[g.nodes[k] for k in sorted(keep)];out.arcs=[{order[m] for m in g.arcs[k]} for k in sorted(keep)];out.index(0)
    out.broken,out.mended=g.broken,g.mended
    return out

BEND=1.                         # metres a straight piece may leave the painted centre
PIECE=36.                       # longest straight piece

def thin(g):
    """The same roads with fewer nodes. All 14 maps travel in one script."""
    n=len(g.nodes);keep=set()
    joined=lambda i:i+1<n and i+1 in g.arcs[i]
    through=lambda i:g.arcs[i]=={i-1,i+1}
    i=0
    while i<n:
        keep.add(i);j=i+1
        if not joined(i):
            i+=1;continue
        a=g.nodes[i]
        while through(j) and joined(j):
            b=g.nodes[j+1];l=math.dist(a,b)
            if l>PIECE or l<1 or any(abs((p[0]-a[0])*(b[1]-a[1])-(p[1]-a[1])*(b[0]-a[0]))/l>BEND for p in g.nodes[i+1:j+1]):break
            j+=1
        i=j
    order={k:i for i,k in enumerate(sorted(keep))}
    out=Graph();out.broken,out.mended=g.broken,g.mended
    for k in sorted(keep):out.add(g.nodes[k])
    for k in keep:
        for m in g.arcs[k]:
            if m not in keep:
                step=m-k
                while m not in keep:m+=step
            out.link(order[k],order[m])
    out.index(0)
    return out

HUGE=60.                        # one group of decals all over the map is no building
ROOM=8.                         # clear on both sides of a road centre: half a road and the search margin

def cells(box,size,wanted):
    """Cover the wanted part of a box with rectangles, row by row, equal rows joined."""
    x0,z0,x1,z1,reason=box
    n,m=max(1,math.ceil((x1-x0)/size)),max(1,math.ceil((z1-z0)/size))
    w,h=(x1-x0)/n,(z1-z0)/m
    out=[];open_={}
    for j in range(m+1):
        runs=set();start=None
        for i in range(n+1):
            on=i<n and j<m and wanted((x0+i*w,z0+j*h,x0+(i+1)*w,z0+(j+1)*h))
            if on and start is None:start=i
            if not on and start is not None:runs.add((start,i));start=None
        for run in list(open_):
            if run not in runs:out.append((x0+run[0]*w,z0+open_.pop(run)*h,x0+run[1]*w,z0+j*h,reason))
        for run in runs:open_.setdefault(run,j)
    return out

def touches(cell,tri):
    """Separating axis test between a rectangle and a triangle."""
    x0,z0,x1,z1=cell
    corners=((x0,z0),(x1,z0),(x1,z1),(x0,z1))
    axes=[(1,0),(0,1)]+[(b[1]-a[1],a[0]-b[0]) for a,b in zip(tri,tri[1:]+tri[:1])]
    for ax,az in axes:
        p=[x*ax+z*az for x,z in corners];q=[x*ax+z*az for x,z in tri]
        if max(p)<min(q) or max(q)<min(p):return False
    return True

def refine(boxes,zones,graph):
    """Protected areas follow their real outline. Buildings leave existing roads open.

    A building box is only an estimate around its decals. The ray test before a road is
    accepted still finds walls that really stand in the way.
    """
    from zones_c19 import PROTECTED
    out=[];zones=list(zones)
    for box in boxes:
        if box[4]==PROTECTED:
            tris=zones.pop(0)
            size=max(5.,max(box[2]-box[0],box[3]-box[1])/14)
            out+=cells(box,size,lambda c:any(touches(c,t) for t in tris))
        elif max(box[2]-box[0],box[3]-box[1])>HUGE:continue
        else:
            r=ROOM+1
            close=[p for d,k in (graph.around(box,r+STEP)) for p in (graph.nodes[k],*((graph.nodes[k][0]+(graph.nodes[m][0]-graph.nodes[k][0])*t/4,graph.nodes[k][1]+(graph.nodes[m][1]-graph.nodes[k][1])*t/4) for m in graph.arcs[k] for t in (1,2,3)))]
            def free(c):return all(math.hypot(max(c[0]-x,0,x-c[2]),max(c[1]-z,0,z-c[3]))>=ROOM for x,z in close)
            out+=cells(box,max(3.,max(box[2]-box[0],box[3]-box[1])/40),free) if close else [box]
    return out

def surroundings(cd,dom,raw,free=False):
    """Obstacles and the road network of one map, ready for the generated search."""
    from zones_c19 import obstacles,domains,PROTECTED
    from follow_c30 import flat
    actors={a.name for a in Scene(cd).actors if b'"non_terraformable_actor"' in a.desc}
    zones=[[tuple(p[i:i+3]) for i in range(0,len(p),3)] for name,p in domains(dom) if name in actors]
    if free:zones=[]
    # A protected area is closed for building, whatever road runs through it.
    closed=refine([b for b in obstacles(cd,dom,free) if b[4]==PROTECTED],zones,Graph())
    r=ROOM
    def inside(boxes):
        grid={}
        for b in boxes:
            for i in range(math.floor((b[0]-r)/50),math.floor((b[2]+r)/50)+1):
                for j in range(math.floor((b[1]-r)/50),math.floor((b[3]+r)/50)+1):grid.setdefault((i,j),[]).append(b)
        return lambda x,z:any(b[0]-r<x<b[2]+r and b[1]-r<z<b[3]+r for b in grid.get((math.floor(x/50),math.floor(z/50)),()))
    shut=inside(closed)
    small=inside(closed+[b for b in obstacles(cd,dom,free) if b[4]!=PROTECTED and max(b[2]-b[0],b[3]-b[1])<=HUGE])
    graph=network(cd,lambda x,z:not shut(x,z),Ground(cd,raw) if raw else None,small)
    return refine(obstacles(cd,dom,free),zones,graph),flat(thin(graph),middle(cd)),graph
