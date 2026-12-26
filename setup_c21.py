"""Transactional Windows manager. CLI arguments accept action/map/mode/free plus --lang and --shortcut."""
import json,os,re,shutil,subprocess,sys,tempfile,time,traceback,uuid,zipfile
from pathlib import Path
import i18n_c54 as i18n
import steam_c9 as st
from catalog_c20 import LIMIT as ROAD_LIMIT
from steam_c13 import resources,guarded_restore
from profiles_c20 import ALL,LEVELS,guard
from labpaths import BUILD,EXE,SCENES
from autoroad import check
from recovery import plain,exclusive,need_space

VERSION=i18n.DISPLAY_VERSION
DISPLAY_VERSION=i18n.DISPLAY_VERSION
ISSUES_URL=i18n.ISSUES_URL
BETA_NOTICE_EN=f'Beta build · Co-op tested with 2 players only · Report issues: {ISSUES_URL}'
BETA_NOTICE_ZH=f'公开测试版 · 多人仅实测 2 人联机正常 · 问题反馈：{ISSUES_URL}'
MODES=('manual','relay','test','coop')
MODE_NAMES=('手动派工 · 普通','自动车队 · 普通','自动车队 · 简单','联机增强 · 房主控制难度')
MODE_NAMES_EN=('Manual Dispatch · Normal','Auto Crew · Normal','Auto Crew · Easy','Co-op Enhanced · Host Controls Difficulty')
OLD_MODES={'manualtext':'manual','relaytext':'relay'}      # up to C31
# What the menu in the game starts with: crew, carry, sand, roads. Co-op uses the relay defaults.
STARTS=dict(manual=(False,False,False,True),relay=(True,False,False,True),test=(True,True,True,True))
CHOICES=(ALL,*LEVELS)           # the installer's map list
INSTALL,CHECK,RESTORE,RECORD,EXPORT=range(5)
TARGETS=st.EXTENDED_PAIR
LAUNCHER_NAME='AutoRoad-Launcher.exe'
SHORTCUT_NAME='AutoRoad-记录日志启动.lnk'
SHORTCUT_NAME_EN='AutoRoad - Launch with Log.lnk'
SHORTCUT_NAMES=(SHORTCUT_NAME,SHORTCUT_NAME_EN)
RECORD_BAT_NAME='AutoRoad-Record-Log.bat'
DONE=[]                         # finished steps, the last one is named when something fails

def _use_lang(lang=None):
    return i18n.normalize(lang) if lang is not None else i18n.current()

def beta_notice(lang=None):
    return BETA_NOTICE_EN if _use_lang(lang)=='en' else BETA_NOTICE_ZH

def mode_names(lang=None):
    return MODE_NAMES_EN if _use_lang(lang)=='en' else MODE_NAMES

def shortcut_name(lang=None):
    return SHORTCUT_NAME_EN if _use_lang(lang)=='en' else SHORTCUT_NAME

def parse_lang(value):
    if not isinstance(value,str):raise ValueError('Unsupported language')
    head=value.strip().lower().replace('_','-').split('-',1)[0]
    if head not in ('zh','en'):raise ValueError(f'Unsupported language: {value}')
    return head

def parse_cli(argv):
    """Split positional args and optional --lang en|zh, --shortcut 0|1."""
    pos=[]
    lang=None
    shortcut=0
    it=iter(argv)
    for tok in it:
        if tok=='--lang':
            try:lang=parse_lang(next(it))
            except StopIteration:raise ValueError('Missing value for --lang')
        elif tok.startswith('--lang='):
            lang=parse_lang(tok.split('=',1)[1])
        elif tok=='--shortcut':
            try:val=next(it)
            except StopIteration:raise ValueError('Missing value for --shortcut')
            check(val in ('0','1'),'Invalid shortcut option')
            shortcut=int(val)
        elif tok.startswith('--shortcut='):
            val=tok.split('=',1)[1]
            check(val in ('0','1'),'Invalid shortcut option')
            shortcut=int(val)
        elif tok.startswith('--'):
            raise ValueError(f'Unknown option: {tok}')
        else:
            pos.append(tok)
    if lang is None:
        env=os.environ.get('AUTOROAD_LANG')
        lang=i18n.normalize(env) if env else 'zh'
    return pos,lang,shortcut

def step(text,lang=None):
    DONE.append(text)
    mark='Done' if _use_lang(lang)=='en' else '完成'
    print(time.strftime('%H:%M:%S'),mark,text,flush=True)

