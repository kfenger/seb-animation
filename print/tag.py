import qrcode, trimesh, zxingcpp, zipfile, numpy as np
from shapely.geometry import box, Polygon, Point
from shapely.ops import unary_union
from shapely.affinity import translate
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from PIL import Image, ImageDraw,ImageFilter
from xml.etree import ElementTree as ET
url='https://kfenger.github.io/seb-animation/'
qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q,border=4,box_size=24)
qr.add_data(url)
qr.make(fit=True)
qr.make_image().save('Seb-QR.png')
matrix=np.array(qr.get_matrix())
pitch=1.1
n=len(matrix)
sz=pitch*n
print('modules',n,sz)
base=Polygon([(-26,35),(26,35),(26,27),(31,-25),(4,-29),(0,-23.5),(-4,-29),(-31,-25),(-26,27)]).buffer(-1.3).buffer(1.3)
base=base.difference(Point(-21,30).buffer(2.3))
pixels=[]
for row,col in zip(*np.where(matrix)):
    x=(col-n/2)*pitch
    y=(n/2-row-1)*pitch+1
    pixels.append(box(x,y,x+pitch,y+pitch))
modules=unary_union(pixels).buffer(-.08,quad_segs=2).buffer(.075,quad_segs=2).simplify(.001)
def lettering(s):
    shape=Polygon()
    for path in TextPath((0,0),s,size=4.2,prop=FontProperties(family='DejaVu Sans',weight='bold')).to_polygons():
        shape=shape.symmetric_difference(Polygon(path).buffer(0))
    x,y,X,Y=shape.bounds
    return translate(shape,-(x+X)/2,30-(y+Y)/2)
tree=Polygon([(21,33.2),(18,29.6),(19.6,29.6),(17.6,27.6),(20.4,27.6),(20.4,26.5),(21.6,26.5),(21.6,27.6),(24.4,27.6),(22.4,29.6),(24,29.6)])
mark=unary_union([modules,lettering('GOD JUL, SEB!'),tree,box(-24,24.9,24,25.9),box(-24,33.8,24,34.5)])
print(mark.difference(base).bounds,lettering("GOD JUL, SEB!").bounds)
assert base.covers(mark)
def solid(p,h,z):
    parts=[]
    for part in getattr(p,'geoms',[p]):
        m=trimesh.creation.extrude_polygon(part,h,engine='earcut')
        assert m.is_volume
        parts.append(m.apply_translation([0,0,z]))
    return trimesh.util.concatenate(parts)
white=solid(base,1.2,0)
black=solid(mark,.4,1.2)
merged=trimesh.boolean.union([white,black],engine='manifold')
assert merged.is_volume
merged.export('Seb.stl')
assert trimesh.load('Seb.stl').is_volume
print(merged.extents,merged.volume*0.00124)
def part(m,id,name):
    vertices=''.join('<vertex x="%.6f" y="%.6f" z="%.6f"/>'%tuple(v) for v in m.vertices)
    faces=''.join('<triangle v1="%d" v2="%d" v3="%d"/>'%tuple(f) for f in m.faces)
    return f'<object id="{id}" name="{name}" type="model" pid="1" pindex="{id-2}"><mesh><vertices>{vertices}</vertices><triangles>{faces}</triangles></mesh></object>'
xml='''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="nb-NO" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
<resources><basematerials id="1"><base name="White PLA" displaycolor="#FFFFFF"/><base name="Black PLA" displaycolor="#000000"/></basematerials>'''+part(white,2,'White PLA')+part(black,3,'Black PLA')+'''<object id="4" type="model" name="Seb"><components><component objectid="2"/><component objectid="3"/></components></object></resources><build><item objectid="4" transform="1 0 0 0 1 0 0 0 1 110 110 0"/></build></model>'''
with zipfile.ZipFile('Seb.3mf','w',8) as f:
    f.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    f.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    f.writestr('3D/3dmodel.model',xml)
    f.writestr('Metadata/model_settings.config','<config><object id="4"><metadata key="name" value="Seb"/><metadata key="extruder" value="1"/><part id="2" subtype="normal_part"><metadata key="name" value="White PLA"/><metadata key="extruder" value="1"/></part><part id="3" subtype="normal_part"><metadata key="name" value="Black PLA"/><metadata key="extruder" value="2"/></part></object></config>')
with zipfile.ZipFile('Seb.3mf') as f:
    root=ET.fromstring(f.read('3D/3dmodel.model'))
    parts=[]
    for mesh in root.findall('.//{*}mesh'):
        v=[[float(e.get(k)) for k in ('x','y','z')] for e in mesh[0]]
        t=[[int(e.get(k)) for k in ('v1','v2','v3')] for e in mesh[1]]
        m=trimesh.Trimesh(v,t)
        assert m.is_volume
        parts.append(m)
def check(m):
    preview=Image.new('RGB',(700,720),'#294340')
    d=ImageDraw.Draw(preview)
    for z,color in [(1.2,'white'),(1.6,'black')]:
        for tri in m.triangles[np.all(np.isclose(m.triangles[:,:,2],z),axis=1) & (m.face_normals[:,2]>.99)]:
            d.polygon([(round(350+x*10),round(390-y*10)) for x,y,_ in tri],fill=color)
    for angle in [0,20,90,167]:
        p=preview.rotate(angle,expand=True).resize((420,420)).filter(ImageFilter.GaussianBlur(.85))
        assert zxingcpp.read_barcode(p).text==url
    preview.save('Seb-preview.png')
check(trimesh.load('Seb.stl'))
check(trimesh.util.concatenate(parts))
assert zxingcpp.read_barcode(Image.open('Seb-QR.png').convert('RGB')).text==url
print('All QR checks passed')
