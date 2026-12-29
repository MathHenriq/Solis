"""A casa de toras: paredes, telhado de tabuinha, varanda, chaminé de pedra. Desenho próprio. Frente (lago) em y=0; fundo em y=7."""
from nucleo import *; import numpy as np
from mathutils import noise
from fora import _malha,alt,folha
HX,FD=4.2,7.0; P0=.46; BE=P0+2.62; INC=.86; CUM=BE+INC*HX; RT=.135; PA=.247; VAR=-2.95; MEZ=P0+2.42; MZ0=4.55
def zt(x): return CUM-INC*abs(x)                                  # face de baixo do telhado
CAT.update({
 'tora':  ('rough_wood',1.25,'#8a5c34',.7,0,.42,{'t':(2.10,1.68,1.24),'sat':.85,'rot':0,'mac':.16}),
 'toraf': ('rough_wood',1.25,'#7a5434',.75,0,.42,{'t':(1.62,1.24,.88),'sat':.95,'rot':0,'mac':.25}),
 'tabuao':('wood_shutter',1.6,'#8a5c34',.55,0,.35,{'t':(1.12,1.18,1.16),'sat':.62,'rot':1,'asp':.8}),
 'deck':  ('rough_wood',1.1,'#6d5a44',.8,0,.35,{'t':(.98,.80,.62),'sat':.9,'rot':1}),
 'pedra': ('rock_boulder_dry',1.3,'#77736c',.85,0,.55,{'t':(.86,.82,.76)}),
 'pedra2':('rock_surface',1.4,'#77736c',.85,0,.55,{'t':(.95,.88,.80)}),
 'rejunte':('concrete_wall_006',1.5,'#8d8474',.95,0,0,{'t':(1.0,.93,.82)}),
 'calafeto':('concrete_wall_006',1.2,'#a89a80',.95,0,0,{'t':(1.55,1.40,1.12)}),
 'telha': ('rough_wood',.9,'#5a4a3a',.85,0,.6,{'t':(.62,.55,.47),'rot':1}),
 'pinus': ('wood_shutter',1.3,'#a9743f',.5,0,.3,{'t':(1.65,1.72,1.66),'sat':.60,'rot':1,'asp':.8}),
 'linhoc':(None,1,'#cfc3a8',.95,0,.0,{}),
})
def anel():
    """topo de tora: anéis de crescimento e rachaduras"""
    if 'anel' in MATS: return MATS['anel']
    m=bpy.data.materials.new('anel'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; b.inputs['Roughness'].default_value=.8; uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'
    w=n.new('ShaderNodeTexWave'); w.wave_type='RINGS'; w.rings_direction='Z'; w.inputs['Scale'].default_value=26; w.inputs['Distortion'].default_value=1.4; w.inputs['Detail'].default_value=3; w.inputs['Detail Scale'].default_value=.6; l.new(uv.outputs[0],w.inputs[0]); r=n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(*lin('#6b4526'),1); r.color_ramp.elements[1].color=(*lin('#c79a63'),1); l.new(w.outputs[0],r.inputs[0])
    z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=9; z.inputs['Detail'].default_value=6; l.new(uv.outputs[0],z.inputs[0]); q=n.new('ShaderNodeMapRange'); q.inputs[3].default_value=.55; q.inputs[4].default_value=1.15; l.new(z.outputs['Fac'],q.inputs[0]); h=n.new('ShaderNodeHueSaturation'); l.new(q.outputs[0],h.inputs['Value']); l.new(r.outputs[0],h.inputs['Color']); l.new(h.outputs[0],b.inputs['Base Color']); MATS['anel']=m; return m
def tora(a,b,r=RT,m='tora',n=18,torto=.012,p=(1,1)):
    """tronco descascado de a até b: engrossa e entorta um pouco, com os anéis nas pontas"""
    a,b=V(a),V(b); d=b-a; L=d.length; t=d.normalized(); u=t.cross(V((0,0,1))); u=(V((1,0,0)) if u.length<1e-3 else u).normalized(); w=t.cross(u); N=max(2,int(L/.32)); s=R.random()*90; bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); an=[]; ox,oy=R.random()*5,R.random()*5
    for i in range(N+1):
        k=i/N; c=a+d*k+u*torto*noise.noise(V((s,k*L*.5,0)))+w*torto*noise.noise(V((s,k*L*.5,9))); e=[]
        for j in range(n): g=j/n*math.tau; rr=r*(1+.035*noise.noise(V((s+math.cos(g)*.8,math.sin(g)*.8,k*L*.9)))); e.append(bm.verts.new(c+(u*math.cos(g)+w*math.sin(g))*rr))
        an.append(e)
    for i in range(N):
        for j in range(n):
            f=bm.faces.new((an[i][j],an[i][(j+1)%n],an[i+1][(j+1)%n],an[i+1][j]))
            for lp,(x,y) in zip(f.loops,((i,j),(i,j+1),(i+1,j+1),(i+1,j))): lp[uv].uv=(y/n*math.tau*r+oy,x/N*L+ox)
    for q,e,sg in ((0,an[0],-1),(1,an[-1],1)):
        if not p[q]: continue
        c=a if q==0 else b; i2=[bm.verts.new(c+(v.co-c)*.9+t*sg*.010) for v in e]; ct=bm.verts.new(c+t*sg*.012)
        for j in range(n):
            k=(j+1)%n; A=(e[j],e[k],i2[k],i2[j]); f=bm.faces.new(A if sg>0 else A[::-1]); f2=bm.faces.new((i2[j],i2[k],ct) if sg>0 else (i2[k],i2[j],ct))
            for g in (f,f2):
                g.material_index=1
                for lp in g.loops: z=lp.vert.co-c; lp[uv].uv=(z.dot(u)+.02*math.sin(s),z.dot(w))
    bm.normal_update(); o=_o('tora',bm,m,True,50); o.data.materials.append(anel()); return o
