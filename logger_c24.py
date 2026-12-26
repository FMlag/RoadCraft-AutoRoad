"""Record what AutoRoad reports while RoadCraft runs, then pack a report the player can send.

The mod writes one short line per action to the game's window caption. This tool reads that
caption from outside. It opens no game memory, injects nothing and sends nothing anywhere.
"""
import json,os,platform,re,sys,time,zipfile
from pathlib import Path
import i18n_c54 as i18n

EXE='Roadcraft - Retail.exe'
MARK='RoadCraft AutoRoad'
VERSION=i18n.DISPLAY_VERSION
ISSUES_URL=i18n.ISSUES_URL
DISPLAY_VERSION=i18n.DISPLAY_VERSION
POLL,CHECK=.02,.25              # seconds between captions, and between response checks
STALL=.15                       # seconds without an answer worth a line
KEEP=12                         # logs of each kind left on disk
SMALL=2*1024**2
YAML_LIMIT=256*1024
SSLDMP_LIMIT=5
PTS_DIR_NAME='RoadCraft PTS'
YAML_FIELD_LIMIT=240
YAML_KEYS=(
    ('time',('time','timestamp','crash_time','datetime','date')),
    ('is_gpu_crash',('is_gpu_crash','gpu_crash')),
    ('message',('message','error_message','crash_message','reason')),
    ('active scene',('active_scene','scene','level','map')),
    ('gpu_name',('gpu_name','gpu','adapter_name','adapter','video_card')),
)
ALERTS=(
    ('Start failed',re.compile(r'\bStart failed\b',re.I)),
    ('No progress',re.compile(r'\bNo progress\b',re.I)),
    ('rejected slot',re.compile(r'\brejected slot\b',re.I)),
    ('skipped progress slot',re.compile(r'\bskipped progress slot\b',re.I)),
    ('member road unconfirmed',re.compile(r'\bmember road unconfirmed\b',re.I)),
    ('mailbox',re.compile(r'\bmailbox\b',re.I)),
    ('dispatch ignored',re.compile(r'\bdispatch ignored\b',re.I)),
    ('rings error',re.compile(r'\brings (?:broken|unknown)\b',re.I)),
    ('rescue failed',re.compile(r'\brescue failed\b',re.I)),
    ('rescue timeout',re.compile(r'\brescue timeout\b',re.I)),
    ('rescue rejected',re.compile(r'\brescue rejected\b',re.I)),
    ('rescue reclaim failed',re.compile(r'\brescue reclaim failed\b',re.I)),
)
MAP_RE=re.compile(r'\bmap=([A-Za-z0-9_.-]+)')

def stamp(t):return time.strftime('%Y%m%d-%H%M%S',time.localtime(t))

def parse_lang(value):
    if not isinstance(value,str):raise ValueError('Unsupported language')
    head=value.strip().lower().replace('_','-').split('-',1)[0]
    if head not in ('zh','en'):raise ValueError(f'Unsupported language: {value}')
    return head

def parse_cli(argv):
    """Parse optional --lang en|zh from logger CLI arguments."""
    lang=None
    it=iter(argv)
    for tok in it:
        if tok=='--lang':
            try:lang=parse_lang(next(it))
            except StopIteration:raise ValueError('Missing value for --lang')
        elif tok.startswith('--lang='):
            lang=parse_lang(tok.split('=',1)[1])
        else:
            raise ValueError(f'Unknown argument: {tok}')
    if lang is None:
        env=os.environ.get('AUTOROAD_LANG')
        lang=i18n.normalize(env) if env else 'zh'
    return lang

def alert_kinds(text):
    """Return matching alert category names for a MOD caption body."""
    found=[name for name,pat in ALERTS if pat.search(text)]
    e=re.search(r'(?:^|\s)e=(\d+)',text)
    if e and e[1]!='0':found.append('e!=0')
    return found