# Part of the original message, what it means, what to do about it.
ADVICE=[
 ('Close RoadCraft and the editor','游戏或编辑器还在运行','完全退出 RoadCraft 和编辑器后重试'),
 ('AutoRoad is busy','另一个 AutoRoad 窗口正在工作','关闭其他 AutoRoad 窗口后重试'),
 ('Steam build differs','游戏版本不是 '+BUILD,'这个版本只支持该构建，请等待模组更新，不要强行安装'),
 ('New build. AutoRoad disabled','游戏已更新，模组已自动停用并备份存档','等待支持新版本的模组'),
 ('Steam replaced the mod','Steam 更新或校验替换了模组文件','在 Steam 里验证游戏文件完整性，再重新安装'),
 ('Partial Steam update','Steam 更新只完成了一部分','在 Steam 里验证游戏文件完整性，再重新安装'),
 ('Modified resources','游戏文件被其他模组或程序改过','先停用其他模组，再到 Steam 验证文件完整性'),
 ('unknown game update or another mod','游戏文件被更新或其他模组改过，为避免损坏没有覆盖','到 Steam 验证文件完整性'),
 ('Unknown input binding','按键文件被其他模组改过','停用修改按键的模组后重试'),
 ('Protected areas already modified','地形保护被其他模组改过','停用类似 Free Roads 的模组后重试'),
 ('unexpected game module','游戏脚本与支持的版本不一致','验证游戏文件完整性，并停用其他模组'),
 ('Specify Steam RoadCraft directory','没有找到唯一的 RoadCraft 安装位置','确认游戏通过 Steam 安装在本机'),
 ('Storm Aftermath missing','游戏地图文件不完整','在 Steam 里验证游戏文件完整性'),
 ('No active installation','当前没有安装 AutoRoad','不需要还原'),
 ('Stop all AutoRoad trucks','还有车辆在 AutoRoad 道路上施工，或存档无法读取','进游戏让车辆停工、保存并退出，再还原'),
 ('Snapshot has active','还有车辆在 AutoRoad 道路上施工','进游戏让车辆停工、保存并退出，再还原'),
 ('No local campaign save','没有找到本机战役存档','先进入一次战役并保存退出'),
 ('No Steam campaign save','没有找到本机战役存档','先进入一次战役并保存退出'),
 ('Campaign folder unavailable','没有找到本机战役存档目录','先进入一次战役并保存退出'),
 ('Campaign changed during','存档正在变化','等 Steam 云同步结束后重试'),
 ('save files changed','存档正在变化','等 Steam 云同步结束后重试'),
 ('Not enough free space','磁盘空间不足','清理空间后重试'),
 ('Invalid road name','道路名称不符合要求','每个名称最多 24 字，不能含 < > { } %'),
 ('Too many road labels',f'道路名称超过 {ROAD_LIMIT} 行',f'删到 {ROAD_LIMIT} 行以内'),
 ('No usable map','没有一张地图的文件与支持的版本一致','在 Steam 里验证游戏文件完整性，并停用地图模组'),
 ('Unknown map road inventory','地图里的原版道路数量与支持的版本不一致','验证游戏文件完整性，并停用地图模组'),
 ('Unexpected redirection','目录是链接或被重定向，为安全起见已停止','把游戏放在普通目录后重试'),
 ('hared','游戏文件是共享链接，为安全起见已停止','验证游戏文件完整性后重试'),
 ('ackup','备份校验没有通过','不要删除备份目录，请导出诊断包'),
 ('ollback','恢复上一次中断的安装时没有通过校验','不要删除备份目录，请导出诊断包'),
 ('recovery','存在无法自动处理的中断安装','不要删除备份目录，请导出诊断包'),
]

