"""Read-only Storm save inspection. No decompressed payloads or user IDs are logged."""
from i18n_c54 import tr
import hashlib,json,struct,zlib
from autoroad import check
from labpaths import STORM
from pathlib import Path
from recovery import plain

def decode(blob):
    check(len(blob)>=53 and blob[:4]==b'SSF1' and blob[52]==3,'unknown save format')
    size,total=struct.unpack_from('<QQ',blob,4)
    check(size==len(blob)-53 and total<=128*1024**2,'unexpected save size')
    check(hashlib.md5(blob[53:]).hexdigest().encode()==blob[20:52],'incomplete save')
    buf=bytearray()
    pos=53
    while pos<len(blob):
        n,k=struct.unpack_from('<II',blob,pos)
        pos+=8
        check(n<=1048576 and k>0 and pos+k<=len(blob) and len(buf)+n<=total,'bad chunk')
        d=zlib.decompressobj()
        block=d.decompress(blob[pos:pos+k],n+1)
        check(d.eof and not d.unused_data and len(block)==n,'bad chunk content')
        buf.extend(block)
        pos+=k
    check(len(buf)==total,'bad size')
    return json.loads(buf)['SslValue']

def inspect_save(blob,bases=None):
    data=decode(blob)
    controllers=data.get('roadPlanningControllers') or {}
    if bases is None:bases={Path(STORM).stem:2}
    plans=[]
    active=0
    for level,base in bases.items():
        storm=controllers.get(level)
        if storm is None:continue
        check('aiLifeControllerDescs' in storm,'unknown worker format')
        for worker in storm['aiLifeControllerDescs'] or []:
            if worker.get('truckUid') and int(worker['roadPlanIndex'])>=base:
                active+=1
        for plan in (storm.get('roadPlanDescs') or [])[base:]:
            plans.append([section['state'] for section in plan['sectionDescs']])
    return plans,active

def scan(folder):
    """Inspect every CompleteSave under folder. Returns (total_active, unreadable_count)."""
    from profiles_c20 import BASES
    saves=sorted(plain(folder).rglob('CompleteSave'))
    check(saves,'No local campaign save found')
    total_active=0
    unreadable=0
    for i,p in enumerate(saves,1):
        try:
            t=plain(p).stat()
            check(t.st_size<=128*1024**2,'large file')
            plans,active=inspect_save(p.read_bytes(),BASES)
            check(t.st_mtime_ns==p.stat().st_mtime_ns,'save in progress')
            print(tr('存档','Save'),i,tr('模组道路状态','AutoRoad plans'),plans,
                  tr('在途施工车','Active trucks'),active)
            total_active+=active
        except (ValueError,OSError,TypeError,KeyError,AttributeError,struct.error,zlib.error):
            print(tr('存档','Save'),i,tr('无法读取或正在写入，请检查。','is unreadable or changing. Check it manually.'))
            unreadable+=1
    return total_active,unreadable

def report(folder,allow_active=False):
    total_active,unreadable=scan(folder)
    warning=tr('警告：先不要加载此战役。请保留备份，勿直接覆盖或同步存档。',
               'Warning! Keep your backups. Do not reload, overwrite or sync this campaign yet.')
    if unreadable:
        print(warning)
        return False
    if total_active:
        if allow_active:
            print(tr(f'警告：覆盖升级检测到 {total_active} 台在途模组施工车，已完成本地存档完整备份并启用读档安全保护，继续升级。',
                     f'Active AutoRoad trucks: {total_active}. Local saves backed up. Continuing the upgrade with load protection.'))
            return True
        print(warning)
        return False
    print(tr('未检测到在途模组施工车。','No trucks are working on AutoRoad plans.'))
    return True