from nucleo import _obj as _o
def parede(eixo,fixo,a0,a1,topo,vaos=(),des=0,m='tora',sobra=.34):
    """toras deitadas, cortadas nos vãos (a0,a1,z0,z1 ou função z→(a0,a1)); eixo 'x' ou 'y'"""
    z=P0-.05+PA*(.5+des); pt=(lambda a,z:(a,fixo,z)) if eixo=='x' else (lambda a,z:(fixo,a,z))
    while True:
        e=topo(z+RT*.6)
        if e is None: break
        lo,hi=(a0-sobra,a1+sobra) if e is True else e; c=[]
        for v in vaos:
            f=v(z) if callable(v) else ((v[0],v[1]) if v[2]-RT*.35<z<v[3]+RT*.35 else None)
            if f: c.append(f)
        x=lo
        for p,q in sorted(c)+[(hi,hi)]:
            if p-x>.12: tora(pt(x,z),pt(p,z),RT*R.uniform(.96,1.04),m)
            x=max(x,q)
        z+=PA
def vidro():
    if 'vidro' in MATS: return MATS['vidro']
    m=bpy.data.materials.new('vidro'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; n.clear(); o=n.new('ShaderNodeOutputMaterial'); t=n.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(.95,.97,.95,1); g=n.new('ShaderNodeBsdfAnisotropic'); g.inputs['Roughness'].default_value=.02; f=n.new('ShaderNodeFresnel'); f.inputs[0].default_value=1.45; x=n.new('ShaderNodeMixShader'); lp=n.new('ShaderNodeLightPath'); y=n.new('ShaderNodeMixShader')
    z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=1.7; b=n.new('ShaderNodeBump'); b.inputs['Distance'].default_value=.004; l.new(z.outputs['Fac'],b.inputs['Height']); l.new(b.outputs[0],g.inputs['Normal'])
    l.new(f.outputs[0],x.inputs[0]); l.new(t.outputs[0],x.inputs[1]); l.new(g.outputs[0],x.inputs[2]); l.new(lp.outputs['Is Shadow Ray'],y.inputs[0]); l.new(x.outputs[0],y.inputs[1]); l.new(t.outputs[0],y.inputs[2]); l.new(y.outputs[0],o.inputs[0]); MATS['vidro']=m; return m
def janela(x0,x1,z0,z1,nx,nz,fl=2,m='pinus'):
    """janela de caixilho de madeira, na frente (y=0 é o meio da parede); fl folhas"""
    w,h=x1-x0,z1-z0; cx,cz=(x0+x1)/2,(z0+z1)/2; E=.32
    for x in (x0-.0,x1+.0): caixa(.06,E,h+.06,(x,0,cz),m,.006)
    caixa(w+.06,E,.06,(cx,0,z1),m,.006); caixa(w+.30,E+.12,.055,(cx,-.03,z0-.01),m,.01)
    for y in (-E/2-.012,E/2+.012):
        for s in (-1,1): caixa(.13,.03,h+.30,(cx+s*(w/2+.06),y,cz),m,.006)
        caixa(w+.40,.036,.15,(cx,y-.003*(1 if y<0 else -1),z1+.10),m,.008)
        if y<0: caixa(w+.46,.07,.03,(cx,y,z1+.19),m,.006)
    fw=(w-.06)/fl
    for k in range(fl):
        a=x0+.03+k*fw; c=a+fw/2
        for x in (a+.026,a+fw-.026): caixa(.052,.045,h-.06,(x,-.03,cz),m,.005)
        for z in (z0+.03+.03,z1-.03-.026): caixa(fw-.004,.041,.056,(c,-.03,z),m,.005)
        for i in range(1,nx): caixa(.022,.027,h-.1,(a+fw*i/nx,-.03,cz),m,.003)
        for j in range(1,nz): caixa(fw-.05,.03,.022,(c,-.03,z0+h*j/nz),m,.003)
    caixa(w-.08,.004,h-.08,(cx,-.03,cz),vidro(),0)
def porta(x0,x1,z1,abre=62):
    w=x1-x0; h=z1-P0; cx=(x0+x1)/2; m='pinus'
    for x in (x0,x1): caixa(.07,.34,h+.05,(x,0,P0+h/2),m,.006)
    caixa(w+.07,.34,.07,(cx,0,z1),m,.006); caixa(w+.1,.36,.045,(cx,0,P0-.0),'deck',.006)
    for y in (-.182,.182):
        for s in (-1,1): caixa(.14,.03,h+.14,(cx+s*(w/2+.07),y,P0+h/2+.06),m,.006)
        caixa(w+.44,.036,.17,(cx,y,z1+.11),m,.008)
    ob=[]; ad=ob.append; n=6; H=h-.05; W=w-.08
    for i in range(n): ad(caixa(W/n-.004,.045,H,(W/n*(i+.5),0,H/2),'tabuao',.006))
    for z in (.28,1.02,H-.25): ad(caixa(W-.06,.028,.13,(W/2,.034,z),'tabuao',.006))
    ad(viga((.1,.034,.36),(W-.1,.034,.96),.028,.11,'tabuao',.005))
    for z in (.28,H-.25): ad(caixa(W*.72,.008,.045,(W*.36,-.027,z),'ferro',.002)); ad(torno([(0,0),(.03,.002),(.034,.008),(0,.012)],(W*.72,-.028,z),'ferro',16,(math.pi/2,0,0))); [ad(torno([(.011,0),(.009,.007),(0,.01)],(W*(.08+.2*k),-.031,z),'ferro',10,(math.pi/2,0,0))) for k in range(4)]
    ad(tubo([(W-.09,-.03,.92),(W-.09,-.075,.95),(W-.09,-.08,1.05),(W-.09,-.075,1.15),(W-.09,-.03,1.18)],.009,'ferro',10,5)); ad(caixa(.05,.008,.34,(W-.09,-.027,1.05),'ferro',.003)); ad(torno([(0,0),(.02,.004),(.022,.03),(.014,.045),(0,.05)],(W-.09,.02,1.05),'latao',20,(-math.pi/2,0,0)))
    grupo(ob,(x0+.04,.10,P0+.03),math.radians(abre))
def celulas(w,h,t,q,rel=3):
    """divide um retângulo w×h em pedras irregulares (Voronoi relaxado) de tamanho ~t"""
    n=max(3,int(w*h/(t*t))); S=[V((q.uniform(0,w),q.uniform(0,h)*1,0)) for _ in range(n)]
    def cel(i):
        P=[(0,0),(w,0),(w,h),(0,h)]; a=S[i]
        for b in sorted((s for j,s in enumerate(S) if j!=i),key=lambda s:(s.x-a.x)**2+((s.y-a.y)*1.25)**2)[:18]:
            nx,ny=b.x-a.x,(b.y-a.y)*1.55; k=nx*(a.x+b.x)/2+ny*(a.y+b.y)/2; Q=[]
            for (x0,y0),(x1,y1) in zip(P,P[1:]+P[:1]):
                d0,d1=nx*x0+ny*y0-k,nx*x1+ny*y1-k
                if d0<=0: Q.append((x0,y0))
                if d0*d1<0: u=d0/(d0-d1); Q.append((x0+(x1-x0)*u,y0+(y1-y0)*u))
            P=Q
            if len(P)<3: return []
        return P
    for _ in range(rel):
        for i in range(n):
            P=cel(i)
            if P: S[i]=V((sum(p[0] for p in P)/len(P),sum(p[1] for p in P)/len(P),0))
    return [c for c in (cel(i) for i in range(n)) if len(c)>2]
def pedras(w,h,t=.24,sem=1,prof=(.035,.085),fundo=.06,mats=('pedra','pedra2'),vao=.007):
    """muro de pedra de rio, de frente pra -y, com a origem no canto de baixo"""
    q=random.Random(sem); ob=[caixa(w,fundo,h,(w/2,fundo/2,h/2),'rejunte',.002,des=(q.random()*3,q.random()*3))]; por={m:bmesh.new() for m in mats}; uvs={m:por[m].loops.layers.uv.new('UV') for m in mats}; srt={m:por[m].faces.layers.float.new('sorte') for m in mats}
    for P in celulas(w,h,t,q):
        cx,cy=sum(p[0] for p in P)/len(P),sum(p[1] for p in P)/len(P); r=max(.02,min(math.hypot(p[0]-cx,p[1]-cy) for p in P)); s=1-vao/r*1.1; P=[(cx+(x-cx)*s,cy+(y-cy)*s) for x,y in P]
        for _ in range(3): P=[z for (x0,y0),(x1,y1) in zip(P,P[1:]+P[:1]) for z in ((x0*.78+x1*.22,y0*.78+y1*.22),(x0*.22+x1*.78,y0*.22+y1*.78))]
        m=q.choice(mats); bm=por[m]; d=q.uniform(*prof); an=[]; ox,oy=q.random()*5,q.random()*5; ti,tj=q.uniform(-.25,.25),q.uniform(-.25,.25); sv=q.random(); k0=q.random()*50
        for e,z in ((1,-.012),(1,d*.35),(.955,d*.68),(.84,d*.9),(.6,d*1.0),(.28,d*1.03)):
            an.append([bm.verts.new((cx+(x-cx)*e,-(z+((x-cx)*ti+(y-cy)*tj)*(1 if z>d*.5 else 0)+.012*noise.noise(V((x*9+k0,y*9,e)))),cy+(y-cy)*e)) for x,y in P])
        fs=[bm.faces.new((A[i],A[(i+1)%len(A)],B[(i+1)%len(A)],B[i])) for A,B in zip(an,an[1:]) for i in range(len(A))]+[bm.faces.new(an[-1])]
        for f in fs:
            f[srt[m]]=sv; f.smooth=True
            for lp in f.loops: c=lp.vert.co; lp[uvs[m]].uv=(c.x+ox+c.y*.6,c.z+oy+c.y*.6)
    for m in mats:
        bm=por[m]; bm.normal_update(); me=bpy.data.meshes.new('pedras'); bm.to_mesh(me); bm.free(); me.materials.append(mat(m)); o=bpy.data.objects.new('pedras',me); bpy.context.scene.collection.objects.link(o); ob.append(o)
    return ob
def vaos_frente():
    zb=BE+.20; hw=2.35
    def emp(z):                                                          # o vidro do frontão acompanha o telhado
        if z<zb-RT*.35: return None
        w=min(hw,(CUM-.62-z)/INC); return (-w-.05,w+.05) if w>.1 else None
    return [(-2.25,-1.15,P0-1,P0+2.12),(.25,3.25,P0+.78,P0+2.18),(-3.72,-2.86,P0+.95,P0+2.12)],emp
def frontao():
    """o vidro alto do frontão, virado pro lago"""
    zb=BE+.20; hw=2.35; tp=lambda x:CUM-.62-INC*abs(x)
    for y in (-.02,):
        c=[(-hw,zb),(hw,zb),(hw,tp(hw)),(0,tp(0)),(-hw,tp(hw))]
        for (a,b),(d,e) in zip(c,c[1:]+c[:1]): viga((a,y,b),(d,y,e),.30,.11,'pinus',.008)
        for y2 in (-.17,.17):
            for (a,b),(d,e) in zip(c,c[1:]+c[:1]): viga((a,y2,b),(d,y2,e),.03,.17,'pinus',.006)
        for x in (-1.57,-.78,0,.78,1.57): caixa(.05 if x else .09,.08,tp(x)-zb,(x,y,(tp(x)+zb)/2),'pinus',.005)
        z=zb+.72; w=min(hw,(CUM-.62-z)/INC); caixa(2*w,.06,.045,(0,y,z),'pinus',.005); z=zb+1.5; w=min(hw,(CUM-.62-z)/INC); caixa(2*w,.06,.045,(0,y,z),'pinus',.005) if w>.2 else None
        v=chapa(c,.004,vidro()); v.location=(0,y,0)
JE=[(.75,1.75,P0+.95,P0+2.12),(5.05,6.05,P0+.95,P0+2.0)]; JD=[(1.15,2.75,P0+.78,P0+2.18),(5.0,6.2,P0+1.12,P0+2.05)]; JF=[(-.55,.55,MEZ+.75,MEZ+1.75)]
def paredes():
    vf,emp=vaos_frente(); lat=lambda z:True if z<BE+.02 else None
    def gab(z):
        if z<BE: return True
        w=(zt(0)-.10-z)/INC; return (-w,w) if w>.25 else None
    parede('x',0,-HX,HX,gab,vf+[emp],0,'tora'); parede('x',FD,-HX,HX,gab,JF,0,'tora')
    parede('y',-HX,0,FD,lat,JE,.5,'tora'); parede('y',HX,0,FD,lat,JD,.5,'tora')
    # calafeto entre as toras
    zb=BE+.20; hw=2.35; tp=lambda x:CUM-.62-INC*abs(x); R4=lambda v:[(v[0],v[2]),(v[1],v[2]),(v[1],v[3]),(v[0],v[3])]
    pent=[(-HX,P0-.1),(HX,P0-.1),(HX,zt(HX)-.02),(0,zt(0)-.04),(-HX,zt(HX)-.02)]
    chapa(pent,.13,'calafeto',[R4((-2.25,-1.15,P0-.05,P0+2.12))]+[R4(v) for v in vf[1:]]+[[(-hw,zb),(hw,zb),(hw,tp(hw)),(0,tp(0)),(-hw,tp(hw))]])
    p=chapa(pent,.13,'calafeto',[R4(v) for v in JF]); p.location=(0,FD,0)
    for x,J in ((-HX,JE),(HX,JD)): p=chapa([(0,P0-.1),(FD,P0-.1),(FD,BE),(0,BE)],.13,'calafeto',[R4(v) for v in J]); p.rotation_euler=(0,0,math.pi/2); p.location=(x,0,0)
    porta(-2.25,-1.15,P0+2.12); janela(*vf[1],2,3,4 if False else 3); janela(*vf[2],2,3,1); frontao()
    for x,J,s in ((-HX,JE,-1),(HX,JD,1)):
        for a,b,z0,z1 in J: grupo(pega(janela,-(b-a)/2,(b-a)/2,z0,z1,2,3,2),(x,(a+b)/2,0),s*math.pi/2)
    for v in JF: grupo(pega(janela,*v,2,2,2),(0,FD,0),math.pi)
def fundacao():
    for x0,y0,L,rz,s in ((-HX-.17,-.17,2*HX+.34,0,3),(HX+.17,-.17,FD+.34,math.pi/2,4),(-HX-.17,FD+.17,FD+.34,-math.pi/2,5),(HX+.17,FD+.17,2*HX+.34,math.pi,6)): grupo(pedras(L,.72,.26,s,fundo=.12),(x0,y0,P0-.05-.72),rz)
def telhado():
    """caibros roliços, forro de tábua e tabuinhas; o musgo cresce mais perto do beiral"""
    y0,y1=VAR-.35,FD+.75; X=HX+.85; q=random.Random(5)
    tora((0,y0+.12,CUM-.17),(0,y1-.1,CUM-.17),.15,'tora')
    for s in (-1,1): tora((s*2.15,y0+.12,zt(2.15)-.15),(s*2.15,y1-.1,zt(2.15)-.15),.125,'tora'); tora((s*HX,y0+.12,BE-.02),(s*HX,y1-.1,BE-.02),.14,'tora')
    y=y0+.25
    while y<y1-.1:
        for s in (-1,1): tora((s*.02,y,zt(0)+.035),(s*X,y,zt(X)+.035),.062,'tora',12)
        y+=.92
    L=math.hypot(X,INC*X); ux,uz=X/L,-INC*X/L; nx,nz=INC*X/L,X/L; e0=.10
    for s in (-1,1):
        t=0
        while t<L:                                                        # forro, tábua por tábua
            w=q.uniform(.13,.17); c=t+w/2; yy=y0
            while yy<y1:
                d=min(q.uniform(2.2,4.2),y1-yy); d=y1-yy if y1-yy-d<.6 else d; caixa(w-.004,d-.003,.022,(s*c*ux,yy+d/2,CUM+c*uz+e0+.011),'pinus',.003,(0,s*math.atan2(-uz,ux),0),gira=False if False else None); yy+=d
            t+=w
    PV,F,UV,ST,K=[],[],[],[],[]
    for s in (-1,1):
        t=L+.05; k=0
        while t>-.05:
            y=y0-.04+q.uniform(-.1,0)
            while y<y1+.04:
                w=q.uniform(.085,.20); le=.44; esp=q.uniform(.010,.018); t0=t+q.uniform(-.018,.022); g=q.gauss(0,.012); lv=q.uniform(0,.010)+(q.random()<.04)*q.uniform(.01,.03); ox,oy=q.random()*6,q.random()*6; b=len(PV)
                for zz in (0,esp):
                    for tt,h in ((t0,.040+lv),(t0-le,.004)):
                        for yy in (y+.003,y+w-.003):
                            yr=yy+g*(tt-t0)*3; H=e0+.024+h+zz*(1 if tt==t0 else .5); PV.append((s*(tt*ux+H*nx),yr,CUM+tt*uz+H*nz)); UV.append((yy-y+ox,t0-tt+oy)); K.append(tt)
                fs=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(0,2,6,4),(1,5,7,3)]; F+=[tuple(b+i for i in (f if s>0 else f[::-1])) for f in fs]; ST+=[q.random()]*5; y+=w
            t-=.155; k+=1
    o=_malha('tabuinhas',PV,F,[telha()],uvs=UV,suave=False); a=o.data.attributes.new('sorte','FLOAT','FACE'); a.data.foreach_set('value',ST); a=o.data.attributes.new('beiral','FLOAT','POINT'); a.data.foreach_set('value',[max(0,min(1,(k-L+3.2)/3.2)) for k in K])
    for s in (-1,1):                                                     # cumeeira, testeira
        viga((s*.10,y0-.05,CUM+e0+.105-.02),(s*.10,y1+.05,CUM+e0+.105-.02),.24,.022,'telha',.004,s*math.atan(INC))
        for y in (y0-.03,y1+.03): viga((0,y,CUM+.07),(s*(X+.02),y,zt(X+.02)+.07),.035,.20,'toraf',.006)