ADVICE_EN=[
 ('Close RoadCraft and the editor','RoadCraft or its editor is still running','Close RoadCraft and the editor completely, then try again'),
 ('AutoRoad is busy','Another AutoRoad window is currently running','Close other AutoRoad windows and try again'),
 ('Steam build differs','Game build does not match '+BUILD,'This release only supports that build; wait for a mod update instead of forcing install'),
 ('New build. AutoRoad disabled','The game updated, so AutoRoad disabled itself and backed up saves','Wait for a compatible AutoRoad update'),
 ('Steam replaced the mod','Steam update or file verification replaced mod files','Verify game files in Steam, then install AutoRoad again'),
 ('Partial Steam update','Steam update only partially completed','Verify game files in Steam, then install AutoRoad again'),
 ('Modified resources','Game files were modified by another mod or tool','Disable other mods, verify game files in Steam, and retry'),
 ('unknown game update or another mod','Game files changed unexpectedly and were not overwritten','Verify game files in Steam'),
 ('Unknown input binding','Input bindings were modified by another mod','Disable keybinding mods and try again'),
 ('Protected areas already modified','Terrain protection zones were modified by another mod','Disable mods such as Free Roads and try again'),
 ('unexpected game module','Game scripts do not match the supported build','Verify game files in Steam and disable other mods'),
 ('Specify Steam RoadCraft directory','Could not locate a unique Steam RoadCraft installation','Make sure RoadCraft is installed locally via Steam'),
 ('Storm Aftermath missing','Game map files are incomplete','Verify game files in Steam'),
 ('No active installation','AutoRoad is not currently installed','Nothing needs to be restored'),
 ('Stop all AutoRoad trucks','Trucks are still active on AutoRoad plans or saves are unreadable','Stop all AutoRoad trucks in-game, save and exit, then restore'),
 ('Snapshot has active','Trucks are still active on AutoRoad plans','Stop all AutoRoad trucks in-game, save and exit, then restore'),
 ('No local campaign save','No local campaign save was found','Enter a campaign once, save, and exit first'),
 ('No Steam campaign save','No local campaign save was found','Enter a campaign once, save, and exit first'),
 ('Campaign folder unavailable','Campaign save folder was not found','Enter a campaign once, save, and exit first'),
 ('Campaign changed during','Save files changed during backup','Wait for Steam Cloud sync to finish and retry'),
 ('save files changed','Save files changed during backup','Wait for Steam Cloud sync to finish and retry'),
 ('Not enough free space','Not enough free disk space','Free up disk space and try again'),
 ('Invalid road name','Road names contain invalid characters or exceed 24 chars','Keep each name <= 24 chars without < > { } %'),
 ('Too many road labels',f'Road names exceed {ROAD_LIMIT} lines',f'Keep at most {ROAD_LIMIT} lines'),
 ('No usable map','No map matched the supported build','Verify game files in Steam and disable map mods'),
 ('Unknown map road inventory','Stock road count does not match the supported build','Verify game files in Steam and disable map mods'),
 ('Unexpected redirection','Game directory is a symlink or junction and was blocked for safety','Move the game to a normal folder and retry'),
 ('hared','Game files are hardlinked/shared and were blocked for safety','Verify game files in Steam and retry'),
 ('ackup','Backup verification failed','Do not delete the backup folder; export diagnostics'),
 ('ollback','Rollback verification failed after an interrupted install','Do not delete the backup folder; export diagnostics'),
 ('recovery','An interrupted installation requires manual review','Do not delete the backup folder; export diagnostics'),
]

def explain(e,lang=None):
    use_lang=_use_lang(lang)
    text=str(e)
    if use_lang=='en':
        for part,what,todo in ADVICE_EN:
            if part in text:return f'{what}. {todo}.'
        if isinstance(e,PermissionError):return 'A file is in use or not writable. Close the game, Steam downloads, and antivirus scans, then try again.'
        if isinstance(e,UnicodeDecodeError):return 'The road names file is not UTF-8 encoded. Save it as UTF-8 in Notepad and retry.'
        if isinstance(e,FileNotFoundError):return 'A required file is missing. Verify game files in Steam and try again.'
        if text and not re.search('[\u4e00-\u9fff]',text):return text.rstrip('.')+'.'
        return f'Unexpected error ({type(e).__name__}). Use "Export Diagnostics" and report it at {ISSUES_URL}.'
    for part,what,todo in ADVICE:
        if part in text:return f'{what}。{todo}。'
    if re.search('[\u4e00-\u9fff]',text):return text.rstrip('。')+'。'
    if isinstance(e,PermissionError):return '文件被占用或没有写入权限。关闭游戏、Steam 下载和杀毒软件扫描后重试。'
    if isinstance(e,UnicodeDecodeError):return '道路名称文件不是 UTF-8 编码。用记事本另存为 UTF-8 后重试。'
    if isinstance(e,FileNotFoundError):return '缺少需要的文件。在 Steam 里验证游戏文件完整性后重试。'
    return f'遇到未预料的问题（{type(e).__name__}）。请选择“导出诊断包”并发给开发者。'

