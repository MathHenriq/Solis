"""O corpo do autômato (Atlas): ossos, volume de madeira por baixo e as roupas, assentadas por simulação de pano no Blender.
Metros, z pra cima, rosto pra -y, braços abertos a 40 graus."""
from escultura import *
from nucleo import *
def dirv(a,b): v=A(*b)-A(*a); return v/np.linalg.norm(v)
J={'quadril':(0,0,.955),'coluna':(0,.004,1.075),'peito':(0,.002,1.215),'pescoco':(0,.016,1.462),'cabeca':(0,.010,1.520)}
CAB=A(0,-.010,1.622); ESC=1.07                                                    # centro da cabeça esculpida
_o=A(.166,.004,1.418); _c=_o+.282*dirv((0,0,0),(.643,.03,-.766)); _p=_c+.248*dirv((0,0,0),(.600,-.16,-.785)); _m=dirv((0,0,0),(.560,-.20,-.80))
for s,l in (('e',1),('d',-1)):
    for k,v in (('ombro',(.040,.002,1.420)),('braco',_o),('antebraco',_c),('mao',_p),('coxa',(.088,.002,.930)),('canela',(.097,-.006,.505)),('pe',(.102,.012,.098)),('dedos',(.106,-.108,.034))): J[f'{k}.{s}']=(v[0]*l,v[1],v[2])
PAI={'quadril':None,'coluna':'quadril','peito':'coluna','pescoco':'peito','cabeca':'pescoco'}
for s in 'ed': PAI.update({f'ombro.{s}':'peito',f'braco.{s}':f'ombro.{s}',f'antebraco.{s}':f'braco.{s}',f'mao.{s}':f'antebraco.{s}',f'coxa.{s}':'quadril',f'canela.{s}':f'coxa.{s}',f'pe.{s}':f'canela.{s}',f'dedos.{s}':f'pe.{s}'})
j=lambda k: J[k]
def tronco(p,f=0):
    q=espelha(p); d=elip(q,(0,.004,1.285),(.142,.098,.165)); d=u(d,elip(q,(0,-.004,1.36),(.150,.088,.090)),.05); d=u(d,elip(q,(0,.0,1.09),(.112,.084,.12)),.07); d=u(d,elip(q,(0,.008,.955),(.140,.102,.095)),.07)
    d=u(d,cone(q,(.0,.014,1.44),(.150,.004,1.420),.040,.046),.05); return d+f
def pescoco(p): return cone(p,(0,.018,1.42),(0,.008,1.56),.047,.044)
def bracos(p,fo=0):
    q=espelha(p); d=cone(q,j('braco.e'),j('antebraco.e'),.047+fo,.037+fo); return u(d,cone(q,j('antebraco.e'),j('mao.e'),.037+fo,.026+fo),.01)
def pernas(p,fo=0):
    q=espelha(p); d=cone(q,j('coxa.e'),j('canela.e'),.076+fo,.050+fo); return u(d,cone(q,j('canela.e'),j('pe.e'),.050+fo,.036+fo),.02)
def corpo(p): return u(u(u(tronco(p),bracos(p),.03),pernas(p),.03),pescoco(p),.03)
# ---- casaco: comprido, justo até a cintura e aberto embaixo
HEM=.42; CINT=1.045
def casaco(p):
    q=espelha(p); d=tronco(p)-.016
    m=cone(q,j('braco.e'),j('antebraco.e'),.066,.056); m=u(m,cone(q,j('antebraco.e'),A(*j('mao.e'))-.004,.056,.050),.02); d=u(d,m,.055)
    z=p[...,2]; t=np.clip((CINT-z)/(CINT-HEM),-.2,1.2); th=np.arctan2(p[...,0],-p[...,1]); r=np.hypot(p[...,0]/(1.10-.03*t),p[...,1]/(.86+.09*t)); sa=r-(.118+.128*np.clip(t,0,2)**.88+.010*np.clip(t,0,1)*np.cos(th*11+.6*np.sin(th*2))); sa=np.maximum(sa*.86,np.maximum(z-CINT-.02,HEM-.06-z)); return u(d,sa,.05)
def remalha(V,T,faces,nome):
    o=pro_blender(nome,V,None,T); bpy.context.view_layer.objects.active=o; [x.select_set(x==o) for x in bpy.context.view_layer.objects]; o.data.remesh_voxel_size=faces; bpy.ops.object.voxel_remesh(); return o
def corta(o,f):
    """tira as faces cujo centro passa no teste"""
    bm=bmesh.new(); bm.from_mesh(o.data); r=[x for x in bm.faces if f(x.calc_center_median())]; bmesh.ops.delete(bm,geom=r,context='FACES'); bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS'); bm.to_mesh(o.data); bm.free()
