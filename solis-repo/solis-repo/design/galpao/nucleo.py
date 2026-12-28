"""O núcleo do galpão: formas em metros, com UV em metros, e materiais que usam o escaneado quando ele existe."""
import bpy, bmesh, math, random, os, json
from mathutils import Vector as V, Matrix as M, Euler
AQUI=os.path.dirname(os.path.abspath(__file__)); PH=AQUI+'/ph'
R=random.Random(7)
def limpa():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear(); FONTES.clear()
def lin(h):
    h=h.lstrip('#'); h=''.join(c*2 for c in h) if len(h)==3 else h
    return tuple(((c/12.92) if c<=.04045 else ((c+.055)/1.055)**2.4) for c in (int(h[i:i+2],16)/255 for i in (0,2,4)))
# nome: (id do escaneado, metros por repetição, cor de reserva, aspereza, metal, variação entre peças, extra)
CAT={
 'tijolo':  ('red_bricks_04',2.5,'#7a4130',.88,0,.0,{'t':(1.55,1.45,1.40),'mac':.35,'sat':.78}),
 'tijolo2': ('brick_wall_006',3.0,'#7a4130',.88,0,.0,{'t':(.8,.74,.7),'mac':.4}),
 'piso':    ('old_wooden_floor_02',2.03,'#6b4426',.5,0,0,{'t':(1.75,1.5,1.32),'sat':.70,'mac':.45,'dupla':1,'asp':.95}),
 'tabua':   ('wood_table_large',1.55,'#6b4426',.5,0,.45,{'t':(.75,.72,.7),'sat':.85}),
 'tampo':   ('wood_table_large',1.55,'#6b4426',.5,0,.15,{'t':(1.4,1.25,1.12),'sat':.85,'asp':.8}),
 'viga':    ('rough_wood',1.0,'#4a2f1c',.75,0,.35,{'t':(.95,.68,.48),'rot':1}),
 'forro':   ('weathered_brown_planks',1.8,'#4b3524',.8,0,.2,{'t':(1.35,1.06,.85),'mac':.4}),
 'nogueira':('wood_table_worn',.75,'#3a2114',.38,0,.3,{'t':(1.0,.88,.8),'asp':.75}),
 'mogno':   ('wood_table_001',1.5,'#3a2114',.38,0,.3,{'rot':1}),
 'carvalho':('wood_table_worn',.75,'#8a5c34',.45,0,.3,{'t':(2.0,1.75,1.5),'asp':.8}),
 'ferro':   ('metal_plate_02',1.6,'#23262a',.5,.6,.1,{'t':(.42,.43,.45),'asp':.8,'sat':.5}),
 'ferrov':  ('green_metal_rust',1.0,'#23322a',.5,.2,.1,{'t':(.50,.62,.60),'sat':.75}),
 'couro':   ('fabric_leather_02',.5,'#5b3a20',.5,0,.0,{'t':(.55,.42,.36)}),
 'couroe':  ('brown_leather',.4,'#5b3a20',.5,0,.0,{'t':(.5,.42,.4)}),
 'corrug':  ('worn_corrugated_iron',1.8,'#5b3a20',.5,.3,.0,{}),
 'caixilho':(None,1,'#1a2422',.45,.3,.1,{}),
 'latao':   (None,1,'#b98532',.24,1,.05,{}),
 'cobre':   (None,1,'#a5552f',.3,1,.05,{}),
 'aco':     (None,1,'#8b8f94',.3,1,.1,{}),
 'esmalte': (None,1,'#1f4a3c',.22,0,.0,{}),
 'branco':  (None,1,'#d9d2c0',.5,0,.0,{}),
 'preto':   (None,1,'#111110',.4,0,.0,{}),
 'papel':   (None,1,'#d8c9a5',.9,0,.25,{}),
 'linho':   (None,1,'#b9ad95',.95,0,.0,{}),
 'la':      (None,1,'#7a3324',.98,0,.0,{}),
 'reboco':  ('worn_plaster_wall',1.8,'#b9ad98',.9,0,.0,{}),
 'concreto':('concrete_wall_006',2.0,'#77736c',.8,0,.0,{'t':(1.5,1.45,1.35)}),
}
MATS={}
def _img(nd,tr,c,nc):
    i=nd.new('ShaderNodeTexImage'); i.image=bpy.data.images.load(c,check_existing=True)
    if nc: i.image.colorspace_settings.name='Non-Color'
    return i