EDITION=re.compile(r'(?P<version>C\d+(?:\.\d+)*|v\d+\.\d+\.\d+(?:-beta)?)-(?P<free>free-)?(?P<mode>\w+)')


def parse(record):
    """Map, mode and free flag of an installation. Editions before C21 did not store the map."""
    m=EDITION.fullmatch(record.get('edition',''))
    codes=[k for k,v in (*LEVELS.items(),(ALL,ALL)) if v==record.get('level')]
    mode=m and OLD_MODES.get(m['mode'],m['mode'])
    return codes[0] if codes else None,mode if mode in MODES else None,bool(m and m['free'])

def label(code,mode=None,lang=None):
    if _use_lang(lang)=='en':
        if mode=='coop' and code==ALL:return 'Maps 02–14'
        return f'All {len(LEVELS)} Maps' if code==ALL else f'Map {code or "Unknown"}'
    if mode=='coop' and code==ALL:return '02–14 图'
    return f'全部 {len(LEVELS)} 张地图' if code==ALL else f'{code or "未知"} 图'

def probe(lang=None):
    """What is installed (map, mode, free, lang) and what to preselect (pick): all maps, unless a single
    map was chosen when all of them were already on offer."""
    use_lang=_use_lang(lang)
    is_en=use_lang=='en'
    found=dict(map=0,pick=0,mode=0,free=0,installed=0,known=0,lang='')
    try:
        game=plain(st.locate())
        manifest=(game.parent.parent/'appmanifest_2104890.acf').read_text(encoding='utf8')
        build=(re.findall(r'"buildid"\s+"(\d+)"',manifest) or ['Unknown' if is_en else '未知'])[0]
        if is_en:
            text=f'Found game build {build}'+('' if build==BUILD else f' (only {BUILD} supported)')
        else:
            text=f'已找到游戏 {build}'+('' if build==BUILD else f'（只支持 {BUILD}）')
    except Exception:
        text='Steam RoadCraft not found' if is_en else '没有找到 Steam 版 RoadCraft'
    try:
        record=read(Path(os.environ['LOCALAPPDATA'])/'RoadCraft-AutoRoad-C13/active.json')
        code,mode,free=parse(record)
        found.update(installed=1,free=int(free),lang=i18n.normalize(record.get('lang','zh')))
        if code:found['map']=CHOICES.index(code)
        version=EDITION.fullmatch(record['edition'])['version']
        if mode=='coop' or version.startswith('v') or int(version[1:].split('.')[0])>=32:found['pick']=found['map']
        if mode:found['mode']=MODES.index(mode)
        found['known']=int(bool(code and mode))
        names=mode_names(use_lang)
        if is_en:
            text+=f' · Installed {version} · {label(code,mode,use_lang)} · '+(names[MODES.index(mode)] if mode else 'Unknown mode')+(' · Free Construction' if free else '')
        else:
            text+=f' · 已装 {version} · {label(code,mode,use_lang)} · '+(names[MODES.index(mode)] if mode else '未知模式')+(' · 自由施工' if free else '')
    except FileNotFoundError:
        text+=' · Not installed' if is_en else ' · 尚未安装'
    except Exception:
        text+=' · Install record unreadable' if is_en else ' · 安装记录无法读取'
    return {**found,'text':text}

def names_file(root):
    root.mkdir(exist_ok=True)
    path=plain(root/'road-names.txt')
    if not path.exists():path.write_text('\n'*ROAD_LIMIT,encoding='utf-8-sig')
    return path

def _vbs_quote(text):
    return '"'+str(text).replace('"','""')+'"'

def find_record_target(lang='zh',base_dir=None,python_exe=None):
    """Locate AutoRoad-Record-Log.bat in the portable directory, or fall back to python + logger_c24.py."""
    use_lang=_use_lang(lang)
    base=Path(base_dir).resolve() if base_dir is not None else Path(__file__).resolve().parent
    for cand in (base/RECORD_BAT_NAME,base.parent/RECORD_BAT_NAME):
        if cand.is_file():
            return cand,f'--lang {use_lang}',cand.parent
    py=Path(python_exe) if python_exe is not None else Path(sys.executable)
    if py.name.lower()=='pythonw.exe' and py.with_name('python.exe').is_file():
        py=py.with_name('python.exe')
    return py,f'-X utf8 -B "{base/"logger_c24.py"}" --lang {use_lang}',base

