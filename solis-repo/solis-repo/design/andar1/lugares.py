"""O que é só deste andar, modelado do zero: a torre, a ruína redonda, a laje do andar 2 nascendo, a cerca, a fogueira, a espada na pedra.
python lugares.py SAIDA.glb   (metros, z pra cima; cada peça na própria origem). A sombra de contato vai na cor de cada ponto."""
import sys,math,numpy as np,bpy,bmesh
from mathutils import Vector,Matrix,noise
SAI=sys.argv[1]; bpy.ops.wm.read_factory_settings(use_empty=True); rng=np.random.default_rng(5); C=bpy.context
MATS={n:bpy.data.materials.new(n) for n in('muro','rocha','madeira','ferro','lamina','ouro','luz','brasa','laje','porta','couro')}
def obj(nome,bm,mat,suave=False):
    me=bpy.data.meshes.new(nome); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new(nome,me); C.collection.objects.link(o)
    for m in(mat if isinstance(mat,(list,tuple)) else [mat]): me.materials.append(MATS[m])
    for p in me.polygons: p.use_smooth=suave
    return o
def caixa(bm,x,y,z,a,b,c,giro=0,mat=0,torto=0,inc=0):
    """caixa de pedra: centro embaixo, medidas inteiras, giro em z; torto = quanto cada canto foge"""
    r=bmesh.ops.create_cube(bm,size=1); M=Matrix.Translation((x,y,z))@Matrix.Rotation(giro,4,'Z')@Matrix.Rotation(inc,4,'Y')
    for v in r['verts']:
        p=Vector((v.co.x*a,v.co.y*b,(v.co.z+.5)*c)); 
        if torto: p+=Vector(rng.normal(0,torto,3))
        v.co=M@p
    for f in {f for v in r['verts'] for f in v.link_faces}: f.material_index=mat
    return r['verts']
def tubo(bm,perfil,lados,cx=0,cy=0,mat=0,fecha=True,torto=0):
    """gira um perfil [(raio,z),...]"""
    A=[[bm.verts.new((cx+r*math.cos(2*math.pi*k/lados),cy+r*math.sin(2*math.pi*k/lados),z)) for k in range(lados)] for r,z in perfil]
    for a,b in zip(A[:-1],A[1:]):
        for k in range(lados): f=bm.faces.new((a[k],a[(k+1)%lados],b[(k+1)%lados],b[k])); f.material_index=mat
    if fecha: bm.faces.new(A[-1]).material_index=mat; bm.faces.new(A[0][::-1]).material_index=mat
    return A
