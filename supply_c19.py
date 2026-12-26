"""Estimate full-load equivalents for the first available sand worker."""
from trial_c9 import op,field
from trial_c13 import named

TRIPS,TONNES=102,103
LAYOUT=[(TRIPS,b'autoTrips',43),(TONNES,b'autoTonnes',43)]

def forecast(s,b,f,save,put,get,require,go,invoke):
    v=lambda i:[op(6,-i)]
    n=lambda i:[op(3,i)]
    def cls(name):return b.constant(field(1,5)+field(6,named(s,name)))
    real,integer=[op(66,(cls(t)>>8)-8388608) for t in ('float','int')]
    def valid(i):require(v(i)+[op(2),op(60,8)],'supplyNext')
    def positive(x):require(x+f(0)+[op(62,10)],'supplyNext')
    # Nominal Tayga reference: 10 t per 20 m. The road worker changes the
    # sand deposit by height, radius and changeScale, independently of payload.
    save(100,get(86)+[real]+f(.5)+[op(47)])
    save(101,f(10))
    save(102,n(0))
    trucks=v(2)+[op(10,27)]
    b.label('supplyNext')
    require(v(102)+invoke(trucks,13)+[op(61,9)],'supplyDone')
    save(103,invoke(trucks,4,v(102)))
    save(102,v(102)+n(1)+[op(39)])
    valid(103)
    save(104,invoke(v(103),34,[cls('PropRoadPlanWorker')]))
    valid(104)
    require(invoke(v(104),58)+n(1)+[op(60,7)],'supplyNext')
    save(105,invoke(v(103),34,[cls('PropLoadVolume')]))
    valid(105)
    save(106,v(104)+[op(10,51)])
    valid(106)
    mass=invoke(v(105),81)
    positive(mass)
    factor=f(1)
    for slot,ref in ((6,.22),(7,.65),(8,1.)):
        x=v(106)+[op(10,slot)]
        positive(x)
        factor+=x+f(ref)+[op(50),op(47)]
    save(100,v(100)+factor+[op(47)])
    save(101,mass+f(1000)+[op(50)])
    b.label('supplyDone')
    for slot,x in ((TONNES,v(100)),(TRIPS,v(100)+v(101)+[op(50)])):
        save(107,x+[integer])
        require(x+v(107)+[real]+f(.0001)+[op(40),op(62,10)],f'rounded{slot}')
        save(107,v(107)+n(1)+[op(39)])
        b.label(f'rounded{slot}')
        put(slot,v(107))
