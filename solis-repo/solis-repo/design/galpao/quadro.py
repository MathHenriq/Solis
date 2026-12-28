import sys,time; sys.path.insert(0,'.'); t=time.time()
from nucleo import *; import luz,re
src=open('prova.py').read(); exec(re.search(r'^CAM=.*$',src,re.M)[0])
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(sys.argv[1])); W,H,am,sai=int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5]
for c in sys.argv[6]: luz.camera(*CAM[c]); luz.render(sai.replace('#',c),W,H,am,float(sys.argv[7])); print(c,round(time.time()-t,1))
