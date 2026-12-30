import sys,time,os; A=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[A,A+'/../casa',A+'/../galpao']; import bpy,math; from mathutils import Vector as V
# python quadro.py partes.blend,... W H amostras saida_#.png cams fase [exposição a mais]
CAM={'z':((-91.9,15.4,1.7),(-91.7,11.6,2.0),26),'y':((-94,15.2,1.8),(-89.9,20.4,2.4),24),'r':((-96.6,15.2,1.85),(-62,16.25,2.9),23),'s':((-86.5,17.6,1.7),(-60,14.6,3.1),26),'j':((-103.55,15.4,12.6),(-70,15.6,1.2),22),'v':((-51,14.6,1.75),(-90,16.6,5.0),24),'m':((-48,-108,54),(-49,-2,2),32),
 'n':((-88.5,12.6,1.75),(-85.5,20.4,4.2),18),'n2':((-73,12.6,1.75),(-69,20.4,4.2),18),'u':((-84.5,19.4,1.75),(-88.5,11.6,4.2),18),'l':((-75.8,19.5,1.75),(-75.8,2,2.6),22),'d':((-90,13.4,1.6),(-88.6,20.4,1.9),30),'g':((-75.8,11.5,1.7),(-75.8,2,1.5),40),'t':((-38,15.3,1.6),(-28,12,1.6),28)}
def junta(L):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for f in L.split(','):
        n=os.path.basename(f)[:-6]
        with bpy.data.libraries.load(os.path.abspath(f),link=True) as (de,pa): pa.collections=[n]
        e=bpy.data.objects.new('p_'+n,None); e.instance_type='COLLECTION'; e.instance_collection=bpy.data.collections[n]; bpy.context.scene.collection.objects.link(e)
if __name__=='__main__':
    a=sys.argv; W,H,am=map(int,a[2:5]); junta(a[1]); import luz,clima; ex=clima.aplica(a[7],[CAM[c][0] for c in a[6].split(',')])+(float(a[8]) if len(a)>8 else 0); s=bpy.context.scene; s.cycles.use_light_tree=True
    for c in a[6].split(','): t=time.time(); luz.camera(*CAM[c]); luz.render(os.path.abspath(a[5].replace('#',f'{c}_{a[7]}')),W,H,am,ex); print(c,a[7],round(time.time()-t,1),flush=True)
