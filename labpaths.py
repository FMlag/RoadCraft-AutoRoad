from pathlib import Path
import re
from autoroad import check

HOME=Path(__file__).resolve().parent
SCENES=Path('root/paks/client/default/scenes')
STORM='rb_map_02_storm_aftermath.pak'
BUILD='27055285'
BASE='616530fa590636659df8c4ad34861a17030798d80bd9fdfe1a417d33014447c0'
GAME=Path((HOME/'game-path.txt').read_text(encoding='utf-8-sig').strip()) if (HOME/'game-path.txt').exists() else Path(r'E:\SteamLibrary\steamapps\common\RoadCraft')
MAP=GAME/SCENES/STORM
COPY=HOME/'editor'
EXE=Path('root/bin/pc/Roadcraft - Retail.exe')

def check_build(game=None):
    game=GAME if game is None else game
    check(game.is_absolute() and game.name.lower()=='roadcraft','Select the Steam RoadCraft directory')
    check(not HOME.is_relative_to(game.resolve()),'Keep the lab outside Steam')
    manifest=(game.parent.parent/'appmanifest_2104890.acf').read_text(encoding='utf8')
    check(re.search(r'"buildid"\s+"'+BUILD+r'"',manifest),'Steam build differs')
    check((game/SCENES/STORM).is_file(),'Storm Aftermath missing')

def idle():
    import subprocess
    listing=subprocess.check_output(['tasklist.exe','/FO','CSV','/NH']).lower()
    for exe in [b'roadcraft.exe',b'roadcraft - retail.exe',b'integrationstudio.exe',b'roadcraft modeditor.exe']:
        check(b'"'+exe+b'"' not in listing,'Close RoadCraft and the editor first')
