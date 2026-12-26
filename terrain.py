"""Storm Aftermath base elevation, excluding changes in player saves."""
import math
import struct
import zipfile

class Terrain:
    def __init__(self, data):
        if len(data)!=1536**2*2:
            raise ValueError('Unexpected height map')
        self.data = data

    @classmethod
    def load(cls, pak):
        if pak.stem != 'rb_map_02_storm_aftermath':
            raise ValueError('This height calibration is only for Storm Aftermath')
        with zipfile.ZipFile(pak) as z:
            name, = [n for n in z.namelist() if n.endswith('_terrain_height_map_ovr_2.pct_mip')]
            return cls(z.read(name))

    def height(self, x, z):
        x,z = 767.5+.75*x,767.5+.75*z
        i,j = math.floor(x), math.floor(z)
        if not (0 <= i < 1535 and 0 <= j < 1535):
            raise ValueError('Outside terrain')
        def row(r):
            a,b = struct.unpack_from('<HH',self.data,2*(r*1536+i))
            return a+(b-a)*(x-i)
        return (row(j)*(1-z+j)+row(j+1)*(z-j))*140/65535

    def route(self, coords):
        return [[x,round(self.height(x,z),5),z] for x,z in coords]