def alisa_borda(o,n=6):
    """deixa a borda cortada reta, sem dente de serra"""
    bm=bmesh.new(); bm.from_mesh(o.data)
    for _ in range(n):
        N={}
        for v in bm.verts:
            if v.is_boundary:
                k=[e.other_vert(v) for e in v.link_edges if e.is_boundary]
                if len(k)==2: N[v]=(v.co*2+k[0].co+k[1].co)/4
        for v,c in N.items(): v.co=c
    bm.to_mesh(o.data); bm.free()
def simula(o,quadros,cresce,pino,colide,rig=5,massa=.35,dobra=.6):
    g=o.vertex_groups.new(name='pino')
    for v in o.data.vertices:
        w=pino(v.co)
        if w>0: g.add([v.index],w,'REPLACE')
    for c in colide:
        if not any(m.type=='COLLISION' for m in c.modifiers): c.modifiers.new('c','COLLISION'); c.collision.thickness_outer=.004; c.collision.cloth_friction=8; c.collision.damping=.6
    m=o.modifiers.new('pano','CLOTH'); s=m.settings; s.quality=7; s.mass=massa; s.tension_stiffness=s.compression_stiffness=rig*3; s.shear_stiffness=rig; s.bending_stiffness=dobra; s.vertex_group_mass='pino'; s.pin_stiffness=1; s.shrink_min=-cresce; s.air_damping=2.5; m.collision_settings.distance_min=.003; m.collision_settings.collision_quality=3; m.collision_settings.use_self_collision=True; m.collision_settings.self_distance_min=.003
    sc=bpy.context.scene; sc.frame_start=1; sc.frame_end=quadros; m.point_cache.frame_end=quadros
    for f in range(1,quadros+1): sc.frame_set(f)
    dg=bpy.context.evaluated_depsgraph_get(); r=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.remove(m); o.data=r; return o

def cano(P,r,n=12,fecha=False):
    P=np.array(P,float); m=len(P); T=np.gradient(P,axis=0) if not fecha else np.roll(P,-1,0)-np.roll(P,1,0); T/=np.linalg.norm(T,axis=1,keepdims=True); N=np.zeros_like(P); a=A(0,0,1) if abs(T[0,2])<.9 else A(1,0,0); a=a-(a@T[0])*T[0]
    for i in range(m): a=a-(a@T[i])*T[i]; a/=np.linalg.norm(a); N[i]=a
    B=np.cross(T,N); r=np.broadcast_to(np.asarray(r,float),(m,)); th=np.linspace(0,2*np.pi,n,endpoint=False); d=np.cos(th)[None,:,None]*B[:,None]+np.sin(th)[None,:,None]*N[:,None]; V=(P[:,None]+r[:,None,None]*d).reshape(-1,3); F=[]
    for i in range(m if fecha else m-1):
        for q in range(n): b=(q+1)%n; k=(i+1)%m; F+=[(i*n+q,k*n+b,i*n+b),(i*n+q,k*n+q,k*n+b)]
    return V,d.reshape(-1,3),np.array(F)