def mat(nome):
    if nome in MATS: return MATS[nome]
    pid,tam,cor,asp,met,var,ex=CAT[nome]
    m=bpy.data.materials.new(nome); m.use_nodes=True; nt=m.node_tree; n=nt.nodes; l=nt.links; b=n['Principled BSDF']
    b.inputs['Roughness'].default_value=asp; b.inputs['Metallic'].default_value=met; b.inputs['Base Color'].default_value=(*lin(cor),1)
    uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'; mp=n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1/tam,)*3; l.new(uv.outputs[0],mp.inputs[0])
    if ex.get('rot'): mp.inputs['Rotation'].default_value=(0,0,math.pi/2)
    at=n.new('ShaderNodeAttribute'); at.attribute_name='sorte'
    d=f'{PH}/{pid}' if pid else ''; cam={}
    if pid and os.path.isdir(d):
        for k in ('diff','rough','nor','arm','ao'):
            f=[x for x in sorted(os.listdir(d)) if f'_{k}' in x]
            if f: cam[k]=d+'/'+f[0]
    if 'diff' in cam:
        t=_img(n,l,cam['diff'],False); l.new(mp.outputs[0],t.inputs[0]); cs=t.outputs[0]; nz=None
        if ex.get('mac') or ex.get('dupla'): nz=n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=.33; nz.inputs['Detail'].default_value=5; l.new(uv.outputs[0],nz.inputs[0])
        if ex.get('dupla'):                                         # segunda amostra, deslocada no sentido da tábua: some a repetição
            m2=n.new('ShaderNodeMapping'); m2.inputs['Scale'].default_value=(1/tam,)*3; m2.inputs['Location'].default_value=(.37,10/18,0); l.new(uv.outputs[0],m2.inputs[0]); t2=_img(n,l,cam['diff'],False); l.new(m2.outputs[0],t2.inputs[0])
            rr=n.new('ShaderNodeMapRange'); rr.inputs[1].default_value=.49; rr.inputs[2].default_value=.51; l.new(nz.outputs['Fac'],rr.inputs[0]); mx=n.new('ShaderNodeMix'); mx.data_type='RGBA'; l.new(rr.outputs[0],mx.inputs[0]); l.new(cs,mx.inputs[6]); l.new(t2.outputs[0],mx.inputs[7]); cs=mx.outputs[2]
        if ex.get('t') or ex.get('sat'):
            hs=n.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=ex.get('sat',1); l.new(cs,hs.inputs['Color']); mu=n.new('ShaderNodeMix'); mu.data_type='RGBA'; mu.blend_type='MULTIPLY'; mu.inputs[0].default_value=1; mu.clamp_result=False; l.new(hs.outputs[0],mu.inputs[6]); mu.inputs[7].default_value=(*ex.get('t',(1,1,1)),1); cs=mu.outputs[2]
        if ex.get('mac'):
            mr=n.new('ShaderNodeMapRange'); mr.inputs[1].default_value=.3; mr.inputs[2].default_value=.7; mr.inputs[3].default_value=1-ex['mac']; mr.inputs[4].default_value=1+ex['mac']; l.new(nz.outputs['Fac'],mr.inputs[0]); hs=n.new('ShaderNodeHueSaturation'); l.new(mr.outputs[0],hs.inputs['Value']); l.new(cs,hs.inputs['Color']); cs=hs.outputs[0]
        if 'rough' in cam: r=_img(n,l,cam['rough'],True); l.new(mp.outputs[0],r.inputs[0]); rs=r.outputs[0]
        elif 'arm' in cam:
            r=_img(n,l,cam['arm'],True); l.new(mp.outputs[0],r.inputs[0]); sp=n.new('ShaderNodeSeparateColor'); l.new(r.outputs[0],sp.inputs[0]); rs=sp.outputs[1]
        else: rs=None
        if rs and ex.get('asp'): mm=n.new('ShaderNodeMath'); mm.operation='MULTIPLY'; mm.inputs[1].default_value=ex['asp']; l.new(rs,mm.inputs[0]); rs=mm.outputs[0]
        if rs: l.new(rs,b.inputs['Roughness'])
        if 'nor' in cam: q=_img(n,l,cam['nor'],True); l.new(mp.outputs[0],q.inputs[0]); nm=n.new('ShaderNodeNormalMap'); nm.uv_map='UV'; l.new(q.outputs[0],nm.inputs['Color']); l.new(nm.outputs[0],b.inputs['Normal'])
    else:
        z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=2.2; z.inputs['Detail'].default_value=8
        ma=n.new('ShaderNodeMapping'); ma.inputs['Scale'].default_value=(1,9,1) if nome in('tabua','viga','forro','nogueira','carvalho') else (1,1,1); l.new(uv.outputs[0],ma.inputs[0]); l.new(ma.outputs[0],z.inputs[0])
        rp=n.new('ShaderNodeValToRGB'); c=lin(cor); rp.color_ramp.elements[0].position=.3; rp.color_ramp.elements[1].position=.72
        rp.color_ramp.elements[0].color=(*[x*.55 for x in c],1); rp.color_ramp.elements[1].color=(*[min(1,x*1.35) for x in c],1); l.new(z.outputs['Fac'],rp.inputs[0]); cs=rp.outputs[0]
        if nome=='tijolo':
            t=n.new('ShaderNodeTexBrick'); t.inputs['Scale'].default_value=1; t.inputs['Brick Width'].default_value=.215; t.inputs['Row Height'].default_value=.075; t.inputs['Mortar Size'].default_value=.006
            t.inputs['Color1'].default_value=(*lin('#8a4a35'),1); t.inputs['Color2'].default_value=(*lin('#5b2f24'),1); t.inputs['Mortar'].default_value=(*lin('#8d8274'),1); l.new(uv.outputs[0],t.inputs[0]); cs=t.outputs[0]
            bp=n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.6; bp.inputs['Distance'].default_value=.01; bp.invert=True; l.new(t.outputs[1],bp.inputs['Height']); l.new(bp.outputs[0],b.inputs['Normal'])
        elif met<.9:
            mr=n.new('ShaderNodeMapRange'); mr.inputs[3].default_value=max(.05,asp-.18); mr.inputs[4].default_value=min(1,asp+.18); l.new(z.outputs['Fac'],mr.inputs[0]); l.new(mr.outputs[0],b.inputs['Roughness'])
    if var:
        h=n.new('ShaderNodeHueSaturation'); mr=n.new('ShaderNodeMapRange'); mr.inputs[3].default_value=1-var*.7; mr.inputs[4].default_value=1+var*.5; l.new(at.outputs['Fac'],mr.inputs[0]); l.new(mr.outputs[0],h.inputs['Value']); l.new(cs,h.inputs['Color']); cs=h.outputs[0]
    l.new(cs,b.inputs['Base Color'])
    MATS[nome]=m; return m
