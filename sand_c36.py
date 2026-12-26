"""The stock job of a sand truck and a dozer on a road that winds.

Stock asks on which side of the line through the end of the road the truck is, and that line
has no ends. On a road that turns back the truck is beyond it from the first metre, so no sand
falls (and the dozer's blade does not follow) until the road has come round. The line now
counts only next to the end it belongs to. The same goes for the line at the start.

Stock also sets the load every frame from the metres driven since the start, which undoes any
refill on the way. A load clearly above that number now starts a new count.
"""
from trial_ssl import Script,fields,field,op,call,check,digest,pack
from trial_c9 import intact
import struct

TASK='road_plan_task'
TASK_HASH='36e5f93203077dbdeaed4d0e88c37b00177d2ffcc05f961534020f6b05512eb3'
JUMPS=(28,29,30,31,32)
MORE=.1                         # of a full load above the count: somebody filled the truck

def body(v):
    entries=list(fields(v))
    return entries,[w for k,w in fields(entries[-1][1]) if k==1] if entries[-1][0]==5 else []

def functions(s,name):
    return [i for i,(t,v) in enumerate(s.data) if t==9 and s.names[dict(fields(dict(fields(v))[2]))[1]]==name.encode()]

def patch(raw):
    check(digest(raw)==TASK_HASH,'Unexpected road work tasks')
    s=Script(raw)
    def swap(name,anchor,build):
        """Rewrite the one function of that name whose words match the anchor."""
        found=[]
        for i in functions(s,name):
            entries,code=body(s.data[i][1])
            if all(code[k:k+len(x)]==x for k,x in anchor.items()):found.append((i,entries,code))
        check(len(found)==1,name+' layout')
        i,entries,code=found[0]
        base=sum(k==4 for k,_ in entries)
        extra=[]
        def number(x):
            extra.append(field(1,3)+b'\x25'+struct.pack('<f',x))
            return op(5,base+len(extra)-1)
        def detour(at,words,skip):
            """Run words before code[at]. Each None in them jumps to skip when false."""
            start=len(code)
            old=code[at]
            check(old&255 not in JUMPS,'detour on a jump')
            code[at]=op(32,start)
            code.extend(op(28,skip) if w is None else w for w in words)
            code.extend([old,op(32,at+1)])
        build(code,detour,number)
        check(all((w&255) not in JUMPS or 0<=(w>>8)-0x800000<len(code) for w in code),'bad jump')
        entries[-1:]=[(4,x) for x in extra]+[(5,pack((1,w) for w in code))]
        s.data[i]=(9,pack(entries))
    me=lambda k:[op(6),op(10,k)]
    def lines(first,last,past,start,stop,reached):
        def build(code,detour,number):
            # Start line: only until the second point after it. Stop line: only from the last leg on.
            detour(start,[*me(reached),*me(first),op(3,1),op(39),op(61,11),None],stop)
            detour(stop,[*me(reached),*me(last),op(3,1),op(43),op(61,12),None],past)
        return build
    def drop_lines(code,detour,number):
        lines(45,46,158,22,56,50)(code,detour,number)
        # Keep the distance origin moving through an inactive gap. The next
        # start must not charge the entire transit to the resumed load.
        last=[op(6,-1),op(6),op(73,40),op(1)]
        tail=[*me(45),op(3),op(61,10),None,*last]
        detour(55,tail,len(code)+len(tail))
    swap('UpdateSandDropper',{18:[*me(31),op(28,22),op(22,1),op(6,-1),*me(30),*me(45)],41:[op(28,56)],
                              54:[op(28,56),op(22,1),op(8),op(6,-1),*me(30),*me(46)],89:[op(28,158)],
                              158:[op(4,1),op(6),op(73,44)]},drop_lines)
    swap('Update',{16:[op(28,18),op(22,1),op(6,-1),*me(26),*me(33)],37:[op(28,52)],
                   50:[op(28,52),op(22,1),op(8),op(6,-1),*me(26),*me(34)],85:[op(28,140)],
                   140:[op(6,-1),op(6),op(73,32)]},lines(33,34,140,18,52,37))
    def refill(code,detour,number):
        put=lambda slot,*x:[*x,op(6),op(73,slot),op(1)]
        full=[*me(26),*call(73)]
        load=[op(6,-1),*full,op(47)]
        detour(64,[*load,op(6,-3),*full,number(MORE),op(47),op(40),op(62,10),None,
                   *put(42,number(0.)),*put(43,number(0.)),*put(34,*load),*put(31,op(4,0)),
                   *load,op(72,-3),op(1)],None)
        # Without a refill go on where stock left off.
        resume=len(code)-2
        for k,w in enumerate(code):
            if w==HOLE:code[k]=op(28,resume)
    def wrapped(code,detour,number):
        def through(at,words,skip):detour(at,[HOLE if w is None else w for w in words],skip)
        refill(code,through,number)
    swap('UpdateDump',{1:[op(6),op(7),op(3),op(14,58),op(72,-1),op(1),*me(51),op(28,71)],
                       58:[op(72,-3),op(1),op(32,64),op(6,-2),op(72,-3),op(1),*me(27),op(6,-3)]},wrapped)
    def resume(code,detour,number):
        # Restore supplies k before Start. Do not visit a distributor twice.
        # Keep the real load as the new baseline, even on a quarry boundary.
        detour(154,[*me(50),op(3),op(60,7),None],159)
        here=len(code)
        code[233]=op(32,here)
        code.extend([*me(50),op(3),op(61,10),op(28,here+6),op(32,here+8),
                     op(6),op(32,234)])
        ends=[*me(24),op(10,8)]
        loop=len(code)
        code.extend([*me(49),op(3,1),op(39),*ends,*call(13),op(61,9),HOLE,
                     *me(50),*ends,*me(49),*call(4,1),op(61,12),HOLE,
                     *me(49),op(3,1),op(39),op(6),op(73,49),op(1),op(32,loop)])
        for i in range(loop,len(code)):
            if code[i]==HOLE:code[i]=op(28,len(code))
        code.extend([op(6),*call(55),op(32,249)])
    swap('Start',{154:[op(6),*call(60),op(1)],233:me(30),249:[op(6),op(73,40)]},resume)
    data=s.encode()
    intact(raw,data)
    return data

HOLE=-1