def pecas_rigidas():
    """tudo que é duro: (nome, material, osso, V, N, T)"""
    L=[]; ad=lambda n,m,o,v: L.append((n,m,o,*v))
    # mãos: palma e dedos de esmalte, juntas de latão
    for s_,l in (('e',1),('d',-1)):
        O=A(*J[f'mao.{s_}']); a=dirv(J[f'antebraco.{s_}'],J[f'mao.{s_}']); v=A(0,-1,0); v=v-(v@a)*a; v/=np.linalg.norm(v); w=np.cross(a,v)*l; w/=np.linalg.norm(w)
        if w[0]*l>0: w=-w
        Bs=np.stack([a,v,w],1); lo=lambda p: O+np.asarray(p)@Bs.T
        def palma(p):
            q=(p-O)@Bs; d=bloco(q,(.047,.0,.0),(.041,.034,.0125),.0125); d=u(d,elip(q,(.040,.022,.006),(.032,.018,.013)),.014); d=u(d,cone(q,(-.006,0,0),(.02,0,0),.020,.021),.012); d=tira(d,elip(q,(.050,-.002,.024),(.032,.022,.013)),.012); return d
        c=lo((.045,0,0)); ad('palma.'+s_,'esmalte',f'mao.{s_}',malha(palma,c-.066,c+.066,.0024))
        ad('punho.'+s_,'latao',f'mao.{s_}',malha(lambda p: n_(p-O)-.0215,O-.026,O+.026,.0022))
        for i,(vv,le,ra) in enumerate(((.0265,.068,.0084),(.0090,.076,.0086),(-.0085,.070,.0083),(-.0255,.056,.0076),(0,0,0))):
            if i<4: b0=A(.088-.004*abs(i-1.2),vv,.0); ang=(12,30,48); d0=lambda g: A(np.cos(np.radians(g)),(vv*.9),np.sin(np.radians(g))); seg=(.46,.30,.24)
            else: b0=A(.024,.030,.006); le=.066; ra=.0092; ang=(0,12,26); d0=lambda g: A(.80-.004*g,.62-.006*g,.28+.008*g); seg=(.42,.33,.25)
            pt=[b0]
            for g,f in zip(ang,seg): x=d0(g); pt.append(pt[-1]+x/np.linalg.norm(x)*le*f)
            P=[lo(x) for x in pt]; n1,n2=f'dedo{i}a.{s_}',f'dedo{i}b.{s_}'; J[n1]=tuple(P[0]); J[n2]=tuple(P[1]); PAI[n1]=f'mao.{s_}'; PAI[n2]=n1
            for k in range(3):
                r0=ra*(1-.09*k); r1=r0*.88; e=dirv(P[k],P[k+1]); f=lambda p,k=k: u(cone(p,P[k]+e*r0*.75,P[k+1]-e*r1*(.55 if k<2 else .9),r0,r1),1e9)
                m=(P[k]+P[k+1])/2; ad(f'falange{i}{k}.{s_}','esmalte' if k<2 else 'esmaltep',n1 if k==0 else n2,malha(f,m-.032,m+.032,.0021)); ad(f'junta{i}{k}.{s_}','latao',f'mao.{s_}' if k==0 else n1 if k==1 else n2,malha(lambda p,k=k: n_(p-P[k])-r0*.90,P[k]-.011,P[k]+.011,.0021))
        # botas de couro
        pe=A(*J[f'pe.{s_}']); de=A(*J[f'dedos.{s_}']); ca=A(*J[f'canela.{s_}']); x0=pe[0]; Lx=lambda p: np.stack([(p[...,0]-x0)*l,p[...,1],p[...,2]],-1)
        def bota(p):
            q=Lx(p); d=cone(q,(-.004,.004,.370),(0,.014,.125),.067,.047); d=u(d,elip(q,(0,.026,.058),(.036,.050,.046)),.03); d=u(d,elip(q,(.002,-.062,.052),(.040,.092,.034)),.045); d=u(d,elip(q,(.002,-.128,.044),(.037,.045,.027)),.03); d=np.maximum(d,.0215-q[...,2]); z=q[...,2]
            d=d+.0022*np.sin(z*150+q[...,1]*40+2*np.sin(q[...,0]*50))*np.exp(-((z-.135)/.045)**2); d=np.maximum(d,z-.365); return np.maximum(d,-(cone(q,(-.004,.004,.420),(0,.014,.24),.061,.043)))
        ad('bota.'+s_,'couro',{'t':'bota','l':s_},malha(bota,(x0-.085,-.19,.012),(x0+.085,.095,.38),.0045))
        def sola(p):
            q=Lx(p); y=q[...,1]; lw=.037+.0065*np.sin((y+.06)*17)*(y<.02); f=np.hypot(q[...,0]/lw,(y+.052)/.128); d=(f-1)*.036; h=np.where(y>.012,.0,np.where(y<-.09,.003+.10*np.clip(-y-.12,0,1)**1.4,.006)); s1=np.maximum(d,np.maximum(q[...,2]-.0245,h-q[...,2])); return u(s1,1e9)
        ad('sola.'+s_,'solado',{'t':'bota','l':s_},malha(sola,(x0-.06,-.20,-.006),(x0+.06,.09,.034),.0035))
        for z0,r0 in ((.335,.0715),(.168,.0555)):
            P=[(x0+l*(-.003+r0*np.cos(t)),.0045+(.366-z0)*.040+r0*np.sin(t)*1.02,z0+.004*np.sin(t)) for t in np.linspace(0,2*np.pi,40,endpoint=False)]; V_,N_,T_=cano(P,.0042,8,True); c=V_.mean(0); V_=np.stack([V_[:,0],V_[:,1],c[2]+(V_[:,2]-c[2])*2.6],1); ad(f'correia{int(z0*1000)}.{s_}','couroe',f'canela.{s_}',(V_,N_,T_))
            c=A(x0+l*(r0+.003),-.004,z0); ad(f'fivela{int(z0*1000)}.{s_}','latao',f'canela.{s_}',malha(lambda p: tira(bloco(p,c,(.0035,.0135,.0135),.003),bloco(p,c,(.02,.0082,.0082),.002),.001),c-.02,c+.02,.0021))
    return L
def calca(p):
    q=espelha(p); z=q[...,2]; d=pernas(p,.009)+.014*np.clip((z-.60)/.15,0,1); d=u(d,elip(q,(0,.006,.955),(.118,.082,.09)),.05); th=np.arctan2(q[...,0]-.095,-q[...,1])
    return np.maximum(d+.0035*np.sin(z*95+1.7*np.sin(th*2)+th)*(np.exp(-((z-.50)/.09)**2)+.8*np.exp(-((z-.37)/.05)**2)),np.maximum(.30-z,z-1.03))
def manta(p):
    """manto curto por cima dos ombros"""
    q=espelha(p); d=tronco(p)-.050; m=cone(q,A(*j('braco.e'))+A(-.03,0,.004),j('antebraco.e'),.092,.112); d=u(d,m,.08); return np.maximum(d,np.maximum(1.10-q[...,2],q[...,0]-.47))
