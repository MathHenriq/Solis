import sys,time,os; sys.path[:0]=[os.path.dirname(os.path.abspath(__file__)),os.path.join(os.path.dirname(os.path.abspath(__file__)),'../galpao')]; import bpy,math; from mathutils import Vector as V; import luz,os; luz.WB=float(os.environ.get('WB',0))
# python quadro.py arq.blend W H amostras saida_#.png cams [exp] [sol az,el,forca] [giro] [nevoa]
CAM={'a':((-3.2,-19.5,.75),(1.2,1.5,2.35),28),'p':((-4.15,-14.6,.98),(.55,1.4,2.05),24),'q':((-.35,-1.15,2.02),(3.6,-12,.9),22),'w':((1.6,2.6,1.62),(2.2,-6,1.22),24),'b':((-9.8,-11.5,1.0),(.6,1.0,2.3),30),'c':((6.8,-9.2,1.35),(-1.2,1.2,2.5),24),'d':((-3.6,-7.2,1.45),(1.1,1.5,2.5),24),'z':((22,-26,16),(0,2,1),35),
     'i':((3.55,3.05,1.92),(-2.6,1.95,1.70),17),'j':((-1.7,.75,2.05),(1.0,7,1.9),20),'k':((3.55,1.05,1.95),(-2.9,5.2,1.72),17),'n':((2.75,2.05,1.72),(1.35,.2,1.13),28),'l':((.1,1.5,1.45),(-4.0,3.75,1.35),24),'m':((-.4,4.4,1.6),(-2.6,6.9,1.75),26),'v':((-3.4,-1.9,1.9),(3.6,-1.6,1.55),20)}
a=sys.argv; bpy.ops.wm.open_mainfile(filepath=a[1]); W,H,am=int(a[2]),int(a[3]),int(a[4]); ex=float(a[7]) if len(a)>7 else .3; az,el,f=[float(x) for x in (a[8] if len(a)>8 else '235,15,9').split(',')]; gi=float(a[9]) if len(a)>9 else 88
e=math.radians(el); z=math.radians(az); p=V((math.cos(z)*math.cos(e),math.sin(z)*math.cos(e),math.sin(e))); luz.sol(tuple(-p),f,'#ffc081',.7); luz.ceuhdr(a[10] if len(a)>10 else 'kloppenheim_06_puresky',gi,float(a[11]) if len(a)>11 else 1.0)
if len(a)>12 and float(a[12]): luz.nevoa(float(a[12]),.55); q=bpy.data.objects['nevoa']; q.scale=(8.1/11.6,6.7/18.6,6.2/8.6); q.location=(0,3.5,3.55)
for o in bpy.data.objects:
    if o.type=='LIGHT' and o.data.type=='POINT': o.data.energy*=float(a[13]) if len(a)>13 else 1
for c in a[6]: t=time.time(); luz.camera(*CAM[c]); luz.render(a[5].replace('#',c),W,H,am,ex); print(c,round(time.time()-t,1))
