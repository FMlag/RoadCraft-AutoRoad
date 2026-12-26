"""Use the Steam resource transaction for either C13 manual or relay mode."""
from i18n_c54 import tr
import argparse,json,os,tempfile,uuid
from pathlib import Path
from steam_c9 import (build,install,restore,check_build,idle,plain,exclusive,need_space,PAK,
                      locate,EXE,check)
from trial_c14 import assemble,BASE
from trial_c13 import WORKER,guard_assignment
from sand_c36 import TASK,patch
from relay_c10 import PINS
from save_c10 import report
from steam_c9 import files,save_backup,OTHER
from zones_c19 import build_other
from profiles_c20 import profile,atlas,guard
from catalog_c20 import configuration

def guarded_restore(game,root,saves,force=False):
    """Keep the most recent terrain and assignments, including on forced recovery."""
    check(plain(root/'active.json').is_file(),'No active installation to restore')
    snapshot=root/('before-restore-'+uuid.uuid4().hex)
    if not force:
        check(report(saves),'Stop all AutoRoad trucks, save and exit before restoring.')
    if force:
        check(input(tr('未检查在途车辆。输入 RESTORE 确认还原：',
                       'Truck assignments unchecked. Type RESTORE to confirm: ')).strip()=='RESTORE',
              tr('已取消，游戏文件未更改。','Canceled. Game files unchanged.'))
    if saves.is_dir():
        snapshot.mkdir()
        save_backup(snapshot,saves)
        if not force:
            check(report(snapshot/'steam-user'),'Snapshot has active or unreadable assignments')
        idle()
        check(files(saves)==json.loads((snapshot/'saves.json').read_text()),
              'Campaign changed during restore preparation. Wait for Steam sync.')
    else:
        check(force and not saves.exists(),'Campaign folder unavailable')
        print(tr('警告：未找到可备份的本机战役目录。','Warning! No local campaign folder to back up.'))
    idle()
    restore(game,root)

def resources(game,out,relay,preview=True,free=False,network=False,codes=None,defaults=None,left=None):
    """codes and defaults: the build with the menu, for these maps."""
    if codes:
        catalog,missing=atlas(game,codes,free,defaults)
        if network:
            from dataclasses import replace
            from autoroad import check
            check(not free and not missing and all(m.base for m in catalog.maps),
                  tr('联机需要所选地图完整、包含原版道路，且不能开启自由施工',
                     'Co-op requires complete maps with stock roads. Turn off Free Construction.'))
            catalog=replace(catalog,network=True)
        boxes=[]
        if left is not None:left.extend(missing)
    else:
        catalog,boxes=profile(game,free,network)
        print(tr('地图','Map'),catalog.level,tr('原版道路','Stock roads'),catalog.base,
              tr('联机','Co-op'),tr('是','Yes') if network else tr('否','No'))
    def generate(src):
        with configuration(catalog):modules=assemble(dict(src,construction_boxes=boxes),relay,preview)
        if WORKER not in modules:modules[WORKER]=guard_assignment(src[WORKER])
        modules[TASK]=patch(src[TASK])
        return modules
    import tab_c45
    extra=tuple(tab_c45.PINS) if codes else ()
    if codes and relay and preview:
        import takeover_c51
        extra+=tuple(k for k in takeover_c51.PINS if k!=WORKER)
    if codes and (network or (relay and preview)):
        from permissions_c46 import ROAD
        extra+=(ROAD,)
    changes=build(game,out,(*PINS,BASE,WORKER,TASK,*extra),generate)

    changes+=build_other(game,out.parent,free)
    return changes

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['check','manual','relay','restore','status','test','play','coop','relaytext','manualtext','forcerestore'])
    parser.add_argument('--free',action='store_true')
    args=parser.parse_args()
    action,free=args.action,args.free
    check(not free or action in ('manual','manualtext','relay','relaytext','test','check'),
          tr('仅安装或检查时可选自由施工。','Free Construction only applies to installation or checks.'))
    check(os.name=='nt',tr('仅支持 Windows Steam 版。','Requires the Steam version for Windows.'))
    local=Path(os.environ['LOCALAPPDATA'])
    saves=local/'Saber/RoadCraftGame/storage/steam/user'
    if action=='status':
        raise SystemExit(0 if report(saves) else 2)
    game=plain(locate())
    print(tr('Steam 版 RoadCraft 目录','RoadCraft Steam folder'),game)
    check((game/EXE).is_file(),tr('找不到 RoadCraft 启动文件。','Missing RoadCraft executable.'))
    root=plain(local/'RoadCraft-AutoRoad-C13')
    root.mkdir(exist_ok=True)
    with exclusive(root):
        idle()
        if action not in ('restore','forcerestore'):guard(game,root,saves)
        check_build(game)
        if action=='play':
            os.startfile('steam://rungameid/2104890')
            return
        if action in ('restore','forcerestore'):
            # Stock scripts look assignments up by plan index and have no third plan.
            guarded_restore(game,root,saves,action=='forcerestore')
            return
        for version in ('C9','C10','C11','C12','C12.1'):
            check(not (local/f'RoadCraft-AutoRoad-{version}/active.json').exists(),
                  tr(f'请先还原 {version}。',f'Restore {version} first.'))
        check(not (root/'active.json').exists(),tr('请先还原当前安装。','Restore the current installation first.'))
        check(report(saves),tr('安装前请检查存档中的在途施工车。','Check saved truck assignments before installing.'))
        other=free
        size=(game/PAK).stat().st_size+((game/OTHER).stat().st_size if other else 0)
        need_space(root,size*3)
        if action=='check':
            for relay in (False,True,'test'):
                with tempfile.TemporaryDirectory(dir=root) as tmp:
                    print(tr('已验证','Verified'),resources(game,Path(tmp)/PAK.name,relay,free=free))
            return
        need_space(game,size*2)
        if free:
            print(tr('自由施工会解除所有地图共用的地形保护。仅限单人，禁止联机。',
                     'Free Construction removes terrain protection on all maps. Single player only.'))
            print(tr('先备份存档。避开车库、装卸区和车队路线。还原不会清除已铺沙土和沥青。',
                     'Back up saves first. Avoid garages, loading zones and convoy routes. Restoring leaves sand and asphalt in place.'))
            check(input(tr('输入 FREE 确认启用自由施工：','Type FREE to enable Free Construction: ')).strip()=='FREE',
                  tr('已取消。','Canceled.'))
        install(game,root,saves,idle,lambda g,p:resources(g,p,'test' if action=='test' else action.startswith('relay'),not action.endswith('text'),free,action=='coop'),'C20.1-'+('free-' if free else '')+action,other=other)

if __name__=='__main__':main()
