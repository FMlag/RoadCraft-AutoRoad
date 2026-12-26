"""Storm: continuous single lane with bounded terrain-based station selection."""
from i18n_c54 import tr
import corridor_c12
from catalog_c20 import CURRENT, LIMIT as ROAD_LIMIT
from smart_c11 import plan,header,ERRORS,LABELS,WINDOW,UI
from trial_c10 import assemble as baseline
from trial_c9 import Script,CONTAINER,op,call,check

def resample(src):
    # The debug builder truncates length/spacing and makes the last span up to
    # twice as long. Use ceil(length/spacing) and uniform steps on all sections.
    s=Script(src)
    c=s.original['DbgInit'].copy()
    check(c[117:120]==[op(66,10),op(72,-15),op(1)] and c[148:150]==[op(6,-2),op(10,13)]
          and c[167]==op(66,11),'spacing code')
    size=[op(6,-14),*call(29)]
    c[120],constructor=op(32,len(c)),c[120]
    c.extend([op(6,-15),op(66,11),op(6,-2),op(10,13),op(47),*size,op(62,9),
              op(28,len(c)+16),op(6,-15),op(3,1),op(39),op(72,-15),op(1),constructor,op(32,121)])
    c[148]=op(32,len(c))
    c.extend([*size,op(6,-15),op(66,11),op(50),op(32,150)])
    s.replace('DbgInit',c)
    return s.encode()

def assemble(src,relay,preview=True,live=None):
    out=baseline(src,relay)
    out[WINDOW]=plan(src[WINDOW],src[WINDOW+'_debug'],preview,corridor=corridor_c12,live=live,crew=relay,boxes=src.get("construction_boxes"))
    out[CONTAINER]=resample(out[CONTAINER])
    if CURRENT.get():
        from ux_c24 import header as guide
        out[UI]=guide(src[UI],live is not None,relay)
        return out
    out[UI]=header(src[UI],dynamic=src.get('construction_boxes') is not None,
        labels={
            **LABELS,
            13:tr('长路已规划','Long route ready'),
            14:tr('长路 · 已设途经点','Long route via waypoint'),
        },
        errors={
            **ERRORS,
            2:tr('终点须距起点 20–1200 米','Choose an end 20–1200m away'),
            3:tr('🔴 坡度或线路超限 · 重选终点','Slope or route limit. Move the end'),
            4:tr('途经点无效 · 原方案保留','Invalid waypoint. Route kept'),
            21:tr('再按 F 暂停或继续派车 · 指向道路可取消','Press F again to pause or resume dispatch. Aim at a road to cancel it.'),
            24:tr(f'已用完 {ROAD_LIMIT} 个道路编号',f'All {ROAD_LIMIT} road slots used'),
            22:tr('派车已暂停 · 先指路再指路外各按 F 继续','Paused. Press F on a road, then off it to resume.') if CURRENT.get() else tr('派车已暂停 · 在路外双按 F 继续','Paused. Press F twice off the road.'),
            23:tr('车队已恢复 · 正在检查进度','Crew resumed. Checking progress'),
            16:tr('🔴 禁止施工区域 · 移动端点或增加绕行距离','No-build zone. Move the end or take a wider detour.'),
            17:tr('🔴 建筑附近 · 请绕行','Route around the building'),
            18:tr('🔴 禁止施工区域 · 保留原路线','No-build zone. Route kept'),
            19:tr('🔴 建筑附近 · 保留原路线','Near a building. Route kept'),
            13:tr('🔴 路线被水面挡住 · 换终点','Water ahead. Try another end'),
            15:tr('转角太急 · 原方案保留','Turn too tight. Route kept'),
            14:tr('途经点会过水 · 原方案保留','Waypoint crosses water. Route kept'),
            7:tr('道路刚完工 · 稍后再选','Road just finished. Try again soon'),
            8:tr('道路未完工 · 指着它按三次可取消','Aim at the road and press three times to cancel.'),
            9:tr('再按两次取消这条道路','Press twice more to cancel road'),
            10:tr('再按一次取消这条道路','Press once more to cancel road'),
            11:tr('有车在施工 · 停车后再取消','Stop work before canceling'),
            12:tr('道路已取消 · 可重新选起点','Canceled. Pick a new start'),
        })
    return out
