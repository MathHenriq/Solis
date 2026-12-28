"""Esculpir por distância: formas que se fundem macias (campo de distância -> malha), com a normal tirada do próprio campo."""
import numpy as np
from skimage.measure import marching_cubes
n_=lambda v: np.sqrt((v*v).sum(-1))
A=lambda *p: np.array(p,float)
def esfera(p,c,r): return n_(p-A(*c))-r
def elip(p,c,r,rot=None):
    q=p-A(*c); q=q@rot if rot is not None else q; r=A(*r); k0=n_(q/r); k1=n_(q/(r*r)); return k0*(k0-1)/np.maximum(k1,1e-9)
def cone(p,a,b,ra,rb):
    """cápsula com raio diferente em cada ponta"""
    a=A(*a);b=A(*b); d=b-a; t=np.clip(((p-a)@d)/(d@d),0,1); return n_(p-a-t[...,None]*d)-(ra+(rb-ra)*t)
def bloco(p,c,h,r=0,rot=None):
    q=p-A(*c); q=q@rot if rot is not None else q; q=np.abs(q)-(A(*h)-r); return n_(np.maximum(q,0))+np.minimum(q.max(-1),0)-r
def u(a,b,k=0):
    if k<=0: return np.minimum(a,b)
    h=np.maximum(k-np.abs(a-b),0)/k; return np.minimum(a,b)-h*h*k*.25
def tira(a,b,k=0): return -u(-a,b,k)
def cruza(a,b,k=0): return -u(-a,-b,k)
def sulco(d,plano,larg,fundo):
    """risco fino na superfície onde o plano passa"""
    return d+fundo*np.exp(-(plano/larg)**2)
def espelha(p): return np.stack([np.abs(p[...,0]),p[...,1],p[...,2]],-1)
def malha(f,lo,hi,passo,blocos=1):
    """malha (vértices, normais, triângulos) da superfície f=0 dentro da caixa"""
    lo=A(*lo);hi=A(*hi); n=np.ceil((hi-lo)/passo).astype(int)+1; g=[lo[k]+np.arange(n[k])*passo for k in range(3)]; D=np.empty(n,'f4')
    for i in range(0,n[0],24): X=np.stack(np.meshgrid(g[0][i:i+24],g[1],g[2],indexing='ij'),-1); D[i:i+24]=f(X)
    v,t,_,_=marching_cubes(D,0,spacing=(passo,)*3); v=v+lo; e=passo*.6; G=np.stack([f(v+e*np.eye(3)[k])-f(v-e*np.eye(3)[k]) for k in range(3)],1); G/=np.linalg.norm(G,axis=1,keepdims=True)+1e-12; return v,G,t
def giro(x=0,y=0,z=0):
    a,b,c=np.radians([x,y,z]); X=np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]]); Y=np.array([[np.cos(b),0,np.sin(b)],[0,1,0],[-np.sin(b),0,np.cos(b)]]); Z=np.array([[np.cos(c),-np.sin(c),0],[np.sin(c),np.cos(c),0],[0,0,1]]); return Z@Y@X
def pro_blender(nome,V,N,T,mat=None):
    import bpy
    me=bpy.data.meshes.new(nome); me.vertices.add(len(V)); me.vertices.foreach_set('co',np.asarray(V,'f4').ravel()); me.loops.add(len(T)*3); me.loops.foreach_set('vertex_index',np.asarray(T,'i4').ravel()); me.polygons.add(len(T)); me.polygons.foreach_set('loop_start',np.arange(0,len(T)*3,3,'i4')); me.update(); me.validate()
    if N is not None: me.normals_split_custom_set_from_vertices(np.asarray(N,'f4'))
    o=bpy.data.objects.new(nome,me); bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o
