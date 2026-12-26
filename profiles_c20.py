"""One map per install, validated against the installed scene and the Steam manifest."""
import json,re,zipfile
from pathlib import Path
from autoroad import check,Scene
from labpaths import BUILD,SCENES,STORM
from catalog_c20 import Catalog,road_names
from tracks_c30 import surroundings,middle

HERE=Path(__file__).resolve().parent
LEVELS={p.split('_')[2]:p for p in """
rb_map_01_storm_preparation rb_map_02_storm_aftermath rb_map_03_incommunicado
rb_map_04_salt_mines rb_map_05_dam_break rb_map_06_sinkholes rb_map_07_rail_failure
rb_map_08_contamination rb_map_09_sand_storm rb_map_10_geothermal rb_map_11_spring_renewal
rb_map_12_autumn_finds rb_map_13_summer_drought rb_map_14_sandy_delta
""".split()}
BASES=dict(zip(LEVELS.values(),(0,2,3,3,5,3,2,5,5,3,2,3,4,2),strict=True))

def selected(directory=HERE):
    path=directory/'map-name.txt'
    value=path.read_text(encoding='utf-8-sig').strip() if path.exists() else '02'
    level=LEVELS.get(value.zfill(2),value)
    check(level in BASES,'Select a campaign map from 01 to 14')
    return level

def profile(game,free=False,network=False,directory=HERE):
    level=selected(directory)
    with zipfile.ZipFile(game/SCENES/(level+'.pak')) as archive:
        def read(suffix):
            name,=[k for k in archive.namelist() if k.endswith(suffix)]
            return archive.read(name)
        cd=read('.cd_list')
        base=sum(b'__type = "road_plan_container";' in actor.desc for actor in Scene(cd).actors)
        check(base==BASES[level],'Unknown map road inventory')
        check(not network or (base and not free),'Co-op requires stock protections and a stock road')
        try:heights=read('_terrain_height_map_ovr_2.pct_mip')
        except ValueError:heights=None
        if heights is not None and len(heights)!=1536**2*2:heights=None
        boxes,roads,graph=surroundings(cd,read('.dom_list'),heights,free)
        print('Road network: nodes',len(graph.nodes),'breaks',graph.broken,'led around',graph.mended,
              'heights','read' if heights else 'MISSING, breaks unknown','centre',middle(cd))
    return Catalog(level,base,road_names(directory/'road-names.txt'),network,True,roads,middle(cd)),boxes

ALL='all'

NEEDED=('.cd_list','.dom_list','_terrain_height_map_ovr_2.pct_mip')    # all a build reads of a map

def atlas(game,codes,free=False,defaults=(True,False,False,True),directory=HERE):
    """One build for several maps. A map that is missing or changed is left out and named."""
    maps=[];left=[]
    for code in codes:
        level=LEVELS[code]
        try:
            with zipfile.ZipFile(game/SCENES/(level+'.pak')) as archive:
                def read(suffix):
                    name,=[k for k in archive.namelist() if k.endswith(suffix)]
                    return archive.read(name)
                cd=read('.cd_list')
                base=sum(b'__type = "road_plan_container";' in actor.desc for actor in Scene(cd).actors)
                check(base==BASES[level],'Unknown map road inventory')
                try:heights=read('_terrain_height_map_ovr_2.pct_mip')
                except ValueError:heights=None
                if heights is not None and len(heights)!=1536**2*2:heights=None
                boxes,roads,graph=surroundings(cd,read('.dom_list'),heights,free)
        except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:
            if len(codes)==1:raise
            print('Map',code,'LEFT OUT:',type(e).__name__,e)
            left.append(code)
            continue
        print('Map',code,'stock roads',base,'nodes',len(graph.nodes),'breaks',graph.broken,'led around',graph.mended,
              'boxes',len(boxes),'heights','read' if heights else 'MISSING','centre',middle(cd))
        maps.append(Catalog(level,base,(),roads=roads,center=middle(cd),boxes=tuple(boxes)))
    check(maps,'No usable map')
    titles=road_names(directory/'road-names.txt')
    # The first map stands for the build where a single value is needed.
    return Catalog(maps[0].level,maps[0].base,titles,False,True,maps=tuple(maps),defaults=tuple(defaults)),left

def guard(game,root,saves):
    """Run before a launcher action. Never write into a partially replaced Steam pair."""
    from steam_c9 import PAIR,EXTENDED_PAIR,hashes,restore,save_backup,plain
    import uuid
    path=plain(root/'active.json')
    if not path.exists():return
    m=json.loads(path.read_text())
    check(m['game']==str(game) and m['build']==BUILD,'Installation metadata mismatch')
    manifest=(game.parent.parent/'appmanifest_2104890.acf').read_text(encoding='utf8')
    match=re.findall(r'"buildid"\s+"(\d+)"',manifest)
    check(len(match)==1,'Steam version unavailable')
    targets=EXTENDED_PAIR if m.get('other') else PAIR
    now=hashes(game,targets)
    if match[0]==BUILD:
        check(now==m['mod'],'Modified resources. Stop and review installation before starting.')
        return
    check(len(m['stock'])==len(m['mod'])==len(now),'Invalid update inventory')
    if all(x in (a,b) for x,a,b in zip(now,m['stock'],m['mod'])):
        backup=root/('before-update-'+uuid.uuid4().hex)
        backup.mkdir()
        save_backup(backup,saves)
        from labpaths import idle
        idle()
        restore(game,root)
        raise ValueError('New build. AutoRoad disabled. Review saved assignments before playing.')
    if all(x!=b or a==b for x,a,b in zip(now,m['stock'],m['mod'])):
        path.rename(root/('superseded-'+uuid.uuid4().hex+'.json'))
        raise ValueError('Steam replaced the mod. Backups retained. Check Steam files before playing.')
    raise ValueError('Partial Steam update. Launch blocked. Verify files in Steam. No files replaced.')
