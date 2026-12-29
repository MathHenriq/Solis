"""O que o vidro, a água da chaleira e a madeira encerada refletem: três panoramas (a sala, o jirau e o lado de fora)."""
import sys,os; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../galpao']
from nucleo import *; import luz
bpy.ops.wm.open_mainfile(filepath=AQ+'/out/vivo/base.blend'); [bpy.data.objects.remove(bpy.data.objects[n]) for n in ('alvo','sondas')]; s=bpy.context.scene
for n,p in (('sala',(.2,2.9,1.95)),('cima',(-1.4,5.8,4.05)),('fora',(-1.6,-5.6,1.05))):
    c=bpy.data.cameras.new(n); c.type='PANO'; c.panorama_type='EQUIRECTANGULAR'; c.clip_start=.05; o=bpy.data.objects.new(n,c); o.location=p; o.rotation_euler=(math.pi/2,0,-math.pi/2); s.collection.objects.link(o); s.camera=o
    s.render.image_settings.file_format='HDR'; luz.render(f'{AQ}/out/vivo/pano_{n}.hdr',1024,512,int(sys.argv[1]),0,'None'); print('pano',n)
