import json,math,base64
import numpy as np
from PIL import Image
lat0,lon0=49.986,14.4255
KX=111320*math.cos(math.radians(lat0));KZ=110574
CX,CZ,HALF=-200.0,-150.0,4000.0
def P(lat,lon):return ((lon-lon0)*KX-CX,-(lat-lat0)*KZ-CZ)
z,x0,y0=map(int,open('dem_meta.txt').read().split())
im=np.array(Image.open('dem_mosaic.png')).astype(np.float64)
elev=im[:,:,0]*256+im[:,:,1]+im[:,:,2]/256-32768
def demAt(lat,lon):
    px=((lon+180)/360*2**z-x0)*256; r=math.radians(lat)
    py=((1-math.log(math.tan(r)+1/math.cos(r))/math.pi)/2*2**z-y0)*256
    i,j=int(py),int(px);fy,fx=py-i,px-j
    return (elev[i,j]*(1-fx)*(1-fy)+elev[i,j+1]*fx*(1-fy)+elev[i+1,j]*(1-fx)*fy+elev[i+1,j+1]*fx*fy)
# height grid 10 m
G=10;N=int(2*HALF/G)+1
hg=np.zeros((N,N))
for r in range(N):
    zz=-HALF+r*G+CZ
    lat=lat0-zz/KZ
    for c in range(N):
        xx=-HALF+c*G+CX
        hg[r,c]=demAt(lat,lon0+xx/KX)
# smooth (separable gaussian sigma ~1.5 cells)
k=np.exp(-np.arange(-4,5)**2/(2*1.5**2));k/=k.sum()
pad=np.pad(hg,4,mode='edge')
tmp=np.array([np.convolve(row,k,'valid') for row in pad])
hs=np.array([np.convolve(col,k,'valid') for col in tmp.T]).T
print('height range',hs.min(),hs.max())
enc=np.clip(np.round((hs-150)*50),0,65535).astype('<u2')
out={'half':HALF,'grid':G,'n':N,'h':base64.b64encode(enc.tobytes()).decode()}

def dp(pts,eps):
    if len(pts)<3:return pts
    a=np.array(pts);s,e=a[0],a[-1];v=e-s;L=np.hypot(*v)
    if L<1e-9:d=np.hypot(*(a-s).T)
    else:d=np.abs(v[0]*(a[:,1]-s[1])-v[1]*(a[:,0]-s[0]))/L
    i=int(np.argmax(d))
    if d[i]>eps:return dp(pts[:i+1],eps)[:-1]+dp(pts[i:],eps)
    return [pts[0],pts[-1]]
def q(pts,res=0.5):
    o=[]
    for x,y in pts:o+= [int(round(x/res)),int(round(y/res))]
    return o
def inside(pts,m=60):return any(abs(x)<HALF+m and abs(y)<HALF+m for x,y in pts)
def area(p):
    s=0
    for i in range(len(p)):x1,y1=p[i];x2,y2=p[(i+1)%len(p)];s+=x1*y2-x2*y1
    return s/2
j=json.load(open('osm/osm.json'))
def ring(g):return [P(p['lat'],p['lon']) for p in g if p]
def join_rings(members,role='outer'):
    segs=[ring(m['geometry']) for m in members if m.get('role')==role and m.get('geometry')]
    rings=[]
    while segs:
        cur=segs.pop(0)
        changed=True
        while changed and math.dist(cur[0],cur[-1])>0.5:
            changed=False
            for i,s in enumerate(segs):
                if math.dist(cur[-1],s[0])<0.5:cur+=s[1:];segs.pop(i);changed=True;break
                if math.dist(cur[-1],s[-1])<0.5:cur+=s[::-1][1:];segs.pop(i);changed=True;break
        rings.append(cur)
    return rings
BLD=[];ROADS=[];AREAS=[];WATERL=[];RAIL=[];LABELS=[]
def areaClass(t):
    lu=t.get('landuse');na=t.get('natural');le=t.get('leisure')
    if na=='water' or lu in('reservoir','basin'):return 'water'
    if lu=='forest' or na=='wood':return 'forest'
    if na=='scrub' or na=='heath':return 'scrub'
    if lu in('meadow','grass') or na=='grassland':return 'meadow'
    if lu=='farmland':return 'farm'
    if lu in('orchard','vineyard'):return 'orchard'
    if lu=='allotments':return 'allot'
    if lu=='residential':return 'resid'
    if lu in('industrial','commercial','retail','construction','brownfield'):return 'indus'
    if lu=='cemetery':return 'cemet'
    if le in('park','garden','dog_park'):return 'park'
    if le in('pitch','sports_centre','playground'):return 'pitch'
    return None
