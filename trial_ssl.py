"""Experimental single-session game script resources for Steam build 27055285.
Generates local assets only. Does not launch, install or modify game processes.
"""
import struct
from runtime_scan import fields, methods
from autoroad import check, digest

WINDOW='debug_activate_build_road_window'
CONTAINER='prop_road_plan_container'
PANEL='infrastructure_details_road_plan_controller'
EXPECTED={
    WINDOW:'c8b167e2082e8b2ffa9c1dfe01ed766878068c3bbd96a695d61efe42253c326e',
    WINDOW+'_debug':'dc7256bf584761eca0c20b8cbccab3ffadaa382ebb21ae48a5af16669d87e04b',
    CONTAINER:'5610f6f4a15356ce679b79a3ddb6f07c0cf3b7ca04a0f65f9c93e5c5d5372a8c',
    CONTAINER+'_debug':'9ba0ed88adb30090d470f0e49574fba812da0c637103af0c632054377edd7fc8',
    PANEL:'41e7f0b308940113961a2010d8e6668777595ce5eaad33e779966dae59cdfbb9',
}


def uint(i):
    check(0<=i<2**64,'bad integer')
    return bytes([i]) if i<128 else bytes([128+i%128])+uint(i>>7)


def field(tag,v):
    if isinstance(v,int):
        return uint(tag*8)+uint(v)
    return uint(tag*8+2)+uint(len(v))+v


def pack(entries):
    return b''.join(field(k,v) for k,v in entries)


def op(code,arg=0):
    check(-0x800000<=arg<0x800000,'invalid operand')
    return ((arg+0x800000)<<8)|code


def call(slot,count=0):
    return [op(7,count),op(3,count),op(14,slot)]


class Script:
    def __init__(self,src):
        self.header=src[:12]
        self.data=list(fields(src[16:]))
        self.names=[v for k,v in self.data if k==6]
        self.original=dict(methods(src))
        check(self.encode()==src,'unsupported encoding')

    def encode(self):
        raw=pack(self.data)
        return self.header+struct.pack('<I',len(raw))+raw

    def append(self,tag,raw):
        indices=[i for i,(k,v) in enumerate(self.data) if k==tag]
        self.data.insert(indices[-1]+1,(tag,raw))
        return len(indices)

    def external(self,name):
        symbol=self.append(6,name.encode())
        i,=[i for i,(k,v) in enumerate(self.data) if k==4]
        table=list(fields(self.data[i][1]))
        index=sum(k==1 for k,v in table)
        table.insert(index,(1,field(1,symbol)))
        self.data[i]=(4,pack(table))
        return self.append(5,field(1,6)+field(10,field(1,index)))

    def replace(self,name,code,extra=()):
        check(all((word&255) not in (28,29,30,31) or
                  0<=(word>>8)-0x800000<len(code) for word in code),'bad jump')
        hits=0
        for i,(tag,value) in enumerate(self.data):
            if tag!=9:continue
            entries=list(fields(value))
            sym=dict(fields(dict(entries)[2]))[1]
            if self.names[sym]!=name.encode():continue
            check(entries[-1][0]==5,'unexpected function format')
            entries[-1:]=[(4,x) for x in extra]+[(5,pack((1,w) for w in code))]
            self.data[i]=(9,pack(entries))
            hits+=1
        check(hits==1 and dict(methods(self.encode()))[name]==code,'rewrite mismatch')


def panel(raw):
    s=Script(raw)
    selector=s.external('DebugActivateBuildRoadWindow')
    old=s.original['SetRequest']
    check(old[15:18]==[op(14,57),op(72,-2),op(1)],'unexpected selection')
    # Preserve the selected original plan unless the experiment returned a live one.
    out=[op(0,3)]+old[1:18]
    out+=[op(70,2),op(3,2)]+call(73,1)+[op(72,-3),op(1)]
    out+=[op(6,-3),op(2),op(60,8),op(28,len(out)+7),
          op(6,-3),op(72,-2),op(1)]
    s.replace('SetRequest',out+old[18:],[field(1,5)+field(6,selector)])
    return s.encode()


def window(raw,debug,points):
    s=Script(raw)
    # Restore just the missing 2-argument road initializer call at the end of EndEdit.
    edit=s.original['EndEdit']
    example=dict(methods(debug))['EndEdit']
    invoke=[op(6,-11),op(5,6),*call(33,1),op(6,-2),op(6,-1),*call(88,2),op(1)]
    check(example[-17-len(invoke):-17]==invoke,'unknown EndEdit signature')
    check(edit[-19:-17]==[op(72,-11),op(1)],'missing container')
    s.replace('EndEdit',edit[:-17]+invoke+edit[-17:])

    level=s.append(6,b'rb_map_02_storm_aftermath')
    const=[field(1,4)+field(5,47),field(1,5)+field(6,80),field(1,4)+field(5,level)]
    # GetRoadPlan(index) is used as the new factory on a dedicated, non-UI object.
    # Stack locals: session, manager. GetPlansManager uses this same global lookup.
    code=[op(0,2)]+s.original['GetPlansManager'][:5]+[op(72,-1),op(1)]
    aborts=[]
    def require(test):
        code.extend(test)
        aborts.append(len(code))
        code.append(None)
    require([op(6,-1),op(2),op(60,8)])
    require([op(6,-1),*call(233)])                    # host
    require([op(6,-1),*call(234),op(33)])             # campaign
    require([op(6,-1),*call(204),op(5,2),op(60,7)])   # level
    require([op(6,-1),*call(208),*call(42),op(33)])   # no connected peers
    code.extend([op(6,-1),*call(246),op(72,-2),op(1)])
    require([op(6,-2),op(2),op(60,8)])
    count=[op(6,-2),op(10,28),*call(13)]
    code.extend(count+[op(3,2),op(60,7)])
    skip=len(code)
    code.append(None)
    for p in points:
        # Match the module's textOffset initializer. V3Create takes z,y,x on stack.
        code.extend([op(6),op(10,52),op(8)])
        for value in reversed(p):
            code.append(op(5,len(const)))
            const.append(field(1,3)+b'\x25'+struct.pack('<f',value))
        code.extend([op(7,3),op(3,3),op(16,72),*call(6,1),op(1)])
    code.extend([op(4,1),op(6),op(73,56),op(1),op(6),*call(80),op(1)])
    code[skip]=op(28,len(code))
    require(count+[op(3,3),op(60,7)])
    code.extend([op(6,-2),op(10,28),op(6,1),*call(4,1),op(21,2)])
    for i in aborts:code[i]=op(28,len(code))
    code.extend([op(2),op(21,2)])
    s.replace('GetRoadPlan',code,const)
    return s.encode()


def resources(inputs,points):
    for key,expected in EXPECTED.items():
        check(digest(inputs[key])==expected,'unexpected game module: '+key)
    check(len(points)==2 and [(x,z) for x,y,z in points]==[(604,-348),(636,-348)]
          and all(18<y<19 for x,y,z in points),'fixed Storm trial only')
    return {WINDOW:window(inputs[WINDOW],inputs[WINDOW+'_debug'],points),
            PANEL:panel(inputs[PANEL]),CONTAINER:inputs[CONTAINER+'_debug']}