def telha():
    if 'telham' in MATS: return MATS['telham']
    m=mat('telha').copy(); m.name='telham'; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; c=b.inputs['Base Color'].links[0].from_socket; ge=n.new('ShaderNodeNewGeometry'); z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=1.1; z.inputs['Detail'].default_value=9; z.inputs['Roughness'].default_value=.68; l.new(ge.outputs['Position'],z.inputs[0]); at=n.new('ShaderNodeAttribute'); at.attribute_name='beiral'
    a=n.new('ShaderNodeMath'); a.operation='MULTIPLY_ADD'; l.new(at.outputs['Fac'],a.inputs[0]); a.inputs[1].default_value=.20; l.new(z.outputs['Fac'],a.inputs[2]); r=n.new('ShaderNodeMapRange'); r.inputs[1].default_value=.55; r.inputs[2].default_value=.72; r.inputs[4].default_value=.92; l.new(a.outputs[0],r.inputs[0]); d=n.new('ShaderNodeTexImage'); d.image=bpy.data.images.load(PH+'/moss_wood/moss_wood_diff_2k.jpg',check_existing=True); uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'; l.new(uv.outputs[0],d.inputs[0])
    hs=n.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=.72; hs.inputs['Value'].default_value=.55; l.new(d.outputs[0],hs.inputs['Color']); x=n.new('ShaderNodeMix'); x.data_type='RGBA'; l.new(r.outputs[0],x.inputs[0]); l.new(c,x.inputs[6]); l.new(hs.outputs[0],x.inputs[7]); l.new(x.outputs[2],b.inputs['Base Color']); MATS['telham']=m; return m