def scan_logs(folder,limit=KEEP):
    """Summarize maps visited and alert counts from recent game-*.log files."""
    maps,seen,counts=[],set(),{}
    if not folder.is_dir():return maps,counts
    for p in sorted(folder.glob('game-*.log'))[-limit:]:
        try:text=p.read_text(encoding='utf-8',errors='replace')
        except OSError:continue
        for line in text.splitlines():
            parts=line.split(None,2)
            if len(parts)<3:continue
            _,kind,body=parts
            if kind=='MOD':
                for m in MAP_RE.findall(body):
                    if m not in seen:seen.add(m);maps.append(m)
                for name in alert_kinds(body):counts[name]=counts.get(name,0)+1
            elif kind in ('STALL','OPEN','ERROR'):
                counts[kind]=counts.get(kind,0)+1
    return maps,counts

class Windows:
    """The few Win32 calls needed. Query rights only."""
    def __init__(self):
        import ctypes
        from ctypes import wintypes as w
        self.c,self.w=ctypes,w
        k,u=ctypes.WinDLL('kernel32',use_last_error=True),ctypes.WinDLL('user32',use_last_error=True)
        class Entry(ctypes.Structure):
            _fields_=[('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),('heap',ctypes.c_size_t),('module',w.DWORD),
                      ('threads',w.DWORD),('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),('exe',w.WCHAR*260)]
        class Memory(ctypes.Structure):
            _fields_=[('size',w.DWORD),('faults',w.DWORD)]+[(f'm{i}',ctypes.c_size_t) for i in range(8)]
        self.Entry,self.Memory=Entry,Memory
        self.callback=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        def sig(dll,name,result,*args):
            fn=getattr(dll,name);fn.restype,fn.argtypes=result,args
            return fn
        P=ctypes.POINTER
        self.snapshot=sig(k,'CreateToolhelp32Snapshot',w.HANDLE,w.DWORD,w.DWORD)
        self.first=sig(k,'Process32FirstW',w.BOOL,w.HANDLE,P(Entry))
        self.next=sig(k,'Process32NextW',w.BOOL,w.HANDLE,P(Entry))
        self.close=sig(k,'CloseHandle',w.BOOL,w.HANDLE)
        self.openp=sig(k,'OpenProcess',w.HANDLE,w.DWORD,w.BOOL,w.DWORD)
        self.code=sig(k,'GetExitCodeProcess',w.BOOL,w.HANDLE,P(w.DWORD))
        self.wait=sig(k,'WaitForSingleObject',w.DWORD,w.HANDLE,w.DWORD)
        self.memory_=sig(k,'K32GetProcessMemoryInfo',w.BOOL,w.HANDLE,P(Memory),w.DWORD)
        self.enum=sig(u,'EnumWindows',w.BOOL,self.callback,w.LPARAM)
        self.owner=sig(u,'GetWindowThreadProcessId',w.DWORD,w.HWND,P(w.DWORD))
        self.visible=sig(u,'IsWindowVisible',w.BOOL,w.HWND)
        self.is_window=sig(u,'IsWindow',w.BOOL,w.HWND)
        self.text=sig(u,'GetWindowTextW',ctypes.c_int,w.HWND,w.LPWSTR,ctypes.c_int)
        self.send=sig(u,'SendMessageTimeoutW',ctypes.c_ssize_t,w.HWND,w.UINT,w.WPARAM,w.LPARAM,w.UINT,w.UINT,P(ctypes.c_size_t))
        self.handle=None
    def find(self):
        snap=self.snapshot(2,0)
        if snap in (None,self.c.c_void_p(-1).value):return None
        try:
            e=self.Entry();e.size=self.c.sizeof(e)
            ok=self.first(snap,self.c.byref(e))
            while ok:
                if e.exe.lower()==EXE.lower():return e.pid
                ok=self.next(snap,self.c.byref(e))
        finally:self.close(snap)
    def attach(self,pid):
        self.handle=self.openp(0x1000|0x100000,False,pid)      # QUERY_LIMITED_INFORMATION, SYNCHRONIZE
        return bool(self.handle)
    def alive(self,pid):
        return self.wait(self.handle,0)==258 if self.handle else self.find()==pid
    def exitcode(self):
        value=self.w.DWORD()
        code=value.value if self.handle and self.code(self.handle,self.c.byref(value)) else None
        if self.handle:self.close(self.handle)
        self.handle=None
        return code
    def window(self,pid):
        found=[]
        def visit(h,_):
            owner=self.w.DWORD()
            self.owner(h,self.c.byref(owner))
            if owner.value==pid and self.visible(h) and self.title(h):found.append(h)
            return True
        self.enum(self.callback(visit),0)
        return next((h for h in found if self.title(h).startswith(MARK)),found[0] if found else None)
    def valid(self,h):return bool(h and self.is_window(h))
    def title(self,h):
        buf=self.c.create_unicode_buffer(1024)
        self.text(h,buf,1024)
        return buf.value
    def answers(self,h):
        out=self.c.c_size_t()
        return bool(self.send(h,0,0,0,2,500,self.c.byref(out)))
    def memory(self):
        m=self.Memory();m.size=self.c.sizeof(m)
        return m.m1//1024**2 if self.handle and self.memory_(self.handle,self.c.byref(m),m.size) else None

class Recorder:
    def __init__(self,api,out,clock=time.time,sleep=time.sleep,show=print,lang=None):
        self.api,self.out,self.clock,self.sleep,self.show=api,out,clock,sleep,show
        self.lang=i18n.normalize(lang) if lang is not None else i18n.current()
        self.last=self.title=''
        self.number=None
        self.lines=self.missed=self.stalls=0
        self.short,self.began=False,clock()
        self.open=None              # work announced and not yet reported back
    def write(self,kind,text,echo=False):
        t=self.clock()
        line=f'{time.strftime("%H:%M:%S",time.localtime(t))}.{int(t%1*1000):03d} {kind:<6} {text}'
        self.out.write(line+'\n')
        self.out.flush()
        self.lines+=1
        if echo:self.show(line)
    def caption(self,title):
        if title==self.title:return
        self.title=title
        if not title.startswith(MARK):
            self.write('WINDOW',title)
            return
        m=re.search(r'\| #(\d+) ([<>])',title)
        if m:
            n=int(m[1])
            # Each new draft counts from one again. Only a jump forward means a lost line.
            # A result normally replaces its own start line before anyone can see it.
            lost=0 if self.number is None else n-self.number-1-(m[2]=='<')
            if lost>0:
                self.missed+=lost
                self.write('MISSED',str(lost))
            self.number=n
            self.open=(title,self.clock()) if m[2]=='>' else None
        body=title[len(MARK)+1:]
        alerts=alert_kinds(body)
        self.write('MOD',body,bool(alerts))
    def run(self,wait=7200):
        """Returns the exit code of the game, or None when it never appeared or is unknown."""
        end=self.clock()+wait
        while (pid:=self.api.find()) is None:
            if self.clock()>end:
                self.write('END','game not started')
                return None
            self.sleep(1)
        self.write('GAME',f'pid {pid} query rights {self.api.attach(pid)}',True)
        self.show(
            'Connected to RoadCraft. Recording is active. Play normally; diagnostics will be packed after you exit the game.'
            if self.lang=='en' else
            '已连接游戏，正在记录。请正常游玩，退出游戏后会自动整理。'
        )
        self.began=self.clock()
        h=None
        checked=beat=busy=0
        valid_fn=getattr(self.api,'valid',None)
        while self.api.alive(pid):
            now=self.clock()
            if h is None or now-beat>=60:
                h=self.api.window(pid) or h
            if now-beat>=60:
                beat=now
                self.write('ALIVE',f'memory {self.api.memory()} MB, {self.lines} lines, {self.stalls} stalls')
            if h is not None:
                title=self.api.title(h)
                if not title and valid_fn is not None and not valid_fn(h):
                    h=self.api.window(pid)
                    busy=0
                    if h is not None:
                        self.write('WINDOW','reattached')
                        title=self.api.title(h)
                if h is not None:
                    self.caption(title)
                if h is not None and now-checked>=CHECK:
                    ok=self.api.answers(h)
                    checked=self.clock()
                    took=checked-now
                    if not ok and valid_fn is not None and not valid_fn(h):
                        h=self.api.window(pid)
                        busy=0
                        if h is not None:
                            self.write('WINDOW','reattached')
                            self.caption(self.api.title(h))
                    elif not ok:
                        if not busy:self.write('STALL','window stopped answering. Last: '+(self.title or '-'))
                        busy=busy or now
                    elif busy or took>=STALL:
                        self.stalls+=1
                        self.write('SLOW',f'{(checked-(busy or now))*1000:.0f} ms. Last: '+(self.title or '-'))
                        busy=0
            self.sleep(POLL)
        code=self.api.exitcode()
        if self.open:self.write('OPEN','work never finished: '+self.open[0],True)
        if busy:self.write('STALL','still not answering when the game ended')
        self.write('END',f'exit code {"unknown" if code is None else hex(code)}, missed {self.missed}, stalls {self.stalls}',True)
        return code

def redact(text):
    """User folders and Steam account numbers never leave the PC."""
    text=re.sub(r'(?i)((?:[\\/]|\\\\)Users(?:\\\\|[\\/]))[^\\/"\r\n]+?(?=[\\/"\r\n]|\'(?:$|[\s,;)\]}])|$)',lambda m:m[1]+'<user>',text)
    return re.sub(r'\b7656\d{13}\b','<steam>',re.sub(r'(?i)((?:storage|steam)(?:\\\\|[\\/])user(?:\\\\|[\\/]))\d+',lambda m:m[1]+'<steam>',text))

def pts_folder(user):
    """Return sibling RoadCraft PTS folder for a Saber/RoadCraftGame user path."""
    return None if user is None else Path(user).parent/PTS_DIR_NAME

def _norm_yaml_key(key):
    key=re.sub(r'([a-z0-9])([A-Z])',r'\1_\2',key.strip())
    return re.sub(r'[\s_-]+','_',key).lower().strip('_')

def _strip_json_comma(val):
    s=val.strip()
    if not s.endswith(','):return s
    head=s[:-1].rstrip()
    if len(head)>=2 and head[0]==head[-1] and head[0] in ('"',"'"):return head
    if head and head[0] not in ('"',"'"):return head
    return s

def _clean_yaml_val(val,unquote=True):
    val=val.strip()
    if unquote and len(val)>=2 and val[0]==val[-1] and val[0] in ('"',"'"):
        q=val[0]
        if q=='"':
            try:
                decoded=json.loads(val)
                val=decoded if isinstance(decoded,str) else val[1:-1].replace(r'\"','"').replace(r'\\','\\')
            except ValueError:
                val=val[1:-1].replace(r'\"','"').replace(r'\\','\\')
        else:
            val=val[1:-1].replace("''","'")
    val=re.sub(r'\s+',' ',val).strip()
    if val.lower() in ('','~','null','none'):return ''
    val=redact(val)
    if len(val)>YAML_FIELD_LIMIT:val=val[:YAML_FIELD_LIMIT-3]+'...'
    return val

def parse_error_yaml(text):
    """Parse Saber RoadCraft PTS error.yaml (JSON-first with YAML/truncated-JSON fallback)."""
    raw={}
    body=text.lstrip('\ufeff')
    parsed_json=False
    try:
        obj=json.loads(body)
    except (ValueError, RecursionError):
        obj=None
    if isinstance(obj,dict):
        parsed_json=True
        for k,v in obj.items():
            if not isinstance(k,str) or v is None or isinstance(v,(list,dict)):continue
            key=_norm_yaml_key(k)
            if not key:continue
            if isinstance(v,bool):val='true' if v else 'false'
            elif isinstance(v,(int,float,str)):val=_clean_yaml_val(str(v),unquote=False)
            else:continue
            if val and key not in raw:raw[key]=val
    if not parsed_json:
        lines=body.splitlines()
        i=0
        while i<len(lines):
            line=lines[i]
            i+=1
            stripped=line.strip()
            if not stripped or stripped.startswith('#') or stripped in ('---','...','{','}','[',']'):continue
            m=re.match(r'^(\s*)["\']?([A-Za-z0-9_ .-]+?)["\']?\s*:\s*(.*)$',line)
            if not m:continue
            indent,key,rest=len(m[1]),_norm_yaml_key(m[2]),m[3].strip()
            if not key:continue
            if rest in ('|','|-','|+','>','>-','>+'):
                block=[]
                while i<len(lines):
                    nxt=lines[i]
                    if nxt.strip()=='':
                        block.append('');i+=1;continue
                    nindent=len(nxt)-len(nxt.lstrip(' \t'))
                    if nindent<=indent:break
                    block.append(nxt.strip());i+=1
                val=_clean_yaml_val(' '.join(x for x in block if x))
            else:
                rest=_strip_json_comma(rest)
                if rest in ('[','{','[]','{}'):continue
                val=_clean_yaml_val(rest)
            if val and key not in raw:raw[key]=val
    out={}
    for label,aliases in YAML_KEYS:
        out[label]=next((raw[a] for a in aliases if a in raw),'')
    return out

def _pts_reports(pts):
    if pts is None:return []
    reports=Path(pts)/'client'/'reports'
    if not reports.is_dir():return []
    found=[p for p in reports.glob('report_*/error.yaml') if p.is_file()]
    if not found:found=[p for p in reports.rglob('error.yaml') if p.is_file()]
    rows=[]
    for p in found:
        try:s=p.stat()
        except OSError:continue
        rows.append((s.st_mtime_ns,s.st_mtime,s.st_size,p))
    rows.sort(key=lambda x:(x[0],x[3].as_posix()),reverse=True)
    return rows

def _pts_ssldumps(pts):
    if pts is None:return []
    dumps=Path(pts)/'client'/'ssl_crash_dump'
    if not dumps.is_dir():return []
    rows=[]
    for p in dumps.rglob('*.ssldmp'):
        if not p.is_file():continue
        try:s=p.stat()
        except OSError:continue
        rows.append((s.st_mtime_ns,s.st_mtime,s.st_size,p))
    rows.sort(key=lambda x:(x[0],x[3].as_posix()),reverse=True)
    return rows

def native_crash_summary(pts):
    """Safely summarize the latest RoadCraft PTS error.yaml and recent .ssldmp files."""
    if pts is None:return 'none'
    pts=Path(pts)
    if not pts.is_dir():return 'none'
    reports=_pts_reports(pts)
    dumps=_pts_ssldumps(pts)
    if not reports and not dumps:return 'none'
    lines=[]
    if reports:
        _,mtime,_,latest=reports[0]
        rel=latest.relative_to(pts).as_posix()
        try:
            with latest.open('r',encoding='utf-8-sig',errors='replace') as f:
                fields=parse_error_yaml(f.read(YAML_LIMIT))
        except OSError as e:
            fields={'time':'','is_gpu_crash':'','message':f'unreadable ({type(e).__name__})','active scene':'','gpu_name':''}
        tline=stamp(mtime)+(f' (yaml: {fields["time"]})' if fields.get('time') else '')
        lines.append(f'latest report: {rel}')
        lines.append(f'time: {tline}')
        for k in ('is_gpu_crash','message','active scene','gpu_name'):
            lines.append(f'{k}: {fields.get(k) or "unknown"}')
    else:
        lines.append('latest report: none')
    if dumps:
        shown=dumps[:SSLDMP_LIMIT]
        hdr=f'recent ssldmp ({len(shown)}):' if len(dumps)<=SSLDMP_LIMIT else f'recent ssldmp ({len(shown)} of {len(dumps)}):'
        lines.append(hdr)
        for _,mtime,size,p in shown:
            lines.append(f'  {p.relative_to(pts).as_posix()} {size} {stamp(mtime)}')
    else:
        lines.append('recent ssldmp: none')
    return redact('\n  '.join(['',*lines]))

def crash_files(user,game,pts=None):
    """List crash artifacts from RoadCraftGame, game dir, and RoadCraft PTS (metadata only)."""
    rows=[]
    for base in (user,game):
        if base is None or not base.is_dir():continue
        for p in base.rglob('*'):
            if re.search(r'crash|\.(ssl)?dmp$|^error\.yaml$',p.name,re.I) and p.is_file() and p.suffix.lower()!='.pak':
                try:s=p.stat()
                except OSError:continue
                rows.append((s.st_mtime_ns,f'{p.relative_to(base).as_posix()} {s.st_size} {stamp(s.st_mtime)}'))
    pts_base=Path(pts) if pts is not None else pts_folder(user)
    if pts_base is not None and pts_base.is_dir():
        for sub in (pts_base/'client'/'reports',pts_base/'client'/'ssl_crash_dump'):
            if not sub.is_dir():continue
            for p in sub.rglob('*'):
                if re.search(r'crash|\.(ssl)?dmp$|^error\.yaml$',p.name,re.I) and p.is_file() and p.suffix.lower()!='.pak':
                    try:s=p.stat()
                    except OSError:continue
                    rel=f'{PTS_DIR_NAME}/{p.relative_to(pts_base).as_posix()}'
                    rows.append((s.st_mtime_ns,f'{rel} {s.st_size} {stamp(s.st_mtime)}'))
    rows.sort(key=lambda x:(x[0],x[1]))
    listed=[text for _,text in rows[-40:]]
    return redact('\n  '.join(['listed only, not included',*listed])) if listed else 'none'

def prune(folder,pattern):
    for p in sorted(folder.glob(pattern))[:-KEEP]:p.unlink(missing_ok=True)

def folders():
    local=Path(os.environ['LOCALAPPDATA'])
    root=local/'RoadCraft-AutoRoad-C13'
    return root,local/'Saber/RoadCraftGame'

def desktop():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders') as key:
            p=Path(winreg.QueryValueEx(key,'Desktop')[0])
        if p.is_dir():return p
    except (ImportError,OSError):pass
    return None

def summary(root,user,game,pts=None):
    """Every part on its own: a broken install is exactly when a report is needed."""
    pts_dir=Path(pts) if pts is not None else pts_folder(user)
    out=[f'AutoRoad {VERSION} report {time.strftime("%Y-%m-%d %H:%M:%S %z")}',
         f'feedback: {ISSUES_URL}',
         f'system {platform.system()} {platform.release()} {platform.version()} {platform.machine()} cpu {os.cpu_count()}']
    def part(name,fn):
        try:
            v=fn()
            s=str(v)
            out.append(f'{name}:{s}' if s.startswith('\n') else f'{name}: {s}')
        except Exception as e:out.append(f'{name}: unavailable, {type(e).__name__} {e}')
    def record():
        m=json.loads((root/'active.json').read_text(encoding='utf-8'))
        keys=('edition','level','build','other')+(('lang',) if 'lang' in m else ())
        return ' '.join(f'{k}={m.get(k)}' for k in keys)
    def resources():
        from steam_c9 import hashes,EXTENDED_PAIR,PAIR
        m=json.loads((root/'active.json').read_text(encoding='utf-8'))
        targets=EXTENDED_PAIR if m.get('other') else PAIR
        return ', '.join(k.name+('=mod' if h==b else '=stock' if h==a else '=UNKNOWN')
                         for k,h,a,b in zip(targets,hashes(game,targets),m['stock'],m['mod']))
    def build():
        text=(game.parent.parent/'appmanifest_2104890.acf').read_text(encoding='utf8')
        return re.findall(r'"buildid"\s+"(\d+)"',text)
    def saves():
        from save_c10 import inspect_save
        from profiles_c20 import BASES
        rows=[]
        for p in sorted((user/'storage/steam/user').rglob('CompleteSave')):
            plans,active=inspect_save(p.read_bytes(),BASES)
            rows.append(f'{len(plans)} roads, surface states {plans}, {active} trucks assigned')
        return rows or 'none'
    maps_seen,recent=scan_logs(root/'logs')
    _,latest=scan_logs(root/'logs',1)
    def alerts(counts):
        return ', '.join(f'{k}={v}' for k,v in sorted(counts.items())) or 'none'
    part('installed',record);part('steam build',build);part('resources',resources)
    part('interrupted upgrade',lambda:(root/'upgrade.json').exists())
    part('maps seen',lambda:', '.join(maps_seen) if maps_seen else 'none')
    part('latest alerts',lambda:alerts(latest))
    part('recent alerts',lambda:alerts(recent))
    part('saves',saves)
    part('native crash summary',lambda:native_crash_summary(pts_dir))
    part('crash files',lambda:crash_files(user,game,pts_dir))
    return redact('\n'.join(out)+'\n')

def export(root,user,game,target=None,now=None,pts=None,lang=None):
    folder=root/'logs'
    folder.mkdir(parents=True,exist_ok=True)
    use_lang=i18n.normalize(lang) if lang is not None else i18n.current()
    tag='diag' if use_lang=='en' else '诊断'
    target=(target or desktop() or folder)/f'AutoRoad-{VERSION}-{tag}-{stamp(now or time.time())}.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        def text(name,value):z.writestr(name,redact(value).encode('utf-8'))
        text('summary.txt',summary(root,user,game,pts=pts))
        for pattern in ('game-*.log','setup-*.log'):
            for p in sorted(folder.glob(pattern))[-KEEP:]:text('logs/'+p.name,p.read_text(encoding='utf-8',errors='replace'))
        names=root/'road-names.txt'
        if names.is_file():text('road-names.txt',names.read_text(encoding='utf-8-sig',errors='replace'))
        # The game's own text logs, wherever this build puts them.
        n=0
        for base in (user,game/'root/bin/pc' if game else None):
            if base is None or not base.is_dir():continue
            for p in sorted(base.rglob('*.log'),key=lambda p:p.stat().st_mtime,reverse=True):
                if n<8 and p.is_file() and p.stat().st_size<=SMALL:
                    text(f'game/{n}-{p.name}',p.read_text(encoding='utf-8',errors='replace'))
                    n+=1
    return target

def record_banner(lang=None):
    use_lang=i18n.normalize(lang) if lang is not None else i18n.current()
    if use_lang=='en':
        return (
            f'AutoRoad {VERSION} Game Logger\n'
            f'Beta build · Co-op tested with 2 players only\n\n'
            f'1. Keep this window open (you may minimize it)\n'
            f'2. Launch RoadCraft from Steam as usual\n'
            f'3. Note the time and what happened if an issue occurs\n'
            f'4. After you exit the game, a diagnostics .zip will be saved to your Desktop\n'
            f'5. Report issues (attach the diagnostics .zip): {ISSUES_URL}\n\n'
            f'Reads only the game window caption and process status; nothing is uploaded.\n'
            f'Waiting for RoadCraft to start...'
        )
    return (
        f'AutoRoad {VERSION}日志记录\n'
        f'公开测试版 · 多人仅实测 2 人联机正常\n\n'
        f'1. 保持这个窗口打开，可以最小化\n'
        f'2. 从 Steam 正常启动 RoadCraft\n'
        f'3. 遇到问题时记下时间和当时的操作\n'
        f'4. 退出游戏后，诊断包会自动生成到桌面\n'
        f'5. 如遇问题请附带桌面诊断 .zip 到 GitHub 反馈：{ISSUES_URL}\n\n'
        f'只读取游戏窗口标题和运行状态，不会上传任何内容。\n'
        f'等待游戏启动……'
    )

def exit_hint(lang=None):
    use_lang=i18n.normalize(lang) if lang is not None else i18n.current()
    if use_lang=='en':
        return f'Recording finished. If you hit any issue, attach the exported diagnostics .zip at {ISSUES_URL}'
    return f'日志记录已结束。如遇问题，请附带导出的诊断 .zip 前往反馈：{ISSUES_URL}'

def record(root,lang=None):
    use_lang=i18n.normalize(lang) if lang is not None else i18n.current()
    folder=root/'logs'
    folder.mkdir(parents=True,exist_ok=True)
    prune(folder,'game-*.log')
    path=folder/f'game-{stamp(time.time())}.log'
    print(record_banner(use_lang),flush=True)
    with path.open('w',encoding='utf-8') as out:
        r=Recorder(Windows(),out,lang=use_lang)
        r.write('START',f'recorder {VERSION} {platform.version()} lang={use_lang}')
        try:r.write('SETUP',(lambda m:f'{m.get("edition")} {m.get("level")}')(json.loads((root/'active.json').read_text(encoding='utf-8'))))
        except (OSError,ValueError):r.write('SETUP','no installation record')
        try:
            # Steam often replaces the first process within seconds. The real game comes next.
            while True:
                if r.run(7200 if not r.short else 120)!=0 or r.clock()-r.began>=30:break
                r.short=True
        except KeyboardInterrupt:r.write('END','stopped by the player')
        except Exception as e:
            r.write('ERROR',f'{type(e).__name__}: {e}',True)
            raise
    print(exit_hint(use_lang),flush=True)

if __name__=='__main__':
    record(folders()[0],lang=parse_cli(sys.argv[1:]))
