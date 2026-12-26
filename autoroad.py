"""AutoRoad experimental offline scene builder. All inputs are read-only."""
from route_audit import audit, surface, validate_path, CURRENT
import argparse, hashlib, json, math, re, struct, zipfile
from pathlib import Path
from dataclasses import dataclass

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def u(n):
    return struct.pack('<I', n)

def string(s):
    return u(len(s)) + s

@dataclass
class Actor:
    name: bytes
    transform: bytes
    extra: bytes
    desc: bytes
    parent: int
    link: bytes
    flag: int

class Scene:
    def __init__(self, data):
        pos = 0
        def take(n):
            nonlocal pos
            start = pos
            pos += n
            check(pos <= len(data), 'truncated scene')
            return data[start:pos]
        def num():
            return int.from_bytes(take(4), 'little')
        def expect(x):
            check(take(len(x)) == x, f'unexpected layout at {pos}')
        def strings():
            return [take(num()) for _ in range(count)]
        self.header = take(64)
        check(self.header.startswith(b'1SERcd_list\0'), 'wrong scene format')
        count = num()
        check(0 < count < 100000, 'invalid actor count')
        expect(u(10)+b'\1')
        names = strings()
        expect(b'\0\1')
        transforms = [take(64) for _ in names]
        expect(b'\1')
        extra = strings()
        expect(b'\2'+self.mask(count))
        desc = []
        for i in range(count):
            expect(b'\0\0')
            end = num()
            desc.append(take(num()))
            check(pos == end, f'bad offset for actor {i}')
            expect(b'\xff\xff'+u(end+6))
        expect(b'\0\0\1')
        parents = [num() for _ in names]
        self.has_links = take(1)
        check(self.has_links in (b'\1', b'\0'), 'unknown link table')
        links = strings() if self.has_links == b'\1' else [b'']*count
        expect(b'\1')
        flags = take(count)
        check(pos == len(data), 'unexpected trailing bytes')
        self.actors = [Actor(*row) for row in zip(names,transforms,extra,desc,parents,links,flags)]

    @staticmethod
    def mask(n):
        return ((1<<n)-1).to_bytes((n+7)//8,'little')

    def encode(self):
        a = self.actors
        b = bytearray(self.header+u(len(a))+u(10)+b'\1')
        b += b''.join(string(x.name) for x in a)
        b += b'\0\1'+b''.join(x.transform for x in a)
        b += b'\1'+b''.join(string(x.extra) for x in a)
        b += b'\2'+self.mask(len(a))
        for x in a:
            end = len(b)+10+len(x.desc)
            b += b'\0\0'+u(end)+string(x.desc)+b'\xff\xff'+u(end+6)
        b += b'\0\0\1'+b''.join(u(x.parent) for x in a)+self.has_links
        if self.has_links == b'\1':
            b += b''.join(string(x.link) for x in a)
        return bytes(b)+b'\1'+bytes(x.flag for x in a)

def matrix(point, dx=0., dz=1.):
    return struct.pack('<16f', dz,0,-dx,0, 0,1,0,0, dx,0,dz,0, *point,1)

def vector(p):
    return ('{x = %.6f;y = %.6f;z = %.6f;}' % tuple(p)).encode()

def geometry(points):
    check(2 <= len(points) <= 64, 'need 2-64 XYZ points')
    for p in points:
        check(len(p)==3 and all(type(x) in (float,int) and math.isfinite(x) and abs(x)<10000 for x in p), 'invalid XYZ')
    parts = []
    for a,b in zip(points,points[1:]):
        length = math.dist(a,b)
        horizontal = math.hypot(b[0]-a[0], b[2]-a[2])
        check(5 <= horizontal <= 1000 and abs(b[1]-a[1]) <= horizontal*.25, 'check distance or grade')
        n = math.ceil(length/40)
        steps = math.ceil(length/n/9.9)
        for k in range(n):
            parts.append([tuple(x+(y-x)*(k+j/steps)/n for x,y in zip(a,b)) for j in range(steps+1)])
    return parts

def append_plan(scene, points, terrain=None):
    actors = scene.actors
    parts = geometry(points)
    if terrain:
        validate_path(points)
        parts = [[(x,round(terrain.height(x,z),5),z) for x,_,z in part] for part in parts]
    nodes = [part[0] for part in parts]+[parts[-1][-1]]
    key = b'AutoRoad_'+hashlib.sha256((b'v2' if terrain else b'')+b''.join(vector(p) for p in nodes)).hexdigest()[:12].encode()
    root = b'|x|'+key+b'__road_plan_container'
    check(not any(b'AutoRoad_' in a.name for a in actors), 'start from a clean map')
    template = next((i for i,a in enumerate(actors) if b'prop_road_plan_zone_controller = ' in a.desc and b'road_plan_zone_old' in a.desc),None)
    check(template is not None, 'no standard zone template in this map')
    base = actors[template]
    children = [a for a in actors if a.parent==template]
    check(len(children)==5 and all(a.name.startswith(base.name+b'__') for a in children), 'unexpected zone children')
    def add(name, t, desc, parent=0xffffffff):
        actors.append(Actor(name,t,b'',desc,parent,b'',1))
    refs = [root+b'__points__point_%d_0'%i for i in range(len(nodes))]
    zones = [root+b'__zones__zone_%d'%i for i in range(2)]
    lanes = b','.join(b'[['+b','.join(map(vector,part))+b']]' for part in parts)
    desc = (b'properties = {prop_road_plan_container = {zoneAtCorners = false;pointLanes = ['+
            b','.join(b'["'+ref+b'"]' for ref in refs)+b'];zones = ["'+b'","'.join(zones)+
            b'"];sectionLanes = ['+lanes+b'];domains = [];};};__type = "road_plan_container";')
    add(root, matrix(nodes[len(nodes)//2]), desc)
    for name,(x,y,z) in zip(refs,nodes):
        add(name,matrix((x,y+.1,z)),b'__type = "road_plan_point";')
    old = struct.unpack('<16f',base.transform)
    for name,ref,a,b in [(zones[0],refs[0],nodes[0],nodes[1]),(zones[1],refs[-1],nodes[-1],nodes[-2])]:
        dx,dz = b[0]-a[0],b[2]-a[2]
        norm = math.hypot(dx,dz)
        dx,dz = dx/norm,dz/norm
        pos = a[0]-18*dx,a[1]+.1,a[2]-18*dz
        if terrain:
            pos = pos[0],terrain.height(pos[0],pos[2])+.1,pos[2]
        desc = base.desc.replace(base.name,name)
        desc,n = re.subn(rb'roadPlanPointActors = \[[^]]*\]',b'roadPlanPointActors = ["'+ref+b'"]',desc)
        check(n==1,'unknown zone format')
        parent = len(actors)
        add(name,matrix(pos,dx,dz),desc)
        for child in children:
            m = struct.unpack('<16f',child.transform)
            x,y,z = [m[i]-old[i] for i in (12,13,14)]
            side,forward = x*old[0]+z*old[2], x*old[8]+z*old[10]
            loc = pos[0]+side*dz+forward*dx,pos[1]+y,pos[2]-side*dx+forward*dz
            if terrain:
                offset = .1 if child.name.endswith(b'__decal') else .6
                loc = loc[0],terrain.height(loc[0],loc[2])+offset,loc[2]
            add(child.name.replace(base.name,name),matrix(loc,dx,dz),child.desc,parent)
    infra, = [a for a in actors if b'prop_level_infrastructure_requests = ' in a.desc]
    marker = b'};__type = "InfrastructureRequestsLibrary";'
    if b'};uiSequence = [' in infra.desc:
        marker = b'};uiSequence = ['
    check(infra.desc.count(marker)==1,'unsupported request library')
    request = key+b' = {isUndiscoverable = false;roadPlanContainer = "'+root+b'";__type = "InfrastructureRequestRoadPlan";};'
    infra.desc = infra.desc.replace(marker,request+marker)
    return key.decode()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def cache_record(e, start):
    name = e.filename.encode()
    return b'\x06\0\0\0?'+string(name)+struct.pack('<QQQHI',start,e.file_size,e.compress_size,e.compress_type,e.CRC)

def verify(pak, *, archive_only=False):
    cache = Path(str(pak)+'.cache').read_bytes()
    with zipfile.ZipFile(pak) as z, pak.open('rb') as src:
        entries = z.infolist()
        records = bytearray()
        for e in entries:
            src.seek(e.header_offset)
            header = src.read(30)
            check(header[:4] == b'PK\3\4', 'bad ZIP header')
            n,m = struct.unpack_from('<HH',header,26)
            check(src.read(n) == e.filename.encode(), 'bad name')
            records += cache_record(e,src.tell()+m)
        check(cache == records, 'cache contents differ')
        check(z.testzip() is None,'bad member CRC')
        if archive_only:
            return
        path, = [e for e in entries if e.filename.endswith('.cd_list')]
        return z.read(path)

def write_pair(src, target, payload, *, replacements=None):
    """Retain the game's ZIP64 directory format and copy untouched compressed data."""
    import zlib
    from copy import copy
    with zipfile.ZipFile(src) as z, src.open('rb') as r, target.open('xb') as w:
        entries = z.infolist()
        r.seek(z.start_dir)
        directory = bytearray(r.read())
        check(directory[-98:-94]==b'PK\6\6' and directory[-42:-38]==b'PK\6\7' and directory[-22:-18]==b'PK\5\6','unexpected ZIP64 layout')
        cache = bytearray()
        oldcache = bytearray()
        pos = 0
        r.seek(0)
        for old in entries:
            e = copy(old)
            name = e.filename.encode()
            check(r.tell()==old.header_offset and old.flag_bits==0,'unexpected ordering or flags')
            head = bytearray(r.read(30+len(name)))
            check(head[30:]==name and head[28:30]==b'\0\0','unexpected local header')
            oldcache += cache_record(old,r.tell())
            e.header_offset = w.tell()
            extra = pos+46+len(name)
            check(directory[pos:pos+4]==b'PK\1\2' and directory[pos+46:extra]==name and
                  directory[extra:extra+12]==b'\1\0\10\0'+struct.pack('<Q',old.header_offset),'directory mismatch')
            struct.pack_into('<Q',directory,extra+4,e.header_offset)
            if (e.filename in replacements if replacements is not None else name.endswith(b'.cd_list')):
                if replacements is not None:
                    payload=replacements[e.filename]
                if e.compress_type==0:
                    compressed=payload
                else:
                    check(e.compress_type==8,'unsupported compression')
                    compressor = zlib.compressobj(6,zlib.DEFLATED,-15)
                    compressed = compressor.compress(payload)+compressor.flush()
                e.CRC,e.compress_size,e.file_size = zlib.crc32(payload),len(compressed),len(payload)
                meta = struct.pack('<III',e.CRC,e.compress_size,e.file_size)
                head[14:26] = meta
                directory[pos+16:pos+28] = meta
                w.write(head)
                cache += cache_record(e,w.tell())
                w.write(compressed)
                r.seek(old.compress_size,1)
            else:
                w.write(head)
                cache += cache_record(e,w.tell())
                left = old.compress_size
                while left:
                    buf = r.read(min(left,2**20))
                    check(buf,'unexpected EOF')
                    w.write(buf)
                    left -= len(buf)
            pos = extra+12
        check(pos==len(directory)-98 and r.tell()==z.start_dir,'unexpected ZIP padding')
        check(oldcache==Path(str(src)+'.cache').read_bytes(),'stock cache mismatch')
        struct.pack_into('<Q',directory,pos+48,w.tell())
        struct.pack_into('<Q',directory,pos+64,w.tell()+pos)
        w.write(directory)
    with Path(str(target)+'.cache').open('xb') as f:
        f.write(cache)

def build(src, points, folder, version=CURRENT):
    check(src.suffix=='.pak' and src.name.startswith('rb_map_'),'select a campaign map')
    with zipfile.ZipFile(src) as z:
        entry, = [e for e in z.namelist() if e.endswith('.cd_list')]
        raw = z.read(entry)
    scene = Scene(raw)
    check(scene.encode()==raw,'roundtrip failed')
    before = len(scene.actors)
    terrain=surface(src,version)
    key = append_plan(scene,points,terrain)
    payload = scene.encode()
    decoded=Scene(payload)
    metrics=audit(decoded.actors,key,terrain) if terrain else None
    check(decoded.actors == scene.actors,'scene mismatch')
    from recovery import need_space,plain
    import shutil
    plain(folder.absolute())
    folder.parent.mkdir(parents=True,exist_ok=True)
    need_space(folder.parent,src.stat().st_size+64*1024**2)
    folder.mkdir(exist_ok=False)
    try:
        return finish_build(folder,src,payload,version,metrics,key,points,raw,scene,before)
    except BaseException:
        shutil.rmtree(folder)
        raise

def finish_build(folder,src,payload,version,metrics,key,points,raw,scene,before):
    pak = folder/src.name
    write_pair(src,pak,payload)
    check(verify(pak)==payload,'output verification failed')
    result = dict(format=version,audit=metrics,map=src.stem,plan=key,points=points,base_sha256=digest(raw),
                  scene_sha256=digest(payload),actors_added=len(scene.actors)-before,
                  original_plans=raw.count(b'pointLanes = '),verified='archive-only')
    (folder/'manifest.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    return result

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('map',type=Path)
    parser.add_argument('route',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.map,json.loads(args.route.read_text(encoding='utf-8-sig')),args.output),indent=2))