def luzidio(nome,cor,forca):
    if nome in MATS: return MATS[nome]
    m=bpy.data.materials.new(nome); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(0,0,0,1); b.inputs['Emission Color'].default_value=(*lin(cor),1); b.inputs['Emission Strength'].default_value=forca; MATS[nome]=m; return m
def _obj(nome,bm,m,sm=False,ang=35):
    me=bpy.data.meshes.new(nome); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new(nome,me); bpy.context.scene.collection.objects.link(o)
    me.materials.append(mat(m) if isinstance(m,str) else m)
    a=me.attributes.new('sorte','FLOAT','FACE'); s=R.random(); a.data.foreach_set('value',[s]*len(me.polygons))
    if sm:
        for p in me.polygons: p.use_smooth=True
        me.set_sharp_from_angle(angle=math.radians(ang))
    return o
def _uvcaixa(bm,des=None,gira=False):
    uv=bm.loops.layers.uv.new('UV'); ox,oy=(R.random()*7,R.random()*7) if des is None else des
    for f in bm.faces:
        n=f.normal; k=max(range(3),key=lambda i:abs(n[i])); a,b=[(1,2),(0,2),(0,1)][k]
        if gira: a,b=b,a
        for lp in f.loops: c=lp.vert.co; lp[uv].uv=(c[a]+ox,c[b]+oy)
