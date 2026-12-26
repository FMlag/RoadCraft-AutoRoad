"""C13 with curved sections and a stock-length cursor ray."""
import struct
from trial_c13 import assemble as baseline
from trial_c9 import Script,CONTAINER,op,call,check,digest,constants,field,intact

BASE='debug_activate_base_window'
PINS={BASE:'e9d7ad53ae87018a940ff311b061a288578a33fcd90b0f394c2fbe0421d51385'}
RAY=2000.   # CameraCdtChecker.CheckTerrain. The debug window asks for MAX_FLOAT.

def ray(raw):
    check(digest(raw)==PINS[BASE],'base window build')
    s=Script(raw)
    fn='GetMouseTerrainCdt'
    check(s.original[fn][30:33]==[op(8),op(4,0),op(5,0)] and s.original[fn][37]==op(16,647)
          and len(constants(s,fn))==1,'terrain ray')
    c=s.original[fn].copy()
    c[32]=op(5,1)
    s.replace(fn,c,[field(1,3)+b'\x25'+struct.pack('<f',RAY)])
    return s.encode()

def curve(raw):
    """Bend the 10 m samples of each section along a Hermite curve through the control points.

    Control points stay exact, so sections join, and a saved route rebuilds the same curve.
    With both tangents equal to the chord the formula is the stock straight line.
    """
    s=Script(raw)
    fn='DbgInit'
    c=s.original[fn].copy()
    line=[op(6,-12),op(6,-17),op(6,-18),op(66,11),*call(16,1),*call(14,1),op(72,-19),op(1)]
    check(c[164:176]==line and c[0]==op(0,21) and c[158:162]==[op(6,-18),op(6,-15),op(3,1),op(43)],'section samples')
    check(c[74:87]==[op(6,-11),*call(4,1)[:2],call(4,1)[2],op(5,9),*call(33,1),*call(79),op(72,-12),op(1)],'point lookup')
    c[0]=op(0,32)
    v=lambda i:[op(6,-i)]
    def save(i,*x):c.extend([*x,op(72,-i),op(1)])
    def point(shift):
        return [op(6,1),op(6,-11),op(3,shift),op(39),*call(4,1),op(5,9),*call(33,1),*call(79)]
    size=len(constants(s,fn))
    one,=[size]
    c[164]=op(32,len(c))
    save(22,*v(14))                      # tangents default to the chord
    save(23,*v(14))
    def tangent(slot,test,a,b):
        c.extend(test)
        hole=len(c)
        c.append(None)
        save(slot,*b,*a,*call(15,1),*call(19),*v(14),*call(29),*call(16,1))
        c[hole]=op(28,len(c))
    tangent(22,[op(6,-11),op(3,0),op(61,10)],point(-1),v(13))
    tangent(23,[op(6,-11),op(3,2),op(39),op(6,1),*call(13),op(61,9)],v(12),point(2))
    # Natural ends: spread the first and last bend over the whole section.
    def natural(slot,other,test):
        c.extend(test)
        hole=len(c)
        c.append(None)
        save(slot,*v(14),op(5,one+1),*call(16,1),*v(other),op(5,one+2),*call(16,1),*call(15,1))
        c[hole]=op(28,len(c))
    natural(22,23,[op(6,-11),op(3,0),op(60,7)])
    natural(23,22,[op(6,-11),op(3,2),op(39),op(6,1),*call(13),op(60,7)])
    save(24,*v(18),op(66,11),*v(15),op(66,11),op(50))       # t
    save(25,op(5,one),*v(24),op(44))                         # 1-t
    save(26,*v(24),*v(25),op(47),*v(25),op(47))             # weight of the start tangent
    save(27,*v(24),*v(24),op(47),*v(25),op(47))             # minus the end tangent weight
    c.extend(line[:-2])
    c.extend([*v(22),*v(14),*call(15,1),*v(26),*call(16,1),*call(14,1)])
    c.extend([*v(23),*v(14),*call(15,1),*v(27),*call(16,1),*call(15,1),op(32,174)])
    s.replace(fn,c,[field(1,3)+b'\x25'+struct.pack('<f',x) for x in (1.,1.5,.5)])
    return s.encode()

def assemble(src,relay,preview=True,live=None):
    out=baseline(src,relay,preview,live)
    out[BASE]=ray(src[BASE])
    intact(src[BASE],out[BASE])
    out[CONTAINER]=curve(out[CONTAINER])
    return out
