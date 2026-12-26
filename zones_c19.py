"""Static Storm construction restrictions and reversible Free Roads package edit."""
import re,math,struct
from collections import defaultdict
from labpaths import SCENES,STORM
from trial_c9 import op,field
import zipfile
from autoroad import Scene,check,verify,write_pair
from steam_c9 import OTHER

ZONE='ssl/game/non_terraformable_actor.cls'

def unlock(raw):
    # Only the empty protection component can be removed. Leave the domain intact.
    check(len(raw)<65536 and re.search(rb'__type\s*=\s*"iactor"\s*;?\s*$',raw),
          'Unknown protected-area actor')
    check(raw.count(b'prop_non_terraformable')==1 and raw.count(b'prop_domain')==1
          and re.search(rb'trackingMode\s*=\s*"EXIT"',raw)
          and re.search(rb'tagFilters\s*=\s*\[\s*"truck_view"\s*\]',raw),
          'Protected areas already modified or incompatible')
    changed,n=re.subn(rb'\bprop_non_terraformable\s*=\s*\{\s*\}\s*;?',b'',raw)
    check(n==1,'Unsupported protected-area component')
    return changed

def build_other(game,directory,free):
    """Free roads only. Up to C28 this also edited the input actions of the draft window. That
    resource holds the descriptions EndEdit builds the road from, and the edit put several
    values on one line, which no stock file does. mouse_c25.buttons makes the actions instead.
    """
    if not free:return []
    source=game/OTHER
    target=directory/OTHER.name
    with zipfile.ZipFile(source) as archive:
        check(archive.namelist().count(ZONE)==1,'Unknown resource inventory')
        changes={ZONE:unlock(archive.read(ZONE))}
        write_pair(source,target,None,replacements=changes)
        verify(target,archive_only=True)
        with zipfile.ZipFile(target) as result:
            check(result.read(ZONE)==changes[ZONE] and archive.namelist()==result.namelist(),
                  'Road controls package mismatch')
    return list(changes)

PROTECTED,BUILDING=3,4
# Candidate samples are at most 4 m apart. Allow 2 m for sampling between centres.
GAP=2.

def domains(blob):
    """dom_list stores a table of actor paths followed by triangle soups in world XZ."""
    check(blob.startswith(b'1SERdom_list\0'),'Unknown map domain layout')
    count,columns,tag=struct.unpack_from('<IIB',blob,64)
    check(0<count<=10000 and columns==9 and tag==1,'Unknown domain columns')
    pos=73
    names=[]
    for _ in range(count):
        size,=struct.unpack_from('<I',blob,pos)
        names.append(blob[pos+4:pos+4+size])
        pos+=4+size
    check(blob[pos:pos+1]==b'\1','Missing domain triangles')
    pos+=1
    for name in names:
        n,=struct.unpack_from('<I',blob,pos)
        pos+=4
        check(pos+24*n<=len(blob),'Truncated domain')
        yield name,list(struct.iter_unpack('<ff',blob[pos:pos+24*n]))
        pos+=24*n

def bounds(points,reason,padding=0.):
    xs,zs=zip(*points)
    check(all(math.isfinite(x) for x in (*xs,*zs)),'Invalid scene coordinate')
    return min(xs)-padding,min(zs)-padding,max(xs)+padding,max(zs)+padding,reason

def obstacles(cd,dom,free=False):
    actors=Scene(cd).actors
    zones={a.name for a in actors if b'"non_terraformable_actor"' in a.desc}
    check(zones,'Missing map protections')
    boxes=[]
    for name,points in domains(dom):
        if name in zones:
            zones.remove(name)
            check(points,'Empty protection')
            if not free:boxes.append(bounds(points,PROTECTED))
    check(not zones,'Incomplete map domain table')
    # Wall decals and leaks on the same prefab give a conservative footprint estimate.
    # Do not group an entire objective (it can include roads and remote spawn areas).
    walls=defaultdict(list)
    for a in actors:
        parent,_,piece=a.name.rpartition(b'__')
        if b'building' not in parent.split(b'__')[-1].lower():continue
        if not piece.startswith((b'decal',b'leak',b'window',b'door')):continue
        x,_,z=struct.unpack_from('<3f',a.transform,48)
        walls[parent].append((x,z))
    for points in walls.values():
        if len(points)>=3:boxes.append(bounds(points,BUILDING,1.5))
    return boxes