def caixa(dx,dy,dz,p=(0,0,0),m='viga',b=.006,rot=(0,0,0),des=None,gira=None,seg=2,nome='caixa',base=False):
    """caixa centrada em p (ou apoiada, com base=True); o veio segue o lado maior"""
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); bmesh.ops.scale(bm,vec=(dx,dy,dz),verts=bm.verts)
    b=min(b,min(dx,dy,dz)*.45)
    if b>0: bmesh.ops.bevel(bm,geom=bm.edges[:],offset=b,segments=seg,profile=.6,affect='EDGES')
    bm.normal_update(); uv=bm.loops.layers.uv.new('UV'); ox,oy=(R.random()*7,R.random()*7) if des is None else des
    ds=(dx,dy,dz)
    for f in bm.faces:
        n=f.normal; k=max(range(3),key=lambda i:abs(n[i])/1)
        a,c=[(1,2),(0,2),(0,1)][k]
        if gira is None and des is None and ds[c]>ds[a]: a,c=c,a
        for lp in f.loops: q=lp.vert.co; lp[uv].uv=(q[a]+ox,q[c]+oy)
    o=_obj(nome,bm,m,True); o.rotation_euler=Euler(rot); o.location=V(p)+(V((0,0,dz/2)) if base else V()); return o
def viga(a,b,w,h,m='viga',bev=.008,torce=0):
    """peça reta de a até b, com largura w e altura h"""
    a,b=V(a),V(b); d=b-a; o=caixa(d.length,w,h,(a+b)/2,m,bev); x=d.normalized(); y=V((0,0,1)).cross(x)
    if y.length<1e-4: y=V((0,1,0))
    y.normalize(); z=x.cross(y); o.rotation_euler=(M((x,y,z)).transposed()@M.Rotation(torce,3,'X')).to_euler(); return o
def torno(perfil,p=(0,0,0),m='latao',n=48,rot=(0,0,0),nome='torno',ang=30):
    """gira o perfil [(raio,z)...] em volta do eixo"""
    bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); an=[]; L=0; Ls=[0]
    for (r0,z0),(r1,z1) in zip(perfil,perfil[1:]): L+=math.hypot(r1-r0,z1-z0); Ls.append(L)
    for r,z in perfil: an.append([bm.verts.new((r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),z)) for i in range(n)] if r>1e-6 else [bm.verts.new((0,0,z))])
    rm=max(r for r,_ in perfil)
    for k in range(len(an)-1):
        A,B=an[k],an[k+1]
        for i in range(n):
            j=(i+1)%n; vs=[A[i%len(A)],A[j%len(A)],B[j%len(B)],B[i%len(B)]]; us=[(i,k),(i+1,k),(i+1,k+1),(i,k+1)]
            u2=[];w=[]
            for v,u in zip(vs,us):
                if v not in w: w.append(v); u2.append(u)
            if len(w)<3: continue
            f=bm.faces.new(w)
            for lp,(ui,vi) in zip(f.loops,u2): lp[uv].uv=(ui/n*2*math.pi*rm,Ls[vi])
    bm.normal_update(); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); o=_obj(nome,bm,m,True,ang); o.location=p; o.rotation_euler=Euler(rot); return o
def cil(r,h,p=(0,0,0),m='ferro',n=32,b=.004,rot=(0,0,0),r2=None):
    r2=r if r2 is None else r2; b=min(b,r*.4,h*.4,r2*.4 if r2 else 1); return torno([(0,0),(r-b,0),(r,b),(r2,h-b),(r2-b,h),(0,h)],p,m,n,rot)
