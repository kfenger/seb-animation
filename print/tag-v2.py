import qrcode, trimesh, zxingcpp, zipfile, numpy as np
from shapely.geometry import box, Polygon, Point
from shapely.ops import unary_union
from shapely.affinity import translate
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from PIL import Image, ImageDraw,ImageFilter
from xml.etree import ElementTree as ET
url='https://kfenger.github.io/seb-animation/'
qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,border=4,box_size=24)
qr.add_data(url)
qr.make(fit=True)

matrix=np.array(qr.get_matrix())
pitch=.96
n=len(matrix)
sz=pitch*n
print('modules',n,sz)
# Tapered legs, shaped hems, belt and a 4 mm lanyard hole.
outline=Polygon([(-19.8,25.8),(19.8,25.8),(19.8,18.6),(21.4,13),(23.8,-20.4),(4,-24.8),(0,-18.1),(-4,-24.8),(-23.8,-20.4),(-21.4,13),(-19.8,18.6)])
silhouette=outline.buffer(-1.45).buffer(1.45,quad_segs=6)
hole=Point(-16,22.2).buffer(2,quad_segs=14)
base=silhouette.difference(hole)
pixels=[]
for row,col in zip(*np.where(matrix)):
    x=(col-n/2)*pitch
    y=(n/2-row-1)*pitch
    pixels.append(box(x,y,(col+1-n/2)*pitch,(n/2-row)*pitch))
modules=unary_union(pixels).buffer(-.207,quad_segs=3).buffer(.193,quad_segs=3).simplify(.004)
def lettering(s):
    shape=Polygon()
    for path in TextPath((0,0),s,size=5.1,prop=FontProperties(family='DejaVu Sans',weight='bold')).to_polygons():
        shape=shape.symmetric_difference(Polygon(path).buffer(0))
    x,y,X,Y=shape.bounds
    return translate(shape,1-(x+X)/2,22.2-(y+Y)/2)
from shapely.geometry import LineString
def tree(x):
    return translate(Polygon([(0,2.46),(-2,.02),(-1,.02),(-2.6,-1.65),(-.46,-1.65),(-.46,-2.4),(.46,-2.4),(.46,-1.65),(2.6,-1.65),(1,.02),(2,.02)]),x,22.2)
panel=box(-17.88,-17.88,17.88,17.88).buffer(1.05,quad_segs=6)
frame=base.difference(panel)
mark=unary_union([modules,frame])
gold=unary_union([lettering('CAT'),tree(14),tree(-10),*[LineString([(sign*4.7,-22.66),(sign*21.9,-18.89)]).buffer(.42,quad_segs=4) for sign in [-1,1]]])
assert frame.covers(gold)
assert base.covers(mark)
def solid(p,h,z):
    parts=[]
    for part in getattr(p,'geoms',[p]):
        m=trimesh.creation.extrude_polygon(part,h,engine='earcut')
        assert m.is_volume
        parts.append(m.apply_translation([0,0,z]))
    return trimesh.util.concatenate(parts)
white=solid(base,1.,0)
black=solid(mark,.4,1.)
yellow=solid(gold,.4,1.4)
merged=trimesh.boolean.union([white,black,yellow],engine='manifold')
assert merged.is_volume
merged.export('CAT-jul.stl')
assert trimesh.load('CAT-jul.stl').is_volume
print(merged.extents,merged.volume*0.00124)
def part(m,id,name):
    vertices=''.join('<vertex x="%.6f" y="%.6f" z="%.6f"/>'%tuple(v) for v in m.vertices)
    faces=''.join('<triangle v1="%d" v2="%d" v3="%d"/>'%tuple(f) for f in m.faces)
    return f'<object id="{id}" name="{name}" type="model" pid="1" pindex="{id-2}"><mesh><vertices>{vertices}</vertices><triangles>{faces}</triangles></mesh></object>'
xml='''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="nb-NO" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
<resources><basematerials id="1"><base name="White PLA" displaycolor="#FFFFFF"/><base name="Black PLA" displaycolor="#000000"/><base name="Yellow PLA" displaycolor="#FFC400"/></basematerials>'''+part(white,2,'White PLA')+part(black,3,'Black PLA')+part(yellow,4,'Yellow PLA')+'''<object id="5" type="model" name="Seb"><components><component objectid="2"/><component objectid="3"/><component objectid="4"/></components></object></resources><build><item objectid="5" transform="1 0 0 0 1 0 0 0 1 110 110 0"/></build></model>'''
with zipfile.ZipFile('CAT-jul.3mf','w',8) as f:
    f.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    f.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    f.writestr('3D/3dmodel.model',xml)
    f.writestr('Metadata/model_settings.config','<config><object id="5"><metadata key="name" value="Seb"/><metadata key="extruder" value="1"/><part id="2" subtype="normal_part"><metadata key="name" value="White PLA"/><metadata key="extruder" value="1"/></part><part id="3" subtype="normal_part"><metadata key="name" value="Black PLA"/><metadata key="extruder" value="2"/></part><part id="4" subtype="normal_part"><metadata key="name" value="Yellow PLA"/><metadata key="extruder" value="3"/></part></object></config>')
with zipfile.ZipFile('CAT-jul.3mf') as f:
    root=ET.fromstring(f.read('3D/3dmodel.model'))
    parts=[]
    for mesh in root.findall('.//{*}mesh'):
        v=[[float(e.get(k)) for k in ('x','y','z')] for e in mesh[0]]
        t=[[int(e.get(k)) for k in ('v1','v2','v3')] for e in mesh[1]]
        m=trimesh.Trimesh(v,t)
        assert m.is_volume
        parts.append(m)
def check(m):
    preview=Image.new('RGB',(600,620),'#294340')
    d=ImageDraw.Draw(preview)
    for z,color in [(1.,'white'),(1.4,'#101115'),(1.8,'#FFC400')]:
        for tri in m.triangles[np.all(np.isclose(m.triangles[:,:,2],z),axis=1) & (m.face_normals[:,2]>.99)]:
            d.polygon([(round(300+x*11),round(320-y*11)) for x,y,_ in tri],fill=color)
    for angle in [0,20,90,167]:
        p=preview.rotate(angle,expand=True).resize((420,420)).filter(ImageFilter.GaussianBlur(.85))
        assert zxingcpp.read_barcode(p).text==url
    preview.save('CAT-jul.png')
    qrimg=Image.new('RGB',(n*30,n*30),'white')
    draw=ImageDraw.Draw(qrimg)
    for tri in m.triangles[np.all(np.isclose(m.triangles[:,:,2],1.4),axis=1) & (m.face_normals[:,2]>.99)]:
        if abs(tri[:,:2]).max()<sz/2:
            draw.polygon([(round((n/2+x/pitch)*30),round((n/2-y/pitch)*30)) for x,y,_ in tri],fill='black')
    qrimg.resize((740,740),Image.Resampling.LANCZOS).save('CAT-QR.png')
check(trimesh.load('CAT-jul.stl'))
check(trimesh.util.concatenate(parts))
assert zxingcpp.read_barcode(Image.open('CAT-QR.png').convert('RGB')).text==url
print('All QR checks passed')