def pilar(x,y,z,w,d,h,sem):
    """sapata de pedra, com as quatro faces"""
    for k,(px,py,L,rz) in enumerate(((x-w/2,y-d/2,w,0),(x+w/2,y-d/2,d,math.pi/2),(x+w/2,y+d/2,w,math.pi),(x-w/2,y+d/2,d,-math.pi/2))): grupo(pedras(L,h,.17,sem*7+k,(.02,.05),fundo=.05),(px,py,z),rz)
    caixa(w-.04,d-.04,h,(x,y,z+h/2),'rejunte',0)
def varanda():
    z=P0-.04; q=random.Random(9); x=-HX-.18
    while x<HX+.15: w=.135; caixa(w-.007,-VAR+.02,.035,(x+w/2,VAR/2-.10,z-.0175),'deck',.004,(0,0,q.uniform(-.001,.001))); x+=w
    for y in (VAR,VAR/2,-.35): viga((-HX-.18,y,z-.12),(HX+.18,y,z-.12),.12,.16,'toraf',.008)
    P=[-HX,-2.62,-.78,1.7,HX]
    for x in P: tora((x,VAR,z-.02),(x,VAR,BE-.14 if abs(x)>4 else BE-.14),.105,'toraf',18,.02); pilar(x,VAR,z-.68,.42,.40,.62,int(x*10)+60)
    tora((-HX-.45,VAR,BE-.12),(HX+.45,VAR,BE-.12),.13,'toraf'); tora((0,VAR,BE),(0,VAR,CUM-.3),.10,'toraf')          # tesoura da frente
    for s in (-1,1): tora((s*(HX-.1),VAR,BE+.06),(s*.05,VAR,CUM-.30),.10,'toraf'); tora((s*.05,VAR,BE+.55),(s*2.0,VAR,zt(2.0)-.28),.08,'toraf'); tora((s*HX,VAR,BE-.95),(s*(HX-.85),VAR,BE-.2),.06,'toraf',12); tora((s*HX,VAR+.05,BE-.95),(s*HX,VAR+.9,BE-.15),.06,'toraf',12)
    def guarda(a,b):
        a,b=V(a),V(b); d=b-a; n=max(1,int(d.length/.17)); tora(a+V((0,0,.92)),b+V((0,0,.92)),.055,'toraf',14); tora(a+V((0,0,.14)),b+V((0,0,.14)),.045,'toraf',12)
        for i in range(1,n): c=a+d*(i/n); tora(c+V((0,0,.14)),c+V((0,0,.92)),q.uniform(.019,.026),'toraf',9,.02,(0,0))
    for a,b in ((P[0],P[1]),(P[2],P[3]),(P[3],P[4])): guarda((a,VAR,z),(b,VAR,z))
    for s in (-1,1): guarda((s*HX,VAR,z),(s*HX,-.15,z))
    for k,(y,zz) in enumerate(((VAR-.24,z-.17),(VAR-.54,z-.34))):                                       # degraus de meia tora
        for d in (0,.145): caixa(1.7,.14,.07,(-1.70,y-d+.05,zz-.035),'deck',.02)
        for x in (-2.35,-1.05): [tora((x-.0,y-.16,zz-.13-.15*j),(x,y+.16,zz-.13-.15*j),.075,'toraf',14) for j in range(2)]