def tubo(pts,r,m='ferro',n=12,suave=0,fecha=False):
    """tubo pelos pontos; suave>0 arredonda por Catmull-Rom"""
    P=[V(q) for q in pts]
    if suave:
        Q=[]; N=len(P)
        for i in range(N if fecha else N-1):
            a,b,c,d=(P[(i-1)%N],P[i],P[(i+1)%N],P[(i+2)%N]) if fecha else (P[max(0,i-1)],P[i],P[i+1],P[min(N-1,i+2)])
            for k in range(suave): t=k/suave; Q.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
        if not fecha: Q.append(P[-1])
        P=Q
    N=len(P); bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); an=[]; T0=None; L=0; Ls=[]
    for i in range(N):
        t=((P[(i+1)%N]-P[i-1]) if fecha or 0<i<N-1 else (P[1]-P[0] if i==0 else P[-1]-P[-2])).normalized()
        if T0 is None: u=t.orthogonal().normalized()
        else: u=(T0.rotation_difference(t)@u).normalized()
        T0=t; w=t.cross(u); rr=r(i/(N-1)) if callable(r) else r; an.append([bm.verts.new(P[i]+(u*math.cos(2*math.pi*j/n)+w*math.sin(2*math.pi*j/n))*rr) for j in range(n)])
        Ls.append(L); L+=(P[(i+1)%N]-P[i]).length
    R0=r(0) if callable(r) else r
    for i in range(N if fecha else N-1):
        for j in range(n):
            f=bm.faces.new((an[i][j],an[i][(j+1)%n],an[(i+1)%N][(j+1)%n],an[(i+1)%N][j]))
            for lp,(a,c) in zip(f.loops,((i,j),(i,j+1),(i+1,j+1),(i+1,j))): lp[uv].uv=(Ls[a] if a<N else L,c/n*2*math.pi*R0)
    if not fecha: bm.faces.new(an[0][::-1]); bm.faces.new(an[-1])
    bm.normal_update(); return _obj('tubo',bm,m,True,50)
def chapa(contorno,esp,m,furos=(),b=0,nome='chapa',eixo='y'):
    """polígono 2D (x,z) com furos, extrudado na espessura (em y). Triangulado por curva do Blender."""
    cu=bpy.data.curves.new(nome,'CURVE'); cu.dimensions='2D'; cu.fill_mode='BOTH'; cu.extrude=esp/2; cu.bevel_depth=0
    for c in (contorno,*furos):
        s=cu.splines.new('POLY'); s.points.add(len(c)-1); s.use_cyclic_u=True
        for q,(x,z) in zip(s.points,c): q.co=(x,z,0,1)
    t=bpy.data.objects.new('t',cu); bpy.context.scene.collection.objects.link(t); me=bpy.data.meshes.new_from_object(t); bpy.data.objects.remove(t); bpy.data.curves.remove(cu)
    bm=bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5)
    bmesh.ops.rotate(bm,cent=(0,0,0),matrix=M.Rotation(math.pi/2,3,'X'),verts=bm.verts); bm.normal_update()
    for k in list(bm.loops.layers.uv): bm.loops.layers.uv.remove(k)
    _uvcaixa(bm,(0,0)); return _obj(nome,bm,m)
def arco(x0,x1,z0,z1,flecha,n=20):
    """abertura com topo em arco abatido: do peitoril z0 ao topo z1"""
    w=(x1-x0)/2; r=(w*w+flecha*flecha)/(2*flecha); cx=(x0+x1)/2; cz=z1-r; a=math.asin(min(1,w/r)); a=a if flecha<=w else math.pi-a
    return [(x0,z0),(x1,z0)]+[(cx+r*math.sin(a-2*a*i/n),cz+r*math.cos(a-2*a*i/n)) for i in range(n+1)]
def junta(objs,nome='junto'):
    objs=[o for o in objs if o]; c=bpy.context
    with c.temp_override(active_object=objs[0],selected_editable_objects=objs,object=objs[0],selected_objects=objs): bpy.ops.object.join()
    objs[0].name=nome; return objs[0]
def pega(f,*a,**k):
    """roda f e devolve só os objetos que ela criou"""
    antes=set(bpy.data.objects); f(*a,**k); return [o for o in bpy.data.objects if o not in antes]