def load_map(game,free):
    with zipfile.ZipFile(game/SCENES/STORM) as archive:
        def read(suffix):
            name,=[k for k in archive.namelist() if k.endswith(suffix)]
            return archive.read(name)
        return obstacles(read('.cd_list'),read('.dom_list'),free)

MARGIN=9.                       # more than half a road plus GAP. Cells are free for certain up to here
LEFT,RIGHT,LOW,HIGH=164,165,166,167     # locals: the free cell the last question fell into
FAR=1e7
LEAF=4
SPREAD=2.

TABLE,ENTRY,LOWER,UPPER,GAPS=172,173,174,175,176     # locals of Spatial.search, GAPS two
TURN,SIGN,CORNERX,LAST=178,179,180,182
HELD=131                        # window field: the table, kept while the window is open
GROUP=6

def packed(boxes,center):
    """Boxes of one map as a tree in few numbers, for builds that carry every map.

    Two floats per box: its corners in half metres, rounded outwards and with MARGIN around it,
    x*GRID+z+1 each. The first is negative for a protected area. A group has a negative second
    float and is followed by the number of table rows it spans.
    """
    from follow_c30 import GRID,CORNER
    rows=[]
    for x0,z0,x1,z1,why in boxes:
        a=[math.floor((v-c-MARGIN+CORNER)*2) for v,c in zip((x0,z0),center)]
        c=[math.ceil((v-c+MARGIN+CORNER)*2) for v,c in zip((x1,z1),center)]
        rows.append((*(min(max(q,0),GRID-2) for q in a+c),why))
    rows=sorted(set(rows))
    inside=lambda a,c:a!=c and a[4]==c[4] and c[0]<=a[0] and c[1]<=a[1] and c[2]>=a[2] and c[3]>=a[3]
    rows=[a for a in rows if not any(inside(a,c) for c in rows)]
    word=lambda x,z:x*GRID+z+1
    def tree(items):
        """The numbers and how many table rows they become."""
        if len(items)<=GROUP:
            out=[]
            for x0,z0,x1,z1,why in items:out+=[word(x0,z0)*(-1 if why==PROTECTED else 1),word(x1,z1)]
            return out,2*len(items)
        out,rows=[],0
        for part in halves(items,2):
            a=word(min(i[0] for i in part),min(i[1] for i in part))
            c=word(max(i[2] for i in part),max(i[3] for i in part))
            inner,size=tree(part)
            out+=[a,-c,size+2]+inner
            rows+=size+2
        return out,rows
    def halves(items,times):
        if not times or len(items)<3:return [items]
        spread=[max(i[k]+i[k+2] for i in items)-min(i[k]+i[k+2] for i in items) for k in (0,1)]
        k=spread[1]>spread[0]
        items=sorted(items,key=lambda i:i[k]+i[k+2])
        m=len(items)//2
        return halves(items[:m],times-1)+halves(items[m:],times-1)
    return tuple(tree(rows)[0]) if rows else ()