# ---------------------------------------------------------------- a torre: 188 m, seis corpos que afinam, contrafortes, janelas em arco, a escada por fora
def torre():
    bm=bmesh.new(); H=188.; n=8; corpos=[(0,22.0),(26,20.6),(58,18.8),(94,17.2),(130,16.0),(162,17.6),(H,22.5)]
    P=[]; 
    for i,(z,r) in enumerate(corpos[:-1]):
        z1,r1=corpos[i+1]; P+=[(r+1.3,z),(r+1.3,z+1.6),(r+.5,z+2.4),(r,z+2.7),(r1+.2 if i<4 else r1*.5+r*.5,z1-2.6)]
        P+=[(r1+.9,z1-1.4),(r1+1.3,z1)]
    tubo(bm,P,64,fecha=True)
    for k in range(n):                                                       # contrafortes, um por lado
        a=2*math.pi*(k+.5)/n; c,s=math.cos(a),math.sin(a)
        for i,(z,r) in enumerate(corpos[:-1]):
            z1=corpos[i+1][0]; h=(z1-z)*(.96 if i<5 else .7); e=4.6-.5*i; caixa(bm,c*(r+e*.36),s*(r+e*.36),z,e,3.0-.18*i,h*.82,a); caixa(bm,c*(r+e*.2),s*(r+e*.2),z+h*.82,e*.62,2.5-.16*i,h*.15,a); caixa(bm,c*(r+e*.36),s*(r+e*.36),z,e+.7,3.7-.18*i,1.5,a)
    luz=[]
    for i,(z,r) in enumerate(corpos[:-1]):                                   # janelas fundas em arco, acesas por dentro
        z1,r1=corpos[i+1]; alt=(z1-z)*.52; 
        for k in range(n):
            for d in((-.115,.115) if i<4 else (0,)):
                a=2*math.pi*k/n+d*(1 if i else 1.1); zb=z+(z1-z)*.24; q=(zb-z)/(z1-z); rr=r+(r1-r)*q; c,s=math.cos(a),math.sin(a)
                if i==0 and k==6: continue
                lar=1.7; 
                for lado in(-1,1): caixa(bm,c*(rr+.15)-s*lado*(lar/2+.35),s*(rr+.15)+c*lado*(lar/2+.35),zb-.6,1.5,.7,alt+.6,a)
                for t in range(7):
                    w=math.pi*(t+.5)/7; y=math.cos(w)*(lar/2+.35); h=math.sin(w)*(lar/2+.35)*1.25; caixa(bm,c*(rr+.15)-s*y,s*(rr+.15)+c*y,zb+alt+h-.35,1.5,.72,.75,a)
                caixa(bm,c*(rr+.3),s*(rr+.3),zb-1.0,2.0,lar+1.8,.5,a); luz.append((c,s,rr,zb,alt,lar,a))
    for zr,rr in((58,19.2),(130,16.6)):                                       # varandas com ameias
        for k in range(56): 
            a=2*math.pi*k/56; c,s=math.cos(a),math.sin(a); caixa(bm,c*(rr+2.7),s*(rr+2.7),zr,1.0,1.25,1.9 if k%2 else 1.05,a)
            if k%2: caixa(bm,c*(rr+1.6),s*(rr+1.6),zr-2.1,2.6,.8,2.0,a)
        tubo(bm,[(rr+.4,zr-.5),(rr+3.2,zr-.4),(rr+3.2,zr+.05),(rr+.4,zr+.1)],64,fecha=False)
    # o portal, virado pro sul (de onde o caminho chega)
    y0=-23.0
    for l in(-1,1):
        for d in range(4): caixa(bm,l*(3.6+d*.75),y0-2.6+d*.75,0,.8,.9,7.6+d*.5)
        caixa(bm,l*7.2,y0-1.4,0,2.6,3.6,12.5); caixa(bm,l*7.2,y0-1.4,12.5,3.2,4.2,.9); caixa(bm,l*7.2,y0-1.4,13.4,1.6,1.9,2.6)
    for d in range(4):
        R0=3.6+d*.75
        for t in range(13): w=math.pi*(t+.5)/13; caixa(bm,math.cos(w)*R0,y0-2.6+d*.75,7.5+d*.5+math.sin(w)*R0*1.12-.45,1.0,.9,1.0)
    for k in range(6): caixa(bm,0,y0-3.6-k*1.0,-.2-k*.30,13.5+k*2.2,1.1,.62)
    o=obj('torre',bm,['muro']); b2=bmesh.new()
    for c,s,rr,zb,alt,lar,a in luz: caixa(b2,c*(rr+.02),s*(rr+.02),zb-.4,.5,lar,alt+1.0,a)
    j=obj('torre_luz',b2,'luz'); b3=bmesh.new(); caixa(b3,0,y0-.2,0,7.4,.5,11.6)
    for l in(-1,1):
        for k in range(9): caixa(b3,l*1.78,y0-.55,.35+k*1.22,3.3,.22,.34,mat=1)
        caixa(b3,l*.35,y0-.75,4.2,.16,.5,2.2,mat=1)
    p=obj('torre_porta',b3,['porta','ferro']); return [o,j,p]
