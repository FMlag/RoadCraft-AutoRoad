"""Static checks on serialized single-lane Storm Aftermath additions."""
import math
import re
import struct
from terrain import Terrain

LEGACY='AutoRoad/1'
CURRENT='AutoRoad/2'

def require(ok, message):
    if not ok:
        raise ValueError(message)

def surface(stock, version):
    require(version in (LEGACY,CURRENT),'Unknown route format')
    return Terrain.load(stock) if version==CURRENT else None

def validate_path(points):
    segments=[]
    for a,b in zip(points,points[1:]):
        x,z=a[0],a[2]
        dx,dz=b[0]-x,b[2]-z
        length=math.hypot(dx,dz)
        require(length>0,'Zero length segment')
        if segments:
            ux,uz=segments[-1][2:]
            require(ux*dx+uz*dz>0,'Turn of 90 degrees or more. Add a wider curve.')
        for px,pz,ux,uz in segments[:-1]:
            det=dx*uz-dz*ux
            if abs(det)>1e-8:
                t=((px-x)*uz-(pz-z)*ux)/det
                s=((px-x)*dz-(pz-z)*dx)/det
                require(not (0<=t<=1 and 0<=s<=1),'Route intersects itself')
            elif abs((px-x)*dz-(pz-z)*dx)<1e-8:
                offsets=[((px-x)*dx+(pz-z)*dz)/length**2,
                         ((px+ux-x)*dx+(pz+uz-z)*dz)/length**2]
                require(max(offsets)<0 or min(offsets)>1,'Route overlaps itself')
        segments.append((x,z,dx,dz))
    require(all(abs(x)<=990 and abs(z)<=990 for x,y,z in points),'Outside map margin')

def audit(actors, key, terrain):
    root=b'|x|'+key.encode()+b'__road_plan_container'
    added=[a for a in actors if a.name.startswith(root)]
    index={a.name:(i,a) for i,a in enumerate(actors) if a.name.startswith(root)}
    require(len(index)==len(added) and root in index,'Duplicate or missing road actor')
    infra,=[a for a in actors if b'prop_level_infrastructure_requests = ' in a.desc]
    require(infra.desc.count(b'roadPlanContainer = "'+root+b'"')==1,'Request does not reference plan')
    container=index[root][1].desc
    fields={}
    for name in (b'pointLanes',b'zones',b'sectionLanes'):
        fields[name]=container.split(name+b' = ',1)[1].split(b'];',1)[0]+b']'
    refs=re.findall(rb'"([^"]+)"',fields[b'pointLanes'])
    zones=re.findall(rb'"([^"]+)"',fields[b'zones'])
    sections=fields[b'sectionLanes'][3:-3].split(b']],[[')
    require(len(refs)==len(sections)+1 and len(zones)==2,'Bad section topology')
    def xyz(name):
        require(name in index,'Unresolved actor reference')
        return struct.unpack_from('<3f',index[name][1].transform,48)
    samples=[]
    grades=[]
    deviations=[]
    for i,part in enumerate(sections):
        nodes=[tuple(map(float,p)) for p in re.findall(rb'\{x = ([-.\d]+);y = ([-.\d]+);z = ([-.\d]+);\}',part)]
        require(2<=len(nodes)<=6,'Bad sample count')
        require(not samples or samples[-1]==nodes[0],'Disconnected sections')
        for ref,node in [(refs[i],nodes[0]),(refs[i+1],nodes[-1])]:
            x,y,z=xyz(ref)
            require(math.dist((x,y-.1,z),node)<.002,'Misplaced control point')
        for a,b in zip(nodes,nodes[1:]):
            d=math.hypot(b[0]-a[0],b[2]-a[2])
            require(0<d<=10.001,'Invalid sample spacing')
            grades.append(abs(b[1]-a[1])/d)
            for j in range(1,10):
                x,y,z=[v+(w-v)*j/10 for v,w in zip(a,b)]
                deviations.append(abs(terrain.height(x,z)-y))
        samples.extend(nodes)
    clearance=[]
    for zone,endpoint in zip(zones,(refs[0],refs[-1])):
        x,y,z=xyz(zone)
        idx,actor=index[zone]
        require(b'roadPlanPointActors = ["'+endpoint+b'"]' in actor.desc,'Zone points to wrong end')
        fx,_,fz=struct.unpack_from('<3f',actor.transform,32)
        ex,_,ez=xyz(endpoint)
        require(math.hypot(x+18*fx-ex,z+18*fz-ez)<.002,'Misaligned zone')
        require(abs(y-terrain.height(x,z)-.1)<.002,'Zone elevation mismatch')
        spawns=re.findall(rb'"([^"]+)"',actor.desc.split(b'spawnPoints = [',1)[1].split(b']',1)[0])
        require(len(spawns)==len(set(spawns))==4,'Expected four unique spawn locators')
        for name in spawns+[zone+b'__decal']:
            lx,ly,lz=xyz(name)
            require(index[name][1].parent==idx,'Wrong child parent')
            if name in spawns:
                clearance.append(ly-terrain.height(lx,lz))
            else:
                require(math.dist((x,y,z),(lx,ly,lz))<.002,'Misplaced zone decal')
    require(all(abs(v-.6)<.002 for v in clearance),'Locator elevation mismatch')
    require(max(grades)<=.2501,'Terrain exceeds 25% grade at sampled points')
    return dict(sections=len(sections),zones=len(zones),locators=len(clearance),
                min_clearance_m=round(min(clearance),3),max_clearance_m=round(max(clearance),3),
                max_grade_pct=round(max(grades)*100,2),max_ground_gap_m=round(max(deviations),3))
