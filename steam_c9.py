"""Install/restore a pair of resources. Never start Steam or the game."""
import argparse,hashlib,json,os,shutil,tempfile,uuid,zipfile
from pathlib import Path
from autoroad import check,verify,write_pair
from labpaths import GAME,SCENES,check_build,idle,BUILD,EXE
from recovery import plain,exclusive,need_space
from trial_c9 import modules,PINS,EXPECTED

PAK=SCENES.parent/'default_ssl.pak'
CACHE=Path(str(PAK)+'.cache')
PAIR=(PAK,CACHE)
OTHER=PAK.with_name('default_other.pak')
EXTENDED_PAIR=PAIR+(OTHER,Path(str(OTHER)+'.cache'))
DEBUG=PAK.parent/'default_non_retail_resources.pak'

def sha(p):
    with plain(p).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def files(folder):
    return {str(p.relative_to(folder)):sha(p) for p in plain(folder).rglob('*') if plain(p).is_file()}

def build(game,out,extra=(),generate=modules):
    with zipfile.ZipFile(game/PAK) as release,zipfile.ZipFile(game/DEBUG) as debug:
        src,paths={},{}
        for key in [*PINS,*EXPECTED,*extra]:
            d=key.endswith('_debug')
            z=debug if d else release
            path,=[n for n in z.namelist() if n.endswith('/'+key+('.sslbin' if d else '_release.sslbin'))]
            src[key]=z.read(path)
            paths[key]=path
        changes={paths[k]:v for k,v in generate(src).items()}
        write_pair(game/PAK,out,None,replacements=changes)
        verify(out,archive_only=True)
        with zipfile.ZipFile(out) as new:
            check(release.namelist()==new.namelist(),'inventory changed')
            for n in new.namelist():
                check(new.read(n)==(changes[n] if n in changes else release.read(n)),'bad build '+n)
    return list(changes)

def save_backup(root,source):
    snap=files(source)
    check(snap and any(Path(k).name=='CompleteSave' for k in snap),'No Steam campaign save')
    target=root/'steam-user'
    shutil.copytree(source,target)
    check(files(target)==snap==files(source),'save files changed during backup')
    (root/'saves.json').write_text(json.dumps(snap,indent=2))
    print('Local backup verified:',target,len(snap))

def replace_file(source,target,expected):
    check(sha(target)==expected and target.stat().st_nlink==1,'resource changed or shared')
    with tempfile.NamedTemporaryFile(dir=target.parent,prefix='.c9-',delete=False) as temp:
        path=Path(temp.name)
    try:
        # Keep the original timestamps. Content checks still use hashes.
        times=target.stat()
        shutil.copyfile(source,path)
        check(sha(source)==sha(path) and sha(target)==expected,'copy mismatch')
        os.utime(path,ns=(times.st_atime_ns,times.st_mtime_ns))
        os.replace(path,target)
    finally:
        path.unlink(missing_ok=True)

def hashes(game,targets=PAIR):
    return [sha(game/k) for k in targets]

def restore(game,root):
    m=json.loads(plain(root/'active.json').read_text())
    check(m['game']==str(game) and m['build']==BUILD and
          uuid.UUID(m['backup']).hex==m['backup'],'backup mismatch')
    backup=plain(root/m['backup'])
    targets=EXTENDED_PAIR if m.get('other') is True else PAIR
    check(len(m['stock'])==len(m['mod'])==len(targets),'Invalid resource inventory')
    current=hashes(game,targets)
    for i,k in enumerate(targets):
        check(current[i] in (m['stock'][i],m['mod'][i]),'unknown game update or another mod, refusing overwrite')
        check(sha(backup/k.name)==m['stock'][i],'original backup damaged')
    for i,k in enumerate(targets):
        if current[i]!=m['stock'][i]:
            replace_file(backup/k.name,game/k,current[i])
    check(hashes(game,targets)==m['stock'],'restore failed')
    (root/'active.json').unlink()
    print('Stock scripts restored. Saved games unchanged. Backup:',backup)

def install(game,root,saves,check_idle,builder=build,edition='C9',*,other=False):
    targets=EXTENDED_PAIR if other else PAIR
    active=plain(root/'active.json')
    check(not active.exists(),'Already installed or interrupted. Restore first.')
    stock=hashes(game,targets)
    check(all((game/k).stat().st_nlink==1 for k in targets),'shared game resource')
    backup=root/uuid.uuid4().hex
    backup.mkdir()
    for k in targets:
        shutil.copyfile(game/k,backup/k.name)
    check([sha(backup/k.name) for k in targets]==stock,'backup failed')
    save_backup(backup,saves)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        out=Path(tmp)/PAK.name
        changed=builder(game,out)
        mod=[sha(Path(tmp)/k.name) for k in targets]
        check_idle()
        check(hashes(game,targets)==stock,'game files changed')
        record=dict(other=other,edition=edition,game=str(game),build=BUILD,backup=backup.name,stock=stock,mod=mod,changes=changed)
        manifest=backup/'manifest.json'
        manifest.write_text(json.dumps(record,indent=2))
        pending=backup/'pending'
        shutil.copyfile(manifest,pending)
        os.replace(pending,active)
        try:
            for i,k in enumerate(targets):
                replace_file(Path(tmp)/k.name,game/k,stock[i])
            check(hashes(game,targets)==mod,'installation failed')
        except BaseException:
            restore(game,root)
            raise
    print(edition,'installed. Game not started. Backup:',backup)

def locate():
    import winreg,re
    if Path(__file__).with_name('game-path.txt').exists():
        return GAME
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as key:
        root=Path(winreg.QueryValueEx(key,'SteamPath')[0])
    libs={root}
    vdf=root/'steamapps/libraryfolders.vdf'
    if vdf.exists():
        libs.update(Path(x.replace(chr(92)*2,chr(92))) for x in
                    re.findall(r'"path"\s+"([^"]+)"',vdf.read_text(encoding='utf8')))
    games=[lib/'steamapps/common/RoadCraft' for lib in libs
           if (lib/'steamapps/appmanifest_2104890.acf').exists() and
              (lib/'steamapps/common/RoadCraft'/EXE).exists()]
    check(len(games)==1,'Specify Steam RoadCraft directory in game-path.txt')
    return games[0]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['check','install','restore'])
    action=parser.parse_args().action
    check(os.name=='nt','Windows Steam only')
    game=plain(locate())
    check_build(game)
    print('Steam RoadCraft:',game)
    check((game/EXE).is_file(),'Missing RoadCraft executable')
    local=Path(os.environ['LOCALAPPDATA'])
    root=plain(local/'RoadCraft-AutoRoad-C9')
    root.mkdir(exist_ok=True)
    with exclusive(root):
        idle()
        if action=='restore':
            restore(game,root)
            return
        need_space(root,(game/PAK).stat().st_size*3)
        if action=='check':
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                print('Verified:',build(game,Path(tmp)/PAK.name))
        else:
            need_space(game,(game/PAK).stat().st_size*2)
            install(game,root,local/'Saber/RoadCraftGame/storage/steam/user',idle)

if __name__=='__main__':
    main()