# ---------------------------------------------------------------- a ruína: um círculo de arcos, uns de pé, outros caídos; no meio, a mesa de pedra
def ruina():
    bm=bmesh.new(); n=12; R=13.; pe=[1,1,1,0,.45,1,1,.7,0,1,1,.5]
    for k in range(n):
        a=2*math.pi*k/n; c,s=math.cos(a),math.sin(a); alt=6.4*pe[k]
        caixa(bm,c*R,s*R,-.6,2.1,2.1,1.1,a,torto=.03)
        z=.5
        while z<alt-.2: h=rng.uniform(.62,.95); caixa(bm,c*R+rng.normal(0,.035),s*R+rng.normal(0,.035),z,1.36+rng.normal(0,.03),1.36+rng.normal(0,.03),h,a+rng.normal(0,.025),torto=.025); z+=h
        if pe[k]==1: caixa(bm,c*R,s*R,z,1.75,1.75,.42,a,torto=.02)
        k2=(k+1)%n
        if pe[k]==1 and pe[k2]==1 and k!=10:                                 # o arco entre duas colunas de pé
            p0=Vector((c*R,s*R,0)); p1=Vector((math.cos(2*math.pi*k2/n)*R,math.sin(2*math.pi*k2/n)*R,0)); d=p1-p0; g=math.atan2(d.y,d.x); L=d.length
            for t in range(11):
                w=math.pi*(1-(t+.5)/11); x=.5+.40*math.cos(w); h=math.sin(w)*L*.36; q=p0+d*x; caixa(bm,q.x,q.y,z+.35+h-.3,.92,1.2,.95,g,inc=-(math.pi/2-w)*.9,torto=.02)
    for _ in range(46):                                                       # o que caiu
        a=rng.random()*6.28; r=rng.uniform(4,19); e=rng.uniform(.35,1.15); caixa(bm,math.cos(a)*r,math.sin(a)*r,-.25*e,e*rng.uniform(.8,1.7),e,e*.8,rng.random()*3,torto=.07,inc=rng.normal(0,.35))
    for k,(r,h) in enumerate(((4.6,.34),(3.7,.62),(2.9,.88))): tubo(bm,[(r,-.4),(r,h-.05),(r-.08,h)],40)
    for a in(.6,2.7,4.8): caixa(bm,math.cos(a)*1.5,math.sin(a)*1.5,.86,.7,.9,.62,a,torto=.03)
    tubo(bm,[(2.05,1.46),(2.12,1.52),(2.12,1.78),(2.0,1.84)],36); return [obj('ruina',bm,'muro')]
# ---------------------------------------------------------------- a laje do andar 2: rocha por baixo, camadas nas beiras, e a borda sul em pedaços
def laje():
    bm=bmesh.new(); nt,nr=220,26; RM=235; V={}
    def raio(a):                                                              # vai mais longe pro norte; no sul a borda é rasgada
        s=math.sin(a); r=RM*(.80+.20*s); r+=26*noise.noise(Vector((math.cos(a)*2.1,s*2.1,4)))+16*noise.noise(Vector((math.cos(a)*6,s*6,9)))+9*noise.noise(Vector((math.cos(a)*15,s*15,2))); return r
    for face in(0,1):
        for i in range(nr+1):
            for k in range(nt):
                a=2*math.pi*k/nt; R0=raio(a); q=i/nr; r=R0*(q**.8); x,y=math.cos(a)*r,math.sin(a)*r; be=max(0,1-(1-q)*5)
                if face==0:                                                    # por baixo: pendentes e degraus de rocha
                    z=-10-16*(1-q)-14*abs(noise.fractal(Vector((x*.018,y*.018,1)),1,2,5))-7*max(0,noise.noise(Vector((x*.05,y*.05,7))))*(1-be); z=z*(1-be*be*.75); z=round(z/2.4)*2.4*.55+z*.45
                else: z=5+3*noise.fractal(Vector((x*.02,y*.02,3)),1,2,4)-be*3
                V[face,i,k]=bm.verts.new((x,y,z))
    for face in(0,1):
        for i in range(nr):
            for k in range(nt):
                q=[V[face,i,k],V[face,i+1,k],V[face,i+1,(k+1)%nt],V[face,i,(k+1)%nt]]; q=q if face else q[::-1]
                if i==0: q=[v for j,v in enumerate(q) if v is not V[face,0,(k+1)%nt] or True]
                try: bm.faces.new(q)
                except ValueError: pass
    m=5; ant=[V[0,nr,k] for k in range(nt)]
    for j in range(1,m+1):
        at=[V[1,nr,k] if j==m else None for k in range(nt)]
        for k in range(nt):
            if at[k] is None: b,t=V[0,nr,k].co,V[1,nr,k].co; p=b.lerp(t,j/m); f=1+.030*noise.noise(Vector((p.x*.06,p.y*.06,j*5.3)))+(.012 if j%2 else -.012); at[k]=bm.verts.new((p.x*f,p.y*f,p.z))
        for k in range(nt): bm.faces.new((ant[k],ant[(k+1)%nt],at[(k+1)%nt],at[k]))
        ant=at
    bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.01); return [obj('laje2',bm,'laje')]
