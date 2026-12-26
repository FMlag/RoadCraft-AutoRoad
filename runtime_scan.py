"""Read-only RoadCraft SSLB v7 method inventory for AutoRoad runtime research."""
from pathlib import Path
import zipfile, re, json, sys, struct

def fields(buf):
    pos = 0
    def varint():
        nonlocal pos
        value = 0
        for shift in range(0,70,7):
            if pos >= len(buf):
                raise ValueError('truncated integer')
            c = buf[pos]
            pos += 1
            value |= (c & 127) << shift
            if c < 128:
                return value
        raise ValueError('oversized integer')
    while pos < len(buf):
        key = varint()
        tag, wire = divmod(key,8)
        if not tag or wire not in (0,1,2,5):
            raise ValueError('unexpected field')
        if wire == 0:
            yield tag,varint()
        else:
            size = varint() if wire==2 else (8 if wire==1 else 4)
            end = pos+size
            if end>len(buf):
                raise ValueError('truncated field')
            yield tag,buf[pos:end]
            pos = end

def methods(raw):
    if raw[:8]!=b'SSLB\x07\x00\x03\x00' or len(raw)<16 or struct.unpack_from('<I',raw,12)[0]!=len(raw)-16:
        raise ValueError('unsupported SSLB header or length')
    entries=list(fields(raw[16:]))
    names=[v for k,v in entries if k==6]
    for k,data in entries:
        if k!=9:continue
        method=dict(fields(data))
        index=dict(fields(method[2]))[1]
        name=names[index].decode()
        words=[word for tag,word in fields(method.get(5,b'')) if tag==1]
        yield name,words

def scan(game):
    folder=game/'root/paks/client/default'
    wanted={'prop_road_plan_container':['DbgInit','OnInitLevel','DbgTerminate'],
            'debug_activate_build_road_window':['EndEdit'],
            'road_plans_manager':['AddPlan','StartCheckingDiscovered'],
            'road_plan_unit':['RequestUpdateForSection','InitRoadPlan']}
    report={}
    with zipfile.ZipFile(folder/'default_ssl.pak') as z, zipfile.ZipFile(folder/'default_non_retail_resources.pak') as other:
        names={n:arc for arc in (other,z) for n in arc.namelist() if n.endswith('.sslbin')}
        report['release_count']=sum(n.endswith('_release.sslbin') for n in names)
        for group,targets in wanted.items():
            for kind in ['debug','release']:
                key=group+'_'+kind
                files=[n for n in names if n.endswith('/'+key+'.sslbin')]
                if not files:
                    report[key]='absent'
                    continue
                file,=files
                inventory={}
                for name,words in methods(names[file].read(file)):
                    if name in targets:
                        inventory.setdefault(name,[]).append([len(words),hex(words[-1]) if words else None])
                if set(inventory)!=set(targets):
                    raise ValueError('Missing method in '+file)
                report[group+'_'+kind]=inventory
    with zipfile.ZipFile(folder/'default_non_retail_resources.pak') as z:
        src=[n for n in z.namelist() if n.endswith('.ssc')]
        report['source_count']=len(src)
        report['calls']={}
        for n in src:
            matches=re.findall(rb'\.AddPlan\s*\(|\.CreateRoadWithPoints\s*\(|\.DbgInit\s*\(\s*points|new\s+RoadPlan\s*\(',z.read(n))
            if matches:report['calls'][Path(n).stem]=[m.decode() for m in matches]
    return report

if __name__=='__main__':
    game=Path(sys.argv[1]) if len(sys.argv)>1 else Path('game-path.txt').read_text(encoding='utf-8-sig').strip()
    print(json.dumps(scan(Path(game)),sort_keys=True))