def build_shortcut_vbs(lnk_path,target,arguments,working_dir,description):
    return '\r\n'.join([
        'Set sh = CreateObject("WScript.Shell")',
        f'Set sc = sh.CreateShortcut({_vbs_quote(lnk_path)})',
        f'sc.TargetPath = {_vbs_quote(target)}',
        f'sc.Arguments = {_vbs_quote(arguments)}',
        f'sc.WorkingDirectory = {_vbs_quote(working_dir)}',
        f'sc.Description = {_vbs_quote(description)}',
        'sc.Save',
    ])+'\r\n'

def create_record_shortcut(lang='zh',desktop_dir=None,base_dir=None,runner=None,python_exe=None):
    """Create an optional Desktop .lnk shortcut pointing to AutoRoad-Record-Log.bat without any custom .exe."""
    import logger_c24
    use_lang=_use_lang(lang)
    desk=Path(desktop_dir) if desktop_dir is not None else logger_c24.desktop()
    if desk is None:return None
    desk.mkdir(parents=True,exist_ok=True)
    lnk_path=desk/shortcut_name(use_lang)
    target,arguments,working_dir=find_record_target(use_lang,base_dir=base_dir,python_exe=python_exe)
    desc=('Launch AutoRoad game logger for RoadCraft' if use_lang=='en'
          else '启动 AutoRoad 游戏日志记录工具')
    script=build_shortcut_vbs(lnk_path,target,arguments,working_dir,desc)
    run_fn=runner or subprocess.run
    fd,vbs_name=tempfile.mkstemp(prefix='autoroad-lnk-',suffix='.vbs')
    os.close(fd)
    vbs_path=Path(vbs_name)
    try:
        # UTF-16LE with BOM ensures WScript handles Unicode shortcut paths on all Windows locales.
        vbs_path.write_bytes(b'\xff\xfe'+script.encode('utf-16-le'))
        run_fn(['wscript.exe','//B','//Nologo',str(vbs_path)],check=True)
    finally:
        vbs_path.unlink(missing_ok=True)
    return lnk_path

def cleanup_launcher(root,desktop_dir=None):
    """Remove all Desktop logging shortcuts (EN & ZH) and legacy launcher copy on restore."""
    import logger_c24
    removed=[]
    desk=Path(desktop_dir) if desktop_dir is not None else logger_c24.desktop()
    targets=[Path(root)/LAUNCHER_NAME]
    if desk is not None:
        targets=[*(desk/name for name in SHORTCUT_NAMES),*targets]
    for p in targets:
        try:
            if p.is_file() or p.is_symlink():
                p.unlink()
                removed.append(p)
        except OSError:
            pass
    return removed

def read(path):
    return json.loads(plain(path).read_text(encoding='utf-8'))

def write(path,data):
    temp=path.with_name(uuid.uuid4().hex+'.tmp')
    temp.write_text(json.dumps(data,indent=2),encoding='utf-8')
    os.replace(temp,plain(path))

def directory(root,key):
    check(uuid.UUID(key).hex==key,'Invalid backup identifier')
    return plain(root/key)

def recover(game,root,idle):
    pending=plain(root/'upgrade.json')
    if not pending.exists():return
    tx=read(pending)
    check(tx['game']==str(game) and tx['build']==BUILD,'Recovery context mismatch')
    backup=directory(root,tx['backup'])
    active=plain(root/'active.json')
    old=tx['previous']
    new=read(backup/'manifest.json')
    current=read(active) if active.exists() else None
    check(current in (old,new),'Installation changed during recovery')
    now=st.hashes(game,TARGETS)
    if current==new and now==new['mod']:
        pending.unlink()
        return
    prev=tx['hashes']
    check(len(prev)==len(new['mod'])==len(TARGETS),'Incomplete recovery data')
    for i,k in enumerate(TARGETS):
        check(now[i] in (prev[i],new['mod'][i]),'Unexpected resource during rollback')
        check(st.sha(backup/'prior'/k.name)==prev[i],'Damaged rollback copy')
    idle()
    for i,k in enumerate(TARGETS):
        if now[i]!=prev[i]:st.replace_file(backup/'prior'/k.name,game/k,now[i])
    check(st.hashes(game,TARGETS)==prev,'Rollback incomplete')
    if old is not None:write(active,old)
    else:active.unlink(missing_ok=True)
    pending.unlink()

