"""Mede cada modelo baixado (caixa em metros, eixo do Blender) e escreve dim.json, que decide o tamanho das texturas."""
import json,os
import numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__))); R={}
def matriz(n):
    if 'matrix' in n: return np.array(n['matrix'],float).reshape(4,4).T
    x,y,z,w=n.get('rotation',(0,0,0,1)); r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]); m=np.eye(4); m[:3,:3]=r*np.array(n.get('scale',(1,1,1))); m[:3,3]=n.get('translation',(0,0,0)); return m
for a in sorted(os.listdir('pm')):
    f=f'pm/{a}/{a}.gltf'
    if not os.path.exists(f): continue
    g=json.load(open(f)); P=[]
    def desce(i,m):
        n=g['nodes'][i]; m=m@matriz(n)
        if 'mesh' in n:
            for p in g['meshes'][n['mesh']]['primitives']:
                c=g['accessors'][p['attributes']['POSITION']]; lo,hi=c['min'],c['max']; P.extend((m@np.array([x,y,z,1]))[:3] for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2]))
        for k in n.get('children',[]): desce(k,m)
    for i in g['scenes'][g.get('scene',0)]['nodes']: desce(i,np.eye(4))
    P=np.array(P); P=np.stack([P[:,0],-P[:,2],P[:,1]],1); R[a]=[P.min(0).round(4).tolist(),P.max(0).round(4).tolist()]
if __name__=='__main__': json.dump(R,open('dim.json','w')); print(len(R),'modelos')