class Spatial:
    """One tree of map cells shared by all candidate loops. Most points fall into the last cell."""
    def __init__(self,boxes,b,f,save,require,go,maps=(),kept=None):
        self.maps=maps          # (boxes, centre) per map. The number of the current one is in follow_c30.MAP
        self.kept=kept          # get and put for window fields
        boxes=boxes or any(m[0] for m in maps)
        self.boxes,self.b,self.f,self.save,self.require,self.go=boxes,b,f,save,require,go
        self.exits=[]
        self.serial=0

    def start(self):
        if self.boxes:self.save(RIGHT,self.f(-FAR))
        if self.maps:self.save(TABLE,[op(2)])

    def query(self,point,fail):
        if not self.boxes:return
        i=len(self.exits)
        self.exits.append(fail)
        self.save(128,point+[op(10,4)])
        self.save(129,point+[op(10,6)])
        self.save(130,[op(3,i)])
        self.go('spatial')
        self.b.label(f'clearZone{i}')

    def emit(self,reason):
        if not self.exits:return
        b=self.b
        M=MARGIN
        def hits(items,cell):
            return [x for x in items if x[0]-M<cell[1] and x[2]+M>cell[0] and x[1]-M<cell[3] and x[3]+M>cell[2]]
        def split(items,cell):
            """The line that leaves the fewest boxes on both sides, or None."""
            best=None
            for axis in (0,1):
                lo,hi=cell[2*axis],cell[2*axis+1]
                lines=sorted({v for x in items for v in (x[axis]-M,x[axis+2]+M) if lo+1<v<hi-1})
                for line in lines:
                    a=sum(x[axis]-M<line for x in items);c=sum(x[axis+2]+M>line for x in items)
                    score=(max(a,c)+SPREAD*(a+c),abs(a-c))
                    if best is None or score<best[0]:best=(score,axis,line)
            return best and best[1:]
        def node(items,cell):
            items=hits(items,cell)
            if not items:
                self.go('zoneClear')
                return
            line=split(items,cell)
            parts=line and [(cell[:2*line[0]+k]+(line[1],)+cell[2*line[0]+k+1:]) for k in (1,0)]
            # Every cut through a box doubles its code. Few boxes are asked directly.
            if not line or len(items)<=LEAF or max(len(hits(items,c)) for c in parts)==len(items):
                # Boxes in reach: the exact question, against the box inflated by half the road width.
                self.save(RIGHT,self.f(-FAR))
                for box in items:
                    self.serial+=1
                    miss=f'missZone{self.serial}'
                    for i,limit in enumerate(box[:4]):
                        self.require([op(6,-128-i%2)]+self.f(limit)+[op(6,-131),op(44 if i<2 else 40),
                                     op(62,12 if i<2 else 11)],miss)
                    self.save(reason,[op(3,box[4])])
                    self.go('zoneHit')
                    b.label(miss)
                self.go('zoneClear')
                return
            axis,at=line
            self.serial+=1
            other=f'rightZone{self.serial}'
            self.require([op(6,-128-axis)]+self.f(at)+[op(62,9)],other)
            self.save((RIGHT,HIGH)[axis],self.f(at))
            node(items,parts[0])
            b.label(other)
            self.save((LEFT,LOW)[axis],self.f(at))
            node(items,parts[1])
        # The return index is already needed on a miss. Share the
        # cached-cell test too, with the same half-open edge convention.
        b.label('spatial')
        for value,limit,sign in ((128,RIGHT,9),(128,LEFT,12),(129,HIGH,9),(129,LOW,12)):
            self.require([op(6,-value),op(6,-limit),op(62,sign)],'zoneMiss')
        self.go('zoneClear')
        b.label('zoneMiss')
        self.save(131,[op(6,-2),op(10,11)]+self.f(.5)+[op(47)]+self.f(GAP)+[op(40)])
        for slot,limit in ((LEFT,-FAR),(RIGHT,FAR),(LOW,-FAR),(HIGH,FAR)):self.save(slot,self.f(limit))
        world=(-FAR,FAR,-FAR,FAR)
        if self.maps:self.search(reason)
        else:node(self.boxes,world)
        def leave(label,first,last):
            """Find the exit by halves."""
            if last-first==1:
                self.go(self.exits[first] if label=='zoneHit' else f'clearZone{first}')
                return
            middle=(first+last)//2
            self.require([op(6,-130),op(3,middle),op(61,9)],f'{label}{middle}')
            leave(label,first,middle)
            b.label(f'{label}{middle}')
            leave(label,middle,last)
        for label in ('zoneClear','zoneHit'):
            b.label(label)
            leave(label,0,len(self.exits))

    def search(self,reason):
        """The same answers as the tree of code, read from a table. The free cell is what is left
        of the map after a cut between the point and every box or group it is not in."""
        from follow_c30 import MAP,GRID,CORNER,load_vectors
        from corridor_c12 import _array
        b,f,save,require,go=self.b,self.f,self.save,self.require,self.go
        get,put,invoke,native=self.kept
        v=lambda i:[op(6,-i)]
        n=lambda i:[op(3,i)]
        real,integer=(op(66,(b.constant(field(1,5)+field(6,t))>>8)-8388608) for t in (44,43))
        inc=lambda x,k=1:x+n(k)+[op(39)]
        at=lambda a,i:invoke(v(a),4,i)
        part=lambda i,k:v(i)+[op(10,4+k)]
        less=lambda x,y:x+y+[op(62,9)]
        minus=lambda x,y:x+y+[op(44)]
        plus=lambda x,y:x+y+[op(40)]
        size=lambda a:invoke(v(a),13)
        push=lambda a,x:b.emit(*invoke(v(a),6,x),op(1))
        require(v(TABLE)+[op(2),op(60,7)],'zoneReady')
        go('zoneData')
        b.label('zoneReady')
        save(ENTRY,n(0))
        go('zoneMore')
        b.label('zoneSkip')
        save(ENTRY,part(LOWER,1)+[integer])
        b.label('zoneMore')
        require(v(ENTRY)+size(TABLE)+[op(61,9)],'zoneClear')
        save(LOWER,at(TABLE,v(ENTRY)))
        save(UPPER,at(TABLE,inc(v(ENTRY))))
        # How far the point is outside on each axis, below zero when it is not.
        def outside(point,k):
            save(GAPS+k,minus(part(LOWER,2*k),v(point)))
            require(less(v(GAPS+k),f(0)),f'zoneSide{k}')
            save(GAPS+k,minus(v(point),part(UPPER,2*k)))
            b.label(f'zoneSide{k}')
        outside(128,0)
        outside(129,1)
        def cut(point,k,low,high):
            require(less(f(0),v(GAPS+k)),'zoneIn')
            require(less(v(point),part(LOWER,2*k)),f'zoneOver{k}')
            require(less(part(LOWER,2*k),v(high)),'zoneSkip')
            save(high,part(LOWER,2*k))
            go('zoneSkip')
            b.label(f'zoneOver{k}')
            require(less(v(low),part(UPPER,2*k)),'zoneSkip')
            save(low,part(UPPER,2*k))
            go('zoneSkip')
        require(less(v(GAPS+1),v(GAPS)),'zoneTall')
        cut(128,0,LEFT,RIGHT)
        b.label('zoneTall')
        cut(129,1,LOW,HIGH)
        b.label('zoneIn')
        require(part(UPPER,1)+f(0)+[op(60,8)],'zoneGroup')
        # A box in reach: the exact question, and no cell to remember.
        save(RIGHT,f(-FAR))
        for k,point in ((0,128),(1,129)):
            require(minus(part(LOWER,2*k),v(point))+minus(v(131),f(MARGIN))+[op(62,11)],'zoneSkip')
            require(minus(v(point),part(UPPER,2*k))+minus(v(131),f(MARGIN))+[op(62,11)],'zoneSkip')
        save(reason,part(UPPER,1)+[integer])
        go('zoneHit')
        b.label('zoneGroup')
        save(ENTRY,inc(v(ENTRY),2))
        go('zoneMore')
        # The table, built once. ENTRY row, LOWER words, GAPS value, GAPS+1 its x, UPPER the new
        # corner, TURN which number of a box or group comes next. 128..131 hold the question.
        b.label('zoneData')
        require(get(HELD)+[op(2),op(60,7)],'zoneHeld')
        save(LOWER,_array(b))
        for k,(boxes,center) in enumerate(self.maps):
            require(v(MAP)+n(k)+[op(60,7)],f'zoneMap{k}')
            save(CORNERX,f(center[0]-CORNER))
            save(CORNERX+1,f(center[1]-CORNER))
            load_vectors(b,f,LOWER,packed(boxes,center))
            go('zoneList')
            b.label(f'zoneMap{k}')
        b.label('zoneList')
        save(TABLE,_array(b))
        save(ENTRY,n(0))
        save(TURN,n(0))
        b.label('zoneRow')
        require(v(ENTRY)+size(LOWER)+[op(61,9)],'zoneListed')
        # The decoded x coordinate (GAPS+1) is dead when reading the
        # previous corner. Use LAST for the component index throughout.
        save(LAST,n(0))
        b.label('zoneComponent')
        for k in range(3):
            if k<2:require(v(LAST)+n(k)+[op(60,7)],f'zoneComponent{k}')
            save(GAPS,at(LOWER,v(ENTRY))+[op(10,4+k)])
            if k<2:
                go('zoneValue')
                b.label(f'zoneComponent{k}')
        b.label('zoneValue')
        require(v(GAPS)+f(0)+[op(60,8)],'zoneListed')
        require(v(TURN)+n(2)+[op(60,7)],'zonePair')
        # Third number of a group: the rows below it.
        save(UPPER,at(TABLE,inc(size(TABLE),-2)))
        b.emit(*v(GAPS),*size(TABLE),op(3,-2),op(39),real,op(40),*v(UPPER),op(73,5),op(1))
        save(TURN,n(0))
        go('zoneNext')
        b.label('zonePair')
        save(SIGN,f(1))
        require(less(v(GAPS),f(0)),'zonePlus')
        save(SIGN,f(-1))
        save(GAPS,v(GAPS)+f(-1)+[op(47)])
        b.label('zonePlus')
        save(GAPS,minus(v(GAPS),f(1)))
        save(GAPS+1,v(GAPS)+f(GRID)+[op(50),integer,real])
        save(UPPER,native(72,plus(v(GAPS+1)+f(.5)+[op(47)],v(CORNERX)),v(SIGN),
                         plus(minus(v(GAPS),v(GAPS+1)+f(GRID)+[op(47)])+f(.5)+[op(47)],v(CORNERX+1))))
        push(TABLE,v(UPPER))
        save(TURN,inc(v(TURN)))
        require(v(TURN)+n(2)+[op(60,7)],'zoneNext')
        # Second corner. GAPS+1 is the first one, its sign tells the kind of box.
        require(less(v(SIGN),f(0)),'zoneBox')
        b.emit(*f(0),*v(UPPER),op(73,5),op(1))
        go('zoneNext')
        b.label('zoneBox')
        b.emit(*f(BUILDING),*v(UPPER),op(73,5),op(1))
        save(GAPS+1,at(TABLE,inc(size(TABLE),-2)))
        require(less(v(GAPS+1)+[op(10,5)],f(0)),'zoneKind')
        b.emit(*f(PROTECTED),*v(UPPER),op(73,5),op(1))
        b.label('zoneKind')
        b.emit(*size(TABLE),real,*v(GAPS+1),op(73,5),op(1))
        save(TURN,n(0))
        b.label('zoneNext')
        save(LAST,inc(v(LAST)))
        require(v(LAST)+n(3)+[op(60,7)],'zoneComponent')
        save(ENTRY,inc(v(ENTRY)))
        go('zoneRow')
        b.label('zoneListed')
        put(HELD,v(TABLE))
        b.label('zoneHeld')
        save(TABLE,get(HELD))
        go('zoneReady')