def grupo(objs,p=(0,0,0),rz=0,s=1,rot=None):
    e=bpy.data.objects.new('grupo',None); bpy.context.scene.collection.objects.link(e)
    for o in objs:
        if o.parent is None: o.parent=e
    e.location=p; e.rotation_euler=Euler(rot) if rot else Euler((0,0,rz)); e.scale=(s,)*3; return e

# ---- objetos escaneados (Poly Haven, CC0) ----
FONTES={}
def _fonte(n):
    if n in FONTES: return FONTES[n]
    a=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{AQUI}/pm/{n}/{n}.gltf'); nv=[o for o in bpy.data.objects if o not in a]; bpy.context.view_layer.update()
    r=[(o.name.split('.')[0],o.data,o.matrix_world.copy(),[V(c) for c in o.bound_box]) for o in nv if o.type=='MESH' and o.name!='Icosphere']
    for o in nv: bpy.data.objects.remove(o)
    FONTES[n]=r; return r
def _tinge(me,t,k):
    """cópia da malha com a cor do material multiplicada (ou recolorida, se t for (escuro,claro))"""
    c=f'{me.name}|{k}'
    if c in bpy.data.meshes: return bpy.data.meshes[c]
    me=me.copy(); me.name=c
    for i,m in enumerate(me.materials):
        nm=f'{m.name}|{k}'
        if nm not in bpy.data.materials:
            m=m.copy(); m.name=nm; n=m.node_tree.nodes; l=m.node_tree.links; b=next(x for x in n if x.type=='BSDF_PRINCIPLED'); e=b.inputs['Base Color']
            if e.is_linked:
                f=e.links[0].from_socket
                if isinstance(t[0],str): bw=n.new('ShaderNodeRGBToBW'); r=n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(*lin(t[0]),1); r.color_ramp.elements[1].color=(*lin(t[1]),1); r.color_ramp.elements[0].position=t[2]; r.color_ramp.elements[1].position=t[3]; l.new(f,bw.inputs[0]); l.new(bw.outputs[0],r.inputs[0]); l.new(r.outputs[0],e)
                else: x=n.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs[0].default_value=1; x.clamp_result=False; l.new(f,x.inputs[6]); x.inputs[7].default_value=(*t,1); l.new(x.outputs[2],e)
        me.materials[i]=bpy.data.materials[nm]
    return me
def obj(n,p=(0,0,0),rz=0,s=1,parte=None,fora=None,tinta=None,rot=None,pivo=False):
    """põe um objeto escaneado: base no ponto p, centro da peça, frente pra -y antes de girar"""
    L=[x for x in _fonte(n) if (parte is None or any(q in x[0] for q in ([parte] if isinstance(parte,str) else parte))) and not (fora and any(q in x[0] for q in ([fora] if isinstance(fora,str) else fora)))]
    P=[m@v for _,_,m,bb in L for v in bb]
    c=V((0,0,0)) if pivo else V(((min(q.x for q in P)+max(q.x for q in P))/2,(min(q.y for q in P)+max(q.y for q in P))/2,min(q.z for q in P)))
    e=bpy.data.objects.new('ph_'+n,None); bpy.context.scene.collection.objects.link(e)
    for nome,me,m,_ in L:
        o=bpy.data.objects.new(nome,_tinge(me,tinta,str(tinta)) if tinta else me); bpy.context.scene.collection.objects.link(o); o.parent=e; o.matrix_local=M.Translation(-c)@m
    e.location=p; e.rotation_euler=Euler(rot) if rot else Euler((0,0,rz)); e.scale=(s,)*3; return e

def antes(*arquivos):
    """importa de uma vez, com a cena vazia, todo objeto citado nos arquivos (importar com a cena cheia é 5 vezes mais lento)"""
    import re; t=''.join(open(f'{AQUI}/{a}').read() for a in arquivos); c=f'{AQUI}/out/fontes.json'
    for n in sorted(set(re.findall(r"'([A-Za-z0-9_]+)'",t))&set(os.listdir(AQUI+'/pm'))): _fonte(n)