def pedrao(nome,sem,mat='laje'):                                             # um bloco solto, pra montar o andar que nasce
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=2); bmesh.ops.subdivide_edges(bm,edges=bm.edges[:],cuts=5,use_grid_fill=True)
    for v in bm.verts: p=v.co.copy(); n=noise.fractal(p*.9+Vector((sem*7,0,0)),1,2,4); c=p.normalized()*1.25; q=p.lerp(c,.35)*(1+.30*n); q.z=round(q.z/.33)*.33*.6+q.z*.4; v.co=q
    return [obj(nome,bm,mat)]
def cerca():
    bm=bmesh.new()
    for x in(0,): 
        for k in range(2): caixa(bm,.0,0,-.5,.13,.12,1.62,rng.normal(0,.05),torto=.012)
    for z in(.38,.80): caixa(bm,1.3,.05,z,2.72,.055,.13,rng.normal(0,.006),torto=.012,inc=rng.normal(0,.01))
    return [obj('cerca',bm,'madeira')]
def fogueira():
    bm=bmesh.new()
    for k in range(13): a=2*math.pi*k/13; caixa(bm,math.cos(a)*.62,math.sin(a)*.62,-.08,.27*rng.uniform(.8,1.2),.24,.24*rng.uniform(.8,1.2),a,0,.02)
    for k in range(7):
        a=2*math.pi*k/7+rng.normal(0,.15); M=Matrix.Rotation(a,4,'Z')@Matrix.Translation((.27,0,.13))@Matrix.Rotation(math.radians(-52),4,'Y')@Matrix.Rotation(rng.random(),4,'Z'); r=bmesh.ops.create_cone(bm,cap_ends=True,segments=9,radius1=.055,radius2=.045,depth=.78)
        for v in r['verts']: v.co=M@v.co
        for f in {f for v in r['verts'] for f in v.link_faces}: f.material_index=1
    for k in range(16): a=rng.random()*6.28; q=rng.random()*.34; caixa(bm,math.cos(a)*q,math.sin(a)*q,.0,.10,.08,.07,a,2,.01)
    return [obj('fogueira',bm,['rocha','madeira','brasa'])]
def lamina(bm,L,w,e,base=0,mat=0,nerv=True):
    """lâmina de losango com vinco, ponta fina; a base em z=base"""
    S=[]; N=26
    for i in range(N+1):
        t=i/N; z=base+L*t; q=w*(1-.18*t)*(1 if t<.86 else math.sqrt(max(0,1-((t-.86)/.14)**1.7))); h=e*(1-.45*t)*(1 if t<.86 else max(.05,1-(t-.86)/.14))
        P=[(q,0),(q*.80,h*.30),(q*.34,h*.86),(q*.20,h*.52 if nerv and t<.72 else h*.95),(0,h*.46 if nerv and t<.72 else h)]; P=P+[(-x,y) for x,y in P[-2::-1]]; P=P+[(x,-y) for x,y in P[-2:0:-1]]; S.append([bm.verts.new((x,y,z)) for x,y in P])
    n=len(S[0])
    for a,b in zip(S[:-1],S[1:]):
        for k in range(n): bm.faces.new((a[k],a[(k+1)%n],b[(k+1)%n],b[k])).material_index=mat
    bm.faces.new(S[0][::-1]).material_index=mat; bm.faces.new(S[-1]).material_index=mat
def arco_guarda(bm,L,r,curva,mat,n=15):
    S=[]
    for i in range(n+1):
        t=i/n*2-1; x=t*L; z=.104+curva*abs(t)**2.2; g=r*(1+.55*abs(t)**5) ; S.append([bm.verts.new((x,g*math.cos(q)*.82,z+g*math.sin(q))) for q in np.linspace(0,2*math.pi,10,endpoint=False)])
    for a,b in zip(S[:-1],S[1:]):
        for k in range(10): bm.faces.new((a[k],b[k],b[(k+1)%10],a[(k+1)%10])).material_index=mat
    bm.faces.new(S[0]).material_index=mat; bm.faces.new(S[-1][::-1]).material_index=mat
