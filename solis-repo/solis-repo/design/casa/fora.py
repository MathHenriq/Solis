"""O lado de fora da casa do lago: o terreno, a água, a floresta e o que cresce no chão. Metros; o lago fica em -y, a casa em y de 0 a 7."""
from nucleo import *; import numpy as np
from mathutils import noise
AGUA=-.95; C=(8,-70); A,B_=(104,62)
CAT.update({'chao':('forrest_ground_01',2.2,'#4a4a2a',.9,0,0,{}),'folhas':('forest_leaves_02',2.4,'#5a4a2a',.9,0,0,{}),'seixo':('river_small_rocks',1.8,'#6d675c',.8,0,0,{}),'trilha':('brown_mud_leaves_01',2.0,'#5a4030',.9,0,0,{})})
def fbm(x,y,s,o=4,z=0): return noise.fractal(V((x*s,y*s,z)),1,2.1,o)
def margem(x,y):
    """distância até a beira do lago: positiva em terra"""
    a=math.atan2(y-C[1],x-C[0]); k=1+.045*math.sin(3*a+.6)+.03*math.sin(7*a+2)+.012*math.sin(17*a); 
    if y>-40: k=1+(k-1)*min(1,max(0,(abs(x)-10)/25))
    r=math.hypot((x-C[0])/A,(y-C[1])/B_)/k; return (r-1)*(B_ if abs(y-C[1])>abs(x-C[0])*.5 else 80)+.35*noise.noise(V((x*.35,y*.35,3)))
def sua(a,b,x): t=min(1,max(0,(x-a)/(b-a))); return t*t*(3-2*t)
TRI=[(-1.5,-3.6),(-1.7,-5.2),(-2.6,-6.8),(-3.4,-8.4)]          # do degrau da varanda ao píer
def dtri(x,y):
    m=9e9
    for (a,b),(c,d) in zip(TRI,TRI[1:]):
        t=min(1,max(0,((x-a)*(c-a)+(y-b)*(d-b))/((c-a)**2+(d-b)**2))); m=min(m,math.hypot(x-a-t*(c-a),y-b-t*(d-b)))
    return m
def alt(x,y):
    d=margem(x,y)
    if d<0: return AGUA+max(-3.2,d*.16)-.05+.05*noise.noise(V((x*.9,y*.9,1)))
    h=AGUA+.95*sua(0,6.5,d)+.10*min(1,d*.6)*fbm(x,y,.35)
    c=max(abs(x)-7.5,-y-3.5,y-9.5,0); l=sua(0,9,c)              # patamar da casa
    f=max(0,d-16); h+=l*(.35*fbm(x,y,.12,3,5)+.030*f+.0016*f*f*(1 if y>-10 else .55)*(.7+.6*noise.noise(V((x*.02,y*.02,9)))))
    if d>60: h=min(h,h*.6+6+22*(.5+.5*noise.noise(V((x*.008,y*.008,2)))))
    if y<-30: h+=sua(6,105,d)*sua(-30,-60,y)*(16+34*max(0,.45+noise.noise(V((x*.011,y*.004,7)))))       # morro coberto de mata do outro lado
    return h