RCL={'motorway':0,'trunk':0,'motorway_link':1,'trunk_link':1,'primary':1,'primary_link':1,'secondary':1,'secondary_link':1,'tertiary':2,'tertiary_link':2,'unclassified':2,'residential':2,'living_street':2,'pedestrian':3,'service':3,'busway':3,'track':4,'footway':5,'path':5,'cycleway':5,'steps':5,'bridleway':5}
def bldInfo(t,a):
    b=t.get('building');lv=t.get('building:levels')
    try:lv=float(str(lv).split(';')[0].replace(',','.')) if lv else None
    except:lv=None
    try:h=float(str(t.get('height','')).replace('m','').strip()) if t.get('height') else None
    except:h=None
    typ=0
    if b in('apartments',) or (b=='residential' and a>500):typ=1
    if b in('industrial','warehouse','service','commercial','retail','supermarket','transportation','office') or (b=='yes' and a>1200):typ=2
    if b in('garage','garages','shed','hut','carport','roof','kiosk','greenhouse'):typ=3
    if b in('civic','school','public','hospital','kindergarten','hotel'):typ=4
    if b in('church','chapel'):typ=5
    if b in('castle',):typ=6
    if b=='bunker':typ=3
    if h is None:
        if lv:h=lv*2.9+(1.5 if typ==0 else 0.5)
        else:h={0:6.5,1:18,2:8,3:2.7,4:10,5:14,6:14}[typ]
        if b=='barn':h=7
    return typ,round(h,1)
for e in j['elements']:
    t=e.get('tags',{})
    if e['type']=='node':
        if t.get('place') or t.get('natural')=='peak':
            x,y=P(e['lat'],e['lon'])
            if abs(x)<HALF and abs(y)<HALF:LABELS.append([t.get('name','?'),round(x),round(y),1 if t.get('place') in('suburb',) else (2 if t.get('natural')=='peak' else 0)])
        continue
    if e['type']=='relation':
        ac=areaClass(t)
        if ac:
            outs=[r for r in join_rings(e.get('members',[])) if len(r)>3]
            ins=[r for r in join_rings(e.get('members',[]),'inner') if len(r)>3]
            if any(inside(r,200) for r in outs):
                AREAS.append([ac]+[q(dp(r,3),1) for r in outs+ins])
        continue
    g=e.get('geometry')
    if not g:continue
    pts=ring(g)
    if not inside(pts):continue
    closed=math.dist(pts[0],pts[-1])<0.1 and len(pts)>3
    if 'building' in t and closed and t.get('building')!='roof':
        poly=dp(pts[:-1]+[pts[0]],0.6)[:-1] if len(pts)>5 else pts[:-1]
        a=abs(area(poly))
        if a<6 or len(poly)<3:continue
        if area(poly)<0:poly=poly[::-1]
        typ,h=bldInfo(t,a)
        BLD.append([typ,h,q(poly,0.5)])
        if t.get('name') and t['name'] in ('zámek Komořany','ČHMÚ','Radnice Prahy 12','Modřanský cukrovar','OC Vltava','Nanebevzetí Panny Marie','Modřanská zvonice','Rezidence Modřanka Tower','Protivzdušná ochrana Prahy'):
            cx=sum(p[0] for p in poly)/len(poly);cy=sum(p[1] for p in poly)/len(poly)
            LABELS.append([t['name'],round(cx),round(cy),3])
        continue
    hw=t.get('highway')
    if hw in RCL and hw not in('proposed','construction'):
        if t.get('tunnel') in('yes','building_passage') and RCL[hw]<=1:
            ROADS.append([RCL[hw],2,q(dp(pts,1.5),1)]);continue
        ROADS.append([RCL[hw],1 if t.get('bridge') else 0,q(dp(pts,1.5),1)]);continue
    if t.get('railway') in('rail','tram') and not t.get('tunnel'):
        RAIL.append([1 if t.get('bridge') else 0,q(dp(pts,2),1)]);continue
    ww=t.get('waterway')
    if ww in('river','stream','ditch','drain','canal','drystream') and not t.get('tunnel'):
        if ww=='river':continue
        WATERL.append([0 if ww=='drystream' else 1,q(dp(pts,2),1)]);continue
    if t.get('aeroway') in('runway','taxiway'):
        AREAS.append(['runway',q(dp(pts,2),1)]) if closed else ROADS.append([6,0,q(dp(pts,2),1)]);continue
    if t.get('aeroway')=='aerodrome':
        cx=sum(p[0] for p in pts)/len(pts);cy=sum(p[1] for p in pts)/len(pts);LABELS.append(['Letiště Točná',round(cx),round(cy),3]);AREAS.append(['meadow',q(dp(pts,3),1)]);continue
    if t.get('barrier')=='wall':continue
    ac=areaClass(t)
    if ac and closed:
        AREAS.append([ac,q(dp(pts,2 if ac=='water' else 3),1)])
        if t.get('name') and ac in('water','pitch','park','indus') and t['name'] not in('Usazovací nádrž','sádky','cvičiště'):
            cx=sum(p[0] for p in pts)/len(pts);cy=sum(p[1] for p in pts)/len(pts)
            if abs(cx)<HALF and abs(cy)<HALF:LABELS.append([t['name'],round(cx),round(cy),3])
# Landuse with name Cukrovar Modřany etc.
order={'farm':0,'meadow':1,'resid':2,'indus':3,'allot':4,'orchard':5,'cemet':6,'park':7,'scrub':8,'forest':9,'pitch':10,'runway':11,'water':12}
AREAS.sort(key=lambda a:order[a[0]])
out.update(b=BLD,r=ROADS,a=AREAS,w=WATERL,rl=RAIL,l=LABELS)
s=json.dumps(out,separators=(',',':'),ensure_ascii=False)
open('map.json','w').write(s)
print('bld',len(BLD),'roads',len(ROADS),'areas',len(AREAS),'water',len(WATERL),'rail',len(RAIL),'labels',len(LABELS),'size',len(s))
import collections;print(collections.Counter(a[0] for a in AREAS));print(LABELS)