def extract(source,target):
    """The few files of a map the build reads. A whole map package is far larger."""
    from profiles_c20 import NEEDED
    with zipfile.ZipFile(source) as a,zipfile.ZipFile(target,'w') as b:
        for k in a.namelist():
            if k.endswith(NEEDED):b.writestr(k,a.read(k))

def stage(game,root,saves,code,mode,free,*,dry=False,idle=st.idle,lang=None):
    """Returns the changed resources and the maps that had to be left out."""
    use_lang=_use_lang(lang)
    is_en=use_lang=='en'
    with i18n.language(use_lang):
        check(code in CHOICES and mode in MODES,'Unknown mode or map')
        check(mode!='coop' or (not free and code!='01'),
              'Co-op requires All Maps (02–14) or a single map from 02 to 14, and cannot use Free Construction'
              if is_en else '联机请选择全部或 02 至 14 图，不能使用自由施工')
        active=plain(root/'active.json')
        old=read(active) if active.exists() else None
        before=st.hashes(game,TARGETS)
        originals=list(before)
        sources=[game/k for k in TARGETS]
        if old is not None:
            check(old['build']==BUILD and old['game']==str(game),
                  'Installation metadata mismatch' if is_en else '安装记录不匹配')
            n=4 if old.get('other') else 2
            check(len(old['stock'])==n and before[:n]==old['mod'],
                  'Existing game files changed; verify installation before upgrading' if is_en else '现有资源发生变化，请先核对安装记录')
            prev=directory(root,old['backup'])
            sources[:n]=[prev/k.name for k in TARGETS[:n]]
            originals[:n]=old['stock']
        check(all(plain(game/k).stat().st_nlink==1 for k in TARGETS),'Shared or redirected game files')
        check([st.sha(p) for p in sources]==originals,'Stock backup damaged' if is_en else '原版备份损坏')
        codes=list(LEVELS) if code==ALL else [code]
        if mode=="coop":codes=[k for k in codes if k!="01"]
        scenes=[game/SCENES/(LEVELS[k]+'.pak') for k in codes]
        check(code==ALL or plain(scenes[0]).is_file(),'Selected map is not installed' if is_en else '所选地图未安装')
        size=sum(p.stat().st_size for p in sources)
        need_space(root,size*4+(game/st.DEBUG).stat().st_size+len(codes)*64*1024**2)
        if not dry:need_space(game,size*2)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            tmp=Path(tmp)
            stock=tmp/'RoadCraft'
            (stock/SCENES).mkdir(parents=True)
            for k,src in zip(TARGETS,sources):shutil.copyfile(src,stock/k)
            shutil.copyfile(game/st.DEBUG,stock/st.DEBUG)
            for scene in scenes:
                try:extract(plain(scene),stock/SCENES/scene.name)
                except (OSError,zipfile.BadZipFile,RuntimeError) as e:
                    if code!=ALL:raise
                    (stock/SCENES/scene.name).unlink(missing_ok=True)
                    print('Map package unreadable:',scene.name,type(e).__name__,e)
            check(st.hashes(stock,TARGETS)==originals,'Staging failed')
            step('Verified stock files' if is_en else '核对原版文件',use_lang)
            print('Building and verifying map' if is_en else '正在构建并校验地图',code,mode,f'lang={use_lang}',flush=True)
            left=[]
            # With the menu every build carries the crew code. The settings decide what runs.
            changed=resources(stock,tmp/st.PAK.name,True,True,free,mode=='coop',
                              codes,STARTS.get(mode,STARTS['relay']),left)
            outputs=[tmp/k.name for k in TARGETS]
            if not free:
                outputs[2:]=[stock/k for k in TARGETS[2:]]
            after=[st.sha(p) for p in outputs]
            step('Built and verified resources' if is_en else '构建并校验资源',use_lang)
            if dry:return changed,left
            check(st.hashes(game,TARGETS)==before,
                  'Game files changed during build' if is_en else '构建期间游戏资源发生变化')
            backup=root/uuid.uuid4().hex
            backup.mkdir()
            (backup/'prior').mkdir()
            for k in TARGETS:
                shutil.copyfile(stock/k,backup/k.name)
                shutil.copyfile(game/k,backup/'prior'/k.name)
            check([st.sha(backup/k.name) for k in TARGETS]==originals,'Stock backup mismatch')
            check([st.sha(backup/'prior'/k.name) for k in TARGETS]==before,'Rollback backup mismatch')
            st.save_backup(backup,saves)
            from save_c10 import report
            upgrading=old is not None
            if is_en:
                save_err='Save is unreadable or being written; check saves before upgrading' if upgrading else 'Stop all AutoRoad trucks, save and exit before installing'
            else:
                save_err='存档损坏或正在写入，请检查后再升级' if upgrading else '请先停止模组施工车辆并保存退出'
            check(report(backup/'steam-user',allow_active=upgrading),save_err)
            record=dict(game=str(game),backup=backup.name,build=BUILD,other=True,stock=originals,
                        edition=VERSION+'-'+('free-' if free else '')+mode,level=LEVELS.get(code,ALL),
                        lang=use_lang,left=left,mod=after,changes=changed)
            write(backup/'manifest.json',record)
            step('Backed up stock files and saves' if is_en else '备份原版文件和存档',use_lang)
            idle()
            check(st.files(saves)==read(backup/'saves.json'),
                  'Save files changed during backup; wait for sync to finish' if is_en else '存档有变动，请等待同步完成')
            check(st.hashes(game,TARGETS)==before,
                  'Game files changed before install' if is_en else '游戏文件已变动')
            pending=plain(root/'upgrade.json')
            check(not pending.exists(),'Pending recovery')
            write(pending,dict(game=str(game),build=BUILD,previous=old,backup=backup.name,hashes=before))
            try:
                for i,k in enumerate(TARGETS):
                    if before[i]!=after[i]:st.replace_file(outputs[i],game/k,before[i])
                check(st.hashes(game,TARGETS)==after,'Installation incomplete')
                write(active,record)
                pending.unlink()
            except BaseException:
                recover(game,root,idle)
                raise
            shutil.rmtree(backup/'prior',ignore_errors=True)
            step('Replaced game resources' if is_en else '替换游戏资源',use_lang)
            print('Backup directory' if is_en else '备份目录',backup)
            DONE.append(backup)
            return changed,left