def clearance(b,water,f,save,require,go,invoke,native,dist,offset,perp,height,pts,count,fail,prefix=""):
    """Last gate before EndEdit. Probe the actual Hermite curve and both road edges."""
    # Keep the edit history in 132..135 intact during a planning pass.
    branch,jump=require,go
    def require(expr,label):branch(expr,prefix+label if label.startswith("gate") else label)
    def go(label):jump(prefix+label if label.startswith("gate") else label)
    def mark(label):b.label(prefix+label)
    v=lambda i:[op(6,-i)]
    n=lambda i:[op(3,i)]
    real=op(66,(b.constant(field(1,5)+field(6,44))>>8)-8388608)
    inc=lambda x,k=1:x+n(k)+[op(39)]
    mul=lambda x,y:x+y+[op(47)]
    sub=lambda x,y:x+y+[op(44)]
    at=lambda k:invoke(pts,4,inc(v(75),k))
    first=v(75)+n(0)+[op(60,7)]
    last=inc(v(75),2)+count+[op(60,7)]
    save(75,n(0))
    mark('gateLeg')
    save(76,at(0))
    save(77,at(1))
    save(78,invoke(v(77),15,v(76)))
    save(79,invoke(v(78),29))
    save(81,v(78))
    save(82,v(78))
    for k,i,j,edge in ((81,-1,1,first),(82,0,2,last)):
        require(edge+[op(33)],f'gateEdge{k}')
        save(k,invoke(invoke(invoke(at(j),15,at(i)),19),16,v(79)))
        mark(f'gateEdge{k}')
    for k,j,edge in ((81,82,first),(82,81,last)):
        require(edge,f'gateInner{k}')
        save(k,invoke(invoke(v(78),16,f(1.5)),15,invoke(v(j),16,f(.5))))
        mark(f'gateInner{k}')
    save(83,n(0))
    save(80,invoke(invoke(perp(v(78)),19),16,mul(v(2)+[op(10,11)],f(.5))))
    mark('gateSample')
    save(84,v(83)+[real]+f(16)+[op(50)])
    save(85,sub(f(1),v(84)))
    save(86,offset(v(76),v(78),v(84)))
    save(86,offset(v(86),invoke(v(81),15,v(78)),mul(mul(v(84),v(85)),v(85))))
    save(86,invoke(v(86),15,invoke(invoke(v(82),15,v(78)),16,mul(mul(v(84),v(84)),v(85)))))
    water.check(v(86),height(v(86)),fail)
    # No ray context in retail. Skip all three probes, including ground lookups.
    require([op(6),op(10,7),op(2),op(60,8)],'gateNoRay')
    # t (84) is dead once the Hermite sample is complete. Centre,
    # left and right must be probed in that order, stopping on first hit.
    save(84,n(0))
    mark('gateProbe')
    save(110,v(86))
    require(v(84)+n(0)+[op(60,8)],'gateRay')
    require(v(84)+n(1)+[op(60,7)],'gateRight')
    save(110,invoke(v(86),14,v(80)))
    go('gateRay')
    mark('gateRight')
    save(110,invoke(v(86),15,v(80)))
    mark('gateRay')
    save(111,height(v(110)))
    # Ignore movable actors and lightweight scenery. A static surface over
    # 1.5 m above grade is not drivable even when absent from the prefab table.
    top=native(72,v(110)+[op(10,4)],v(111)+f(48)+[op(40)],v(110)+[op(10,6)])
    save(112,native(626,top,native(72,f(0),f(-1),f(0)),f(49),[op(6),op(10,7)]))
    require(v(112)+[op(2),op(60,8)],'gateClear')
    require(invoke(v(112),27),'gateClear')
    require(invoke(v(112),15)+[op(2),op(60,7)],'gateClear')
    require(invoke(v(112),16)+[op(2),op(60,7)],'gateClear')
    require(sub(v(112)+[op(10,4),op(10,5)],v(111))+f(1.5)+[op(62,10)],'gateClear')
    save(water.reason,n(BUILDING))
    go(fail)
    mark('gateClear')
    save(84,inc(v(84)))
    require(v(84)+n(3)+[op(60,7)],'gateProbe')
    mark('gateNoRay')
    save(83,inc(v(83)))
    require(v(83)+n(17)+[op(61,9)],'gateNext')
    go('gateSample')
    mark('gateNext')
    save(75,inc(v(75)))
    require(inc(v(75))+count+[op(61,12)],'gateLeg')
