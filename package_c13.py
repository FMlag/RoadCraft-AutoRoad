"""Bundle only source, instructions and local launchers. No game data."""
import zipfile
from pathlib import Path
from hashlib import sha256

FILES='i18n_c54 takeover_c51 rescue_ui_c51 permissions_c46 tab_c45 defer_c45 room_c37 map_panel_c42 sand_c36 glow_c35 panel_c34 marks_c33 settings_c32 follow_c30 tracks_c30 key_c26 mouse_c25 ux_c24 catalog_c20 profiles_c20 sync_c20 supply_c19 controls_c19 zones_c19 steam_c13 trial_c14 preview_c14 manage_c15 hazard_c16 relay_c16 trial_c132 trial_c13 trial_c121 trial_c12 corridor_c12 smart_c11 trial_c10 relay_c10 save_c10 steam_c9 trial_c9 trial_c83 trial_c82 trial_c8 trial_campaign trial_ssl runtime_scan autoroad route_audit terrain labpaths recovery'.split()
def bundle(path):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.write('C20.1.md','AutoRoad-C20.1/C20.1.md')
        z.write('C20.md','AutoRoad-C20.1/C20.md')
        z.writestr('AutoRoad-C20.1/map-name.txt','02\r\n')
        z.writestr('AutoRoad-C20.1/road-names.txt','\r\n'*8)
        z.write('C19.md','AutoRoad-C20.1/C19.md')
        z.write('LENGTH-C12.md','AutoRoad-C20.1/LENGTH-C12.md')
        for f in FILES:
            z.write(f+'.py','AutoRoad-C20.1/'+f+'.py')
        for i,action in enumerate(['check','manual','relay','status','restore','manualtext','relaytext','forcerestore','test','coop','play'],1):
            cmd=f'''@echo off
setlocal
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
"C:\\Python314\\python.exe" -X utf8 -B steam_c13.py {action}
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Check the warning above before continuing.
pause
exit /b %rc%
'''
            for free in (False,True):
                if free and action in ('status','restore','forcerestore','coop','play'):continue
                prefix='Free-' if free else ''
                content=cmd.replace('steam_c13.py '+action,'steam_c13.py '+action+' --free') if free else cmd
                z.writestr(f'AutoRoad-C20.1/{prefix}{i}-{action.title()}.cmd',content.replace('\n','\r\n').encode())
    print(path,sha256(path.read_bytes()).hexdigest())

if __name__=='__main__':bundle(Path('AutoRoad-C20.1.zip'))