def chamine():
    x0=-HX-.13; a,b=2.55,4.45; h1=2.9
    ob=[]; W=b-a; D=.72; bs=-.35
    for w,o,rz,sem in ((W,(x0-D,b,bs),-math.pi/2,21),(D+.1,(x0-D,a,bs),0,22),(D+.1,(x0+.1,b,bs),math.pi,23)): grupo(pedras(w,h1-bs,.27,sem,(.04,.10)),o,rz)
    a2,b2=3.0,4.0; H=CUM+.55-h1; D2=.62                                     # estreita e sobe pelo beiral
    for w,o,rz,sem in ((b2-a2,(x0-D2,b2,h1),-math.pi/2,24),(b2-a2,(x0,a2,h1),math.pi/2,27),(D2,(x0-D2,a2,h1),0,25),(D2,(x0,b2,h1),math.pi,26)): grupo(pedras(w,H,.23,sem,(.03,.07)),o,rz)
    caixa(D-.06,W-.06,h1-bs,(x0-D/2,(a+b)/2,(h1+bs)/2),'rejunte',.01); caixa(D2-.06,b2-a2-.06,H,(x0-D2/2,3.5,h1+H/2),'rejunte',.01)
    for y,s in ((a2-.25,1),(b2+.25,-1)): caixa(D-.02,.56,.10,(x0-D/2,y,h1+.10),'pedra',.03,(s*.42,0,0))
    caixa(D2+.24,1.24,.10,(x0-D2/2,3.5,h1+H+.04),'pedra',.03); caixa(.3,.55,.3,(x0-D2/2,3.5,h1+H+.2),'ferro',.01)
def monta():
    fundacao(); paredes(); telhado(); varanda(); chamine()
