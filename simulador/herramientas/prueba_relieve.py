#!/usr/bin/env python3
"""Prueba descartada: ¿sirve este relieve para simular un desborde?

Marca las celdas que quedan a menos de h metros sobre el nivel del río y están conectadas
a él, y las compara con la mancha de EMSR199. Resultado (30/12/2026): NO sirve; con h = 1 m
marca unos 122 km2 y solo el 2 % coincide. No genera ninguna capa para el simulador.
"""
import sys,json,glob
from preparar_datos import *
from scipy.ndimage import label,gaussian_filter1d,distance_transform_edt
from scipy.spatial import cKDTree
from shapely import contains_xy
d=np.load(RAIZ.parents[1]/'blender/projects/piura/data/dem.npz')
z=d['elev'].astype(float);lon0,lon1=d['lon'];lat0,lat1=d['lat']
print('dem',z.shape,'paso m',(lon1-lon0)/z.shape[1]*110600)
P=50;xs=np.arange(X0+P/2,X1,P);ys=np.arange(Y1-P/2,Y0,-P);gx,gy=np.meshgrid(xs,ys)
lon,lat=A_GEO(gx,gy);r=(lat0-lat)/(lat0-lat1)*z.shape[0]-.5;c=(lon-lon0)/(lon1-lon0)*z.shape[1]-.5
osm=json.load(open('datos_origen/osm/entorno.json'))['elements']
rio=[LineString(linea(e['geometry'])) for e in osm if e['type']=='way' and e.get('tags',{}).get('waterway')=='river']
print('rios',{e['tags'].get('name') for e in osm if e['type']=='way' and e.get('tags',{}).get('waterway')=='river'})
rio=unary_union(rio).intersection(RECORTE);L=linemerge(rio) if rio.geom_type!='LineString' else rio
L=max(getattr(L,'geoms',[L]),key=lambda q:q.length);print('largo km',L.length/1e3,'total',rio.length/1e3)
sh=RAIZ.parent/'data/raw/emsr199/aoi10_piura'
m=[make_valid(shape(s.shape.__geo_interface__)) for s in shapefile.Reader(glob.glob(str(sh/'*crisis_information_poly.shp'))[0],encoding='latin1').iterShapeRecords()]
m=unary_union(m);aoi=make_valid(shape(shapefile.Reader(glob.glob(str(sh/'*area_of_interest.shp'))[0],encoding='latin1').shape(0).__geo_interface__))
agua=unary_union([g for e in osm if e.get('tags',{}).get('natural')=='water' and (g:=poligono_osm(e)) is not None]).union(rio.buffer(30))
In=contains_xy(aoi,gx,gy)&~contains_xy(agua,gx,gy);F=contains_xy(m,gx,gy)
print('celdas analizadas',In.sum(),'inundadas',(F&In).sum())
def auc(v,p):
    o=np.argsort(v,kind='stable');rk=np.empty(len(v));rk[o]=np.arange(1,len(v)+1);n=p.sum();return 1-(rk[p].sum()-n*(n+1)/2)/(n*(len(v)-n))
s=np.arange(0,L.length,50);pt=np.array([L.interpolate(q).coords[0] for q in s])
dist,_=cKDTree(pt).query(np.c_[gx.ravel(),gy.ravel()]);dist=dist.reshape(gx.shape)
for sig in(0,1,2):
    zz=gaussian_filter(z,sig) if sig else z
    Z=map_coordinates(zz,[r,c],order=1)
    lo,la=A_GEO(pt[:,0],pt[:,1])
    def zc(a,b):
        lo,la=A_GEO(a,b);return map_coordinates(zz,[(lat0-la)/(lat0-lat1)*z.shape[0]-.5,(lo-lon0)/(lon1-lon0)*z.shape[1]-.5],order=1)
    b=np.min([zc(pt[:,0]+i,pt[:,1]+j) for i in(-100,0,100) for j in(-100,0,100)],axis=0)
    nivel=gaussian_filter1d(b,40)
    dd,ii=cKDTree(pt).query(np.c_[gx.ravel(),gy.ravel()],k=20);w=1/(dd+50)**2
    N=(nivel[ii]*w).sum(1)/w.sum(1);H=Z-N.reshape(gx.shape)
    cerca=In&(dist<4000)
    print('sigma',sig,'perfil',nivel[::120].round(1),'ruido lecho m',np.std(b-nivel).round(2),'AUC altura',round(auc(H[In],F[In]),3),'AUC dist',round(auc(dist[In],F[In]),3),'| <4km altura',round(auc(H[cerca],F[cerca]),3),'dist',round(auc(dist[cerca],F[cerca]),3))
    sem=dist<150
    for h in(1,2,3,4,5,6):
        lab,_=label((H<h)|sem);ok=np.isin(lab,np.unique(lab[sem]));A=ok&In
        t=(A&F).sum();print('  h',h,'km2',round(A.sum()*P*P/1e6,1),'capta 2017',round(t/(F&In).sum(),2),'precision',round(t/max(A.sum(),1),3),'CSI',round(t/((A|F)&In).sum(),3))