def main(args):
    check(os.name=='nt','Windows Steam only')
    pos,lang,shortcut=parse_cli(args)
    is_en=lang=='en'
    check(len(pos)==4,'Invalid selection')
    action,index,kind,free=map(int,pos)
    check(0<=index<len(CHOICES) and 0<=kind<len(MODES) and free in (0,1) and action in range(5),'Invalid selection')
    with i18n.language(lang):
        if action==EXPORT:
            import logger_c24
            root,user=logger_c24.folders()
            try:game=plain(st.locate())
            except Exception:game=None
            out=logger_c24.export(root,user,game,lang=lang)
            if is_en:
                return f'Diagnostics exported: {out}. Contains logs, install state, and road progress summary (no saves or account IDs). Report issues: {ISSUES_URL}'
            return f'诊断包已生成：{out}。包含日志、安装状态和道路进度摘要，不含存档和账号。如遇问题请前往反馈：{ISSUES_URL}'
        code=CHOICES[index]
        game=plain(st.locate())
        check((game/EXE).is_file(),'RoadCraft executable not found' if is_en else '未找到 RoadCraft')
        local=Path(os.environ['LOCALAPPDATA'])
        saves=local/'Saber/RoadCraftGame/storage/steam/user'
        root=plain(local/'RoadCraft-AutoRoad-C13')
        root.mkdir(exist_ok=True)
        with exclusive(root):
            st.idle()
            step('Confirmed game is closed' if is_en else '确认游戏已关闭',lang)
            if action==1:check(not (root/'upgrade.json').exists(),
                               'Interrupted upgrade detected; run Install or Restore first' if is_en else '存在中断升级，请先运行安装或还原')
            else:recover(game,root,st.idle)
            if action==0:guard(game,root,saves)
            st.check_build(game)
            if action==2:
                guarded_restore(game,root,saves)
                cleanup_launcher(root)
                if is_en:
                    return f'Stock files restored. Current saves were backed up to {root}. Already paved terrain is not reverted.'
                return f'原版资源已还原。当前存档已备份到 {root}，已铺的地形不会复原。'
            for version in ('9','10','11','12','12.1'):
                check(not (local/f'RoadCraft-AutoRoad-C{version}/active.json').exists(),
                      'Please restore legacy experimental version first' if is_en else '请先还原旧实验版')
            home=Path(__file__).resolve().parent
            (home/'map-name.txt').write_text('02' if code==ALL else code,encoding='utf-8')
            names=plain(root/'road-names.txt')
            if names.is_file():shutil.copyfile(names,home/'road-names.txt')
            def recheck():
                st.idle()
                st.check_build(game)
            _,left=stage(game,root,saves,code,MODES[kind],bool(free),dry=action==1,idle=recheck,lang=lang)
            if is_en:
                note='' if not left else f' Note: maps {", ".join(left)} are missing or differ from the supported build and were skipped.'
                if action==1:return 'Check passed without modifying game files.'+note
                sc_note=''
                if shortcut:
                    try:
                        lnk=create_record_shortcut(lang=lang)
                        if lnk is not None:sc_note=f' Desktop shortcut created: {lnk}.'
                    except Exception as e:
                        print('Desktop shortcut skipped:',type(e).__name__,e,flush=True)
                return (f'Install complete: {label(code,MODES[kind],lang)} · {MODE_NAMES_EN[kind]}'
                        +(' · Free Construction' if free else '')
                        +f'.{note}{sc_note} Backup saved to {DONE[-1]}. '
                        +f'To restore stock files, run AutoRoad Setup again and choose Restore Stock. ({BETA_NOTICE_EN})')
            note='' if not left else f'注意：{"、".join(left)} 图的文件缺失或与支持的版本不同，这些图里模组不工作。'
            if action==1:return '检查通过，没有修改游戏。'+note
            sc_note=''
            if shortcut:
                try:
                    lnk=create_record_shortcut(lang=lang)
                    if lnk is not None:sc_note=f'已创建桌面录日志快捷方式：{lnk}。'
                except Exception as e:
                    print('创建桌面快捷方式已跳过：',type(e).__name__,e,flush=True)
            return (f'安装完成：{label(code,MODES[kind],lang)} · {MODE_NAMES[kind]}'
                    +(' · 自由施工' if free else '')
                    +f'。{note}{sc_note}备份在 {DONE[-1]}。要恢复原版，请再次运行本程序并选择“还原原版”。')

