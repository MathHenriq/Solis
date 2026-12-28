"""Três panoramas da sala (o que o latão, o vidro e o piso encerado refletem), na orientação do three.js."""
import sys; sys.path.insert(0,'.')
from nucleo import *; import luz
bpy.ops.wm.open_mainfile(filepath=AQUI+'/out/final2.blend'); bpy.data.objects.remove(bpy.data.objects['nevoa']); s=bpy.context.scene
for n,p in (('sala',(-1.2,6.6,1.9)),('baixo',(3.0,12.9,1.55)),('cima',(3.2,11.4,4.4))):
    c=bpy.data.cameras.new(n); c.type='PANO'; c.panorama_type='EQUIRECTANGULAR'; c.clip_start=.05; o=bpy.data.objects.new(n,c); o.location=p; o.rotation_euler=(math.pi/2,0,-math.pi/2); s.collection.objects.link(o); s.camera=o
    s.render.image_settings.file_format='HDR'; luz.render(f'{AQUI}/out/vivo/pano_{n}.hdr',1024,512,int(sys.argv[1]),0,'None'); print('pano',n)