def espada(nome,L,w,guarda,curva,mats=('lamina','ferro','couro','ouro')):
    """a nossa: origem na mão, lâmina subindo em +z"""
    bm=bmesh.new(); lamina(bm,L,w,.0062,.115,0); tubo(bm,[(.0155,-.092),(.0172,-.05),(.0160,0),(.0175,.05),(.0158,.094)],14,mat=2)
    for k in range(15): z=-.088+k*.0126; tubo(bm,[(.0178,z),(.0192,z+.003),(.0178,z+.006)],12,mat=2,fecha=False)
    arco_guarda(bm,guarda,.0105,curva,1); caixa(bm,0,0,.092,.050,.030,.040,mat=3); tubo(bm,[(.007,-.150),(.021,-.140),(.026,-.122),(.021,-.103),(.012,-.092)],16,mat=1); tubo(bm,[(.012,-.158),(.012,-.150)],12,mat=3)
    o=obj(nome,bm,mats,True); return [o]
def pedra_espada():                                                          # a espada presa na pedra: uma de outro tempo, com runas
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=5,radius=1)
    for v in bm.verts:
        p=v.co.copy(); n=noise.fractal(p*1.1+Vector((3,1,8)),1,2,6); q=Vector((p.x*1.35,p.y*1.1,p.z*.92))*(1+.28*n); q.z=min(q.z,.78+.06*noise.noise(q*2)); v.co=q
    return [obj('pedra_espada',bm,'rocha',True)]
def placa():
    bm=bmesh.new(); caixa(bm,0,0,-.4,.12,.12,2.35,torto=.01)
    for z,g,l in((1.52,.0,1.0),(1.24,.0,.92)): caixa(bm,l*.40,-.07,z,l,.045,.21,g,torto=.01)
    return [obj('placa',bm,'madeira')]
F=[torre(),ruina(),laje(),pedrao('bloco0',1),pedrao('bloco1',2),pedrao('bloco2',3),cerca(),fogueira(),espada('espada',.86,.0245,.105,.022),espada('espada_velha',.98,.030,.13,-.012),pedra_espada(),placa()]
# uv em metros pela face que mais aparece; a cor do ponto guarda a sombra de contato
import bpy_extras; sc=C.scene; sc.render.engine='CYCLES'; sc.cycles.samples=24; sc.cycles.device='CPU'; sc.world=bpy.data.worlds.new('w'); sc.render.bake.target='VERTEX_COLORS'; tri=0
for L in F:
    for o in L:
        me=o.data; bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        if o.name in('torre','ruina') : bmesh.ops.subdivide_edges(bm,edges=[e for e in bm.edges if e.calc_length()>(7 if o.name=='torre' else 1.4)],cuts=1,use_grid_fill=True)
        bmesh.ops.triangulate(bm,faces=bm.faces); uv=bm.loops.layers.uv.new('uv'); gira=o.name=='torre'
        for f in bm.faces:
            n=f.normal; ax=max(range(3),key=lambda i:abs(n[i])); cm=f.calc_center_median(); rad=math.hypot(cm.x,cm.y)
            for l in f.loops:
                p=l.vert.co
                if gira and ax!=2 and rad>12: 
                    a=math.atan2(p.y,p.x); a0=math.atan2(cm.y,cm.x); a=a0+((a-a0+math.pi)%(2*math.pi)-math.pi); l[uv].uv=(a*18,p.z)
                else: l[uv].uv=(p.y,p.z) if ax==0 else (p.x,p.z) if ax==1 else (p.x,p.y)
        bm.to_mesh(me); bm.free(); tri+=len(me.polygons); me.color_attributes.new('Col','FLOAT_COLOR','POINT'); me.color_attributes.active_color_index=0
        if o.name in('espada','espada_velha','torre_luz') or o.name.startswith('bloco'):
            for d in me.color_attributes['Col'].data: d.color=(1,1,1,1)
            continue
        for x in bpy.data.objects: x.hide_render=x is not o
        sc.world.light_settings.distance={'torre':6,'laje2':30}.get(o.name,1.6); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); C.view_layer.objects.active=o; bpy.ops.object.bake(type='AO')
for x in bpy.data.objects: x.hide_render=False; x.select_set(True)
bpy.ops.export_scene.gltf(filepath=SAI,export_format='GLB',export_yup=True,export_materials='EXPORT',export_vertex_color='ACTIVE',export_all_vertex_colors=True,export_apply=False,use_selection=True); print('triângulos',tri,[ (o.name,len(o.data.polygons)) for L in F for o in L])