def result(text):
    Path(__file__).with_name('result.txt').write_bytes(text.encode('utf-16-le'))

class Tee:
    def __init__(self,*streams):self.streams=[x for x in streams if x]
    def write(self,text):
        for x in self.streams:x.write(text)
        return len(text)
    def flush(self):
        for x in self.streams:x.flush()

def logged(args):
    """Run one action. Everything printed and any traceback also goes to a log on disk."""
    from logger_c24 import folders,prune,stamp
    try:
        _,lang,_=parse_cli(args)
    except Exception:
        lang='zh'
    folder=folders()[0]/'logs'
    log=None
    try:
        folder.mkdir(parents=True,exist_ok=True)
        prune(folder,'setup-*.log')
        log=(folder/f'setup-{stamp(time.time())}.log').open('a',encoding='utf-8')
    except OSError:pass                     # a missing log must never stop a restore
    old=sys.stdout,sys.stderr
    sys.stdout,sys.stderr=Tee(old[0],log),Tee(old[1],log)
    try:
        print(f'AutoRoad {VERSION}',time.strftime('%Y-%m-%d %H:%M:%S'),'args',*args,sys.version.split()[0],flush=True)
        print(beta_notice(lang),flush=True)
        text=main(args)
        print('OK',text,flush=True)
        return 0,text
    except Exception as e:
        traceback.print_exc()
        last=next((x for x in reversed(DONE) if isinstance(x,str)),None)
        if lang=='en':
            text=explain(e,lang)+(f' Completed up to: {last}.' if last else '')+('' if log is None else ' Detailed log saved; use "Export Diagnostics" to share a report.')
        else:
            text=explain(e,lang)+(f' 已完成到：{last}。' if last else '')+('' if log is None else ' 详细记录已保存，可选择“导出诊断包”。')
        print('FAILED',text,flush=True)
        return 1,text
    finally:
        sys.stdout,sys.stderr=old
        if log:log.close()

if __name__=='__main__':
    if sys.argv[1:2]==['probe']:
        _,lang,_=parse_cli(sys.argv[2:])
        lines=['[probe]',*(f'{k}={v}' for k,v in probe(lang=lang).items())]
        Path(__file__).with_name('probe.ini').write_text('\r\n'.join(lines)+'\r\n',encoding='utf-16')
    elif sys.argv[1:]==['names']:
        from logger_c24 import folders
        os.startfile(names_file(folders()[0]))
    else:
        code,text=logged(sys.argv[1:])
        result(text)
        sys.exit(code)
