"""O ciclo da vila: a mesma rua em cada hora. Mexe só no céu, no sol, na água e na força das lâmpadas; a cena não muda."""
from nucleo import *; import luz,vila,fora
#        céu fotografado                     giro força sat | sol (de onde vem, altura, força, cor) | lâmpadas exposição neblina chuva poça molhado branco (K)
FASES={'sol':('syferfontein_1d_clear_puresky',None,1.25,1.0,(-35,46,15,'#ffe3bd'),.13,.0,0,0,(.52,.60),1.0,0),
 'mapa':('qwantani_dusk_1_puresky',150,.42,1.25,None,1.9,1.1,0,0,(.42,.48),.6,5200),
 'tarde':('qwantani_sunset_puresky',None,.8,1.0,(-14,9,6.0,'#ff9a55'),.8,.3,.004,0,(.45,.52),.9,0),
 'chuva':('kloppenheim_06_puresky',40,.42,.22,None,.95,.7,.009,1,(.35,.43),.34,5900),
 'noite':('qwantani_dusk_1_puresky',0,.11,1.5,None,.95,.85,.012,0,(.41,.48),.42,5000)}
def rumo(n):
    """em que direção o céu fotografado é mais claro (graus), pra alinhar com o sol da cena"""
    im=bpy.data.images.load(f'{AQUI}/hd/{n}.hdr'); w,h=im.size; import numpy as np; a=np.empty(w*h*4,'f'); im.pixels.foreach_get(a); a=a.reshape(h,w,4)[:,:,:3].sum(2); y,x=np.unravel_index(a.argmax(),a.shape); return -((x+.5)/w-.5)*360,((y+.5)/h-.5)*180
def _molha(m,f):
    if not m.use_nodes: return
    for b in m.node_tree.nodes:
        if b.type=='BSDF_PRINCIPLED':
            e=b.inputs['Roughness']
            if e.is_linked: q=m.node_tree.nodes.new('ShaderNodeMath'); q.operation='MULTIPLY'; q.inputs[1].default_value=f; m.node_tree.links.new(e.links[0].from_socket,q.inputs[0]); m.node_tree.links.new(q.outputs[0],e)
            else: e.default_value*=f
def neblina(d,caixa_=((-104,-14),(3,29),(0,15))):
    (a,b),(c,e),(f,g)=caixa_; o=caixa(b-a,e-c,g-f,((a+b)/2,(c+e)/2,(f+g)/2),'preto',0); m=bpy.data.materials.new('neblina'); m.use_nodes=True; n=m.node_tree.nodes; n.clear(); v=n.new('ShaderNodeVolumeScatter'); v.inputs['Density'].default_value=d; v.inputs['Anisotropy'].default_value=.45; s=n.new('ShaderNodeOutputMaterial'); m.node_tree.links.new(v.outputs[0],s.inputs['Volume']); o.data.materials[0]=m
def ondula(m):
    """a gota que bate na poça: cada célula tem um anel de tamanho sorteado, que só mexe no reflexo"""
    n=m.node_tree.nodes; l=m.node_tree.links; uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'; v=n.new('ShaderNodeTexVoronoi'); v.voronoi_dimensions='2D'; v.inputs['Scale'].default_value=5.5; l.new(uv.outputs[0],v.inputs['Vector']); c=n.new('ShaderNodeSeparateColor'); l.new(v.outputs['Color'],c.inputs[0])
    def mt(op,*a):
        x=n.new('ShaderNodeMath'); x.operation=op
        for i,q in enumerate(a): l.new(q,x.inputs[i]) if hasattr(q,'links') else setattr(x.inputs[i],'default_value',q)
        return x.outputs[0]
    r=mt('MULTIPLY',c.outputs[0],.42); a=mt('DIVIDE',mt('SUBTRACT',v.outputs['Distance'],r),.045); h=mt('MULTIPLY',mt('EXPONENT',mt('MULTIPLY',mt('MULTIPLY',a,a),-.5)),mt('COSINE',mt('MULTIPLY',a,2.6))); h=mt('MULTIPLY',h,mt('SUBTRACT',1.05,c.outputs[0]))
    b=next(x for x in n if x.type=='BSDF_PRINCIPLED'); e=b.inputs['Normal']; u=n.new('ShaderNodeBump'); u.inputs['Strength'].default_value=1; u.inputs['Distance'].default_value=.0022; l.new(h,u.inputs['Height']); l.new(e.links[0].from_socket,u.inputs['Normal']); l.new(u.outputs[0],e)
def chuva(n=15000,longe=()):
    """riscos finos caindo tortos do vento"""
    q=random.Random(8); m=bpy.data.materials.new('gota'); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.8,.85,.9,1); b.inputs['Alpha'].default_value=.42; b.inputs['Roughness'].default_value=.3; b.inputs['Transmission Weight'].default_value=.55
    P=[];F=[]; d=V((.05,.03,1)).normalized()
    for _ in range(n):
        x=q.uniform(-98,-52) if q.random()<.6 else q.uniform(-97,-84); p=V((x,q.uniform(11.4,20.6),q.uniform(.1,11))); L=q.uniform(.22,.5)
        if any((p.x-c[0])**2+(p.y-c[1])**2<7 for c in longe): continue
        w=q.uniform(.0014,.0026); k=len(P)
        for u in (V((w,0,0)),V((0,w,0))): P+=[p-u,p+u,p+u+d*L,p-u+d*L]
        F+=[(k,k+1,k+2,k+3),(k+4,k+5,k+6,k+7)]
    o=fora._malha('chuva',[tuple(p) for p in P],F,[m],suave=False); o.visible_shadow=False
def aplica(n,cams=()):
    ceu,giro,f,sat,s,k,ex,nev,ch,poca,mol,luz.WB=FASES[n]
    if giro is None: giro=rumo(ceu)[0]-s[0]
    luz.ceuhdr(ceu,giro,f,sat)
    if s: az,el,fo,cor=s; z,e=math.radians(az),math.radians(el); luz.sol(tuple(-V((math.cos(z)*math.cos(e),math.sin(z)*math.cos(e),math.sin(e)))),fo,cor,.6)
    for l in bpy.data.lights:
        if l.type in('POINT','SPOT'): l.energy*=k
    for m in bpy.data.materials:
        r=m.name.split('|')[0]
        if r=='rua': w=m.node_tree.nodes['poca']; w.inputs[1].default_value,w.inputs[2].default_value=poca; m.node_tree.nodes['molhado'].inputs[1].default_value=min(1,.52*mol/.8 if mol<1 else 1.0); ondula(m) if ch else None
        elif mol<.5 and r in('laje','meiofio','seixo','ardosia','listra','CoffeeCart_01'): _molha(m,.45)
    if s and s[1]>30:                                            # de dia as lâmpadas da rua ficam apagadas; as de dentro de casa seguem
        for m in bpy.data.materials:
            r=m.name.split('.')[0]
            if r in('bulbo','lamp2','lamp3'): next(b for b in m.node_tree.nodes if b.type=='BSDF_PRINCIPLED').inputs['Emission Strength'].default_value=.55
            if 'brasa' in (m.node_tree.nodes if m.use_nodes else ()): b=m.node_tree.nodes['brasa']; b.inputs[0].default_value=(.75,.78,.78,1); b.inputs[1].default_value=.35
    if nev: neblina(nev)
    if ch: chuva(longe=cams)
    return ex
