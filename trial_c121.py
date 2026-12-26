"""C12 plus the terrain cache pass that stock only runs once, shortly after loading."""
from trial_c12 import assemble as baseline
from trial_c9 import Script,CONTAINER,op,call,check,digest
from relay_c10 import MANAGER,PINS

CACHE_ALL,UPDATE_POLYS=67,77   # RoadPlansManager.CacheTerrainParams, RoadPlan.UpdatePolyInfo

def slots(manager):
    """Take both method slots from the retail UpdateAllPlans instead of trusting numbers."""
    check(digest(manager)==PINS[MANAGER],'manager build')
    c=Script(manager).original['UpdateAllPlans']
    check(c[1:6]==[op(6),*call(CACHE_ALL),op(1)] and
          c[30:35]==[op(6,-4),*call(UPDATE_POLYS),op(1)],'cache sequence')

def cache(raw):
    # Pass every plan, as stock does: the native tool may replace its cache rather than
    # extend it. Refresh surface states on the new plan only, leaving stock roads alone.
    s=Script(raw)
    c=s.original['DbgInit'].copy()
    add=[op(6,-2),op(6),op(10,72),*call(60,1),op(1)]
    i,=[i for i in range(len(c)) if c[i:i+len(add)]==add]
    i+=len(add)
    check(c[i]&255==70,'scheduler setup')
    saved,c[i]=c[i],op(32,len(c))
    c+=[op(6,-2),*call(CACHE_ALL),op(1),op(6),op(10,72),*call(UPDATE_POLYS),op(1),saved,op(32,i+1)]
    s.replace('DbgInit',c)
    return s.encode()

def assemble(src,relay,preview=True,live=None):
    slots(src[MANAGER])
    out=baseline(src,relay,preview,live)
    out[CONTAINER]=cache(out[CONTAINER])
    return out