def _malha(nome,P,F,mats,idx=None,uvs=None,suave=True,cores=None):
    me=bpy.data.meshes.new(nome); me.from_pydata([tuple(p) for p in P],[],[tuple(f) for f in F]); 
    for m in mats: me.materials.append(mat(m) if isinstance(m,str) else m)
    if idx is not None: me.polygons.foreach_set('material_index',idx)
    u=me.uv_layers.new(name='UV'); vi=np.empty(len(me.loops),np.int32); me.loops.foreach_get('vertex_index',vi); co=np.array(P,np.float32); u.data.foreach_set('uv',(co[vi][:,:2] if uvs is None else np.asarray(uvs,np.float32)[vi]).ravel())
    if suave: me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    if cores is not None: a=me.color_attributes.new('mix','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.asarray(cores,np.float32).ravel())
    me.update(); o=bpy.data.objects.new(nome,me); bpy.context.scene.collection.objects.link(o); return o
def _tex(n,l,uv,pid,tam,k,cor=False):
    m=n.new('ShaderNodeMapping'); m.inputs['Scale'].default_value=(1/tam,)*3; l.new(uv.outputs[0],m.inputs[0]); t=n.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(f'{PH}/{pid}/{pid}_{k}_2k.jpg',check_existing=True)
    if k!='diff': t.image.colorspace_settings.name='Non-Color'
    l.new(m.outputs[0],t.inputs[0]); return t.outputs[0]
def mat_chao():
    """mistura por vértice: r trilha, g seixo, b folha seca; embaixo d'água a cor some com a fundura"""
    m=bpy.data.materials.new('terreno'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'; at=n.new('ShaderNodeVertexColor'); at.layer_name='mix'; s=n.new('ShaderNodeSeparateColor'); l.new(at.outputs[0],s.inputs[0])
    nz=n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=3.2; nz.inputs['Detail'].default_value=6; l.new(uv.outputs[0],nz.inputs[0])
    P=[('forrest_ground_01',2.2,(.50,.64,.34)),('brown_mud_leaves_01',2.0,(.85,.80,.72)),('river_small_rocks',1.7,(.85,.83,.80)),('forest_leaves_02',2.6,(.62,.56,.46))]; cs=ns=None
    for i,(p,t,c) in enumerate(P):
        d=_tex(n,l,uv,p,t,'diff'); mu=n.new('ShaderNodeMix'); mu.data_type='RGBA'; mu.blend_type='MULTIPLY'; mu.inputs[0].default_value=1; l.new(d,mu.inputs[6]); mu.inputs[7].default_value=(*c,1); d=mu.outputs[2]; q=_tex(n,l,uv,p,t,'nor')
        if cs is None: cs,ns=d,q; continue
        a=n.new('ShaderNodeMath'); a.operation='MULTIPLY_ADD'; l.new(s.outputs[i-1],a.inputs[0]); a.inputs[1].default_value=1.7; z=n.new('ShaderNodeMath'); z.operation='SUBTRACT'; l.new(nz.outputs['Fac'],z.inputs[0]); z.inputs[1].default_value=.85; l.new(z.outputs[0],a.inputs[2]); r=n.new('ShaderNodeMapRange'); r.inputs[1].default_value=.15; r.inputs[2].default_value=.45; l.new(a.outputs[0],r.inputs[0])
        for w,(x,y) in enumerate(((cs,d),(ns,q))):
            k=n.new('ShaderNodeMix'); k.data_type='RGBA'; l.new(r.outputs[0],k.inputs[0]); l.new(x,k.inputs[6]); l.new(y,k.inputs[7])
            if w: ns=k.outputs[2]
            else: cs=k.outputs[2]
    k=n.new('ShaderNodeMix'); k.data_type='RGBA'; l.new(at.outputs[1],k.inputs[0]); k.inputs[6].default_value=(.010,.017,.013,1); l.new(cs,k.inputs[7]); l.new(k.outputs[2],b.inputs['Base Color']); b.inputs['Roughness'].default_value=.92
    nm=n.new('ShaderNodeNormalMap'); nm.uv_map='UV'; l.new(ns,nm.inputs['Color']); l.new(nm.outputs[0],b.inputs['Normal']); return m
def terreno():
    M_=mat_chao()
    def grade(x0,x1,y0,y1,p,nome,buraco=None,baixa=0):
        xs=np.arange(x0,x1+p/2,p); ys=np.arange(y0,y1+p/2,p); P=[]; K=[]
        for y in ys:
            for x in xs:
                d=margem(x,y); z=alt(x,y); f=fbm(x,y,.5,3,7); P.append((x,y,z-baixa*(1 if buraco and buraco[0]<x<buraco[1] and buraco[2]<y<buraco[3] else 0)))
                t=(1-sua(.45,1.0,dtri(x,y)+.25*f)) if d>0 else 0; g=1-sua(.3,2.0,d+.9*f); lf=sua(9,16,max(abs(x),y-1))*(.75+.5*f) if y>-12 else .6
                K.append((t,min(1,g),max(0,min(1,lf)),1 if d>0 else math.exp(-1.5*max(0,AGUA-z-.05))))
        nx=len(xs); F=[(j*nx+i,j*nx+i+1,(j+1)*nx+i+1,(j+1)*nx+i) for j in range(len(ys)-1) for i in range(nx-1)]
        return _malha(nome,P,F,[M_],cores=K)
    grade(-24,24,-22,26,.2,'terreno_perto'); grade(-200,200,-260,170,2.5,'terreno_longe',(-22,22,-20,24),1.2)
def agua():
    m=bpy.data.materials.new('agua'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; n.clear(); o=n.new('ShaderNodeOutputMaterial'); g=n.new('ShaderNodeBsdfAnisotropic'); g.inputs['Roughness'].default_value=.015; t=n.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(.72,.80,.72,1); f=n.new('ShaderNodeFresnel'); f.inputs[0].default_value=1.33; x=n.new('ShaderNodeMixShader')
    tc=n.new('ShaderNodeNewGeometry'); mp=n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(.55,1.5,1); l.new(tc.outputs['Position'],mp.inputs[0]); h=None
    for esc,am in ((.9,1),(4.2,.22),(.12,3)):
        z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=esc; z.inputs['Detail'].default_value=3; l.new(mp.outputs[0],z.inputs[0]); mm=n.new('ShaderNodeMath'); mm.operation='MULTIPLY_ADD'; mm.inputs[1].default_value=am; l.new(z.outputs['Fac'],mm.inputs[0]); 
        if h: l.new(h,mm.inputs[2])
        else: mm.inputs[2].default_value=0
        h=mm.outputs[0]
    b=n.new('ShaderNodeBump'); b.inputs['Strength'].default_value=1; b.inputs['Distance'].default_value=.0065; l.new(h,b.inputs['Height']); l.new(b.outputs[0],g.inputs['Normal']); l.new(b.outputs[0],f.inputs['Normal'])
    l.new(f.outputs[0],x.inputs[0]); l.new(t.outputs[0],x.inputs[1]); l.new(g.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0])
    return _malha('agua',[(-190,-240,AGUA),(190,-240,AGUA),(190,20,AGUA),(-190,20,AGUA)],[(0,1,2,3)],[m],suave=False)
def folha(m,k=.35,tinta=None):
    """folha deixa a luz passar: difusa na frente, translúcida atrás, recortada pelo alfa"""
    if m.get('folha'): return
    m['folha']=1; n=m.node_tree.nodes; l=m.node_tree.links; b=next(x for x in n if x.type=='BSDF_PRINCIPLED'); o=next(x for x in n if x.type=='OUTPUT_MATERIAL'); e=b.inputs['Base Color']; a=b.inputs['Alpha']; tr=n.new('ShaderNodeBsdfTranslucent'); x=n.new('ShaderNodeMixShader'); x.inputs[0].default_value=k
    if e.is_linked:
        c=e.links[0].from_socket
        if tinta: mu=n.new('ShaderNodeMix'); mu.data_type='RGBA'; mu.blend_type='MULTIPLY'; mu.inputs[0].default_value=1; mu.clamp_result=False; l.new(c,mu.inputs[6]); mu.inputs[7].default_value=(*tinta,1); c=mu.outputs[2]; l.new(c,e)
        g=n.new('ShaderNodeMix'); g.data_type='RGBA'; g.blend_type='MULTIPLY'; g.inputs[0].default_value=1; g.clamp_result=False; l.new(c,g.inputs[6]); g.inputs[7].default_value=(1.5,1.6,.8,1); l.new(g.outputs[2],tr.inputs[0])
    l.new(b.outputs[0],x.inputs[1]); l.new(tr.outputs[0],x.inputs[2]); s=x.outputs[0]
    if a.is_linked:
        t=n.new('ShaderNodeBsdfTransparent'); y=n.new('ShaderNodeMixShader'); f=a.links[0].from_socket; l.remove(a.links[0]); a.default_value=1; l.new(f,y.inputs[0]); l.new(t.outputs[0],y.inputs[1]); l.new(s,y.inputs[2]); s=y.outputs[0]
    l.new(s,o.inputs[0])
ESP={}
def especie(nome,modelo,partes=None,vegetal=True,tinta=None,k=.35,centra=True):
    """coleção com as malhas de um modelo, cada variação de pé no zero, pra espalhar"""
    lib=f'{AQUI}/out/esp_{nome}.blend'
    if os.path.exists(lib):
        with bpy.data.libraries.load(lib,link=False) as (de,pa): pa.collections=[nome]
        c=pa.collections[0]; bpy.context.scene.collection.children.link(c); bpy.context.view_layer.layer_collection.children[nome].exclude=True; ESP[nome]=c; return c
    c=bpy.data.collections.new(nome); bpy.context.scene.collection.children.link(c)
    for i,(n,me,m,bb) in enumerate(_f(modelo)):
        if partes and not any(p in n for p in partes): continue
        P=[m@v for v in bb]; cx=(min(q.x for q in P)+max(q.x for q in P))/2; cy=(min(q.y for q in P)+max(q.y for q in P))/2; z0=min(q.z for q in P)
        o=bpy.data.objects.new(f'{nome}_{i:02d}',me); c.objects.link(o); t=m.to_translation(); o.matrix_world=M.Translation(-(V((cx,cy,z0)) if centra else V((t.x,t.y,0))))@m
        if vegetal:
            for q in me.materials: folha(q,k,tinta) if not any(z in q.name.lower() for z in ('trunk','bark','wood','branch')) else None
    bpy.context.view_layer.layer_collection.children[nome].exclude=True; ESP[nome]=c; bpy.data.libraries.write(lib,{c},fake_user=False); return c
from nucleo import _fonte as _f
def semeia(nome,pts):
    """pts: (x,y,z,giro,escala,variação[,inclina]) → instâncias por nós de geometria"""
    if not pts: return
    me=bpy.data.meshes.new('s_'+nome); me.from_pydata([p[:3] for p in pts],[],[]); r=me.attributes.new('giro','FLOAT_VECTOR','POINT'); r.data.foreach_set('vector',np.array([((p[6] if len(p)>6 else 0),(p[7] if len(p)>7 else 0),p[3]) for p in pts],np.float32).ravel()); e=me.attributes.new('esc','FLOAT','POINT'); e.data.foreach_set('value',[p[4] for p in pts]); v=me.attributes.new('var','INT','POINT'); v.data.foreach_set('value',[p[5] for p in pts])
    o=bpy.data.objects.new('s_'+nome,me); bpy.context.scene.collection.objects.link(o); g=bpy.data.node_groups.new('s_'+nome,'GeometryNodeTree'); g.interface.new_socket('G',in_out='INPUT',socket_type='NodeSocketGeometry'); g.interface.new_socket('G',in_out='OUTPUT',socket_type='NodeSocketGeometry'); n=g.nodes; l=g.links
    i=n.new('NodeGroupInput'); u=n.new('NodeGroupOutput'); k=n.new('GeometryNodeInstanceOnPoints'); c=n.new('GeometryNodeCollectionInfo'); c.inputs['Collection'].default_value=ESP[nome]; c.inputs['Separate Children'].default_value=True; c.inputs['Reset Children'].default_value=False
    def at(q,t): a=n.new('GeometryNodeInputNamedAttribute'); a.data_type=t; a.inputs['Name'].default_value=q; return a.outputs[0]
    l.new(i.outputs[0],k.inputs['Points']); l.new(c.outputs[0],k.inputs['Instance']); k.inputs['Pick Instance'].default_value=True; l.new(at('var','INT'),k.inputs['Instance Index']); er=n.new('FunctionNodeEulerToRotation'); l.new(at('giro','FLOAT_VECTOR'),er.inputs[0]); l.new(er.outputs[0],k.inputs['Rotation']); l.new(at('esc','FLOAT'),k.inputs['Scale']); l.new(k.outputs[0],u.inputs[0])
    o.modifiers.new('g','NODES').node_group=g; return o
def livre(x,y,f=0):
    """longe da casa, da varanda, da trilha e da água"""
    return margem(x,y)>.25 and not(-5.1-f<x<5.1+f and -3.4-f<y<7.6+f) and dtri(x,y)>.55+f*.5
def floresta(q,longe=True):
    especie('abeto','fir_tree_01'); especie('muda','fir_sapling_medium'); especie('mudinha','fir_sapling'); especie('arvoreta','tree_small_02',tinta=(1.15,1.05,.7))
    ab=[]; mu=[]; pe=[]; ar=[]; L=[]
    FIX=[(-9.6,2.0,1.0,0),(-8.2,10.5,1.1,1),(8.9,8.8,1.05,0),(10.8,1.6,.9,2),(-13.5,-2.6,.95,1),(15.5,-3.0,1.05,0),(-2.5,13.5,1.15,0),(3.8,14.5,1.0,1)]
    for x,y,s,v in FIX: ab.append((x,y,alt(x,y)-.12,q.random()*6,s*1.12,v)); L.append((x,y))
    t=0
    while len(ab)<230 and t<20000:
        t+=1; x=q.uniform(-75,75); y=q.uniform(-14,95); 
        if margem(x,y)<2.2 or (abs(x)<8 and y<12) or (abs(x)<11 and y<-1): continue
        m=2.6+.03*math.hypot(x,y)
        if any((a-x)**2+(b-y)**2<m*m for a,b in L): continue
        L.append((x,y)); ab.append((x,y,alt(x,y)-.12,q.random()*6.28,q.uniform(.8,1.35),q.choice((0,1,1,2,2)),q.gauss(0,.02),q.gauss(0,.02)))
    for k in range(4000):
        x=q.uniform(-40,40); y=q.uniform(-9,45)
        if len(mu)>90: break
        if margem(x,y)<1.6 or (abs(x)<7.4 and y<9.6) or dtri(x,y)<2.2 or any((a-x)**2+(b-y)**2<1.7 for a,b in L): continue
        L.append((x,y)); mu.append((x,y,alt(x,y)-.05,q.random()*6.28,q.uniform(.35,.95),q.randrange(3)))
    for x,y,s in ((-6.9,-2.6,.95),(6.6,-4.6,.8),(12.5,-5.2,1.1),(-16,-4.5,1.2),(7.2,9.6,1.0)): ar.append((x,y,alt(x,y)-.05,q.random()*6,s,0))
    semeia('abeto',ab); semeia('muda',mu); semeia('arvoreta',ar)
    if longe:                                                              # a outra margem e os morros
        fa=[]
        while len(fa)<5200:
            x=q.uniform(-190,190); y=q.uniform(-255,160); d=margem(x,y)
            if d<1.5 or (abs(x)<75 and y>-14) or q.random()<d/170: continue
            g=.5+noise.noise(V((x*.06,y*.06,17))); fa.append((x,y,alt(x,y)-.2,q.random()*6.28,q.uniform(.62,1.05)+.55*max(0,min(1,g))*q.uniform(.5,1),2 if q.random()<.6 else q.choice((0,1)),q.gauss(0,.025),q.gauss(0,.025)))
        fb=[]
        while len(fb)<2600:                                                # abetos novos na beira, fechando a mata até o chão
            x=q.uniform(-170,170); y=q.uniform(-230,40); d=margem(x,y)
            if d<1.0 or d>26 or (abs(x)<75 and y>-14) or q.random()<d/30: continue
            fb.append((x,y,alt(x,y)-.1,q.random()*6.28,q.uniform(1.0,2.2)+(q.random()<.3)*q.uniform(.6,2.2),q.randrange(3),q.gauss(0,.03),q.gauss(0,.03)))
        ESP['abetol']=ESP['abeto']; semeia('abetol',fa); ESP['mudal']=ESP['muda']; semeia('mudal',fb)
    return L
def chaoverde(q,dens=1):
    especie('capim','grass_medium_01',tinta=(1.30,1.38,.74)); especie('capim2','grass_medium_02',tinta=(1.30,1.36,.78)); especie('mato','shrub_03',tinta=(1,1,.8)); especie('flor','celandine_01'); especie('dente','dandelion_01'); especie('samb','fern_02',partes=['_b','_c','_d'],tinta=(1,1.05,.7)); especie('urtiga','nettle_plant'); especie('pedra','rock_moss_set_01',vegetal=False); especie('pedra2','rock_moss_set_02',vegetal=False); especie('seixo','stone_01',vegetal=False); especie('galho','dry_branches_medium_01',vegetal=False)
    G=[];H=[];Mt=[];Fl=[];De=[];Sa=[];Ur=[]
    def pt(x,y,e,v,afunda=.01): return (x,y,alt(x,y)-afunda,q.random()*6.28,e,v,q.gauss(0,.08),q.gauss(0,.08))
    for k in range(int(150000*dens)):
        r=26*math.sqrt(q.random()); a=q.random()*6.283; x=r*math.cos(a); y=r*math.sin(a)-2
        if not livre(x,y): continue
        f=noise.noise(V((x*.28,y*.28,11)))+.35*noise.noise(V((x*1.1,y*1.1,4))); som=sua(9,17,max(abs(x),y-2)); 
        if q.random()>(.72+1.1*f)*(1-.72*som): continue
        if q.random()<.72: G.append(pt(x,y,q.uniform(.75,1.45),q.choice((0,1,2,3,4,5,6,7,8,9,10))))
        else: H.append(pt(x,y,q.uniform(.7,1.3),q.randrange(5)))
    for k in range(int(5200*dens)):
        x=q.uniform(-22,22); y=q.uniform(-10,22)
        if not livre(x,y,.1): continue
        f=noise.noise(V((x*.4,y*.4,21))); w=q.random()
        if f>.18 and w<.5: Fl.append(pt(x,y,q.uniform(.8,1.4),q.randrange(max(1,len(ESP['flor'].objects)))))
        elif f<-.25 and w<.35: De.append(pt(x,y,q.uniform(.7,1.2),q.randrange(max(1,len(ESP['dente'].objects)))))
        elif .05<f<.16 and w<.3: Mt.append(pt(x,y,q.uniform(.9,1.6),q.randrange(4)))
        elif abs(f)<.05 and w<.35 and max(abs(x),y)>6.2: Sa.append(pt(x,y,q.uniform(.7,1.25),q.randrange(3),.03))
        elif f<-.1 and w>.965: Ur.append(pt(x,y,q.uniform(.8,1.2),q.randrange(max(1,len(ESP['urtiga'].objects)))))
    Ju=[]
    for k in range(int(9000*dens)):                                        # capim alto na beira d'água
        x=q.uniform(-26,26); y=q.uniform(-13,-5); d=margem(x,y)
        if not -.55<d<.55 or dtri(x,y)<1.3 or noise.noise(V((x*.3,y*.3,31)))<.02: continue
        Ju.append((x,y,alt(x,y)-.02,q.random()*6.28,q.uniform(2.0,3.6),q.choice((3,4,5)),q.gauss(0,.1),q.gauss(0,.1)))
    P=[];Q=[];Sx=[];Ga=[]
    for x,y,e,v in ((-6.2,-8.0,.5,0),(-5.2,-8.9,.34,3),(1.4,-8.7,.42,4),(3.4,-8.2,.6,1),(5.6,-8.9,.45,5),(9.5,-8.0,.75,2),(-10.5,-8.3,.8,1),(7.4,-.8,.4,3),(-7.0,5.2,.45,5),(6.8,4.4,.3,0),(-14,-7.4,.6,4),(13,-7.5,.55,0)): P.append((x,y,alt(x,y)-.22*e*1.4,q.random()*6.28,e,v,q.uniform(-.2,.2),q.uniform(-.2,.2)))
    for k in range(900):
        x=q.uniform(-24,24); y=q.uniform(-14,20); d=margem(x,y)
        if -1.6<d<1.3 and dtri(x,y)>.9: Q.append((x,y,alt(x,y)-.04,q.random()*6.28,q.uniform(.05,.17),q.randrange(len(ESP['pedra2'].objects)),q.uniform(-.4,.4),q.uniform(-.4,.4)))
        elif d>1.3 and livre(x,y,.3) and q.random()<.06: Q.append((x,y,alt(x,y)-.05,q.random()*6.28,q.uniform(.08,.28),q.randrange(len(ESP['pedra2'].objects)),q.uniform(-.3,.3),0))
        if d>4 and livre(x,y,.6) and max(abs(x),y)>8 and q.random()<.16: Ga.append((x,y,alt(x,y)+.01,q.random()*6.28,q.uniform(.6,1.2),q.randrange(max(1,len(ESP['galho'].objects)))))
    ESP['junco']=ESP['capim']
    for n,p in (('capim',G),('capim2',H),('mato',Mt),('flor',Fl),('dente',De),('samb',Sa),('urtiga',Ur),('junco',Ju),('pedra',P),('pedra2',Q),('galho',Ga)): semeia(n,p)
    print('chão',{n:len(p) for n,p in (('capim',G),('capim2',H),('flor',Fl),('dente',De),('samb',Sa),('junco',Ju),('pedra2',Q),('galho',Ga))})
def montanhas():
    """serra azulada no fundo, dos dois lados do lago"""
    m=bpy.data.materials.new('serra'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; b.inputs['Base Color'].default_value=(.030,.045,.032,1); b.inputs['Roughness'].default_value=1
    P=[];F=[]; na=300; nr=26
    for j in range(nr+1):
        for i in range(na):
            a=i/na*math.tau; r=330+j*34; x,y=r*math.cos(a),r*math.sin(a)-40; w=math.sin(j/nr*math.pi)**.8; h=(70+95*(.5+.5*noise.noise(V((math.cos(a)*2.1,math.sin(a)*2.1,5)))))*w*(.62+.62*abs(noise.fractal(V((x*.006,y*.006,1)),1,2,6)))
            P.append((x,y,h-8))
    F=[(j*na+i,j*na+(i+1)%na,(j+1)*na+(i+1)%na,(j+1)*na+i) for j in range(nr) for i in range(na)]; return _malha('serra',P,F,[m])
